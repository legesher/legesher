"""Two builds of legesher-packs one word apart (CORE-3103).

The first build is the real package, built from the pack tree. The second is
built from a copy of the tree in which one language's word for one English
keyword is changed and that language's own release number is raised. The
second build also raises the package's version the way a changed word does
(the minor number, below 1.0), so installing it over the first is an upgrade.

legesher-i18n requires legesher-packs on one minor line (CORE-3104), so an
install reaches the second build only with a legesher-i18n whose range has
moved to it, as the pull request that raises the minor moves it.
``packs_requirement_for`` gives the range an engine wheel is built with.

No word is written here. The word that changes is read from the pack's own
tables when the pair is built, and the new word is made from it: the old word
written twice, or longer again where the pack already uses that spelling.

The word history: when the tree holds the history writer of CORE-1893
(``libs/i18n/scripts/build_word_history.py``), each build carries a history
made the way a release makes it, the first from the tree and the second from
the first's history and the changed copy. It covers the languages the caller
names, which is all the harness reads. Until the writer exists the builds
carry no history, and the checks that need one are expected failures that
name CORE-1893.

Another suite that needs the same pair can import this file by its path,
with ``legesher_i18n`` and ``legesher_core`` importable and ``uv`` on PATH,
and call ``harness_languages``, ``build_first``, ``build_second`` and
``build_engine_wheels`` (whose ``out`` must not exist yet). Or it
runs this file with the monorepo's environment, from the repository root::

    uv run python libs/packs/tests/upgrade_fixture.py --language sv --out <dir>

which writes ``first/wheel/<wheel>``, ``second/wheel/<wheel>`` and
``change.json`` (the language, the term, both words, both release numbers,
both package versions and both wheel paths), and no engine wheels.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import keyword
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parents[1]
TREE = REPO_ROOT / "libs" / "i18n" / "language-packs"
TARGET = "python"
HISTORY_WRITER = REPO_ROOT / "libs" / "i18n" / "scripts" / "build_word_history.py"
I18N_SOURCE = REPO_ROOT / "libs" / "i18n"
PACKS_NAME = "legesher-packs"

#: The English keyword whose word the second build changes. This is Python's
#: own word, not a rendering; CORE-1893's example is the Swedish word for it.
TERM = "in"

#: The language CORE-3103 names. Checked against the registry.
SWEDISH = "sv"

#: Sections whose words a name in code can be read as. The new word must not
#: be one of them already.
WORD_SECTIONS = ("keywords", "builtins", "exceptions", "implicit_params", "members")

_VERSION_IN_INIT = re.compile(r'^__version__\s*=\s*"(?P<version>[^"]+)"', re.M)
_VERSION_IN_PYPROJECT = re.compile(r'^version\s*=\s*"(?P<version>[^"]+)"', re.M)


class FixtureError(RuntimeError):
    """The tree or the build cannot give the pair the harness needs."""


@dataclass(frozen=True)
class Change:
    """The one word that differs between the two builds."""

    language: str
    term: str
    old_word: str
    new_word: str
    first_release: str
    second_release: str


@dataclass(frozen=True)
class Build:
    """One built wheel of legesher-packs."""

    wheel: Path
    version: str
    history: Path | None


def module_dir(tree: Path, code: str) -> Path:
    return tree / TARGET / code / f"legesher_i18n_{TARGET}_{code}"


def tier_files(tree: Path, code: str) -> list[Path]:
    """The language's tier files, oldest first."""
    files = list((module_dir(tree, code) / "packs").glob("*.yml"))
    return sorted(files, key=lambda p: tuple(int(n) for n in p.stem.split(".")))


