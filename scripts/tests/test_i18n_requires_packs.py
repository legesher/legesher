"""legesher-i18n requires legesher-packs on the packs package's minor line (CORE-3104).

Below 1.0 a new ``legesher-packs`` minor changes a word, adds a language or
changes the file format, and a patch release does none of those
(``libs/packs/CHANGELOG.md``). So ``legesher-i18n`` declares exactly one minor
line, ``>=X.Y.0,<X.(Y+1).0``, where ``X.Y`` is the version in
``libs/packs/pyproject.toml``:

* a packs minor that moves without this range leaves every ``legesher-i18n``
  on the packs of the line before;
* a range that moves without the packs minor names a release nobody made.

``legesher-packs`` declares no requirement back (that would be a cycle), so
this range is the only place the pairing is written down.

In the workspace the requirement resolves to ``libs/packs`` itself, so a minor
raised in the tree locks before that release is on the index. It is installed
as a built package, never editable, and rebuilt when a pack file changes: the
loader reads the packs from the installed package alone.

On a TestPyPI rehearsal branch the package is a development release of the
release it rehearses (``X.Y.Z.devN``, ``.github/RELEASE_CHECKLIST.md``), and
it counts as that release here.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
I18N = ROOT / "libs" / "i18n" / "pyproject.toml"
PACKS = ROOT / "libs" / "packs" / "pyproject.toml"
PACKS_NAME = "legesher-packs"


def _project(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))["project"]


def _packs_requirements() -> list[Requirement]:
    """Every requirement on legesher-packs in legesher-i18n, extras included."""
    project = _project(I18N)
    declared = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        declared.extend(extra)
    return [
        requirement
        for requirement in map(Requirement, declared)
        if canonicalize_name(requirement.name) == PACKS_NAME
    ]


def _minor_line(version: Version) -> set[str]:
    """The range of ``version``'s minor line, below 1.0. A development release
    is on the line of the release it rehearses."""
    if version.major != 0:
        pytest.fail(
            f"{PACKS_NAME} is at {version}: what its version numbers mean from 1.0 "
            "on is not decided (CORE-2183), so this test cannot say which range "
            "legesher-i18n should declare"
        )
    return {f">=0.{version.minor}.0", f"<0.{version.minor + 1}.0"}


def test_legesher_i18n_requires_legesher_packs_once_and_always():
    found = _packs_requirements()
    assert len(found) == 1, (
        f"libs/i18n/pyproject.toml should require {PACKS_NAME} once, in "
        f"[project] dependencies; found {[str(r) for r in found]}"
    )
    (requirement,) = found
    required = {str(Requirement(d)) for d in _project(I18N).get("dependencies", [])}
    assert str(requirement) in required, (
        f"{requirement} is an optional requirement; the packs are not optional"
    )
    assert requirement.marker is None, (
        f"{requirement} carries a marker, so some installs get no packs"
    )
    assert not requirement.extras and requirement.url is None, str(requirement)


def test_the_range_is_the_packs_packages_minor_line():
    (requirement,) = _packs_requirements()
    packs_version = Version(_project(PACKS)["version"])
    declared = {str(spec) for spec in requirement.specifier}
    expected = _minor_line(packs_version)
    assert declared == expected, (
        f"libs/i18n/pyproject.toml requires {requirement}, but {PACKS_NAME} in "
        f"the tree is {packs_version}: declare "
        f'"{PACKS_NAME}{",".join(sorted(expected))}" '
        "(move the range with every minor of the packs package)"
    )
    rehearsed = Version(packs_version.base_version)
    assert requirement.specifier.contains(rehearsed), (
        f"{requirement} does not admit {rehearsed}"
    )


def test_the_workspace_resolves_legesher_packs_to_the_tree():
    root = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    uv = root["tool"]["uv"]
    assert "libs/packs" in uv["workspace"]["members"], (
        "libs/packs is not a workspace member, so legesher-i18n's requirement "
        "would resolve from the index and a minor raised in the tree could "
        "not lock"
    )
    source = uv["sources"].get(PACKS_NAME)
    assert source == {"workspace": True, "editable": False}, (
        f"[tool.uv.sources] {PACKS_NAME} is {source}. It must be the workspace "
        "member, installed as a built package: an editable install holds no "
        "pack file, and the loader reads the packs from the installed package"
    )
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    (locked,) = [p for p in lock["package"] if p["name"] == PACKS_NAME]
    assert locked["source"] == {"directory": "libs/packs"}, (
        f"uv.lock takes {PACKS_NAME} from {locked['source']}, not a build of the tree"
    )
    assert locked["version"] == _project(PACKS)["version"], (
        "uv.lock is stale: run `uv lock`"
    )


def test_a_changed_pack_file_rebuilds_the_installed_package():
    """The installed copy is a build, so uv must be told what it was built from.

    The pack files sit outside ``libs/packs``. Without a cache key that names
    them, ``uv sync`` keeps the first build and every test reads words the
    tree no longer has. A file key sees a file that was added or changed and
    not one that was removed, so the commit is a key as well: a pack removed
    by a commit, a merge or a change of branch rebuilds the package.
    """
    document = tomllib.loads(PACKS.read_text(encoding="utf-8"))
    keys = document.get("tool", {}).get("uv", {}).get("cache-keys", [])
    files = {key.get("file") for key in keys if isinstance(key, dict)}
    tree = (PACKS.parent / "../i18n/language-packs").resolve()
    assert tree == (ROOT / "libs" / "i18n" / "language-packs").resolve()
    assert tree.is_dir(), f"the pack tree is not at {tree}"
    for needed in ("../i18n/language-packs/**", "pyproject.toml", "pdm_build.py"):
        assert needed in files, (
            f"libs/packs/pyproject.toml [tool.uv] cache-keys {sorted(map(str, files))} "
            f"lack {needed!r}, so a change there does not rebuild the installed "
            f"{PACKS_NAME}"
        )
    assert {"git": {"commit": True}} in keys, (
        f"libs/packs/pyproject.toml [tool.uv] cache-keys {keys} lack "
        "{ git = { commit = true } }, so a pack file removed by a commit or a "
        f"change of branch stays in the installed {PACKS_NAME}"
    )
