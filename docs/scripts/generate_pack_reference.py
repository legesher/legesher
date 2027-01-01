"""Generate the docs site's pack reference data from the installed legesher-packs.

The reference pages document what a user installs, so their data is read from
the ``legesher-packs`` distribution installed in the running interpreter (the
version pinned in ``docs/scripts/requirements.txt``), never from the pack tree
in this repository.

Outputs under ``--out``:

* ``index.json``: the release details (the package's own version and the
  dataset revision built from the same files) and one entry per language with
  its release number, stage, names and term counts.
* ``languages/<code>.json``: one language's tables at the newest Python
  version the pack covers, each row with the versions its word applies to.

Where each fact comes from:

* Words, Python versions, each language's release number and stage: the
  installed package (its pack files, ``manifest.json`` and each pack's
  ``__init__.py``).
* The spelling of Python's own names: Python. The packs key built-in names in
  lowercase (``valueerror``); a page shows the name a reader types.
* Names, BCP 47 tags and script direction: the language registry,
  ``libs/i18n/legesher_i18n/languages.json``. It is not a pack file.
* The tables themselves: ``load_pack_view`` in
  ``scripts/generate_reference_docs.py``, the view the review templates are
  built from, pointed at the installed package.

The generator refuses, naming the offender, when the installed package is not
what its manifest lists (its version, its languages and every file), when the
manifest names no dataset revision (a build from a checkout, such as the one in
this repository's own environment, and not a release), when a
pack's version files disagree on its stage, when the package carries a language
the registry does not know or a built-in name with no known spelling, or when
it carries no version index.

``--check`` regenerates into a temporary directory and compares it with
``--out``; it exits 1 and lists the files that differ.
"""

from __future__ import annotations

import argparse
import builtins
import filecmp
import hashlib
import importlib.util
import json
import sys
import tempfile
import typing
from importlib import metadata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "libs" / "i18n"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import generate_reference_docs as reference  # noqa: E402
from legesher_i18n.pack_loader import PACKS_PACKAGE, read_pack_version  # noqa: E402
from legesher_i18n.schema_validator import LanguagePackMetadata  # noqa: E402

#: The distribution the pages are built from, and the import name
#: ``legesher-i18n`` finds it by.
DISTRIBUTION = "legesher-packs"
IMPORT_NAME = PACKS_PACKAGE
TARGET = "python"
#: The layout of ``manifest.json`` this reads, and the layout of the data it writes.
MANIFEST_FORMAT = 1
FORMAT = 1

DEFAULT_OUT = REPO_ROOT / "docs" / "pack-reference"

#: Built-in names added after Python 3.10, the oldest version this runs on. An
#: interpreter older than one of them cannot be asked how it is spelled, and
#: the data must not depend on the interpreter that generates it.
NEWER_NAMES = (
    "BaseExceptionGroup",
    "ExceptionGroup",
    "PythonFinalizationError",
    "ImportCycleError",
    "__lazy_import__",
    "frozendict",
    "sentinel",
)

#: The stage values and the stage of a pack that states none, both from the
#: pack metadata schema, so this file never names a stage of its own.
_STAGE_FIELD = LanguagePackMetadata.model_fields["review_status"]
STAGES: tuple[str, ...] = typing.get_args(_STAGE_FIELD.annotation)
DEFAULT_STAGE: str = _STAGE_FIELD.default


class PackReferenceError(Exception):
    """The installed package cannot be turned into reference data."""


def installed_package_root() -> Path:
    """The directory of the ``legesher-packs`` installed in this interpreter.

    Found with ``find_spec``, as ``legesher-i18n`` finds it: the package is
    data, and nothing in it is imported or run.
    """
    try:
        spec = importlib.util.find_spec(IMPORT_NAME)
    except (ImportError, ValueError):
        spec = None
    if spec is None or not spec.submodule_search_locations:
        raise PackReferenceError(
            f"{DISTRIBUTION} is not installed in this interpreter ({sys.executable}). "
            "Install docs/scripts/requirements.txt, which pins it."
        )
    return Path(next(iter(spec.submodule_search_locations))).resolve()