def read_table(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def identifier_values(path: Path) -> str:
    """One pack file's identifier values, joined; never a comment or a message.

    The sections are the ones the schema checks with the running interpreter's
    identifier rules, read from its validators as
    ``libs/i18n/tests/interpreter_gaps.py`` reads them. A message is display
    text, so a zero-width non-joiner in a Persian, Kannada or Telugu message
    needs no newer interpreter.
    """
    from legesher_i18n.schema_validator import LanguagePackSchema

    validators = LanguagePackSchema.__pydantic_decorators__.field_validators
    sections = [
        field
        for name in ("validate_mappings", "validate_variable_conventions")
        for field in validators[name].info.fields
    ]
    table = read_table(path)
    return " ".join(
        str(value)
        for section in sections
        for value in (table.get(section) or {}).values()
    )


def word_for(tree: Path, code: str, term: str = TERM) -> tuple[str, list[Path]]:
    """The language's word for ``term``, and every tier file that writes it.

    A later tier repeats a word only to change it, so two different words in
    one language would be two changes, not one; that is refused.
    """
    words = {}
    for path in tier_files(tree, code):
        word = (read_table(path).get("keywords") or {}).get(term)
        if word is not None:
            words[path] = word
    if not words:
        raise FixtureError(f"{code}: no tier file gives a word for {term!r}")
    if len(set(words.values())) != 1:
        raise FixtureError(
            f"{code}: the tier files give {term!r} more than one word; "
            "the harness changes exactly one"
        )
    return next(iter(words.values())), sorted(words)


def has_combining_mark(word: str) -> bool:
    """A nonspacing or spacing mark, in a word stored as NFC."""
    return unicodedata.normalize("NFC", word) == word and any(
        unicodedata.category(ch) in ("Mn", "Mc") for ch in word
    )


def harness_languages(tree: Path = TREE) -> list[str]:
    """Swedish, and the first registered language whose word for ``in`` has a
    combining mark and whose files every supported Python can read.

    The second condition keeps the choice the same on every interpreter: a
    pack whose identifiers need a newer Unicode table (``si`` and ``ja`` from
    3.13) cannot load on the floor at all. A language whose tiers give the
    term more than one word is passed over; Swedish must give one.
    """
    from legesher_i18n.language_registry import get_active_language_codes
    from legesher_i18n.schema_validator import interpreter_needed_for_identifier

    codes = sorted(get_active_language_codes())
    if SWEDISH not in codes:
        raise FixtureError(f"{SWEDISH!r} is not in the language registry")
    word_for(tree, SWEDISH)  # Swedish must have one word to change
    for code in codes:
        try:
            word, _ = word_for(tree, code)
        except FixtureError:  # no single word for the term: not a candidate
            continue
        if not has_combining_mark(word):
            continue
        text = " ".join(identifier_values(p) for p in tier_files(tree, code))
        if interpreter_needed_for_identifier(text) is None:
            return [SWEDISH, code]
    raise FixtureError(
        f"no registered language's word for {TERM!r} has a combining mark in a "
        "pack every supported Python can read"
    )


def taken_words(tree: Path, code: str) -> set[str]:
    """Every word of the language's tables, as compared (NFKC and casefold)."""
    from legesher_core.text_identity import compare_key

    taken = set()
    for path in tier_files(tree, code):
        table = read_table(path)
        for section in WORD_SECTIONS:
            values = table.get(section) or {}
            if isinstance(values, dict):
                taken.update(
                    compare_key(v) for v in values.values() if isinstance(v, str)
                )
    return taken


def new_word_for(old: str, taken: set[str]) -> str:
    """The old word written twice, longer while the pack already uses it."""
    from legesher_core.text_identity import compare_key

    candidate = old + old
    while (
        compare_key(candidate) in taken
        or keyword.iskeyword(candidate)
        or keyword.issoftkeyword(candidate)
    ):
        candidate += old
    if not candidate.isidentifier():
        raise FixtureError(f"{candidate!r} made from {old!r} is not an identifier")
    return candidate


def raise_patch(release: str) -> str:
    """The next release number. The harness takes no view on which part a
    changed word moves in a language's own number; it raises the last."""
    major, minor, patch = (int(n) for n in release.split("."))
    return f"{major}.{minor}.{patch + 1}"


#: A number as the release run and the build hook read one: ASCII digits, no
#: leading zero (``scripts/release_packs.py``, ``libs/packs/pdm_build.py``).
_NUMBER = r"(?:0|[1-9][0-9]*)"
#: The versions the release run builds: a release, or on a TestPyPI rehearsal
#: branch a development release of one. The same shape as the release
#: script's ``REHEARSAL``.
_PACKAGE_VERSION = re.compile(
    rf"(?P<major>{_NUMBER})\.(?P<minor>{_NUMBER})\.(?P<patch>{_NUMBER})"
    rf"(?:\.dev{_NUMBER})?"
)


def release_numbers(version: str) -> tuple[int, int, int]:
    """The three numbers of ``X.Y.Z`` or of ``X.Y.Z.devN``.

    Read from the package's version, and from a language's own release
    number, which is always ``X.Y.Z``. A development release counts as the
    release it rehearses, so the harness also runs on a rehearsal branch,
    where the release run's package-suite gate runs it.
    """
    match = _PACKAGE_VERSION.fullmatch(version)
    if not match:
        raise ValueError(f"{version!r} is not a package version (X.Y.Z or X.Y.Z.devN)")
    return int(match["major"]), int(match["minor"]), int(match["patch"])


def raise_minor(version: str) -> str:
    """The package's next version when a word changes (below 1.0, the minor)."""
    major, minor, _ = release_numbers(version)
    return f"{major}.{minor + 1}.0"


def tree_packs_requirement() -> str:
    """legesher-i18n's requirement on legesher-packs, as its pyproject.toml writes it."""
    pyproject = I18N_SOURCE / "pyproject.toml"
    dependencies = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"][
        "dependencies"
    ]
    found = [
        text
        for text in dependencies
        if canonicalize_name(Requirement(text).name) == PACKS_NAME
    ]
    if len(found) != 1:
        raise FixtureError(
            f"{pyproject} should require {PACKS_NAME} once, found {found}"
        )
    return found[0]


