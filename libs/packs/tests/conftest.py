"""Shared fixtures: the built artifacts, the tree they come from, the registry,
and the clean environments the installed wheels are tried in."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parents[1]
TREE = REPO_ROOT / "libs" / "i18n" / "language-packs"
TARGET = "python"
PACKAGE_DIR = "legesher_packs"


def pytest_configure(config: pytest.Config) -> None:
    """Refuse parallel workers: every worker would build in ``libs/packs/``.

    The build writes its manifest under ``libs/packs/.pdm-build/``, so two
    builds at once race on it. The suite builds each artifact once per run.
    """
    if getattr(config.option, "numprocesses", None):
        raise pytest.UsageError(
            "libs/packs/tests run serially: drop -n (each run builds the "
            "package in libs/packs/, and parallel builds race there)"
        )


VERSION_IN_PYPROJECT = re.compile(r'^version\s*=\s*"(?P<version>[^"]+)"', re.M)
VERSION_IN_INIT = re.compile(r'^__version__\s*=\s*"(?P<version>[^"]+)"', re.M)


def module_dir(root: Path, code: str) -> Path:
    return root / TARGET / code / f"legesher_i18n_{TARGET}_{code}"


def expected_files(code: str) -> dict[str, Path]:
    """What ships for one language, keyed by its path under ``legesher_packs/``."""
    module = module_dir(TREE, code)
    base = f"{TARGET}/{code}/{module.name}"
    files = {f"{base}/__init__.py": module / "__init__.py"}
    for tier in sorted((module / "packs").glob("*.yml")):
        files[f"{base}/packs/{tier.name}"] = tier
    return files


def tree_release_number(code: str) -> tuple[str, str]:
    """``(pyproject version, __init__ version)`` of one pack in the tree."""
    pyproject = (TREE / TARGET / code / "pyproject.toml").read_text(encoding="utf-8")
    init = (module_dir(TREE, code) / "__init__.py").read_text(encoding="utf-8")
    return (
        VERSION_IN_PYPROJECT.search(pyproject).group("version"),
        VERSION_IN_INIT.search(init).group("version"),
    )


def declared_version() -> str:
    text = (PACKAGE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return VERSION_IN_PYPROJECT.search(text).group("version")


def build(out_dir: Path, *args: str) -> list[Path]:
    """Run ``uv build`` on this package; return the artifacts it wrote."""
    if shutil.which("uv") is None:  # pragma: no cover - uv is the repo's toolchain
        pytest.fail("these tests build with `uv`, which is not on PATH")
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["uv", "build", str(PACKAGE_ROOT), "--out-dir", str(out_dir), *args],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return sorted(
        p for p in out_dir.iterdir() if p.suffix == ".whl" or p.name.endswith(".tar.gz")
    )


def build_fails(out_dir: Path, *args: str, source: Path | None = None) -> str:
    """Run a build that must fail; return its combined output."""
    out_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["uv", "build", str(source or PACKAGE_ROOT), "--out-dir", str(out_dir), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0, f"the build was expected to fail:\n{result.stdout}"
    return result.stdout + result.stderr


@dataclass(frozen=True)
class Artifact:
    """One built artifact, read into memory: ``{path under the root: bytes}``."""

    path: Path
    files: dict[str, bytes]

    def under(self, prefix: str) -> dict[str, bytes]:
        return {
            name[len(prefix) :]: data
            for name, data in self.files.items()
            if name.startswith(prefix)
        }

    @property
    def manifest(self) -> dict:
        return json.loads(self.files[f"{PACKAGE_DIR}/manifest.json"])


def read_wheel(path: Path) -> Artifact:
    with zipfile.ZipFile(path) as wheel:
        return Artifact(path, {name: wheel.read(name) for name in wheel.namelist()})


def read_sdist(path: Path) -> Artifact:
    files: dict[str, bytes] = {}
    with tarfile.open(path) as sdist:
        for member in sdist.getmembers():
            if member.isfile():
                name = member.name.split("/", 1)[1]
                files[name] = sdist.extractfile(member).read()
    return Artifact(path, files)


@dataclass(frozen=True)
class Built:
    wheel: Artifact  # built from the sdist, as an index installer would
    sdist: Artifact
    direct_wheel: Artifact  # built from the tree


@pytest.fixture(scope="session")
def built(tmp_path_factory) -> Built:
    via_sdist = build(tmp_path_factory.mktemp("via-sdist"))
    direct = build(tmp_path_factory.mktemp("direct"), "--wheel")
    wheels = [p for p in via_sdist if p.suffix == ".whl"]
    sdists = [p for p in via_sdist if p.name.endswith(".tar.gz")]
    assert len(wheels) == 1 and len(sdists) == 1, via_sdist
    assert len(direct) == 1, direct
    return Built(read_wheel(wheels[0]), read_sdist(sdists[0]), read_wheel(direct[0]))


def venv_python(venv: Path) -> Path:
    if sys.platform == "win32":  # pragma: no cover - the push matrix only
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def minimal_env(venv: Path) -> dict[str, str]:
    """No PYTHONPATH, no VIRTUAL_ENV, no workspace: only the new environment."""
    env = {"PATH": os.pathsep.join([str(venv_python(venv).parent), os.defpath])}
    for name in ("SYSTEMROOT", "TEMP", "TMP"):  # Windows needs these to start
        if name in os.environ:
            env[name] = os.environ[name]
    return env


def copy_of_i18n(dest: Path) -> Path:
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


@pytest.fixture(scope="session")
def registry() -> list[str]:
    from legesher_i18n.language_registry import get_active_language_codes

    codes = sorted(get_active_language_codes())
    assert codes, "the language registry is empty"
    return codes
