"""The built wheel in a clean environment, beside a built legesher-i18n (CORE-3101).

Both wheels are installed into a new virtual environment, and a probe runs
from an empty directory with a stripped environment, so nothing in the
monorepo can be found. The legesher-i18n wheel carries no pack file
(CORE-3104), so every registered language must load from the legesher-packs
files, with the tree's words, and each language's release number read from
the installed package must equal the tree's.

The words loaded from the tree are the reference. They are loaded in this
process through the same loader, pointed at the tree with
``LEGESHER_PACKS_DIR``.

The loader checks identifiers with the running interpreter's tables, so on an
interpreter older than a pack's newest identifier character needs (the ``si``
and ``ja`` 3.13 tiers on 3.10 to 3.12), those tiers do not load from either
side. That language's comparison is a strict expected failure there, decided
from the identifier values in the pack files, the same ledger as
``libs/i18n/tests/interpreter_gaps.py``. A message is not an identifier, so a
joiner or non-joiner in one does not count. A load error on any other tier
fails ``test_only_the_interpreter_gap_...``.
"""

from __future__ import annotations

import functools
import hashlib
import json
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

import pytest

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import PACKS_DIR_ENV, LanguagePackLoader, _tier_versions
from legesher_i18n.schema_validator import interpreter_needed_for_identifier

from tests.upgrade_fixture import (
    copy_of_i18n,
    identifier_values,
    packs_requirement_for,
    tree_packs_requirement,
)
from tests.conftest import (
    TARGET,
    TREE,
    VERSION_IN_INIT,
    build,
    declared_version,
    minimal_env,
    module_dir,
    tree_release_number,
    venv_python,
)

CODES = sorted(get_active_language_codes())

#: One pack file's identifier values (``tests/upgrade_fixture.py``), parsed
#: once: collection reads the shipped files, which do not change during a run.
_identifier_values = functools.cache(identifier_values)


def _language_case(code: str):
    """``code``, with a strict expected failure where this interpreter is too old."""
    text = " ".join(
        _identifier_values(path)
        for path in sorted((module_dir(TREE, code) / "packs").glob("*.yml"))
    )
    needed = interpreter_needed_for_identifier(text)
    if needed is None or sys.version_info[:2] >= needed:
        return code
    return pytest.param(
        code,
        marks=pytest.mark.xfail(
            strict=True,
            reason=(
                f"needs the identifier rules of CPython {needed[0]}.{needed[1]}+: "
                f"this interpreter's tables ({unicodedata.unidata_version}) reject "
                "a character in this pack (libs/i18n/tests/interpreter_gaps.py)"
            ),
        ),
    )


LANGUAGE_CASES = [_language_case(code) for code in CODES]


def _gap_tiers() -> set[tuple[str, str]]:
    """``(code, tier)`` pairs this interpreter cannot load, from the pack files.

    A tier loads through every older tier it extends, so a character in any
    of them counts.
    """
    gap = set()
    for code in CODES:
        packs = module_dir(TREE, code) / "packs"
        text = ""
        for tier in _tier_versions(packs):
            text += " " + _identifier_values(packs / f"{tier}.yml")
            needed = interpreter_needed_for_identifier(text)
            if needed is not None and sys.version_info[:2] < needed:
                gap.add((code, tier))
    return gap


#: The only tiers allowed to fail to load, on either side.
GAP_TIERS = _gap_tiers()
SECTIONS = (
    "keywords",
    "builtins",
    "exceptions",
    "implicit_params",
    "members",
    "symbols",
    "variable_conventions",
    "messages",
)

