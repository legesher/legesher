"""``load_pack_view`` on a pack tree whose packs have no ``pyproject.toml`` (CORE-3105).

The installed ``legesher-packs`` lays each language out without a
``pyproject.toml``: the language's release number is in the package's manifest
and in the pack's ``__init__.py``. A caller that reads such a tree passes the
pack's identity in; the view's rows are the same either way.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
REGISTRY_FILE = ROOT / "libs" / "i18n" / "legesher_i18n" / "languages.json"
REGISTRY_DATA = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
REGISTRY = REGISTRY_DATA["languages"]
CANONICAL = REGISTRY_DATA["canonical_language"]
CODES = sorted(REGISTRY)
RTL_CODES = [code for code in CODES if REGISTRY[code]["rtl"]]
# The canonical language, the registry's first and last, and one written right to left.
SAMPLE = sorted({CANONICAL, CODES[0], CODES[-1], *RTL_CODES[:1]})


def _generator():
    name = "generate_reference_docs"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Registered before exec: the generator's dataclasses resolve their
    # string annotations through sys.modules[module.__name__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


G = _generator()


def _tree_without_pyproject(tmp_path: Path, code: str) -> Path:
    packs_root = tmp_path / "packs"
    for name in sorted({code, CANONICAL}):
        shutil.copytree(PACKS_DIR / name, packs_root / name)
        (packs_root / name / "pyproject.toml").unlink()
    shutil.copy2(PACKS_DIR / "version-index.yml", packs_root / "version-index.yml")
    return packs_root


@pytest.mark.parametrize("code", SAMPLE)
def test_identity_stands_in_for_a_missing_pyproject(tmp_path: Path, code: str) -> None:
    packs_root = _tree_without_pyproject(tmp_path, code)
    view = G.load_pack_view(
        code, packs_root=packs_root, identity=("some-distribution", "9.8.7")
    )
    assert (view.pack_name, view.pack_version) == ("some-distribution", "9.8.7")
    assert view.metadata.pack == "some-distribution"
    assert view.metadata.pack_version == "9.8.7"
    # The words do not depend on where the identity came from.
    in_tree = G.load_pack_view(code)
    assert view.rows == in_tree.rows
    assert view.digest == in_tree.digest


@pytest.mark.parametrize("code", SAMPLE)
def test_without_identity_the_pyproject_is_required(tmp_path: Path, code: str) -> None:
    packs_root = _tree_without_pyproject(tmp_path, code)
    with pytest.raises(FileNotFoundError, match="pyproject.toml"):
        G.load_pack_view(code, packs_root=packs_root)


@pytest.mark.parametrize("code", SAMPLE)
def test_without_identity_the_pyproject_is_the_source(code: str) -> None:
    view = G.load_pack_view(code)
    assert view.pack_name == G.pack_distribution_name(PACKS_DIR / code)
    assert view.pack_version == G.pack_version_from_pyproject(PACKS_DIR / code)
