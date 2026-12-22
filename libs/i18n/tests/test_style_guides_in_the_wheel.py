"""The style guides ship inside the built package and load from it.

``--full`` builds every model prompt from the style guides. While they sat
beside the package instead of inside it, the wheel did not carry them: an
installed ``legesher-i18n`` looked for ``site-packages/style-guides/python.yml``,
every model call failed, and the CLI still reported success. A source checkout
never showed it, because there the folder was on disk.

These tests build the sdist and, from it, the wheel (what ``uv build`` does
in the release), then check both archives against the folder in the tree and
load every guide from the unpacked wheel in a separate interpreter. A guide
that does not reach the wheel fails here, by name.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from legesher_i18n.style_guides import STYLE_GUIDES_DIR, StyleGuideLoader

I18N_ROOT = Path(__file__).resolve().parents[1]

#: Where the guides sit inside the package, as an archive spells the path.
IN_PACKAGE = STYLE_GUIDES_DIR.relative_to(I18N_ROOT).as_posix()

#: Every file in the folder: the guides, the overlays, the schema and the
#: README all travel together.
GUIDE_FILES = sorted(p.name for p in STYLE_GUIDES_DIR.iterdir() if p.is_file())

#: The languages with a guide of their own, read from the folder itself.
LANGUAGES = StyleGuideLoader(STYLE_GUIDES_DIR).get_supported_languages()

#: Loads every guide from the unpacked wheel only and prints them as JSON.
_FROM_THE_WHEEL = """
import json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
import legesher_i18n
from legesher_i18n.style_guides import STYLE_GUIDES_DIR, StyleGuideLoader
assert Path(legesher_i18n.__file__).resolve().is_relative_to(root), legesher_i18n.__file__
loader = StyleGuideLoader()
assert loader.style_guides_dir.resolve().is_relative_to(root), loader.style_guides_dir
codes = loader.get_supported_languages()
print(json.dumps({
    "dir": str(loader.style_guides_dir),
    "languages": codes,
    "guides": {code: loader.load(code) for code in codes},
}, default=str, sort_keys=True))
"""


def test_the_folder_is_inside_the_package() -> None:
    """The wheel ships ``legesher_i18n/`` only, so the guides must be in it."""
    assert IN_PACKAGE.startswith("legesher_i18n/"), IN_PACKAGE
    assert "python.yml" in GUIDE_FILES
    assert LANGUAGES, "no language guides found in " + str(STYLE_GUIDES_DIR)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Build the sdist, then the wheel from it, from a copy of the package."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH; it builds the package")
    work = tmp_path_factory.mktemp("style-guides-build")
    source = work / "i18n"
    shutil.copytree(
        I18N_ROOT,
        source,
        ignore=shutil.ignore_patterns(
            "tests", "__pycache__", "*.pyc", "*.db", "dist", "build", "bundled_packs"
        ),
    )
    out = work / "dist"
    result = subprocess.run(
        [uv, "build", "--out-dir", str(out), str(source)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    (wheel,) = out.glob("legesher_i18n-*.whl")
    (sdist,) = out.glob("legesher_i18n-*.tar.gz")
    unpacked = work / "unpacked"
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(unpacked)
    return {"wheel": wheel, "sdist": sdist, "unpacked": unpacked}


def _missing(present: set[str]) -> list[str]:
    return [name for name in GUIDE_FILES if name not in present]


def test_every_guide_file_is_in_the_wheel(built: dict[str, Path]) -> None:
    prefix = IN_PACKAGE + "/"
    with zipfile.ZipFile(built["wheel"]) as archive:
        present = {
            name[len(prefix) :]
            for name in archive.namelist()
            if name.startswith(prefix) and "/" not in name[len(prefix) :]
        }
    missing = _missing(present)
    assert not missing, f"{built['wheel'].name} lacks {prefix}: {', '.join(missing)}"


def test_every_guide_file_is_in_the_sdist(built: dict[str, Path]) -> None:
    with tarfile.open(built["sdist"]) as archive:
        names = archive.getnames()
    # An sdist holds one top-level folder, ``legesher_i18n-<version>/``.
    prefix = f"{names[0].split('/', 1)[0]}/{IN_PACKAGE}/"
    present = {
        name[len(prefix) :]
        for name in names
        if name.startswith(prefix) and "/" not in name[len(prefix) :]
    }
    missing = _missing(present)
    assert not missing, f"{built['sdist'].name} lacks {prefix}: {', '.join(missing)}"


@pytest.fixture(scope="module")
def from_the_wheel(built: dict[str, Path]) -> dict:
    result = subprocess.run(
        [sys.executable, "-I", "-c", _FROM_THE_WHEEL, str(built["unpacked"])],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_the_installed_loader_lists_every_language(from_the_wheel: dict) -> None:
    assert from_the_wheel["languages"] == LANGUAGES


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_guide_loads_from_the_wheel_as_from_the_tree(
    from_the_wheel: dict, code: str
) -> None:
    """The merged guide the wheel serves is the one the tree serves."""
    in_tree = json.loads(
        json.dumps(StyleGuideLoader(STYLE_GUIDES_DIR).load(code), default=str)
    )
    assert from_the_wheel["guides"][code] == in_tree
