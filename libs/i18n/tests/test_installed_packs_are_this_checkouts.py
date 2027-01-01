"""The installed ``legesher-packs`` holds this checkout's pack tree (CORE-3104).

The engine's tests load packs from the installed ``legesher-packs``. In this
workspace uv builds that package from ``libs/i18n/language-packs`` and builds
it again when a file there is added or changed, and on a new commit
(``cache-keys`` in ``libs/packs/pyproject.toml``), so ``uv sync`` and ``uv run``
test the tree's own words. An environment synced before the tree changed and
then used directly (``.venv/bin/pytest``), or a pack file removed and not yet
committed, would test the earlier words, and every other test would pass on
them. This one fails and names the command that always builds again.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from legesher_i18n import pack_loader
from legesher_i18n.pack_loader import PACKS_DIR_ENV

TREE = Path(__file__).resolve().parents[1] / "language-packs"

#: What the package carries from the tree, relative to the tree.
CARRIED = (
    "*/version-index.yml",
    "*/*/legesher_i18n_*/__init__.py",
    "*/*/legesher_i18n_*/packs/*.yml",
)


def _tree_files() -> dict[str, Path]:
    return {
        path.relative_to(TREE).as_posix(): path
        for pattern in CARRIED
        for path in TREE.glob(pattern)
    }


def _installed_files(root: Path) -> dict[str, Path]:
    return {
        path.relative_to(root).as_posix(): path
        for target in sorted(p for p in root.iterdir() if (TREE / p.name).is_dir())
        for path in target.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


@pytest.mark.skipif(
    bool(os.environ.get(PACKS_DIR_ENV)),
    reason=f"{PACKS_DIR_ENV} is set, so this run does not read the installed package",
)
def test_the_installed_package_is_built_from_this_tree() -> None:
    root = pack_loader._packs_package_root()
    assert root is not None, (
        "legesher-packs is not installed: run `uv sync --all-extras`"
    )
    tree, installed = _tree_files(), _installed_files(root)
    assert len(tree) > 100, f"only {len(tree)} pack files found under {TREE}"
    differing = sorted(
        name
        for name in tree.keys() | installed.keys()
        if name not in tree
        or name not in installed
        or tree[name].read_bytes() != installed[name].read_bytes()
    )
    assert not differing, (
        f"{len(differing)} pack files differ between {TREE} and the installed "
        f"legesher-packs at {root}, first {differing[:5]}. The installed "
        "package was built from an earlier tree: run "
        "`uv sync --all-extras --reinstall-package legesher-packs`, which builds it again."
    )
