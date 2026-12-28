"""The upgrade harness: code written under one build of legesher-packs, then
a second build one word apart installed over it (CORE-3103).

For each language the harness chooses from the registry (Swedish, and one
whose word for ``in`` carries a combining mark), ``upgrade_fixture`` builds
the real package and a second wheel in which that word is changed and the
language's release number raised. Both are installed, one over the other, in
a new environment beside wheels of the engine built from this tree, and
everything that reads the packs runs there, from an empty directory, so the
monorepo tree cannot be found.

Code is written under the first build: an English program, localized by the
installed engine, is stored as its author would keep it. Then the second build
is installed over the first, together with a legesher-i18n wheel whose range
on legesher-packs has moved to the second build's minor line (CORE-3104), as
an upgrade of legesher-i18n brings it, and:

* the checks that pass today: the loader reads the second build's words and
  release number, and the stored file no longer reads back, which records the
  present behaviour so that the day it changes is visible;
* the migration checks of CORE-1893: ``legesher migrate`` moves the stored
  file, reports a name spelled like the new word and writes nothing, and moves
  the file back byte for byte with the word history inside legesher-packs.

``migration_checks.json`` holds the state of the migration checks. While it
says ``expected_failure`` each one is a strict expected failure naming
CORE-1893, so the day ``legesher migrate`` lands they pass, strictness fails
the run, and the change that lands it sets the state to ``pass``. The packs
release run (CORE-3102) is to read the same file and refuse a release that
changes a word while the checks are expected failures. A plain check holds the
state to the installed CLI: ``expected_failure`` while it has no ``migrate``,
``pass`` once it has.

Before Python 3.12 the pure-Python tokenizer reads a word with a combining
mark as fragments (interpreter gap 1, ``libs/core/tests/interpreter_gaps.py``),
so the engine cannot read such a stored file back at all. The checks that read
one are strict expected failures for that language there, decided from the
words and the running tokenizer.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tokenize
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from legesher_core.round_trip import compiles
from legesher_i18n.language_registry import get_language_name

from tests.conftest import (
    declared_version,
    minimal_env,
    tree_release_number,
    venv_python,
)
from tests.upgrade_fixture import (
    TERM,
    TREE,
    Build,
    Change,
    FixtureError,
    build_engine_wheels,
    build_first,
    build_i18n_wheel,
    build_second,
    has_combining_mark,
    harness_languages,
    new_word_for,
    packs_requirement_for,
    raise_minor,
    release_numbers,
    taken_words,
    tree_packs_requirement,
    word_for,
)

LANGUAGES = harness_languages()

#: Written in English and localized under the first build. It uses the word
#: that changes twice, in a loop and in a test.
PROGRAM = (
    "def total(numbers):\n"
    "    result = 0\n"
    "    for number in numbers:\n"
    "        if number in (1, 2):\n"
    "            result += number\n"
    "    return result\n"
    "\n"
    "\n"
    "print(total(range(3)))\n"
)


def conflict_program(name: str) -> str:
    """English with a name spelled like the second build's word."""
    return f"{name} = 3\nfor number in range({name}):\n    print(number)\n"


# -- the state of the migration checks ----------------------------------------

STATE_FILE = Path(__file__).with_name("migration_checks.json")
STATE = json.loads(STATE_FILE.read_text(encoding="utf-8"))
STATES = ("expected_failure", "pass")
MIGRATION_CHECKS: list[str] = []


def migration_check(test):
    """A check CORE-1893 turns green; strict expected failure while the state
    file says so."""
    MIGRATION_CHECKS.append(test.__name__)
    if STATE.get("state") == "expected_failure":
        return pytest.mark.xfail(
            strict=True,
            reason=(
                f"{STATE.get('ticket')}: `legesher migrate` and the word history are "
                f"not merged; when they are, set the state in {STATE_FILE.name} to pass"
            ),
        )(test)
    return test


def test_the_state_file_names_exactly_the_migration_checks():
    assert STATE.get("state") in STATES, (
        f"{STATE_FILE.name}: state must be one of {STATES}"
    )
    assert STATE.get("ticket") == "CORE-1893", f"{STATE_FILE.name}: ticket"
    assert sorted(STATE.get("checks", [])) == sorted(MIGRATION_CHECKS), (
        f"{STATE_FILE.name} lists {sorted(STATE.get('checks', []))}; the module "
        f"marks {sorted(MIGRATION_CHECKS)}"
    )


