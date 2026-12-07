"""Build hook for legesher-packs: the pack files, copied byte for byte.

The pack files are generated into ``libs/i18n/language-packs/`` and stay
there. This hook maps them into the artifact under ``legesher_packs/``
without copying anything into the source tree, and writes the manifest.

Two ways in:

* **From the monorepo** (the default, or ``-C packs-source=<dir>``): the
  source is the directory that holds one folder per target language. The
  hook maps every pack file, writes ``legesher_packs/manifest.json`` and
  maps the optional inputs below.
* **From the sdist**: the sdist already carries ``legesher_packs/python/``
  and its manifest. The hook checks every file against the manifest's
  checksum and refuses the build on any difference.

Optional inputs, each a ``-C`` (``--config-setting``) value:

* ``packs-source``: the pack tree to build from, instead of the monorepo's.
* ``generation-record``: a JSON object with ``database_revision`` and
  ``gates``, written where the packs were generated. Recorded as the
  manifest's ``generation``; ``null`` when none is given.
* ``history-dir``: the word history, one file per pack. Copied to
  ``legesher_packs/history/`` and listed in the manifest.

Standard library only: the hook runs in an isolated build environment.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess  # nosec B404 - git is run with a fixed argument list
from pathlib import Path
from typing import Any

PACKAGE_DIR = "legesher_packs"
MANIFEST = f"{PACKAGE_DIR}/manifest.json"
HISTORY_DIR = f"{PACKAGE_DIR}/history"
DATASET = "legesher/language-packs"
MANIFEST_FORMAT = 1

#: The tree, relative to this file, when building inside the monorepo.
_MONOREPO_SOURCE = Path("..") / "i18n" / "language-packs"

#: The same pattern the pack version hook reads (require_pack_version_bump).
_VERSION_IN_INIT = re.compile(r'^__version__\s*=\s*"(?P<version>[^"]+)"', re.M)
_RELEASE_NUMBER = re.compile(r"\d+\.\d+\.\d+")

#: Files directly under a target folder that ship beside the packs.
_TARGET_FILES = ("version-index.yml",)


class PacksBuildError(RuntimeError):
    """The pack tree or the build inputs cannot make a correct package."""


def pdm_build_hook_enabled(context: Any) -> bool:
    # An editable install points at the source package, which holds no pack
    # files; the loader then falls through to its other sources.
    return context.target != "editable"


def pdm_build_update_files(context: Any, files: dict[str, Path]) -> None:
    root = Path(context.root)
    settings = context.config_settings
    source = _source(root, settings)
    if source is None:
        verify_against_manifest(root / PACKAGE_DIR)
        return

    _refuse_build_output_in_source(root)
    packs = collect_pack_files(source)
    history = collect_history_files(_optional_dir(settings, "history-dir"))
    for rel, path in packs.items():
        files[f"{PACKAGE_DIR}/{rel}"] = path
    for rel, path in history.items():
        files[f"{HISTORY_DIR}/{rel}"] = path

    manifest = build_manifest(
        version=context.config.metadata["version"],
        source=source,
        packs=packs,
        history=history,
        generation=_generation_record(settings),
    )
    out = context.ensure_build_dir() / MANIFEST
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    files[MANIFEST] = out


def _source(root: Path, settings: dict[str, Any]) -> Path | None:
    """The pack tree to build from, or None when building from an sdist.

    An unpacked sdist has ``PKG-INFO`` at its root. Its files were mapped
    when the sdist was built, so the inputs (which a frontend passes to both
    steps of an sdist-then-wheel build) are not applied a second time.
    """
    if (root / "PKG-INFO").is_file():
        if not (root / MANIFEST).is_file():
            raise PacksBuildError(f"the sdist at {root} carries no {MANIFEST}")
        return None
    given = settings.get("packs-source")
    if given:
        path = Path(given).resolve()
        if not path.is_dir():
            raise PacksBuildError(f"packs-source {path} is not a directory")
        return path
    default = (root / _MONOREPO_SOURCE).resolve()
    if default.is_dir():
        return default
    raise PacksBuildError(
        f"no pack tree at {default}: build from the monorepo, from an sdist, "
        "or pass -C packs-source=<dir>"
    )


def _refuse_build_output_in_source(root: Path) -> None:
    """Files the hook generates must not also sit in the source package.

    pdm-backend includes everything under ``legesher_packs/``, so a stale
    copy there would ship beside (or instead of) the tree's files.
    """
    for rel in (f"{PACKAGE_DIR}/python", MANIFEST, HISTORY_DIR):
        if (root / rel).exists():
            raise PacksBuildError(
                f"{root / rel} exists in the source package; the build "
                "writes it. Remove it and build again."
            )


def collect_pack_files(source: Path) -> dict[str, Path]:
    """Every file that ships, keyed by its path under ``legesher_packs/``.

    For each target folder: its ``version-index.yml``, and for each language
    folder the module's ``__init__.py`` (the language's own release number)
    and every ``packs/*.yml``. Every folder under a target must be a pack.
    """
    files: dict[str, Path] = {}
    targets = sorted(p for p in source.iterdir() if _shipped_dir(p))
    if not targets:
        raise PacksBuildError(f"{source} holds no target folder")
    for target_dir in targets:
        target = target_dir.name
        for path in sorted(target_dir.iterdir()):
            if path.is_dir() or path.name.startswith("."):
                continue
            if path.name not in _TARGET_FILES:
                raise PacksBuildError(
                    f"{path} is not a pack folder or a known file "
                    f"({', '.join(_TARGET_FILES)}); it would not ship"
                )
            files[f"{target}/{path.name}"] = path
        languages = sorted(p for p in target_dir.iterdir() if _shipped_dir(p))
        if not languages:
            raise PacksBuildError(f"{target_dir} holds no language folder")
        for lang_dir in languages:
            module = f"legesher_i18n_{target}_{lang_dir.name}"
            module_dir = lang_dir / module
            init = module_dir / "__init__.py"
            tiers = sorted((module_dir / "packs").glob("*.yml"))
            if not init.is_file() or not tiers:
                raise PacksBuildError(
                    f"{lang_dir} is not a pack: it needs {module}/__init__.py "
                    f"and at least one {module}/packs/*.yml"
                )
            read_release_number(init)
            base = f"{target}/{lang_dir.name}/{module}"
            files[f"{base}/__init__.py"] = init
            for tier in tiers:
                files[f"{base}/packs/{tier.name}"] = tier
    for path in files.values():
        if path.is_symlink():
            raise PacksBuildError(f"{path} is a symbolic link; packs ship files")
    return files


def _shipped_dir(path: Path) -> bool:
    return (
        path.is_dir() and path.name != "__pycache__" and not path.name.startswith(".")
    )


def read_release_number(init: Path) -> str:
    """A language's own release number, from the ``__init__.py`` beside its packs.

    Refuses what the loader cannot read as a number: no ``__version__`` line,
    more than one, or a value that is not three dot-separated digit groups.
    """
    found = _VERSION_IN_INIT.findall(init.read_text(encoding="utf-8"))
    if len(found) != 1:
        raise PacksBuildError(
            f'{init} must declare __version__ = "X.Y.Z" once (found {len(found)})'
        )
    if not _RELEASE_NUMBER.fullmatch(found[0]):
        raise PacksBuildError(f"{init} declares __version__ {found[0]!r}, not X.Y.Z")
    return found[0]


def collect_history_files(history_dir: Path | None) -> dict[str, Path]:
    """The word history files, keyed by their path under ``history/``."""
    if history_dir is None:
        return {}
    files: dict[str, Path] = {}
    for path in sorted(history_dir.rglob("*")):
        if path.is_symlink():
            raise PacksBuildError(f"{path} is a symbolic link; history ships files")
        if path.is_file():
            files[path.relative_to(history_dir).as_posix()] = path
    return files


def _optional_dir(settings: dict[str, Any], key: str) -> Path | None:
    given = settings.get(key)
    if not given:
        return None
    path = Path(given).resolve()
    if not path.is_dir():
        raise PacksBuildError(f"{key} {path} is not a directory")
    return path


def _generation_record(settings: dict[str, Any]) -> dict[str, Any] | None:
    given = settings.get("generation-record")
    if not given:
        return None
    record = json.loads(Path(given).read_text(encoding="utf-8"))
    if (
        not isinstance(record, dict)
        or not {"database_revision", "gates"} <= record.keys()
    ):
        raise PacksBuildError(
            f"generation-record {given} must be a JSON object with "
            "database_revision and gates"
        )
    return record


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(checksums: dict[str, str]) -> str:
    """One checksum over every listed file: its path and its own checksum."""
    lines = "".join(f"{rel}\t{checksums[rel]}\n" for rel in sorted(checksums))
    return "sha256:" + hashlib.sha256(lines.encode("utf-8")).hexdigest()


def build_manifest(
    *,
    version: str,
    source: Path,
    packs: dict[str, Path],
    history: dict[str, Path],
    generation: dict[str, Any] | None,
) -> dict[str, Any]:
    checksums = {rel: sha256(path) for rel, path in packs.items()}
    checksums.update({f"history/{rel}": sha256(path) for rel, path in history.items()})
    languages: dict[str, dict[str, str]] = {}
    for rel, path in packs.items():
        parts = rel.split("/")
        if len(parts) == 4 and parts[3] == "__init__.py":
            languages.setdefault(parts[0], {})[parts[1]] = read_release_number(path)
    return {
        "format": MANIFEST_FORMAT,
        "package": "legesher-packs",
        "version": version,
        "dataset": DATASET,
        # The dataset revision published from the same files. The release run
        # records it; a local build has none.
        "dataset_revision": None,
        "source": _git_source(source),
        "generation": generation,
        "languages": languages,
        "files": dict(sorted(checksums.items())),
        "fingerprint": fingerprint(checksums),
    }


def _git_source(source: Path) -> dict[str, str | None]:
    """The commit the pack tree was read at, and whether it matched it."""
    try:
        commit = subprocess.run(  # nosec B603 B607 - fixed arguments, no shell
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        status = subprocess.run(  # nosec B603 B607 - fixed arguments, no shell
            ["git", "-C", str(source), "status", "--porcelain", "--", "."],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "tree": None}
    return {"commit": commit, "tree": "dirty" if status.strip() else "clean"}


def verify_against_manifest(package_dir: Path) -> None:
    """Building from an sdist: every shipped file must match the manifest."""
    manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
    listed: dict[str, str] = manifest["files"]
    present = {
        p.relative_to(package_dir).as_posix()
        for sub in ("python", "history")
        if (package_dir / sub).is_dir()
        for p in (package_dir / sub).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    problems = sorted(
        [f"{rel}: not in the manifest" for rel in present - listed.keys()]
        + [f"{rel}: listed but missing" for rel in listed.keys() - present]
        + [
            f"{rel}: checksum differs"
            for rel in present & listed.keys()
            if sha256(package_dir / rel) != listed[rel]
        ]
    )
    if fingerprint(listed) != manifest["fingerprint"]:
        problems.append("fingerprint: does not match the listed checksums")
    if problems:
        raise PacksBuildError(
            "the sdist's files do not match its manifest:\n  " + "\n  ".join(problems)
        )