PROBE = """
import json, sys
from importlib.metadata import requires, version
from pathlib import Path
import legesher_packs
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader, _tier_versions

sections = sys.argv[2].split(",")
loader = LanguagePackLoader()
found = loader._discover_packs()
report = {
    "packs_root": str(legesher_packs.ROOT),
    "i18n_requires": requires("legesher-i18n") or [],
    "packs_version": version("legesher-packs"),
    "languages": {},
}
for code in get_active_language_codes():
    module_dir = found.get(f"python-{code}")
    entry = {"module_dir": None, "init": None, "tiers": {}}
    if module_dir is not None:
        entry["module_dir"] = str(module_dir)
        entry["init"] = (module_dir / "__init__.py").read_text(encoding="utf-8")
        for tier in _tier_versions(module_dir / "packs"):
            try:
                pack = loader.load(code, "python", tier, enforce_min_interpreter=False)
            except Exception as error:
                entry["tiers"][tier] = {"error": f"{type(error).__name__}: {error}"}
                continue
            entry["tiers"][tier] = {
                "files": pack.inheritance_chain,
                "words": {s: getattr(pack, s) for s in sections},
                "metadata": pack.metadata.model_dump(mode="json") if pack.metadata else None,
            }
    report["languages"][code] = entry
Path(sys.argv[1]).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
"""


def _wheel_files(wheel: Path) -> dict[str, str]:
    """Every file in a wheel: its name and the sha256 of its bytes."""
    with zipfile.ZipFile(wheel) as archive:
        return {
            info.filename: hashlib.sha256(archive.read(info)).hexdigest()
            for info in archive.infolist()
            if not info.is_dir()
        }


@pytest.fixture(scope="module")
def probes(tmp_path_factory) -> dict[str, dict]:
    """Install both wheels into a new environment and run the probe.

    ``installed`` is the probe's report; ``i18n_wheel`` and ``packs_wheel``
    are the files of the two wheels that were installed.
    """
    if shutil.which("uv") is None:  # pragma: no cover - uv is the repo's toolchain
        pytest.fail("this test builds and installs with `uv`, which is not on PATH")
    base = tmp_path_factory.mktemp("clean-env")
    (packs_wheel,) = build(base / "packs", "--wheel")
    i18n_out = base / "i18n-wheel"
    subprocess.run(
        [
            "uv",
            "build",
            str(copy_of_i18n(base / "i18n", declared_version())),
            "--no-sources",
            "--wheel",
            "--out-dir",
            str(i18n_out),
        ],
        cwd=base,
        check=True,
        capture_output=True,
    )
    (i18n_wheel,) = sorted(i18n_out.glob("*.whl"))

    venv = base / "venv"
    subprocess.run(
        ["uv", "venv", "--python", sys.executable, str(venv)],
        check=True,
        capture_output=True,
    )
    python = venv_python(venv)
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            str(python),
            str(packs_wheel),
            str(i18n_wheel),
        ],
        check=True,
        capture_output=True,
    )
    elsewhere = base / "elsewhere"
    elsewhere.mkdir()
    probe = base / "probe.py"
    probe.write_text(PROBE, encoding="utf-8")

    def run(label: str) -> dict:
        out = base / f"{label}.json"
        subprocess.run(
            [str(python), "-I", str(probe), str(out), ",".join(SECTIONS)],
            cwd=elsewhere,
            env=minimal_env(venv),
            check=True,
            capture_output=True,
        )
        return json.loads(out.read_text(encoding="utf-8"))

    return {
        "installed": run("installed"),
        "i18n_wheel": _wheel_files(i18n_wheel),
        "packs_wheel": _wheel_files(packs_wheel),
    }