# -- the languages ---------------------------------------------------------------


def _read_whole(word: str) -> bool:
    """Whether the running tokenizer reads ``word`` as one name."""
    try:
        tokens = [
            t
            for t in tokenize.generate_tokens(io.StringIO(word).readline)
            if t.type not in (tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER)
        ]
    except (tokenize.TokenError, SyntaxError):
        return False
    return (
        len(tokens) == 1
        and tokens[0].type == tokenize.NAME
        and tokens[0].string == word
    )


def _names(text: str) -> list[tuple[str, int, int]]:
    """Every NAME token of ``text``: the word, its line and 1-based column."""
    return [
        (token.string, token.start[0], token.start[1] + 1)
        for token in tokenize.generate_tokens(io.StringIO(text).readline)
        if token.type == tokenize.NAME
    ]


def _respelled(text: str, name: str, word: str) -> str:
    """``text`` with every NAME token ``name`` written as ``word``."""
    lines = text.splitlines(keepends=True)
    for _, row, column in sorted(
        (t for t in _names(text) if t[0] == name), key=lambda t: (-t[1], -t[2])
    ):
        line = lines[row - 1]
        lines[row - 1] = line[: column - 1] + word + line[column - 1 + len(name) :]
    return "".join(lines)


def _words(code: str) -> tuple[str, str]:
    old, _ = word_for(TREE, code)
    return old, new_word_for(old, taken_words(TREE, code))


def _reading_case(code: str):
    """``code``, a strict expected failure where this tokenizer splits its words."""
    if all(_read_whole(word) for word in _words(code)):
        return pytest.param(code, id=code)
    return pytest.param(
        code,
        id=code,
        marks=pytest.mark.xfail(
            strict=True,
            reason=(
                f"CPython {sys.version_info.major}.{sys.version_info.minor}'s "
                f"pure-Python tokenizer reads this pack's word for {TERM!r} as "
                "fragments, so no stored file in it reads back here (interpreter "
                "gap 1, libs/core/tests/interpreter_gaps.py)"
            ),
        ),
    )


ANY_PYTHON = [pytest.param(code, id=code) for code in LANGUAGES]
READING = [_reading_case(code) for code in LANGUAGES]


def test_the_languages_come_from_the_registry():
    swedish, marked = LANGUAGES
    assert swedish == "sv"
    assert has_combining_mark(word_for(TREE, marked)[0]), marked


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("0.1.0", "0.2.0"),
        ("0.9.3", "0.10.0"),
        # A TestPyPI rehearsal builds a development release, and the release
        # run's package-suite gate runs this harness on that branch.
        ("0.1.0.dev1", "0.2.0"),
        ("0.9.3.dev12", "0.10.0"),
    ],
)
def test_the_second_builds_version_is_the_next_minor(version, expected):
    assert raise_minor(version) == expected


@pytest.mark.parametrize(
    ("version", "expected"),
    [("0.9.3", (0, 9, 3)), ("0.9.3.dev12", (0, 9, 3)), ("10.0.21", (10, 0, 21))],
)
def test_a_versions_three_numbers_are_read_whole(version, expected):
    assert release_numbers(version) == expected


#: The release the tree's package version is, or rehearses on a rehearsal
#: branch, as three numbers.
TREE_RELEASE = release_numbers(declared_version())


def _version_under_test(kind: str) -> str:
    major, minor, patch = TREE_RELEASE
    nxt = raise_minor(f"{major}.{minor}.{patch}")
    return {
        "the release": f"{major}.{minor}.{patch}",
        "a patch rehearsal": f"{major}.{minor}.{patch + 1}.dev1",
        "the next minor": nxt,
        "a rehearsal of the next minor": f"{nxt}.dev1",
    }[kind]


@pytest.mark.parametrize(
    "kind",
    [
        "the release",
        "a patch rehearsal",
        "the next minor",
        "a rehearsal of the next minor",
    ],
)
def test_the_engine_wheel_admits_the_packs_version_under_test(kind):
    """The range ``packs_requirement_for`` gives an engine wheel (CORE-3104).

    The tree's own requirement while it admits the version; the next minor's
    range otherwise, with a development release as the lower bound, because
    PEP 440 puts ``X.Y.0.devN`` below ``X.Y.0``.
    """
    version = _version_under_test(kind)
    requirement = Requirement(packs_requirement_for(version))
    assert requirement.specifier.contains(version, prereleases=True), (
        f"{requirement} does not admit {version}"
    )
    if kind in ("the release", "a patch rehearsal"):
        assert requirement == Requirement(tree_packs_requirement())
        return
    _, minor, _ = release_numbers(version)
    lower = version if kind.startswith("a rehearsal") else f"0.{minor}.0"
    assert requirement.specifier == SpecifierSet(f">={lower},<0.{minor + 1}.0")
    major, tree_minor, patch = TREE_RELEASE
    assert not requirement.specifier.contains(f"{major}.{tree_minor}.{patch}"), (
        f"{requirement} still admits the release before"
    )


