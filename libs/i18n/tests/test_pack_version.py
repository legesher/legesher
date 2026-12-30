"""A loaded pack's release number, ``metadata.pack_version`` (CORE-1893).

The release number (``0.0.5``) is what a project names in ``pack_versions``
and what the map's pin records. It has one source, ``__version__`` in the
pack's own ``__init__.py``, read from the directory the tables came from.
The loader can serve one copy's tables while another copy is installed (the
monorepo tree, the bundled copy, an installed distribution), so a number
read from anywhere else can describe tables that were not loaded.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

from legesher_i18n import (
    LanguagePackLoader,
    PackValidationError,
    SchemaValidator,
    get_active_language_codes,
    read_pack_version,
)
from legesher_i18n.pack_loader import _tier_versions
from legesher_i18n.schema_validator import interpreter_needed_for_identifier
from tests.interpreter_gaps import IDENTIFIER_SECTIONS, needs_identifier_rules_of

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

I18N_ROOT = Path(__file__).resolve().parents[1]
PACKS_ROOT = I18N_ROOT / "language-packs" / "python"
LANGUAGES = get_active_language_codes()


def module_dir(code: str) -> Path:
    return PACKS_ROOT / code / f"legesher_i18n_python_{code}"


def released(code: str) -> str:
    """The release the pack's ``pyproject.toml`` names: the other copy of
    the number, which the version-bump hook keeps in step with
    ``__init__.py``, read here independently of the loader."""
    with open(PACKS_ROOT / code / "pyproject.toml", "rb") as fh:
        return tomllib.load(fh)["project"]["version"]


def test_the_registry_names_the_packs_in_the_tree() -> None:
    """A guard on the sweeps below: an empty registry would pass them."""
    assert LANGUAGES
    assert set(LANGUAGES) == {
        path.name for path in PACKS_ROOT.iterdir() if path.is_dir()
    }


def tiers_of(code: str) -> list[str]:
    return _tier_versions(module_dir(code) / "packs")


def _xy(tier: str) -> tuple[int, int]:
    major, minor = tier.split(".")
    return int(major), int(minor)


def tier_case(code: str, tier: str):
    """``(code, tier)``, ledgered where this interpreter's identifier rules
    reject a value the tier serves (``tests/interpreter_gaps.py``): the
    identifier values of the tier and the tiers it extends, a later tier's
    value replacing an earlier one's, and never a comment."""
    served: dict[tuple[str, str], str] = {}
    for older in tiers_of(code):
        if _xy(older) > _xy(tier):
            continue
        path = module_dir(code) / "packs" / f"{older}.yml"
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for section in IDENTIFIER_SECTIONS:
            for term, value in (data.get(section) or {}).items():
                served[(section, str(term))] = str(value)
    needed = interpreter_needed_for_identifier(" ".join(served.values()))
    if needed is None:
        return pytest.param(code, tier, id=f"{code}-{tier}")
    return pytest.param(
        code, tier, id=f"{code}-{tier}", marks=needs_identifier_rules_of(needed)
    )


TIER_CASES = [tier_case(code, tier) for code in LANGUAGES for tier in tiers_of(code)]


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_pack_states_its_release(code: str) -> None:
    assert tiers_of(code)
    assert LanguagePackLoader().pack_version(code) == released(code)


@pytest.mark.parametrize(("code", "tier"), TIER_CASES)
def test_every_tier_of_every_pack_carries_its_release(code: str, tier: str) -> None:
    pack = LanguagePackLoader().load(
        code, "python", tier, enforce_min_interpreter=False
    )
    assert pack.metadata is not None
    assert pack.metadata.pack_version == released(code)
    # The Python grammar keeps its own name and value.
    assert pack.version == tier


# --- read as text, never run ------------------------------------------------


def write_init(directory: Path, text: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "__init__.py").write_text(text, encoding="utf-8")
    return directory


