"""The build hook's inputs and refusals (CORE-3101).

Every refusal is exercised on a throwaway copy of the tree or of a built
sdist, never on the tree itself. The language each defect goes into comes
from the registry.
"""

from __future__ import annotations

import json
import shutil
import tarfile
import unicodedata
import zipfile
from pathlib import Path

import pytest
import yaml
from legesher_i18n.language_registry import get_active_language_codes

import pdm_build
from tests.conftest import (
    PACKAGE_DIR,
    PACKAGE_ROOT,
    TARGET,
    TREE,
    build,
    build_fails,
    module_dir,
)

CODES = sorted(get_active_language_codes())
FIRST = CODES[0]


def _combining_word() -> str:
    """A keyword with a combining mark, read from the first pack that has one."""
    for code in CODES:
        data = yaml.safe_load(
            (module_dir(TREE, code) / "packs" / "3.10.yml").read_text(encoding="utf-8")
        )
        for word in (data.get("keywords") or {}).values():
            if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word):
                return word
    raise AssertionError("no registered pack has a keyword with a combining mark")


@pytest.fixture
def tree_copy(tmp_path) -> Path:
    copy = tmp_path / "language-packs"
    shutil.copytree(TREE, copy, ignore=shutil.ignore_patterns("__pycache__"))
    return copy


# -- what the hook collects --------------------------------------------------


def test_the_hook_collects_every_registered_language():
    files = pdm_build.collect_pack_files(TREE)
    assert {rel.split("/")[1] for rel in files if rel.count("/") >= 2} == set(CODES)


def test_a_language_folder_that_is_not_a_pack_is_refused(tree_copy):
    (module_dir(tree_copy, FIRST) / "__init__.py").unlink()
    with pytest.raises(
        pdm_build.PacksBuildError, match=f"python/{FIRST} is not a pack"
    ):
        pdm_build.collect_pack_files(tree_copy)


def test_a_file_beside_the_packs_that_would_not_ship_is_refused(tree_copy):
    (tree_copy / TARGET / "notes.txt").write_text("x\n", encoding="utf-8")
    with pytest.raises(
        pdm_build.PacksBuildError, match="notes.txt is not a pack folder"
    ):
        pdm_build.collect_pack_files(tree_copy)


@pytest.mark.parametrize(
    "init, problem",
    [
        ('"""No number."""\n', "found 0"),
        ('__version__ = "0.0.1"\n__version__ = "0.0.2"\n', "found 2"),
        ('__version__ = "0.1"\n', "not X.Y.Z"),
        ('__version__ = "0.0.1rc1"\n', "not X.Y.Z"),
    ],
)
def test_a_release_number_the_loader_cannot_read_is_refused(tree_copy, init, problem):
    (module_dir(tree_copy, FIRST) / "__init__.py").write_text(init, encoding="utf-8")
    with pytest.raises(pdm_build.PacksBuildError, match=problem):
        pdm_build.collect_pack_files(tree_copy)


def test_a_symbolic_link_is_refused(tree_copy):
    tier = sorted((module_dir(tree_copy, FIRST) / "packs").glob("*.yml"))[-1]
    real = tier.with_suffix(".real")
    tier.rename(real)
    try:
        tier.symlink_to(real)
    except OSError as error:  # pragma: no cover - Windows without symlink rights
        pytest.skip(f"cannot create a symbolic link here: {error}")
    with pytest.raises(pdm_build.PacksBuildError, match="symbolic link"):
        pdm_build.collect_pack_files(tree_copy)


# -- optional inputs ---------------------------------------------------------


def test_history_files_ship_byte_identical_and_are_listed(tmp_path):
    history = tmp_path / "history"
    entry = history / TARGET / f"{FIRST}.json"
    entry.parent.mkdir(parents=True)
    entry.write_text(
        json.dumps({"word": _combining_word()}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (wheel,) = build(tmp_path / "out", "--wheel", "-C", f"history-dir={history}")
    with zipfile.ZipFile(wheel) as archive:
        shipped = archive.read(f"{PACKAGE_DIR}/history/{TARGET}/{FIRST}.json")
        manifest = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
    assert shipped == entry.read_bytes()
    assert f"history/{TARGET}/{FIRST}.json" in manifest["files"]


def test_the_generation_record_is_recorded(tmp_path):
    record = {"database_revision": "0" * 40, "gates": {"verify_pack_regen": "pass"}}
    path = tmp_path / "generation.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    (wheel,) = build(tmp_path / "out", "--wheel", "-C", f"generation-record={path}")
    with zipfile.ZipFile(wheel) as archive:
        manifest = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
    assert manifest["generation"] == record


def test_a_generation_record_without_its_fields_is_refused(tmp_path):
    path = tmp_path / "generation.json"
    path.write_text(json.dumps({"gates": {}}), encoding="utf-8")
    output = build_fails(tmp_path / "out", "--wheel", "-C", f"generation-record={path}")
    assert "database_revision and gates" in output


def test_a_changed_pack_tree_builds_from_packs_source(tree_copy, tmp_path):
    """The input the upgrade harness needs: a build from a modified copy."""
    tier = module_dir(tree_copy, FIRST) / "packs" / "3.10.yml"
    tier.write_bytes(tier.read_bytes() + b"# changed in a throwaway copy\n")
    (wheel,) = build(tmp_path / "out", "--wheel", "-C", f"packs-source={tree_copy}")
    with zipfile.ZipFile(wheel) as archive:
        shipped = archive.read(
            f"{PACKAGE_DIR}/{tier.relative_to(tree_copy).as_posix()}"
        )
        manifest = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
    assert shipped == tier.read_bytes()
    assert manifest["source"] == {"commit": None, "tree": None}


# -- refusals at build time --------------------------------------------------


def test_build_output_left_in_the_source_package_is_refused(tmp_path):
    project = tmp_path / "packs"
    shutil.copytree(
        PACKAGE_ROOT,
        project,
        ignore=shutil.ignore_patterns("tests", ".pdm-build", "__pycache__"),
    )
    (project / PACKAGE_DIR / TARGET).mkdir()
    output = build_fails(
        tmp_path / "out", "--wheel", "-C", f"packs-source={TREE}", source=project
    )
    assert f"{PACKAGE_DIR}/{TARGET} exists in the source package" in output


def test_a_wheel_from_a_tampered_sdist_is_refused(built, tmp_path):
    with tarfile.open(built.sdist.path) as sdist:
        sdist.extractall(tmp_path, filter="data")
    (project,) = [p for p in tmp_path.iterdir() if p.is_dir()]
    tier = sorted((project / PACKAGE_DIR / TARGET / FIRST).rglob("3.10.yml"))[0]
    tier.write_bytes(tier.read_bytes() + b"# tampered\n")
    output = build_fails(tmp_path / "out", "--wheel", source=project)
    assert (
        f"{tier.relative_to(project / PACKAGE_DIR).as_posix()}: checksum differs"
        in output
    )


def test_a_file_added_to_the_sdist_is_refused(built, tmp_path):
    with tarfile.open(built.sdist.path) as sdist:
        sdist.extractall(tmp_path, filter="data")
    (project,) = [p for p in tmp_path.iterdir() if p.is_dir()]
    extra = project / PACKAGE_DIR / TARGET / FIRST / "extra.yml"
    extra.write_text("x: 1\n", encoding="utf-8")
    output = build_fails(tmp_path / "out", "--wheel", source=project)
    assert f"{TARGET}/{FIRST}/extra.yml: not in the manifest" in output