@pytest.fixture(scope="module")
def tree_packs() -> dict[str, dict]:
    """Every registered language's tiers, loaded from the monorepo tree."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(PACKS_DIR_ENV, str(TREE))
        return _load_tree_packs()


def _load_tree_packs() -> dict[str, dict]:
    loader = LanguagePackLoader()
    found = loader._discover_packs()
    packs: dict[str, dict] = {}
    for code in CODES:
        source = found[f"{TARGET}-{code}"].resolve()
        assert source.is_relative_to(TREE.resolve()), (
            f"{code}: the reference must come from the tree, not {source}"
        )
        packs[code] = {}
        for tier in _tier_versions(source / "packs"):
            try:
                pack = loader.load(code, TARGET, tier, enforce_min_interpreter=False)
            except Exception as error:  # only GAP_TIERS may; a test checks
                packs[code][tier] = {"error": f"{type(error).__name__}: {error}"}
                continue
            packs[code][tier] = {
                "words": json.loads(
                    json.dumps(
                        {s: getattr(pack, s) for s in SECTIONS}, ensure_ascii=False
                    )
                ),
                "metadata": pack.metadata.model_dump(mode="json")
                if pack.metadata
                else None,
            }
    return packs


def _under(path: str, root: str) -> bool:
    return Path(path).resolve().is_relative_to(Path(root).resolve())


@pytest.mark.parametrize("side", ["installed", "tree"])
def test_only_the_interpreter_gap_keeps_a_tier_from_loading(probes, tree_packs, side):
    """Every tier loads, except those the pack files say this interpreter cannot read."""
    tiers = (
        {code: entry["tiers"] for code, entry in probes[side]["languages"].items()}
        if side != "tree"
        else tree_packs
    )
    unexpected = sorted(
        f"{code} {tier}: {pack['error']}"
        for code, by_tier in tiers.items()
        for tier, pack in by_tier.items()
        if "error" in pack and (code, tier) not in GAP_TIERS
    )
    assert not unexpected, "\n".join(unexpected)


def test_the_legesher_i18n_wheel_requires_legesher_packs(probes):
    """The built wheel declares what libs/i18n/pyproject.toml declares (CORE-3104).

    The range is what an installer reads, so it is checked in the wheel's own
    metadata, and the legesher-packs installed beside it must satisfy it. On
    a rehearsal branch of a new minor the package is ``X.Y.0.devN``, which
    PEP 440 puts below the range of its minor line; there the wheel is built
    with the lower bound at that release
    (``upgrade_fixture.packs_requirement_for``).
    """
    report = probes["installed"]
    declared = [
        Requirement(text)
        for text in report["i18n_requires"]
        if canonicalize_name(Requirement(text).name) == "legesher-packs"
    ]
    assert len(declared) == 1, report["i18n_requires"]
    (requirement,) = declared
    assert requirement.marker is None, str(requirement)
    assert requirement.specifier.contains(report["packs_version"], prereleases=True), (
        f"the installed legesher-packs {report['packs_version']} is outside {requirement}"
    )
    built_with = Requirement(packs_requirement_for(report["packs_version"]))
    assert requirement.specifier == built_with.specifier, (
        f"the wheel requires {requirement}, not {built_with}"
    )
    if not Version(report["packs_version"]).is_devrelease:
        in_pyproject = Requirement(tree_packs_requirement())
        assert requirement.specifier == in_pyproject.specifier, (
            f"the wheel requires {requirement}; libs/i18n/pyproject.toml "
            f"declares {in_pyproject}"
        )


def _pack_files(wheel: dict[str, str]) -> dict[str, str]:
    """The pack files among a wheel's files: the tables, each language's
    ``__init__.py`` and the version index, wherever the wheel puts them."""
    return {
        name: digest
        for name, digest in wheel.items()
        if f"/{TARGET}/" in f"/{name}"
        and (name.endswith(".yml") or name.endswith("/__init__.py"))
    }


def test_the_legesher_i18n_wheel_holds_no_pack_file(probes):
    """The packs ship in legesher-packs alone (CORE-3104).

    The wheel is built from a copy of the package with the pack tree beside
    it, as a checkout has it (``upgrade_fixture.copy_of_i18n``). No file in it
    has the bytes of a pack file, whatever its name, and none sits where a
    pack file would.
    """
    in_packs = _pack_files(probes["packs_wheel"])
    tables = {name for name in in_packs if name.endswith(".yml")}
    assert len(tables) >= len(CODES), (
        f"the legesher-packs wheel carries {len(tables)} pack tables for "
        f"{len(CODES)} languages, so there is nothing to compare with"
    )
    by_digest = {digest: name for name, digest in in_packs.items()}
    i18n = probes["i18n_wheel"]
    assert any(name.startswith("legesher_i18n/") for name in i18n), sorted(i18n)[:5]
    same_bytes = sorted(
        f"{name} (the bytes of {by_digest[digest]})"
        for name, digest in i18n.items()
        if digest in by_digest
    )
    placed = sorted(
        name
        for name in i18n
        if "bundled_packs/" in name
        or "language-packs/" in name
        or "/packs/" in f"/{name}"
        and name.endswith(".yml")
    )
    assert not (same_bytes or placed), (
        f"the legesher-i18n wheel carries pack files: {same_bytes[:5]} "
        f"({len(same_bytes)}); at a pack file's place: {placed[:5]} ({len(placed)})"
    )


def test_every_pack_file_comes_from_the_package(probes):
    report = probes["installed"]
    wrong = sorted(
        [
            f"{code}: discovered at {entry['module_dir']}"
            for code, entry in report["languages"].items()
            if entry["module_dir"] is None
            or not _under(entry["module_dir"], report["packs_root"])
        ]
        + [
            f"{code} {tier}: {file}"
            for code, entry in report["languages"].items()
            for tier, pack in entry["tiers"].items()
            for file in pack.get("files", ())
            if not _under(file, report["packs_root"])
        ]
        + [
            f"{code} {tier}: did not load ({pack['error']})"
            for code, entry in report["languages"].items()
            for tier, pack in entry["tiers"].items()
            if "error" in pack and (code, tier) not in GAP_TIERS
        ]
    )
    assert not wrong, "not loaded from legesher-packs:\n" + "\n".join(wrong)


def test_every_registered_language_loads(probes, tree_packs):
    report = probes["installed"]
    assert sorted(report["languages"]) == CODES
    problems = sorted(
        f"{code}: tiers {sorted(entry['tiers'])}, tree {sorted(tree_packs[code])}"
        for code, entry in report["languages"].items()
        if entry["module_dir"] is None
        or not _under(entry["module_dir"], report["packs_root"])
        or sorted(entry["tiers"]) != sorted(tree_packs[code])
    )
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("code", LANGUAGE_CASES)
def test_the_loaded_words_equal_the_trees(probes, tree_packs, code):
    installed = probes["installed"]["languages"][code]["tiers"]
    for tier, reference in tree_packs[code].items():
        loaded = installed[tier]
        assert "error" not in loaded, f"{code} {tier}: {loaded.get('error')}"
        assert "error" not in reference, f"{code} {tier} (tree): {reference['error']}"
        for section in SECTIONS:
            assert loaded["words"][section] == reference["words"][section], (
                f"{code} {tier} {section}"
            )
        assert loaded["metadata"] == reference["metadata"], f"{code} {tier} metadata"


def test_words_with_combining_marks_are_among_those_compared(probes):
    """The comparison above covers scripts a lossy read would damage."""
    marked = sorted(
        code
        for code, entry in probes["installed"]["languages"].items()
        for pack in entry["tiers"].values()
        for word in pack.get("words", {}).get("keywords", {}).values()
        if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word)
        and unicodedata.normalize("NFC", word) == word
    )
    assert marked, "no loaded keyword carries a combining mark in NFC form"


@pytest.mark.parametrize("code", CODES)
def test_each_languages_release_number_from_the_installed_package_equals_the_trees(
    probes, code
):
    init = probes["installed"]["languages"][code]["init"]
    match = VERSION_IN_INIT.search(init or "")
    assert match is not None, f"{code}: no __version__ in the installed __init__.py"
    in_pyproject, in_init = tree_release_number(code)
    assert match.group("version") == in_pyproject == in_init