def test_the_file_is_read_and_never_run(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    directory = write_init(
        tmp_path / "pack",
        f'__version__ = "1.2.3"\nopen({str(marker)!r}, "w").close()\n'
        "raise SystemExit(3)\n",
    )
    assert read_pack_version(directory) == "1.2.3"
    assert not marker.exists()


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="no-assignment"),
        pytest.param('__version__ = "0.0.5"\n__version__ = "0.0.6"\n', id="two"),
        pytest.param("__version__ = '0.0.5'\n", id="single-quotes"),
        pytest.param('__version__ = "0.0.5rc1"\n', id="pre-release"),
        pytest.param('__version__ = "0.5"\n', id="two-groups"),
        pytest.param('__version__ = "0.0.05"\n', id="leading-zero"),
        pytest.param('__version__ = "०.०.५"\n', id="devanagari-digits"),
        pytest.param('__version__ = "0.0.5\\n"\n', id="escaped-newline"),
        pytest.param('    __version__ = "0.0.5"\n', id="indented"),
        pytest.param('VERSION = "0.0.5"\n', id="other-name"),
    ],
)
def test_a_file_that_states_no_single_release_reads_as_none(
    tmp_path: Path, text: str
) -> None:
    assert read_pack_version(write_init(tmp_path / "pack", text)) is None