def test_an_engine_range_from_1_0_is_refused():
    with pytest.raises(FixtureError, match="CORE-2183"):
        packs_requirement_for("1.0.0")


def test_the_second_build_is_an_upgrade_from_a_development_release():
    # The comparison ``test_the_second_build_is_installed_over_the_first``
    # makes, at the version a rehearsal branch declares.
    assert release_numbers(raise_minor("0.1.0.dev1")) > release_numbers("0.1.0.dev1")


@pytest.mark.parametrize(
    "version",
    [
        "0.1",
        "0.1.0rc1",
        "0.1.0.post1",
        "v0.1.0",
        "",
        "0.1.0.dev",
        "0.1.0.dev1.dev2",
        # Refused by the release script too: a leading zero, and a digit that
        # is not ASCII (ARABIC-INDIC DIGIT ZERO and ONE).
        "0.01.0",
        "0.1.0.dev01",
        "0.\u0660.5",
        "0.1.0.dev\u0661",
    ],
)
def test_a_version_the_release_run_would_not_build_is_refused(version):
    with pytest.raises(ValueError, match="not a package version"):
        raise_minor(version)
    with pytest.raises(ValueError, match="not a package version"):
        release_numbers(version)


# -- the builds and the environment ---------------------------------------------

PROBE = r"""
import json, re, sys
from importlib.metadata import version
from pathlib import Path

import legesher_i18n, legesher_packs
from legesher_core import TokenTranslator
from legesher_i18n.pack_loader import LanguagePackLoader, _tier_versions

out, code, term, request_path = sys.argv[1:5]
request = json.loads(Path(request_path).read_text(encoding="utf-8"))
loader = LanguagePackLoader()
module_dir = loader._discover_packs().get(f"python-{code}")
init = (module_dir / "__init__.py").read_text(encoding="utf-8") if module_dir else ""
found = re.search(r'^__version__\s*=\s*"([^"]+)"', init, re.M)
manifest = json.loads(legesher_packs.MANIFEST.read_text(encoding="utf-8"))
history = legesher_packs.HISTORY_DIR / "python" / f"{code}.json"
try:
    releases = sorted(json.loads(history.read_text(encoding="utf-8"))["releases"])
except Exception as error:
    releases = f"{type(error).__name__}: {error}"
report = {
    "package_version": version("legesher-packs"),
    "packs_root": str(legesher_packs.ROOT),
    "bundled": (
        Path(legesher_i18n.__file__).parent / "bundled_packs" / "python" / code
    ).is_dir(),
    "module_dir": str(module_dir) if module_dir else None,
    "init_release": found.group(1) if found else None,
    "manifest_release": manifest["languages"]["python"].get(code),
    "history_releases": releases,
    "words": {},
    "localized": {},
    "read_back": {},
}
for tier in _tier_versions(module_dir / "packs") if module_dir else []:
    pack = loader.load(code, "python", tier, enforce_min_interpreter=False)
    report["words"][tier] = pack.keywords.get(term)
translator = TokenTranslator.from_language_pack(code)
reader = translator.reverse()
texts = dict(request.get("read_back", {}))
for name, english in request.get("localize", {}).items():
    report["localized"][name] = texts[name] = translator.translate_code(english)
for name, text in texts.items():
    try:
        report["read_back"][name] = {"text": reader.translate_code(text)}
    except Exception as error:
        report["read_back"][name] = {"error": f"{type(error).__name__}: {error}"}
Path(out).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
"""


def _run(command: list[str], **kwargs) -> subprocess.CompletedProcess:
    result = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", **kwargs
    )
    if result.returncode != 0:
        raise AssertionError(f"{' '.join(command)}:\n{result.stdout}{result.stderr}")
    return result


@pytest.fixture(scope="session")
def engine_wheels(tmp_path_factory) -> list[Path]:
    """legesher-i18n, legesher-core, legesher-runtime and the CLI, built from
    this tree. The legesher-i18n wheel still bundles the packs."""
    return build_engine_wheels(tmp_path_factory.mktemp("engine") / "wheels")