def load_manifest(root: Path) -> dict:
    """The package's ``manifest.json``, checked against the installed version."""
    path = root / "manifest.json"
    if not path.is_file():
        raise PackReferenceError(
            f"{path} is missing: {root} is not a built {DISTRIBUTION} "
            "(a source checkout has no manifest). Run the generator with `make "
            "generate-pack-reference`, or with an interpreter that has the release "
            "docs/scripts/requirements.txt pins, not this repository's own copy."
        )
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("format") != MANIFEST_FORMAT:
        raise PackReferenceError(
            f"{path} is format {manifest.get('format')}, and this generator reads "
            f"format {MANIFEST_FORMAT}."
        )
    if manifest.get("package") != DISTRIBUTION:
        raise PackReferenceError(
            f"{path} describes {manifest.get('package')!r}, not {DISTRIBUTION!r}."
        )
    if TARGET not in manifest.get("languages", {}):
        raise PackReferenceError(f"{path} lists no {TARGET!r} languages.")
    if not manifest.get("dataset_revision"):
        raise PackReferenceError(
            f"{path} names no dataset revision: {root} was built from a checkout, "
            f"not released. The repository's own environment holds such a build of "
            f"{DISTRIBUTION}. Run the generator with `make generate-pack-reference`, "
            "or with an interpreter that has the release docs/scripts/requirements.txt "
            "pins."
        )
    return manifest


def check_installed_version(manifest: dict) -> None:
    """Refuse when the installed distribution and its manifest name different versions."""
    try:
        installed = metadata.version(DISTRIBUTION)
    except metadata.PackageNotFoundError as error:
        raise PackReferenceError(
            f"{DISTRIBUTION} has no installed distribution metadata."
        ) from error
    if installed != manifest["version"]:
        raise PackReferenceError(
            f"the installed {DISTRIBUTION} is {installed} but its manifest says "
            f"{manifest['version']}."
        )


def check_files(root: Path, manifest: dict) -> None:
    """Refuse a package whose files are not the ones its manifest lists.

    The pages say what one release holds. A pack file edited, added or removed
    after the build would put something else on them.
    """
    listed: dict[str, str] = manifest["files"]
    present = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        # Python writes the .pyc files itself, when the package is imported.
        if path.is_file() and path.suffix != ".pyc"
    } - {"__init__.py", "manifest.json"}
    problems = [f"{name}: missing" for name in listed.keys() - present]
    problems += [f"{name}: not in the manifest" for name in present - listed.keys()]
    problems += [
        f"{name}: not the file the package was built with"
        for name in present & listed.keys()
        if f"sha256:{hashlib.sha256((root / name).read_bytes()).hexdigest()}"
        != listed[name]
    ]
    if problems:
        raise PackReferenceError(
            f"the installed {DISTRIBUTION} is not what its manifest lists. "
            "Install it again.\n  " + "\n  ".join(sorted(problems))
        )


def load_registry() -> dict:
    """The language registry: names, BCP 47 tags and script direction."""
    return reference.load_languages()


def pack_stage(code: str, layers: list[tuple[str, dict]]) -> str:
    """The pack's stage, from ``metadata.review_status`` in its version files.

    The first version file states it, and the pack's README takes its status
    from the same file (``scripts/update_pack_readme_counts.py``). A pack that
    states none there has the schema's default. A later file may repeat the
    stage but not state another: a pack has one, and a page cannot show two.
    """
    stated = {
        version: (data.get("metadata") or {}).get("review_status")
        for version, data in layers
    }
    first = layers[0][0]
    stage = stated[first] or DEFAULT_STAGE
    others = [
        f"{version}.yml: {other}"
        for version, other in stated.items()
        if other not in (None, stage)
    ]
    if others:
        said = stated[first] or f"none, which means {stage}"
        raise PackReferenceError(
            f"{code}: a pack's review_status is the one its first version file "
            f"states ({first}.yml: {said}), and a later file may only repeat it "
            f"({', '.join(others)})."
        )
    if stage not in STAGES:
        raise PackReferenceError(
            f"{code}: review_status {stage!r} is not one of {', '.join(STAGES)}."
        )
    return stage