def packs_requirement_for(version: str) -> str:
    """The requirement a legesher-i18n wheel is built with to sit beside
    legesher-packs ``version``.

    The tree's own requirement while it admits ``version``. Otherwise the
    range of ``version``'s minor line, which is what the pull request that
    raises the minor writes (``scripts/tests/test_i18n_requires_packs.py``).
    A development release counts as the release it rehearses: PEP 440 puts
    ``X.Y.0.devN`` below ``X.Y.0``, so on a rehearsal branch, where the
    release run's package-suite gate runs these tests, the lower bound is the
    development release itself.
    """
    declared = tree_packs_requirement()
    if Requirement(declared).specifier.contains(version, prereleases=True):
        return declared
    major, minor, _ = release_numbers(version)
    if major != 0:
        raise FixtureError(
            f"{PACKS_NAME} {version}: the range for a version from 1.0 on is not "
            "decided (CORE-2183)"
        )
    lower = version if Version(version).is_devrelease else f"0.{minor}.0"
    return f"{PACKS_NAME}>={lower},<0.{minor + 1}.0"


def _replace_version(path: Path, pattern: re.Pattern[str], new: str) -> str:
    """Replace the one version line ``pattern`` finds; return the old value."""
    text = path.read_bytes().decode("utf-8")
    found = list(pattern.finditer(text))
    if len(found) != 1:
        raise FixtureError(f"{path}: expected one version line, found {len(found)}")
    match = found[0]
    start, end = match.span("version")
    path.write_bytes((text[:start] + new + text[end:]).encode("utf-8"))
    return match.group("version")


