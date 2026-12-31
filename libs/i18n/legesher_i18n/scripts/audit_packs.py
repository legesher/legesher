#!/usr/bin/env python3
"""Audit every shipped language pack with the Unicode/script safety layer.

Walks ``libs/i18n/language-packs/{target}/{lang}/.../packs/*.yml`` for every
programming language that has a folder there (or the one ``--target`` names),
loads each pack with full inheritance resolution, and runs :meth:`SchemaValidator.validate_pack_strict`
over the merged result. Findings are grouped by language and by finding-code,
printed as a readable report, and the process exits non-zero when any finding
is present.

This is the engine behind the ``validate-packs`` CI job. The data-correction
PRs (CORE-1318) cleared every **error**, so the job now runs this **blocking**:
the process exits non-zero on any error (safety / correctness), while advisory
**warnings** (descriptions-as-terms, non-ASCII digits) are surfaced for native
review without failing CI.

Two of the aggregated checks are Python-specific and are switched off for
non-Python targets (CORE-1372): the CPython-XID min-interpreter check and the
cross-partition collision pass. See :data:`_PYTHON_GATE_TARGETS`. The remaining
per-target grammar (version tokens, identifier rules, partitions) is owned by
CORE-1503's per-target profiles.

A pack for any other programming language must carry a ``default.yml``: it is
the file the loader reads when a caller names no version, and without it a pack
that exists is reported as not found. Its words must be those of the version
it states.

Usage::

    python -m legesher_i18n.scripts.audit_packs                    # every pack
    python -m legesher_i18n.scripts.audit_packs --lang si          # one language
    python -m legesher_i18n.scripts.audit_packs --target python    # one target
    python -m legesher_i18n.scripts.audit_packs --quiet            # summary only
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

from legesher_i18n.pack_loader import LanguagePackLoader
from legesher_i18n.schema_validator import (
    Finding,
    LanguagePackSchema,
    SchemaValidator,
)
from legesher_i18n.word_history import WORD_SECTIONS

# Targets whose packs run the Python-specific gates in ``validate_pack_strict``:
# the CPython-XID min-interpreter check (a CPython-only Unicode-version trap)
# and the cross-partition collision pass (CPython's ``tokenize`` dispatches
# flat, so a value shared across partitions round-trips to the wrong token —
# CORE-710). JavaScript's acorn AST is category-aware, so cross-partition
# homonyms are legal and neither gate applies. Interim seed for the per-target
# profiles formalised in CORE-1503.
_PYTHON_GATE_TARGETS: frozenset[str] = frozenset({"python"})

_DEFAULT_TARGET = "python"

# This file lives at libs/i18n/legesher_i18n/scripts/audit_packs.py; the packs
# live at libs/i18n/language-packs/<target>.
_PACKS_ROOT = Path(__file__).resolve().parents[2] / "language-packs"


def _language_packs_root(target: str = _DEFAULT_TARGET) -> Path:
    """Return the ``language-packs/<target>`` directory in the working tree."""
    return _PACKS_ROOT / target


def _targets_in_tree() -> list[str]:
    """Every programming language with a folder under ``language-packs``.

    Read from the folders and never from a list, so a new target cannot be
    left out of the audit. The folders are the ones the ``legesher-packs``
    build ships.
    """
    if not _PACKS_ROOT.is_dir():
        return []
    return sorted(
        path.name
        for path in _PACKS_ROOT.iterdir()
        if path.is_dir() and path.name != "__pycache__" and path.name[0] != "."
    )


def _discover_pack_files(
    root: Path, lang_filter: str | None, target: str = _DEFAULT_TARGET
) -> list[Path]:
    """Return every concrete pack YAML under *root*, optionally filtered.

    Skips the top-level ``version-index.yml`` and any non-pack YAML; only files
    living inside a ``packs/`` directory are returned.
    """
    files: list[Path] = []
    for path in sorted(root.glob(f"*/legesher_i18n_{target}_*/packs/*.yml")):
        lang = path.parents[2].name
        if lang_filter and lang != lang_filter:
            continue
        files.append(path)
    return files


def _pack_files_by_target(
    targets: list[str], lang: str | None
) -> dict[str, list[Path]]:
    """The pack files of each programming language in ``targets``.

    Raises:
        FileNotFoundError: When a target folder holds no pack, or no target
            has a pack for ``lang``. A language need not have a pack for every
            target, but a folder in which nothing is found is a broken layout,
            and passing it would leave its packs unread.
    """
    files: dict[str, list[Path]] = {}
    for target in targets:
        root = _language_packs_root(target)
        files[target] = _discover_pack_files(root, lang, target)
        if not files[target] and not (
            lang and _discover_pack_files(root, None, target)
        ):
            raise FileNotFoundError(f"No pack files found under {root}")
    if not any(files.values()):
        raise FileNotFoundError(f"No {lang or 'language'} pack found in {_PACKS_ROOT}")
    return files


def _default_findings(
    loader: LanguagePackLoader, pack_files: list[Path], target: str
) -> list[tuple[str, str, list[Finding]]]:
    """Each pack whose ``default.yml`` is missing or is not one of its versions.

    ``default.yml`` is what a caller that names no version is served. It is no
    version of its own: the word history and the release comparison read the
    ``X.Y.yml`` files, so its words must be those of the version it states.
    Python packs have no ``default.yml``: their callers always name a version.
    """
    if target == _DEFAULT_TARGET:
        return []
    found: list[tuple[str, str, list[Finding]]] = []
    for folder in sorted({path.parent for path in pack_files}):
        lang = folder.parents[1].name
        if not (folder / "default.yml").is_file():
            code = "missing-default"
            message = (
                "the pack has no default.yml, so it is not found when no version "
                "is named"
            )
        else:
            try:
                default = loader.load(lang, target, enforce_min_interpreter=False)
                stated = loader.load(
                    lang, target, default.version, enforce_min_interpreter=False
                )
            except Exception as exc:  # noqa: BLE001 (report, don't abort the run)
                code = "default-version"
                message = (
                    "default.yml or the version it states does not load: "
                    f"{type(exc).__name__}: {exc}"
                )
            else:
                differ = [
                    section
                    for section in WORD_SECTIONS
                    if getattr(default, section) != getattr(stated, section)
                ]
                # The loader answers a later version with the newest it has.
                if not (folder / f"{default.version}.yml").is_file():
                    code = "default-version"
                    message = (
                        f"default.yml states version {default.version}, which the "
                        "pack does not have"
                    )
                elif differ:
                    code = "default-differs"
                    message = (
                        f"default.yml states version {default.version} and has other "
                        f"{', '.join(differ)} than {default.version}.yml"
                    )
                else:
                    continue
        location = str(folder / "default.yml")
        found.append((lang, "default", [Finding("error", code, location, message)]))
    return found


def _audit_pack_file(
    loader: LanguagePackLoader,
    pack_file: Path,
    target: str = _DEFAULT_TARGET,
) -> tuple[str, str, list[Finding]]:
    """Load + audit one pack file. Returns (lang, version, findings).

    Loads through the inheritance-resolving loader so the audit sees the merged
    pack a consumer would actually get. A load failure (malformed YAML, missing
    parent) is surfaced as a single ``load-error`` finding rather than crashing
    the whole run. The Python-only gates run only when *target* is in
    :data:`_PYTHON_GATE_TARGETS`.
    """
    lang = pack_file.parents[2].name
    version = pack_file.stem  # e.g. "3.13" or "default"
    python_gates = target in _PYTHON_GATE_TARGETS

    try:
        # enforce_min_interpreter=False: the auditor inspects the raw pack
        # (it has its own check_min_interpreter_identifier); it must see the
        # 3.13-only Sinhala values rather than have the loader refuse them.
        pack = loader.load(
            lang,
            target,
            None if version == "default" else version,
            enforce_min_interpreter=False,
        )
    except Exception as exc:  # noqa: BLE001 — report, don't abort the run
        return (
            lang,
            version,
            [
                Finding(
                    severity="error",
                    code="load-error",
                    location=str(pack_file),
                    message=f"{type(exc).__name__}: {exc}",
                )
            ],
        )

    # ``validate_pack_strict`` wants a LanguagePackSchema. Build one via
    # ``model_construct`` from the already-merged pack, *bypassing* Pydantic's
    # ``validate_mappings``: that legacy validator's ``str.isidentifier`` check
    # is interpreter-version-dependent and would reject legitimate ZWJ-bearing
    # Sinhala values before the deterministic safety layer ever sees them. The
    # safety layer is the authority here.
    schema = LanguagePackSchema.model_construct(
        language=pack.language,
        target=pack.target,
        version=pack.version,
        extends=None,
        keywords=dict(pack.keywords),
        builtins=dict(pack.builtins),
        exceptions=dict(pack.exceptions),
        implicit_params=dict(pack.implicit_params),
        # getattr: the audit seam accepts pack-like objects (tests pass duck-
        # typed stubs), and packs predating the members field audit as empty.
        members=dict(getattr(pack, "members", {}) or {}),
        operators={},
        standard_library={},
        cultural_notes=[],
        metadata=pack.metadata,
    )
    findings = SchemaValidator.validate_pack_strict(
        schema,
        lang,
        run_min_interpreter=python_gates,
        run_cross_section=python_gates,
    )
    return lang, version, findings


def _print_report(
    results: list[tuple[str, str, list[Finding]]], quiet: bool, audited: int
) -> tuple[int, int]:
    """Print the grouped report and return ``(errors, warnings)``.

    ``audited`` is the number of pack files read. A file can have more than one
    entry in ``results``, and a missing ``default.yml`` has one and no file.

    Errors are BLOCKING (safety / correctness: foreign script, NFKC instability,
    keyword collisions, illegal format chars, min-interpreter traps, duplicate
    targets, invalid identifiers). Warnings are ADVISORY quality signals
    (descriptions-as-terms, non-ASCII digits) that surface for native review but
    do not fail the gate.
    """
    by_lang: dict[str, list[tuple[str, Finding]]] = defaultdict(list)
    code_counter: Counter[str] = Counter()
    errors = 0
    warnings = 0

    for lang, version, findings in results:
        for finding in findings:
            by_lang[lang].append((version, finding))
            code_counter[finding.code] += 1
            if finding.severity == "error":
                errors += 1
            else:
                warnings += 1

    if not quiet:
        for lang in sorted(by_lang):
            print(f"\n=== {lang} ({len(by_lang[lang])} findings) ===")
            for version, finding in sorted(
                by_lang[lang],
                key=lambda vf: (vf[0], vf[1].code, vf[1].location, vf[1].message),
            ):
                print(
                    f"  [{finding.severity}] {finding.code} "
                    f"({lang} {version}) {finding.location}: {finding.message}"
                )

    print("\n--- Audit summary ---")
    print(f"Packs audited: {audited}")
    print(f"Languages with findings: {len(by_lang)}")
    print(f"Blocking errors: {errors}")
    print(f"Advisory warnings: {warnings}")
    if code_counter:
        print("By code:")
        for code, count in code_counter.most_common():
            print(f"  {code}: {count}")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns a process exit code (0 == clean)."""
    targets = _targets_in_tree()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lang",
        default=None,
        help="Audit only this language code (e.g. 'si'). Default: all packs.",
    )
    parser.add_argument(
        "--target",
        default=None,
        choices=targets,
        help=(
            "Audit only this programming language. Default: every one with a "
            "folder under language-packs. Targets other than Python skip the "
            "CPython-only gates."
        ),
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Print only the summary, not per-finding detail.",
    )
    args = parser.parse_args(argv)

    try:
        files = _pack_files_by_target(
            [args.target] if args.target else targets, args.lang
        )
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2

    # The tree being walked, not the installed legesher-packs: a finding
    # names a file, so the pack audited must be loaded from that file.
    loader = LanguagePackLoader(packs_dir=_PACKS_ROOT.resolve())
    results: list[tuple[str, str, list[Finding]]] = []
    for target, pack_files in files.items():
        for lang, version, findings in [
            *(_audit_pack_file(loader, pf, target) for pf in pack_files),
            *_default_findings(loader, pack_files, target),
        ]:
            label = lang if target == _DEFAULT_TARGET else f"{target}/{lang}"
            results.append((label, version, findings))
    errors, _warnings = _print_report(
        results, args.quiet, sum(map(len, files.values()))
    )

    # BLOCKING gate (CORE-1318): fail only on ERRORS. Advisory warnings
    # (descriptions-as-terms, non-ASCII digits) are surfaced for native review
    # but do not fail CI. The data-correction PRs cleared every error, so the
    # validate-packs workflow now runs this without continue-on-error.
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