def python_spelling(section: str, name: str) -> str:
    """Python's own spelling of a built-in *name* the packs key in lowercase.

    ``valueerror`` is ``ValueError`` and ``notimplemented`` is
    ``NotImplemented``. A name Python spells in lowercase comes back as it is.
    """
    if section not in ("builtins", "exceptions"):
        return name
    known = {spelled.lower(): spelled for spelled in (*dir(builtins), *NEWER_NAMES)}
    if name not in known:
        raise PackReferenceError(
            f"{section}.{name}: Python {sys.version_info[0]}.{sys.version_info[1]} has "
            "no such name, so its spelling is unknown. Add it to NEWER_NAMES."
        )
    return known[name]


def _row(section: str, row: reference.TermRow) -> dict:
    """One table row. ``word`` is None for a term the pack has no word for."""
    english = python_spelling(section, row.english)

    def shown(word: str | None) -> str | None:
        # A word equal to its own key says the name stays, and the engine
        # then writes the name as Python has it, never the lowercase key.
        return english if word == row.term else word

    data: dict = {
        "term": row.term,
        "english": english,
        "word": shown(row.word),
        "from": row.applies_from,
    }
    if row.earlier:
        # Each entry: first version, last version, the word used across them.
        data["earlier"] = [
            [first, last, shown(word)] for first, last, word in row.earlier
        ]
    return data


def build_language(code: str, *, root: Path, manifest: dict, registry: dict) -> dict:
    """One language's reference data, from the package directory *root*."""
    packs_root = root / TARGET
    release = manifest["languages"][TARGET][code]
    if code not in registry:
        raise PackReferenceError(
            f"{code}: the package carries this language but the language registry "
            f"({reference.LANGUAGES_JSON.relative_to(REPO_ROOT)}) does not."
        )
    packs_dir = reference.find_packs_dir(code, packs_root)
    declared = read_pack_version(packs_dir.parent)
    if declared != release:
        raise PackReferenceError(
            f"{code}: manifest.json says release {release} but "
            f"{packs_dir.parent.name}/__init__.py says {declared}."
        )

    # The view takes the Python version each word starts at from the index
    # beside the packs, and falls back to this repository's own when there is
    # none. A page built from the package never reads the repository's.
    index_path = packs_root / "version-index.yml"
    if not index_path.is_file():
        raise PackReferenceError(
            f"{index_path} is missing: the package carries no version index to "
            "read the Python version of each word from."
        )
    layers = reference.version_layers(packs_dir)
    view = reference.load_pack_view(
        code,
        packs_root=packs_root,
        registry=registry,
        # Named, never the view's default: the page is at the newest Python
        # version the installed pack has a file for.
        python_version=layers[-1][0],
        identity=(DISTRIBUTION, release),
    )
    stage = pack_stage(code, layers)

    sections = []
    for section in reference.SECTIONS:
        rows = view.section_rows(section)
        if not rows:
            continue
        sections.append(
            {
                "id": section,
                "rows": [_row(section, row) for row in rows],
            }
        )

    return {
        "format": FORMAT,
        "code": code,
        "bcp47": view.bcp47,
        "name": view.name,
        "native": view.native,
        "rtl": view.rtl,
        "deprecated": view.status == "deprecated",
        "stage": stage,
        "release": release,
        "python": view.python,
        "python_versions": list(view.python_versions),
        "sections": sections,
    }


def index_entry(language: dict) -> dict:
    """The list page's row for one language."""
    return {
        "code": language["code"],
        "bcp47": language["bcp47"],
        "name": language["name"],
        "native": language["native"],
        "rtl": language["rtl"],
        "deprecated": language["deprecated"],
        "stage": language["stage"],
        "release": language["release"],
        "python_versions": [
            language["python_versions"][0],
            language["python_versions"][-1],
        ],
        "terms": {
            section["id"]: sum(1 for row in section["rows"] if row["word"] is not None)
            for section in language["sections"]
        },
    }