def make_changed_tree(
    dest: Path, code: str, *, tree: Path = TREE, term: str = TERM
) -> Change:
    """Copy ``tree`` to ``dest`` with one word of ``code`` changed and its
    release number raised. Every other byte of every shipped file is kept,
    except in the tier files that write the word, whose tables are written
    again; reading them back must give the original tables with that one
    word changed, or the copy is refused."""
    shutil.copytree(tree, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    old, files = word_for(dest, code, term)
    new = new_word_for(old, taken_words(dest, code))
    for path in files:
        table = read_table(path)
        table["keywords"][term] = new
        path.write_bytes(
            yaml.safe_dump(
                table, allow_unicode=True, sort_keys=False, width=1_000_000
            ).encode("utf-8")
        )
        expected = read_table(tree / path.relative_to(dest))
        expected["keywords"][term] = new
        if read_table(path) != expected:
            raise FixtureError(
                f"{path}: rewriting the table changed more than {term!r}"
            )
    module = module_dir(dest, code)
    current = _VERSION_IN_INIT.search(
        module.joinpath("__init__.py").read_text(encoding="utf-8")
    )
    if current is None:
        raise FixtureError(f"{module}/__init__.py declares no __version__")
    first = current.group("version")
    second = raise_patch(first)
    _replace_version(module / "__init__.py", _VERSION_IN_INIT, second)
    in_pyproject = _replace_version(
        module.parent / "pyproject.toml", _VERSION_IN_PYPROJECT, second
    )
    if in_pyproject != first:
        raise FixtureError(
            f"{code}: __init__.py says {first}, pyproject.toml {in_pyproject}"
        )
    return Change(code, term, old, new, first, second)


def package_version(pyproject: Path) -> str:
    found = _VERSION_IN_PYPROJECT.search(pyproject.read_text(encoding="utf-8"))
    if found is None:
        raise FixtureError(f"{pyproject} declares no version")
    return found.group("version")


def make_package_copy(dest: Path, version: str) -> Path:
    """This package's source, without its tests or build output, at ``version``."""
    shutil.copytree(
        PACKAGE_ROOT,
        dest,
        ignore=shutil.ignore_patterns(
            "tests", ".pdm-build", "dist", "build", "__pycache__", "*.pyc", ".*cache"
        ),
    )
    _replace_version(dest / "pyproject.toml", _VERSION_IN_PYPROJECT, version)
    return dest


def write_history(
    tree: Path, out: Path, codes: list[str], previous: Path | None
) -> Path | None:
    """The word history of ``codes`` as ``tree`` holds them, added to
    ``previous``; None while the tree has no history writer (CORE-1893).

    Once the engine has the history (``legesher_i18n.word_history``), a
    missing writer is an error: a build without a history would keep the
    migration checks failing for a reason that is not theirs.
    """
    if not HISTORY_WRITER.is_file():
        if importlib.util.find_spec("legesher_i18n.word_history") is not None:
            raise FixtureError(
                f"legesher_i18n.word_history exists but {HISTORY_WRITER} does not: "
                "the fixture writes the history with that script"
            )
        return None
    source = out.parent / f"{out.name}-source"
    (source / TARGET).mkdir(parents=True)
    for path in (tree / TARGET).iterdir():
        if path.is_file():
            shutil.copy2(path, source / TARGET / path.name)
    for code in codes:
        shutil.copytree(tree / TARGET / code, source / TARGET / code)
    out.mkdir(parents=True)
    command = [
        sys.executable,
        str(HISTORY_WRITER),
        "--packs-root",
        str(source),
        "--history-dir",
        str(out),
    ]
    if previous is not None:
        command += ["--previous", str(previous)]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise FixtureError(
            f"the history writer failed:\n{result.stdout}{result.stderr}"
        )
    return out


def _uv_build(package: Path, out: Path, *args: str) -> None:
    if shutil.which("uv") is None:  # pragma: no cover - uv is the repo's toolchain
        raise FixtureError("the wheels are built with `uv`, which is not on PATH")
    command = ["uv", "build", str(package), "--wheel", "--out-dir", str(out), *args]
    result = subprocess.run(
        command, cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8"
    )
    if result.returncode != 0:
        raise FixtureError(
            f"{' '.join(command)} failed:\n{result.stdout}{result.stderr}"
        )


def build_wheel(package: Path, out: Path, settings: dict[str, str]) -> Path:
    """``uv build --wheel`` of ``package`` with ``-C`` settings; the wheel."""
    args = [arg for key, value in settings.items() for arg in ("-C", f"{key}={value}")]
    _uv_build(package, out, *args)
    wheels = sorted(out.glob("*.whl"))
    if len(wheels) != 1:
        raise FixtureError(f"expected one wheel in {out}, found {wheels}")
    return wheels[0]


def copy_of_i18n(dest: Path, packs_version: str) -> Path:
    """What a legesher-i18n wheel to sit beside legesher-packs ``packs_version``
    is built from, outside the source tree.

    Every file at the top of the package directory is copied, a build hook
    included if one is ever added again, and the pack tree is copied beside
    the package, where a checkout has it. So a build that picked the packs up
    again, through a hook or through the build settings, would put them in
    the wheel built here, and ``test_clean_environment`` would see them. The
    requirement on legesher-packs is ``packs_requirement_for(packs_version)``.
    """
    source = I18N_SOURCE
    dest.mkdir()
    for path in sorted(source.iterdir()):
        if path.is_file():
            shutil.copy2(path, dest / path.name)
    ignore = shutil.ignore_patterns(
        "__pycache__", "*.pyc", "translations.db*", "bundled_packs"
    )
    for folder in ("legesher_i18n", "language-packs"):
        shutil.copytree(source / folder, dest / folder, ignore=ignore)
    declared = tree_packs_requirement()
    wanted = packs_requirement_for(packs_version)
    if wanted != declared:
        pyproject = dest / "pyproject.toml"
        text = pyproject.read_text(encoding="utf-8")
        if text.count(f'"{declared}"') != 1:
            raise FixtureError(f"{pyproject}: expected {declared!r} once")
        pyproject.write_text(
            text.replace(f'"{declared}"', f'"{wanted}"'), encoding="utf-8"
        )
    return dest


def build_i18n_wheel(out: Path, packs_version: str) -> Path:
    """A legesher-i18n wheel from this tree that admits legesher-packs
    ``packs_version``, built against the published names, into ``out``,
    which must not exist yet."""
    out.mkdir(parents=True)
    source = copy_of_i18n(out.parent / f"{out.name}-source", packs_version)
    _uv_build(source, out, "--no-sources")
    (wheel,) = sorted(out.glob("legesher_i18n-*.whl"))
    return wheel


def build_engine_wheels(
    out: Path, packages: tuple[str, ...] = ("core", "runtime", "legesher")
) -> list[Path]:
    """Wheels of legesher-i18n and of ``packages`` (folders under ``libs/``),
    built from this tree against the published names, not the workspace,
    into ``out``, which must not exist yet.

    The legesher-i18n wheel admits the legesher-packs version in the tree
    and carries no pack file, so the words can only come from an installed
    legesher-packs.
    """
    out.mkdir(parents=True)
    packs_version = package_version(PACKAGE_ROOT / "pyproject.toml")
    source = copy_of_i18n(out.parent / f"{out.name}-i18n-source", packs_version)
    _uv_build(source, out, "--no-sources")
    for name in packages:
        _uv_build(REPO_ROOT / "libs" / name, out, "--no-sources")
    return sorted(out.glob("*.whl"))


def build_first(out: Path, history_languages: list[str]) -> Build:
    """The real package, from the tree as it is."""
    history = write_history(TREE, out / "history", history_languages, previous=None)
    settings = {"history-dir": str(history)} if history is not None else {}
    wheel = build_wheel(PACKAGE_ROOT, out / "wheel", settings)
    return Build(wheel, package_version(PACKAGE_ROOT / "pyproject.toml"), history)


def build_second(
    first: Build, code: str, out: Path, history_languages: list[str]
) -> tuple[Build, Change]:
    """A copy of the package one word of ``code`` apart from ``first``."""
    tree = out / "language-packs"
    change = make_changed_tree(tree, code)
    version = raise_minor(first.version)
    package = make_package_copy(out / "package", version)
    history = write_history(
        tree, out / "history", history_languages, previous=first.history
    )
    settings = {"packs-source": str(tree)}
    if history is not None:
        settings["history-dir"] = str(history)
    wheel = build_wheel(package, out / "wheel", settings)
    return Build(wheel, version, history), change


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build two wheels of legesher-packs one word apart (CORE-3103)."
    )
    parser.add_argument(
        "--language", default=SWEDISH, help="the language whose word changes"
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="an empty or new directory"
    )
    args = parser.parse_args(argv)

    from legesher_i18n.language_registry import get_active_language_codes

    if args.language not in get_active_language_codes():
        parser.error(f"{args.language!r} is not in the language registry")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error(f"{out} is not empty")
    first = build_first(out / "first", [args.language])
    second, change = build_second(first, args.language, out / "second", [args.language])
    record = {
        **asdict(change),
        "first_version": first.version,
        "second_version": second.version,
        "first_wheel": str(first.wheel),
        "second_wheel": str(second.wheel),
        "history": first.history is not None,
    }
    (out / "change.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(out / "change.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
