"""The built wheel in a clean environment, beside a built legesher-i18n (CORE-3101).

Both wheels are installed into a new virtual environment, and a probe runs
from an empty directory with a stripped environment, so nothing in the
monorepo can be found. The probe runs twice:

1. with the copy bundled in the legesher-i18n wheel still present: every pack
   must be loaded from the legesher-packs files;
2. after that copy is deleted, as the second legesher-i18n release will ship:
   every registered language must load, with the tree's words, and each
   language's release number read from the installed package must equal the
   tree's.

The words loaded from the tree are the reference. They are loaded in this
process, which runs in the monorepo, through the same loader.

The loader checks identifiers with the running interpreter's tables, so on an
interpreter older than a pack's newest identifier character needs (the ``si``
and ``ja`` 3.13 tiers on 3.10 to 3.12), those tiers do not load from either
side. That language's comparison is a strict expected failure there, decided
from the pack files, the same ledger as ``libs/i18n/tests/interpreter_gaps.py``.
A load error on any other tier fails ``test_only_the_interpreter_gap_...``.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader, _tier_versions
from legesher_i18n.schema_validator import interpreter_needed_for_identifier

from tests.conftest import (
    REPO_ROOT,
    TARGET,
    TREE,
    VERSION_IN_INIT,
    build,
    module_dir,
    tree_release_number,
)

CODES = sorted(get_active_language_codes())


def _language_case(code: str):
    """``code``, with a strict expected failure where this interpreter is too old."""
    text = "".join(
        path.read_text(encoding="utf-8")
        for path in (module_dir(TREE, code) / "packs").glob("*.yml")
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
            text += (packs / f"{tier}.yml").read_text(encoding="utf-8")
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
from pathlib import Path
import legesher_i18n, legesher_packs
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader, _tier_versions

sections = sys.argv[2].split(",")
loader = LanguagePackLoader()
found = loader._discover_packs()
report = {
    "packs_root": str(legesher_packs.ROOT),
    "bundled_root": str(Path(legesher_i18n.__file__).parent / "bundled_packs"),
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


def _venv_python(venv: Path) -> Path:
    if sys.platform == "win32":  # pragma: no cover - the push matrix only
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def _minimal_env(venv: Path) -> dict[str, str]:
    """No PYTHONPATH, no VIRTUAL_ENV, no workspace: only the new environment."""
    env = {"PATH": os.pathsep.join([str(_venv_python(venv).parent), os.defpath])}
    for name in ("SYSTEMROOT", "TEMP", "TMP"):  # Windows needs these to start
        if name in os.environ:
            env[name] = os.environ[name]
    return env


def _copy_of_i18n(dest: Path) -> Path:
    """What the legesher-i18n wheel is built from, outside the source tree.

    Its build hook copies the packs into ``legesher_i18n/bundled_packs/`` and
    skips the copy when that folder exists, so a build in the source tree that
    is interrupted can leave a partial copy that the next build ships.
    """
    source = REPO_ROOT / "libs" / "i18n"
    dest.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE", "pdm_build.py"):
        shutil.copy2(source / name, dest / name)
    ignore = shutil.ignore_patterns(
        "__pycache__", "*.pyc", "translations.db*", "bundled_packs"
    )
    for folder in ("legesher_i18n", "language-packs"):
        shutil.copytree(source / folder, dest / folder, ignore=ignore)
    return dest


@pytest.fixture(scope="module")
def probes(tmp_path_factory) -> dict[str, dict]:
    """Install both wheels into a new environment; run the probe twice."""
    if shutil.which("uv") is None:  # pragma: no cover - uv is the repo's toolchain
        pytest.fail("this test builds and installs with `uv`, which is not on PATH")
    base = tmp_path_factory.mktemp("clean-env")
    (packs_wheel,) = build(base / "packs", "--wheel")
    i18n_out = base / "i18n-wheel"
    subprocess.run(
        [
            "uv",
            "build",
            str(_copy_of_i18n(base / "i18n")),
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
    python = _venv_python(venv)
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
            env=_minimal_env(venv),
            check=True,
            capture_output=True,
        )
        return json.loads(out.read_text(encoding="utf-8"))

    both = run("both")
    bundled = Path(both["bundled_root"])
    assert (bundled / TARGET).is_dir(), (
        "the legesher-i18n wheel carries no bundled copy"
    )
    shutil.rmtree(bundled)
    return {"both": both, "package_only": run("package-only")}


@pytest.fixture(scope="module")
def tree_packs() -> dict[str, dict]:
    """Every registered language's tiers, loaded from the monorepo tree."""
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


@pytest.mark.parametrize("side", ["both", "package_only", "tree"])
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


def test_with_both_present_every_pack_file_comes_from_the_package(probes):
    report = probes["both"]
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


def test_without_the_bundled_copy_every_registered_language_loads(probes, tree_packs):
    report = probes["package_only"]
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
    installed = probes["package_only"]["languages"][code]["tiers"]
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
        for code, entry in probes["package_only"]["languages"].items()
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
    init = probes["package_only"]["languages"][code]["init"]
    match = VERSION_IN_INIT.search(init or "")
    assert match is not None, f"{code}: no __version__ in the installed __init__.py"
    in_pyproject, in_init = tree_release_number(code)
    assert match.group("version") == in_pyproject == in_init