def build_reference(root: Path, registry: dict) -> tuple[dict, dict[str, dict]]:
    """``(index, {code: language data})`` for the package directory *root*."""
    manifest = load_manifest(root)
    codes = sorted(manifest["languages"][TARGET])
    paths = [name.split("/") for name in manifest["files"]]
    folders = {path[1] for path in paths if path[0] == TARGET and len(path) > 2}
    unlisted = sorted(folders - set(codes))
    if unlisted:
        raise PackReferenceError(
            f"the package has files for {', '.join(unlisted)}, but its manifest lists "
            f"no {TARGET} release of it."
        )
    unknown = [code for code in codes if code not in registry]
    if unknown:
        raise PackReferenceError(
            f"the package carries {', '.join(unknown)} but the language registry "
            f"({reference.LANGUAGES_JSON.relative_to(REPO_ROOT)}) does not."
        )
    languages = {
        code: build_language(code, root=root, manifest=manifest, registry=registry)
        for code in codes
    }
    index = {
        "format": FORMAT,
        "package": {"name": manifest["package"], "version": manifest["version"]},
        "dataset": {
            "name": manifest["dataset"],
            "revision": manifest.get("dataset_revision"),
        },
        "target": TARGET,
        "canonical_language": json.loads(
            reference.LANGUAGES_JSON.read_text(encoding="utf-8")
        )["canonical_language"],
        "languages": [index_entry(languages[code]) for code in codes],
    }
    return index, languages


def _dump(data: dict) -> str:
    # Words are written as stored (NFC, joiners kept), never escaped.
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def _dump_language(language: dict) -> str:
    """A language file with one table row per line, so a changed word is a one-line diff."""

    def compact(value: object) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = ["{"]
    for key, value in language.items():
        if key != "sections":
            lines.append(f" {compact(key)}: {compact(value)},")
    lines.append(' "sections": [')
    sections = language["sections"]
    for position, section in enumerate(sections):
        lines.append(f'  {{"id": {compact(section["id"])}, "rows": [')
        rows = section["rows"]
        lines.extend(
            f"   {compact(row)}{',' if number < len(rows) - 1 else ''}"
            for number, row in enumerate(rows)
        )
        lines.append(f"  ]}}{',' if position < len(sections) - 1 else ''}")
    lines.append(" ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_reference(out: Path, index: dict, languages: dict[str, dict]) -> None:
    """Write the data under *out*, removing a language file the package no longer has."""
    languages_dir = out / "languages"
    languages_dir.mkdir(parents=True, exist_ok=True)
    (out / "index.json").write_text(_dump(index), encoding="utf-8")
    for code, language in languages.items():
        (languages_dir / f"{code}.json").write_text(
            _dump_language(language), encoding="utf-8"
        )
    for stale in languages_dir.glob("*.json"):
        if stale.stem not in languages:
            stale.unlink()


def _relative_files(directory: Path) -> set[str]:
    return {
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*")
        if path.is_file()
    }


def differences(fresh: Path, committed: Path) -> list[str]:
    """Paths that differ between a fresh generation and the committed data."""
    fresh_files = _relative_files(fresh)
    committed_files = _relative_files(committed) if committed.is_dir() else set()
    found = [f"missing: {name}" for name in sorted(fresh_files - committed_files)]
    found += [
        f"not generated: {name}" for name in sorted(committed_files - fresh_files)
    ]
    found += [
        f"differs: {name}"
        for name in sorted(fresh_files & committed_files)
        if not filecmp.cmp(fresh / name, committed / name, shallow=False)
    ]
    return found


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="directory the data is written to (default: docs/pack-reference)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; exit 1 when --out differs from a fresh generation",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        root = installed_package_root()
        manifest = load_manifest(root)
        check_installed_version(manifest)
        check_files(root, manifest)
        index, languages = build_reference(root, load_registry())
    except PackReferenceError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    described = (
        f"{index['package']['name']} {index['package']['version']}, "
        f"{len(languages)} languages"
    )
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            write_reference(Path(tmp), index, languages)
            found = differences(Path(tmp), args.out)
        if found:
            print(
                f"ERROR: {args.out} is out of date against the installed {described}:",
                file=sys.stderr,
            )
            for line in found:
                print(f"  {line}", file=sys.stderr)
            print(
                "Run `make generate-pack-reference` and commit the result.",
                file=sys.stderr,
            )
            return 1
        print(f"{args.out} matches the installed {described}.")
        return 0

    write_reference(args.out, index, languages)
    print(f"wrote {args.out} from the installed {described} ({root}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
