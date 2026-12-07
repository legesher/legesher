"""The build hook's inputs and refusals (CORE-3101).

Every refusal is exercised on a throwaway copy of the tree or of a built
sdist, never on the tree itself. The language each defect goes into comes
from the registry.
"""

from __future__ import annotations

import json
import shutil
import subprocess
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
        # The loader's spelling rule (CORE-1893): one release, one spelling.
        ('__version__ = "0.0.05"\n', "not X.Y.Z"),
        ('__version__ = "0.٠.5"\n', "not X.Y.Z"),
        ('__version__ = "0.0.5"\n' + "#" * (64 * 1024) + "\n", "larger than"),
    ],
)
def test_a_release_number_the_loader_cannot_read_is_refused(tree_copy, init, problem):
    (module_dir(tree_copy, FIRST) / "__init__.py").write_text(init, encoding="utf-8")
    with pytest.raises(pdm_build.PacksBuildError, match=problem):
        pdm_build.collect_pack_files(tree_copy)


def test_a_release_number_file_that_is_not_utf8_is_refused(tree_copy):
    init = module_dir(tree_copy, FIRST) / "__init__.py"
    init.write_bytes(b'__version__ = "0.0.5"\n# \xff\xfe\n')
    with pytest.raises(pdm_build.PacksBuildError, match="is not UTF-8"):
        pdm_build.collect_pack_files(tree_copy)


def test_a_symbolic_link_is_refused(tree_copy):
    tier = sorted((module_dir(tree_copy, FIRST) / "packs").glob("*.yml"))[-1]
    real = tier.with_suffix(".real")
    tier.rename(real)
    _symlink_or_skip(tier, real)
    with pytest.raises(pdm_build.PacksBuildError, match="symbolic link"):
        pdm_build.collect_pack_files(tree_copy)


def test_a_symbolic_link_to_a_folder_is_refused(tree_copy):
    packs = module_dir(tree_copy, FIRST) / "packs"
    real = packs.with_name("packs-real")
    packs.rename(real)
    _symlink_or_skip(packs, real)
    with pytest.raises(pdm_build.PacksBuildError, match="packs is a symbolic link"):
        pdm_build.collect_pack_files(tree_copy)


def _symlink_or_skip(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError as error:  # pragma: no cover - Windows without symlink rights
        pytest.skip(f"cannot create a symbolic link here: {error}")


@pytest.mark.parametrize("key", ["packs-source", "history-dir", "generation-record"])
def test_a_relative_input_path_is_refused(key):
    with pytest.raises(pdm_build.PacksBuildError, match="pass an absolute path"):
        pdm_build._absolute({key: "libs/i18n/language-packs"}, key)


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


def test_the_dataset_revision_is_recorded(tmp_path):
    revision = "language-packs-v0.6.0"
    (wheel,) = build(tmp_path / "out", "--wheel", "-C", f"dataset-revision={revision}")
    with zipfile.ZipFile(wheel) as archive:
        manifest = json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))
    assert manifest["dataset_revision"] == revision


@pytest.mark.parametrize(
    "revision",
    [
        "0.6.0",
        "language-packs-v0.6",
        "language-packs-v0.06.0",
        "legesher-packs-v0.1.0",
        "language-packs-v0.6.0\n",
    ],
)
def test_a_dataset_revision_that_is_not_a_release_tag_is_refused(revision):
    with pytest.raises(pdm_build.PacksBuildError, match="not a dataset release tag"):
        pdm_build._dataset_revision({"dataset-revision": revision})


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


# -- what the manifest says about the source ---------------------------------


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "-c",
            "user.name=probe",
            "-c",
            "user.email=probe@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-C",
            str(repo),
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _source_of(tmp_path: Path, label: str, source: Path) -> dict:
    (wheel,) = build(tmp_path / label, "--wheel", "-C", f"packs-source={source}")
    with zipfile.ZipFile(wheel) as archive:
        return json.loads(archive.read(f"{PACKAGE_DIR}/manifest.json"))["source"]


def test_the_manifest_names_a_commit_only_for_files_it_tracks(tmp_path):
    """Clean means every file equals its blob; a copy git ignores names no commit."""
    repo = tmp_path / "repo"
    shutil.copytree(TREE, repo / "packs", ignore=shutil.ignore_patterns("__pycache__"))
    (repo / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    _git(repo.parent, "init", "-q", str(repo))
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "packs")
    head = _git(repo, "rev-parse", "HEAD")

    assert _source_of(tmp_path, "clean", repo / "packs") == {
        "commit": head,
        "tree": "clean",
    }

    tier = module_dir(repo / "packs", FIRST) / "packs" / "3.10.yml"
    original = tier.read_bytes()
    tier.write_bytes(original.replace(b"\n", b"\r\n"))
    assert _source_of(tmp_path, "crlf", repo / "packs") == {
        "commit": head,
        "tree": "dirty",
    }
    tier.write_bytes(original)

    shutil.copytree(repo / "packs", repo / "ignored" / "packs")
    assert _source_of(tmp_path, "ignored", repo / "ignored" / "packs") == {
        "commit": None,
        "tree": None,
    }


# -- refusals at build time --------------------------------------------------


@pytest.mark.parametrize(
    "stray",
    [
        f"{TARGET}/{FIRST}/stale.yml",
        "manifest.json",
        "notes.yml",
        "__pycache__/notes.yml",
    ],
)
def test_anything_but_init_in_the_source_package_is_refused(tmp_path, stray):
    project = tmp_path / "packs"
    shutil.copytree(
        PACKAGE_ROOT,
        project,
        ignore=shutil.ignore_patterns("tests", ".pdm-build", "__pycache__"),
    )
    path = project / PACKAGE_DIR / stray
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n", encoding="utf-8")
    output = build_fails(
        tmp_path / "out", "--wheel", "-C", f"packs-source={TREE}", source=project
    )
    assert f"{PACKAGE_DIR}/{stray} in the source package would ship unchecked" in output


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


@pytest.mark.parametrize(
    "extra",
    [
        f"{TARGET}/{FIRST}/extra.yml",
        f"other/{FIRST}/legesher_i18n_other_{FIRST}/packs/3.10.yml",
        f"{TARGET}/{FIRST}/legesher_i18n_{TARGET}_{FIRST}/packs/__pycache__/3.99.yml",
    ],
)
def test_a_file_added_to_the_sdist_is_refused(built, tmp_path, extra):
    with tarfile.open(built.sdist.path) as sdist:
        sdist.extractall(tmp_path, filter="data")
    (project,) = [p for p in tmp_path.iterdir() if p.is_dir()]
    path = project / PACKAGE_DIR / extra
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x: 1\n", encoding="utf-8")
    output = build_fails(tmp_path / "out", "--wheel", source=project)
    assert f"{extra}: not in the manifest" in output