@pytest.fixture(scope="session")
def first_build(tmp_path_factory) -> Build:
    return build_first(tmp_path_factory.mktemp("first"), LANGUAGES)


@pytest.fixture(scope="session")
def upgraded_i18n_wheel(first_build, tmp_path_factory) -> Path:
    """legesher-i18n from this tree, its range moved to the second build's
    minor line. The second build's version is the same for every language."""
    return build_i18n_wheel(
        tmp_path_factory.mktemp("upgraded-i18n") / "wheel",
        raise_minor(first_build.version),
    )


@dataclass
class Upgrade:
    """One language's upgrade, set up: the first build was installed, code was
    written under it, and the second build is installed over it."""

    change: Change
    first: Build
    second: Build
    venv: Path
    home: Path
    before: dict
    after: dict
    stored: dict[str, str]

    def env(self) -> dict[str, str]:
        env = minimal_env(self.venv)
        env.update(
            HOME=str(self.home),
            USERPROFILE=str(self.home),
            GIT_CONFIG_GLOBAL=str(self.home / "gitconfig"),
            GIT_CONFIG_NOSYSTEM="1",
            PYTHONIOENCODING="utf-8",
            PYTHONUTF8="1",
        )
        return env

    def probe(self, request: dict) -> dict:
        work = Path(self.home) / "probe"
        work.mkdir(exist_ok=True)
        (work / "probe.py").write_text(PROBE, encoding="utf-8")
        (work / "request.json").write_text(
            json.dumps(request, ensure_ascii=False), encoding="utf-8"
        )
        _run(
            [
                str(venv_python(self.venv)),
                "-I",
                str(work / "probe.py"),
                str(work / "report.json"),
                self.change.language,
                self.change.term,
                str(work / "request.json"),
            ],
            cwd=work,
            env=self.env(),
        )
        return json.loads((work / "report.json").read_text(encoding="utf-8"))

    def read_back(self, text: str) -> dict:
        """The English the installed build reads ``text`` as."""
        return self.probe({"read_back": {"text": text}})["read_back"]["text"]

    def legesher(self, *args: str, cwd: Path) -> subprocess.CompletedProcess:
        executable = venv_python(self.venv).parent / (
            "legesher.exe" if sys.platform == "win32" else "legesher"
        )
        return subprocess.run(
            [str(executable), *args],
            cwd=cwd,
            env=self.env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )


@pytest.fixture(scope="module")
def upgrade(
    request, engine_wheels, first_build, upgraded_i18n_wheel, tmp_path_factory
) -> Upgrade:
    code = request.param
    base = tmp_path_factory.mktemp(f"upgrade-{code}")
    second, change = build_second(first_build, code, base / "second", LANGUAGES)

    venv = base / "venv"
    _run(["uv", "venv", "--python", sys.executable, str(venv)])
    python = str(venv_python(venv))
    _run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            python,
            str(first_build.wheel),
            *map(str, engine_wheels),
        ]
    )
    home = base / "home"
    home.mkdir()
    upgrade = Upgrade(change, first_build, second, venv, home, {}, {}, {})

    # Code written under the first build, stored in the localized form.
    upgrade.before = upgrade.probe(
        {
            "localize": {
                "program": PROGRAM,
                "conflict": conflict_program(change.new_word),
            }
        }
    )
    upgrade.stored = dict(upgrade.before["localized"])

    # The upgrade: legesher-packs on its next minor, with the legesher-i18n
    # that admits it. The upgraded legesher-i18n has the same version number,
    # so it is reinstalled by name.
    _run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            python,
            "--reinstall-package",
            "legesher-i18n",
            str(second.wheel),
            str(upgraded_i18n_wheel),
        ]
    )
    upgrade.after = upgrade.probe({"read_back": upgrade.stored})

    # The migration reads old words from the word history alone: the bundled
    # copy, which holds the first build's words, goes, as it will from the
    # second legesher-i18n release.
    bundled = [
        p for p in venv.rglob("bundled_packs") if p.parent.name == "legesher_i18n"
    ]
    assert len(bundled) == 1, f"expected one bundled copy, found {bundled}"
    shutil.rmtree(bundled[0])
    return upgrade


# -- the builds are one word apart ----------------------------------------------