def test_a_missing_oversized_or_undecodable_file_reads_as_none(
    tmp_path: Path,
) -> None:
    assert read_pack_version(tmp_path / "absent") is None
    big = write_init(tmp_path / "big", '__version__ = "0.0.5"\n' + "#" * 70_000)
    assert read_pack_version(big) is None
    latin = tmp_path / "latin"
    latin.mkdir()
    (latin / "__init__.py").write_bytes(b'__version__ = "0.0.5"\n# \xe9\n')
    assert read_pack_version(latin) is None
    directory = tmp_path / "directory"
    (directory / "__init__.py").mkdir(parents=True)
    assert read_pack_version(directory) is None


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes here")
def test_a_named_pipe_is_not_read(tmp_path: Path) -> None:
    """A FIFO reports size 0 and would block a read forever, so the read runs
    in a child process with a timeout: a reader that blocks fails this test
    instead of hanging the run."""
    pipe = tmp_path / "pipe"
    pipe.mkdir()
    os.mkfifo(pipe / "__init__.py")
    code = (
        "import sys; from pathlib import Path; "
        "from legesher_i18n import read_pack_version; "
        "print(read_pack_version(Path(sys.argv[1])))"
    )
    try:
        result = subprocess.run(
            [sys.executable, "-c", code, str(pipe)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("reading a pack directory whose __init__.py is a FIFO blocked")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "None"


# --- one source -------------------------------------------------------------


def copy_pack(code: str, destination: Path, release: str) -> Path:
    """A copy of a real pack's module directory stating ``release``."""
    copied = destination / f"legesher_i18n_python_{code}"
    shutil.copytree(module_dir(code), copied)
    init = copied / "__init__.py"
    text = init.read_text(encoding="utf-8")
    init.write_text(
        text.replace(f'"{released(code)}"', f'"{release}"', 1), encoding="utf-8"
    )
    return copied


def loader_serving(code: str, directory: Path) -> LanguagePackLoader:
    loader = LanguagePackLoader()
    loader._discovered_packs = {f"python-{code}": directory}
    return loader


#: A pack whose script carries combining marks, so the copy is a real one.
COPIED = "hi" if "hi" in LANGUAGES else LANGUAGES[0]


def test_the_release_comes_from_the_directory_the_tables_came_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = copy_pack(COPIED, tmp_path / "first", "7.0.1")
    second = copy_pack(COPIED, tmp_path / "second", "7.0.2")
    # A distribution's version is never consulted (the 24 Sep probe).
    monkeypatch.setattr("importlib.metadata.version", lambda name: "9.9.9")
    for directory, release in ((first, "7.0.1"), (second, "7.0.2")):
        loader = loader_serving(COPIED, directory)
        pack = loader.load(COPIED, "python", "3.13")
        assert pack.inheritance_chain[-1].startswith(str(directory))
        assert pack.metadata.pack_version == release
        assert loader.pack_version(COPIED) == release
    tree = LanguagePackLoader().load(COPIED, "python", "3.13")
    assert tree.metadata.pack_version == released(COPIED)


def state_pack_version(path: Path, value: object) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.setdefault("metadata", {})["pack_version"] = value
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


@pytest.mark.parametrize("value", ["0.0.5", None], ids=["a-release", "null"])
@pytest.mark.parametrize("which", ["oldest", "newest"])
def test_a_pack_file_that_states_it_is_refused(
    tmp_path: Path, which: str, value: object
) -> None:
    """In the newest tier, and in the oldest, whose ``metadata`` a later
    tier's replaces whole, so only a check of each file finds it."""
    copied = copy_pack(COPIED, tmp_path, released(COPIED))
    tiers = _tier_versions(copied / "packs")
    stated = copied / "packs" / f"{tiers[0 if which == 'oldest' else -1]}.yml"
    state_pack_version(stated, value)
    loader = loader_serving(COPIED, copied)
    with pytest.raises(PackValidationError) as refused:
        loader.load(COPIED, "python", tiers[-1])
    assert "pack_version" in str(refused.value)
    assert str(stated) in str(refused.value)


def test_the_schema_refuses_it_in_pack_data() -> None:
    data = yaml.safe_load(
        (module_dir(COPIED) / "packs" / "3.10.yml").read_text(encoding="utf-8")
    )
    SchemaValidator.validate_pack(data, Path("3.10.yml"))
    data["metadata"]["pack_version"] = "0.0.5"
    with pytest.raises(PackValidationError, match="pack_version"):
        SchemaValidator.validate_pack(data, Path("3.10.yml"))


# --- from a built wheel -----------------------------------------------------

#: Run against the unpacked wheel only: the tree's ``language-packs`` is not
#: beside it, so every table and every release comes from ``bundled_packs``.
#: Each tier's outcome is recorded, so a tier this interpreter cannot load is
#: judged by the same ledger as in the tree.
_IN_THE_WHEEL = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import legesher_i18n
from legesher_i18n import LanguagePackLoader, LanguagePackError
from legesher_i18n.pack_loader import _tier_versions
root = Path(sys.argv[1]).resolve()
assert Path(legesher_i18n.__file__).resolve().is_relative_to(root), legesher_i18n.__file__
loader = LanguagePackLoader()
found = {}
for directory in map(Path, loader._discover_packs().values()):
    target, code = directory.parts[-3:-1]
    assert directory.resolve().is_relative_to(root), directory
    tiers = {}
    for tier in _tier_versions(Path(directory) / "packs"):
        try:
            pack = loader.load(code, target, tier, enforce_min_interpreter=False)
            tiers[tier] = pack.metadata.pack_version
        except LanguagePackError as exc:
            tiers[tier] = "error: " + type(exc).__name__
    release = loader.pack_version(code, target)
    found.setdefault(target, {})[code] = {"release": release, "tiers": tiers}
print(json.dumps(found))
"""


@pytest.fixture(scope="module")
def in_the_wheel(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """What the ``legesher-i18n`` wheel serves: built from a copy of the
    package, so the build hook's ``bundled_packs`` never appears in the
    tree, unpacked, and loaded in a separate interpreter."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH; it builds the wheel")
    work = tmp_path_factory.mktemp("wheel")
    source = work / "i18n"
    shutil.copytree(
        I18N_ROOT,
        source,
        ignore=shutil.ignore_patterns(
            "tests", "__pycache__", "*.pyc", "*.db", "dist", "bundled_packs"
        ),
    )
    out = work / "dist"
    subprocess.run(
        [uv, "build", "--wheel", "--out-dir", str(out), str(source)],
        check=True,
        capture_output=True,
    )
    (wheel,) = out.glob("legesher_i18n-*.whl")
    unpacked = work / "unpacked"
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(unpacked)
    result = subprocess.run(
        [sys.executable, "-I", "-c", _IN_THE_WHEEL, str(unpacked)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_the_wheel_holds_every_pack_and_tier(in_the_wheel: dict) -> None:
    """Of every programming language in the tree, not of Python alone."""
    tree = {
        target.name: {
            lang.name: (
                read_pack_version(module),
                sorted(_tier_versions(module / "packs")),
            )
            for lang in target.iterdir()
            if (module := lang / f"legesher_i18n_{target.name}_{lang.name}").is_dir()
        }
        for target in PACKS_ROOT.parent.iterdir()
        if target.is_dir()
    }
    assert set(tree["python"]) == set(LANGUAGES)
    assert {
        target: {
            code: (pack["release"], sorted(pack["tiers"]))
            for code, pack in packs.items()
        }
        for target, packs in in_the_wheel.items()
    } == tree


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_pack_in_the_wheel_states_its_release(
    in_the_wheel: dict, code: str
) -> None:
    assert in_the_wheel["python"][code]["release"] == released(code)


@pytest.mark.parametrize(("code", "tier"), TIER_CASES)
def test_every_tier_in_the_wheel_carries_its_release(
    in_the_wheel: dict, code: str, tier: str
) -> None:
    assert in_the_wheel["python"][code]["tiers"][tier] == released(code)
