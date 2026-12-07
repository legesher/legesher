"""The built wheel and sdist of legesher-packs (CORE-3101).

Every language comes from the registry, never a list written here. The pack
files are compared byte for byte with the tree they were built from.
"""

from __future__ import annotations

import hashlib
import subprocess
from email.parser import Parser

import pytest
import yaml
from legesher_i18n.language_registry import get_active_language_codes

from tests.conftest import (
    PACKAGE_DIR,
    PACKAGE_ROOT,
    REPO_ROOT,
    TARGET,
    TREE,
    declared_version,
    expected_files,
    module_dir,
    tree_release_number,
)

CODES = sorted(get_active_language_codes())
PACKS = f"{PACKAGE_DIR}/"
DATASET_URL = "https://huggingface.co/datasets/legesher/language-packs"


def _metadata(built):
    (name,) = [n for n in built.wheel.files if n.endswith(".dist-info/METADATA")]
    return Parser().parsestr(built.wheel.files[name].decode("utf-8"))


def _languages_in(files: dict[str, bytes]) -> set[str]:
    return {
        name.split("/")[1]
        for name in files
        if name.startswith(f"{TARGET}/") and name.count("/") >= 2
    }


def test_one_wheel_and_one_sdist_at_the_declared_version(built):
    version = declared_version()
    assert built.wheel.path.name == f"legesher_packs-{version}-py3-none-any.whl"
    assert built.sdist.path.name == f"legesher_packs-{version}.tar.gz"
    assert _metadata(built)["Version"] == version
    assert built.wheel.manifest["version"] == version


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
def test_every_registered_language_ships_and_nothing_else(built, registry, artifact):
    files = getattr(built, artifact).under(PACKS)
    shipped = _languages_in(files)
    assert shipped == set(registry), (
        f"missing: {sorted(set(registry) - shipped)}; "
        f"not registered: {sorted(shipped - set(registry))}"
    )


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
def test_pack_files_are_byte_identical_to_the_tree(built, artifact, code):
    shipped = {
        name: data
        for name, data in getattr(built, artifact).under(PACKS).items()
        if name.startswith(f"{TARGET}/{code}/")
    }
    expected = expected_files(code)
    assert shipped.keys() == expected.keys(), (
        f"{code}: missing {sorted(expected.keys() - shipped.keys())}, "
        f"extra {sorted(shipped.keys() - expected.keys())}"
    )
    for name, path in expected.items():
        assert shipped[name] == path.read_bytes(), f"{name} differs from {path}"


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
def test_version_index_is_byte_identical_to_the_tree(built, artifact):
    shipped = getattr(built, artifact).under(PACKS)
    tree = TREE / TARGET / "version-index.yml"
    assert shipped[f"{TARGET}/version-index.yml"] == tree.read_bytes()


def test_the_pack_tree_holds_nothing_the_package_leaves_out(built):
    """Every file under a pack's module directory in the tree ships."""
    shipped = built.wheel.under(PACKS)
    left_out = sorted(
        path.relative_to(TREE).as_posix()
        for code in CODES
        for path in module_dir(TREE, code).rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.relative_to(TREE).as_posix() not in shipped
    )
    assert left_out == []


def test_the_wheel_built_from_the_sdist_equals_the_wheel_built_from_the_tree(built):
    assert built.wheel.under(PACKS) == built.direct_wheel.under(PACKS)


def test_metadata_declares_apache_2_0_and_ships_the_licence(built):
    metadata = _metadata(built)
    assert metadata["License-Expression"] == "Apache-2.0"
    licence = built.wheel.files[
        f"legesher_packs-{declared_version()}.dist-info/licenses/LICENSE"
    ]
    assert licence == (PACKAGE_ROOT / "LICENSE").read_bytes()
    assert licence == (REPO_ROOT / "LICENSE").read_bytes()
    assert built.sdist.files["LICENSE"] == licence


def test_metadata_names_the_dataset(built):
    urls = dict(
        value.split(", ", 1) for value in _metadata(built).get_all("Project-URL") or []
    )
    assert urls.get("Dataset") == DATASET_URL
    assert built.wheel.manifest["dataset"] == "legesher/language-packs"


def test_the_package_declares_no_dependency(built):
    """legesher-i18n depends on this package; a dependency back would be a cycle."""
    assert _metadata(built).get_all("Requires-Dist") is None


@pytest.mark.parametrize("code", CODES)
def test_every_pack_file_states_the_licence_the_package_declares(built, code):
    declared = _metadata(built)["License-Expression"]
    stated = {}
    for name, path in expected_files(code).items():
        if name.endswith(".yml"):
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            licence = (data.get("metadata") or {}).get("license")
            if licence is not None:
                stated[path.name] = licence
    assert stated, f"{code}: no pack file states a licence"
    assert set(stated.values()) == {declared}, f"{code}: {stated}"


def test_the_manifest_lists_every_shipped_file_with_its_checksum(built):
    manifest = built.wheel.manifest
    shipped = {
        name: data
        for name, data in built.wheel.under(PACKS).items()
        if name not in ("__init__.py", "manifest.json")
    }
    assert manifest["files"].keys() == shipped.keys()
    for name, data in shipped.items():
        assert (
            manifest["files"][name] == "sha256:" + hashlib.sha256(data).hexdigest()
        ), name
    lines = "".join(f"{name}\t{manifest['files'][name]}\n" for name in sorted(shipped))
    assert (
        manifest["fingerprint"]
        == "sha256:" + hashlib.sha256(lines.encode()).hexdigest()
    )


@pytest.mark.parametrize("code", CODES)
def test_the_manifest_records_each_languages_release_number_from_the_tree(built, code):
    in_pyproject, in_init = tree_release_number(code)
    assert in_pyproject == in_init, f"{code}: the tree disagrees with itself"
    assert built.wheel.manifest["languages"][TARGET][code] == in_pyproject


def test_the_manifest_names_the_commit_the_tree_was_read_at(built):
    head = subprocess.run(
        ["git", "-C", str(TREE), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert built.wheel.manifest["source"]["commit"] == head
    assert built.wheel.manifest["source"]["tree"] in ("clean", "dirty")


def test_a_build_without_inputs_records_no_generation_history_or_dataset_revision(
    built,
):
    manifest = built.wheel.manifest
    assert manifest["generation"] is None
    assert manifest["dataset_revision"] is None
    assert not any(name.startswith("history/") for name in manifest["files"])