def _wheel_files(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as wheel:
        return {
            name: wheel.read(name)
            for name in wheel.namelist()
            if name.startswith("legesher_packs/") and "/history/" not in name
        }


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_the_two_builds_are_one_word_apart(upgrade):
    change = upgrade.change
    first, second = (
        _wheel_files(upgrade.first.wheel),
        _wheel_files(upgrade.second.wheel),
    )
    assert sorted(first) == sorted(second)
    module = f"legesher_packs/python/{change.language}/legesher_i18n_python_{change.language}"
    differing = {name for name in first if first[name] != second[name]}
    tables = {name for name in differing if name.startswith(f"{module}/packs/")}
    assert differing - tables == {
        f"{module}/__init__.py",
        "legesher_packs/manifest.json",
    }
    assert tables, "no tier file of the language changed"
    for name in tables:
        before, after = yaml.safe_load(first[name]), yaml.safe_load(second[name])
        assert before["keywords"][change.term] == change.old_word, name
        assert after["keywords"][change.term] == change.new_word, name
        after["keywords"][change.term] = change.old_word
        assert after == before, f"{name}: more than one word differs"
    manifests = [
        json.loads(files["legesher_packs/manifest.json"]) for files in (first, second)
    ]
    languages = [m["languages"]["python"] for m in manifests]
    assert languages[0].pop(change.language) == change.first_release
    assert languages[1].pop(change.language) == change.second_release
    assert languages[0] == languages[1]
    assert [m["version"] for m in manifests] == [
        upgrade.first.version,
        upgrade.second.version,
    ]


# -- the checks that pass today --------------------------------------------------


def _under(path: str | None, root: str) -> bool:
    return path is not None and Path(path).resolve().is_relative_to(
        Path(root).resolve()
    )


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_the_second_build_is_installed_over_the_first(upgrade):
    before, after = upgrade.before["package_version"], upgrade.after["package_version"]
    assert before == upgrade.first.version == declared_version(), "not the real package"
    assert after == upgrade.second.version
    assert release_numbers(after) > release_numbers(before), (
        f"{before} to {after} is not an upgrade"
    )


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_every_requirement_holds_after_the_upgrade(upgrade):
    """legesher-i18n requires legesher-packs on one minor line, so the second
    build is reached only beside a legesher-i18n that admits it (CORE-3104)."""
    result = subprocess.run(
        ["uv", "pip", "check", "--python", str(venv_python(upgrade.venv))],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_the_loader_reads_the_second_builds_words(upgrade):
    change = upgrade.change
    for report in (upgrade.before, upgrade.after):
        assert report["bundled"], (
            "the bundled copy was missing, so the loader had no choice"
        )
        assert _under(report["module_dir"], report["packs_root"]), report["module_dir"]
    assert change.old_word != change.new_word, "the second build changes nothing"
    assert upgrade.before["words"], "no tier loaded"
    assert set(upgrade.before["words"]) == set(upgrade.after["words"])
    assert set(upgrade.before["words"].values()) == {change.old_word}
    assert set(upgrade.after["words"].values()) == {change.new_word}


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_the_languages_release_number_is_the_second_builds(upgrade):
    change = upgrade.change
    before, after = upgrade.before, upgrade.after
    assert change.first_release == tree_release_number(change.language)[1]
    assert before["init_release"] == before["manifest_release"] == change.first_release
    assert after["init_release"] == after["manifest_release"] == change.second_release
    assert release_numbers(change.second_release) > release_numbers(
        change.first_release
    ), f"{change.first_release} to {change.second_release} does not raise the number"


@pytest.mark.parametrize("upgrade", READING, indirect=True)
def test_the_stored_file_no_longer_reads_back(upgrade):
    """Present behaviour: nothing reads the file with the words it was written in."""
    change = upgrade.change
    stored = upgrade.stored["program"]
    assert change.old_word in [name for name, _, _ in _names(stored)], stored
    under_first = upgrade.before["read_back"]["program"]
    assert under_first == {"text": PROGRAM}, (
        f"did not read back under the first build: {under_first}"
    )
    assert compiles(under_first["text"])
    # Today the old word is left as a name where the keyword stood.
    under_second = upgrade.after["read_back"]["program"]
    assert under_second == {"text": _respelled(PROGRAM, TERM, change.old_word)}, (
        f"the stored file reads differently under the second build: {under_second}"
    )
    assert not compiles(under_second["text"])


# -- the migration checks (CORE-1893) ---------------------------------------------


@pytest.mark.parametrize("upgrade", ANY_PYTHON, indirect=True)
def test_the_state_matches_the_installed_cli(upgrade, tmp_path):
    """``expected_failure`` exactly while the CLI built from this tree has no
    ``migrate``, so the migration checks cannot keep failing for another
    reason once it lands."""
    result = upgrade.legesher("migrate", "--help", cwd=tmp_path)
    output = result.stdout + result.stderr
    if STATE.get("state") == "expected_failure":
        assert result.returncode == 2 and "No such command 'migrate'" in output, (
            f"the CLI has migrate; set the state in {STATE_FILE.name} to pass\n{output}"
        )
    else:
        assert result.returncode == 0, output


def _project(root: Path, upgrade: Upgrade, *names: str) -> dict[str, bytes]:
    """A project written under the first build: its pack_versions entry and
    the stored files. Returns every file's bytes."""
    code = upgrade.change.language
    config = root / ".legesher" / "config.yml"
    config.parent.mkdir(parents=True)
    config.write_text(
        yaml.safe_dump(
            {"language": code, "pack_versions": {code: upgrade.change.first_release}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    for name in names:
        (root / f"{name}.py").write_bytes(upgrade.stored[name].encode("utf-8"))
    return _snapshot(root)


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _entry(root: Path, code: str) -> str | None:
    data = yaml.safe_load(
        (root / ".legesher" / "config.yml").read_text(encoding="utf-8")
    )
    return (data.get("pack_versions") or {}).get(code)


def _migrate(upgrade: Upgrade, root: Path, to: str) -> subprocess.CompletedProcess:
    return upgrade.legesher(
        "migrate",
        ".",
        "--lang",
        upgrade.change.language,
        "--to",
        to,
        "--write",
        cwd=root,
    )


@pytest.mark.parametrize("upgrade", READING, indirect=True)
@migration_check
def test_migrate_moves_the_stored_file_and_its_english_is_unchanged(upgrade, tmp_path):
    change = upgrade.change
    _project(tmp_path, upgrade, "program")
    result = _migrate(upgrade, tmp_path, change.second_release)
    assert result.returncode == 0, result.stdout + result.stderr
    moved = (tmp_path / "program.py").read_text(encoding="utf-8")
    assert moved != upgrade.stored["program"]
    assert change.new_word in moved
    under_first = upgrade.before["read_back"]["program"]
    assert upgrade.read_back(moved) == under_first == {"text": PROGRAM}
    assert _entry(tmp_path, change.language) == change.second_release


@pytest.mark.parametrize("upgrade", READING, indirect=True)
@migration_check
def test_migrate_reports_a_name_spelled_like_the_new_word_and_writes_nothing(
    upgrade, tmp_path
):
    change = upgrade.change
    before = _project(tmp_path, upgrade, "program", "conflict")
    stored = upgrade.stored["conflict"]
    places = [
        (line, column)
        for name, line, column in _names(stored)
        if name == change.new_word
    ]
    assert places, f"the stored file holds no name {change.new_word!r}"
    result = _migrate(upgrade, tmp_path, change.second_release)
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    language = get_language_name(change.language)
    for line, column in places:
        expected = (
            f"conflict.py:{line}:{column}: the name '{change.new_word}' would read as "
            f"the keyword '{change.term}' with {language} {change.second_release}; "
            f"rename it, for example to '{change.new_word}_'"
        )
        assert expected in output, output
    assert _snapshot(tmp_path) == before, "migrate wrote a file"


@pytest.mark.parametrize("upgrade", READING, indirect=True)
@migration_check
def test_migrate_back_gives_the_original_file_byte_for_byte(upgrade, tmp_path):
    change = upgrade.change
    history = upgrade.after["history_releases"]
    assert isinstance(history, list), f"no word history in legesher-packs: {history}"
    assert {change.first_release, change.second_release} <= set(history)
    _project(tmp_path, upgrade, "program")
    there = _migrate(upgrade, tmp_path, change.second_release)
    assert there.returncode == 0, there.stdout + there.stderr
    assert (tmp_path / "program.py").read_bytes() != upgrade.stored["program"].encode(
        "utf-8"
    )
    back = _migrate(upgrade, tmp_path, change.first_release)
    assert back.returncode == 0, back.stdout + back.stderr
    assert (tmp_path / "program.py").read_bytes() == upgrade.stored["program"].encode(
        "utf-8"
    )
    assert _entry(tmp_path, change.language) == change.first_release
