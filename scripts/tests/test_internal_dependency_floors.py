"""Each published package works against the oldest sibling versions it accepts.

In the workspace, ``[tool.uv.sources]`` resolves every ``legesher-*``
requirement to the sibling checkout, so no other test runs a package against
the versions its metadata lets an installer choose. ``legesher`` 0.29.0
declared ``legesher-core>=0.28.3`` while its CLI imported names that core first
released in 0.29.0: pip accepted the pair and the CLI could not start
(CORE-3119). 0.28.0 had the same defect one module over.

For each published package with ``legesher-*`` requirements, the package's
wheel is built from the tree and installed with every ``legesher-*``
requirement at the lowest version PyPI has that it allows (the sibling's wheel
from the tree when PyPI has none). A sibling's wheel from the tree comes with
the tree's wheel for each ``legesher-*`` requirement of its own that PyPI
cannot satisfy yet. In that environment:

* every module of the package is imported, and every console script loaded;
* every sibling ``import`` statement in the package's files is resolved,
  wherever it sits (inside functions, ``__main__``, folders without an
  ``__init__.py``): ``import m`` needs ``m``, ``from m import name`` needs
  ``name`` in ``m``. Only imports under ``if TYPE_CHECKING:`` and in a ``try``
  that handles ``ImportError`` or ``ModuleNotFoundError`` are exempt.

Each failure is then looked up against the newest sibling versions on PyPI
and against the tree's siblings:

* it works with a newer sibling already on PyPI: the floor is too low, and
  the test fails until it is raised;
* it works only with the tree's sibling (an API added in this release cycle):
  no floor written in a pull request can name the version that will carry it.

  * Between two foundation packages (``legesher``, ``legesher-core``,
    ``legesher-i18n``) that is expected and needs nothing: they share one
    version, and the foundation release writes each floor on a foundation
    sibling to the version it cuts
    (``scripts/write_foundation_sibling_floors.py``, CORE-3121).
    ``test_foundation_sibling_floors.py`` proves that release.
  * Anywhere else (a package with its own version line, on either side) it
    needs an ``AWAITING_RELEASE`` entry naming the ticket whose release
    carries it, and the floor is raised by hand once that release is out;
* it fails with the tree's siblings too: the package is broken, and the test
  fails.

What it does not check: a name used as an attribute (``module.name``,
``Class.method``) unless the module runs it on import, and behaviour beyond
import.

Needs ``uv`` and PyPI. Offline, outside CI, it skips; in CI it fails.
"""

from __future__ import annotations

import functools
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None

ROOT = Path(__file__).resolve().parents[2]
IN_CI = bool(os.environ.get("CI"))

#: ``libs/vs-code``'s ``pyproject.toml`` is a dependency bundle for the editor
#: extension that is never published, so no installer ever sees its floors.
NOT_PUBLISHED = {"legesher-vs-code"}


def _floors_script():
    path = ROOT / "scripts" / "write_foundation_sibling_floors.py"
    spec = importlib.util.spec_from_file_location(
        "write_foundation_sibling_floors", path
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


#: The packages the foundation release versions together, read from the
#: release config by the script that writes their floors on each other.
FOUNDATION = frozenset(
    canonicalize_name(
        tomllib.loads(path.read_text(encoding="utf-8"))["project"]["name"]
    )
    for path in _floors_script().foundation_pyprojects(ROOT)
)

#: Failures that only the tree's siblings avoid, because the sibling code they
#: need is in no release yet. Not needed, and refused, for what a foundation
#: package needs from a foundation sibling: the foundation release writes that
#: floor to the version it cuts. Package, then each failure's key exactly as the
#: test prints it (``legesher_core.round_trip:compiles`` for an import;
#: ``import legesher.cli`` or ``console script legesher`` for a module or
#: script that cannot load, which a failing top-level import usually also
#: causes), then the ticket whose release carries the code. Once that release
#: is on PyPI, raise the floor and remove the entries: the test fails on an
#: entry no longer needed.
AWAITING_RELEASE: dict[str, dict[str, str]] = {}

PROBE = r'''
import ast, importlib, importlib.metadata, json, pkgutil, sys


def tops_of(dist):
    return sorted({
        f.parts[0].removesuffix(".py")
        for f in dist.files or ()
        if f.parts and f.parts[0] != ".." and f.suffix == ".py"
        and not f.parts[0].endswith((".dist-info", ".data"))
    })


dist = importlib.metadata.distribution(sys.argv[1])
sibling_tops = {top for name in sys.argv[2:] for top in tops_of(importlib.metadata.distribution(name))}
tops = tops_of(dist)
walk, refs = {}, {}


def error_text(error):
    return f"{type(error).__name__}: {error}"


# 1. Import every module, load every console script.
for top in tops:
    try:
        package = importlib.import_module(top)
    except Exception as error:
        walk[f"import {top}"] = error_text(error)
        continue
    for info in pkgutil.walk_packages(
        getattr(package, "__path__", []),
        top + ".",
        onerror=lambda name: walk.setdefault(f"import {name}", "failed while walking"),
    ):
        if info.name.rsplit(".", 1)[-1] == "__main__":
            continue
        try:
            importlib.import_module(info.name)
        except Exception as error:
            walk[f"import {info.name}"] = error_text(error)
for entry in dist.entry_points:
    if entry.group == "console_scripts":
        try:
            entry.load()
        except Exception as error:
            walk[f"console script {entry.name}"] = error_text(error)


# 2. Resolve every sibling import statement in the package's files.
GUARDS = {"ImportError", "ModuleNotFoundError"}


def guards_imports(handler):
    if handler.type is None:
        return False
    names = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(getattr(n, "id", getattr(n, "attr", None)) in GUARDS for n in names)


def is_type_checking(test):
    return "TYPE_CHECKING" in (getattr(test, "id", None), getattr(test, "attr", None))


class Imports(ast.NodeVisitor):
    def __init__(self):
        self.found = []

    def visit_If(self, node):
        if is_type_checking(node.test):
            for child in node.orelse:
                self.visit(child)
            return
        self.generic_visit(node)

    def visit_Try(self, node):
        if any(guards_imports(h) for h in node.handlers):
            for child in node.handlers + node.orelse + node.finalbody:
                self.visit(child)
            return
        self.generic_visit(node)

    visit_TryStar = visit_Try

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name.split(".")[0] in sibling_tops:
                self.found.append((node.lineno, alias.name, None))

    def visit_ImportFrom(self, node):
        if node.level == 0 and node.module and node.module.split(".")[0] in sibling_tops:
            for alias in node.names:
                if alias.name != "*":
                    self.found.append((node.lineno, node.module, alias.name))


def resolve(module, name):
    """None when the import works, else why it does not."""
    try:
        target = importlib.import_module(module)
    except Exception as error:
        return error_text(error)
    if name is None or hasattr(target, name):
        return None
    try:
        importlib.import_module(f"{module}.{name}")
    except ModuleNotFoundError as error:
        if error.name == f"{module}.{name}":
            return f"{module} has no name {name!r}"
        return error_text(error)
    except Exception as error:
        return error_text(error)
    return None


for record in dist.files or ():
    if record.suffix != ".py" or not record.parts or record.parts[0] == "..":
        continue
    visitor = Imports()
    visitor.visit(ast.parse(record.locate().read_text(encoding="utf-8"), filename=str(record)))
    for line, module, name in visitor.found:
        key = f"{module}:{name}" if name else module
        if key in refs:
            continue
        reason = resolve(module, name)
        if reason is not None:
            refs[key] = f"{record}:{line}: {reason}"

print(json.dumps({"modules": tops, "walk": walk, "refs": refs}))
'''


def _projects() -> dict[str, dict]:
    projects = {}
    for pyproject in sorted((ROOT / "libs").glob("*/pyproject.toml")):
        project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project")
        if project and "name" in project:
            projects[canonicalize_name(project["name"])] = {
                **project,
                "dir": pyproject.parent,
            }
    return projects


PROJECTS = _projects()


def _internal(project: dict) -> list[Requirement]:
    return [
        requirement
        for requirement in map(Requirement, project.get("dependencies", []))
        if canonicalize_name(requirement.name) in PROJECTS
    ]


CASES = sorted(
    name
    for name, project in PROJECTS.items()
    if name not in NOT_PUBLISHED and _internal(project)
)


def _requested_extras(name: str) -> set[str]:
    """The extras some sibling asks this package for (``legesher-core[treesitter]``)."""
    return {
        extra
        for project in PROJECTS.values()
        for requirement in _internal(project)
        if canonicalize_name(requirement.name) == name
        for extra in requirement.extras
    }


@functools.cache
def _published(name: str) -> tuple[Version, ...]:
    """Every non-yanked version with files on PyPI, oldest first; empty if none."""
    url = f"https://pypi.org/pypi/{name}/json"
    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - fixed https URL
            releases = json.load(response)["releases"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return ()
        raise
    except urllib.error.URLError as error:
        if IN_CI:
            raise
        pytest.skip(f"PyPI is unreachable ({error.reason}); this check needs it")
    return tuple(
        sorted(
            Version(version)
            for version, files in releases.items()
            if files and not all(file.get("yanked") for file in files)
        )
    )


def _allowed(requirement: Requirement) -> list[str]:
    return [
        str(version)
        for version in _published(requirement.name)
        if requirement.specifier.contains(version, prereleases=False)
    ]


@contextmanager
def _build_lock(name: str):
    """Builds of one package share ``libs/<pkg>/.pdm-build``; one at a time."""
    if fcntl is None:  # pragma: no cover - Windows runs nothing in parallel here
        yield
        return
    key = hashlib.sha256(str(ROOT).encode()).hexdigest()[:12]
    path = Path(tempfile.gettempdir()) / f"legesher-floors-{key}-{name}.lock"
    with path.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _build_wheel(name: str, out_dir: Path) -> Path:
    with _build_lock(name):
        build = subprocess.run(
            [
                "uv",
                "build",
                str(PROJECTS[name]["dir"]),
                "--wheel",
                "--out-dir",
                str(out_dir),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
    assert build.returncode == 0, f"building {name} failed:\n{build.stderr[-2000:]}"
    (wheel,) = out_dir.glob(f"{name.replace('-', '_')}-*.whl")
    return wheel


def _venv_python(venv: Path) -> Path:
    if sys.platform == "win32":  # pragma: no cover - CI runs this on Linux
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def _with_extras(name: str, extras: set[str]) -> str:
    return f"{name}[{','.join(sorted(extras))}]" if extras else name


def _lowest(requirement: Requirement) -> str | None:
    allowed = _allowed(requirement)
    if allowed:
        return allowed[0]
    local = PROJECTS[canonicalize_name(requirement.name)]["version"]
    if not requirement.specifier.contains(local, prereleases=True):
        pytest.fail(f"nothing on PyPI or in the tree satisfies {requirement}")
    return None


def _newest(requirement: Requirement) -> str | None:
    allowed = _allowed(requirement)
    return allowed[-1] if allowed else None


def _tree(requirement: Requirement) -> None:
    return None


def _at_release(requirement: Requirement) -> str | None:
    """What the next foundation release publishes for a foundation package:
    its foundation siblings at the version that release cuts, which only the
    tree can build today, and every other sibling at its floor."""
    if canonicalize_name(requirement.name) in FOUNDATION:
        return None
    return _lowest(requirement)


class _Run:
    """The package's wheel with its siblings at chosen versions: what fails there."""

    def __init__(self, name: str, own: Path, base: Path, label: str, pick):
        self.chosen: list[str] = []
        pins: list[str] = []
        from_tree: list[str] = []
        for requirement in _internal(PROJECTS[name]):
            spec = _with_extras(requirement.name, requirement.extras)
            version = pick(requirement)
            if version is None:
                sibling = canonicalize_name(requirement.name)
                wheel = _build_wheel(sibling, base / "wheels" / sibling)
                pins.append(f"{spec} @ {wheel.as_uri()}")
                from_tree.append(sibling)
                self.chosen.append(
                    f"{requirement.name}=={PROJECTS[sibling]['version']} (tree)"
                )
            else:
                pins.append(f"{spec}=={version}")
                self.chosen.append(f"{requirement.name}=={version}")
        self._pin_what_only_the_tree_has(name, from_tree, base, pins)

        venv = base / f"venv-{label}"
        subprocess.run(
            ["uv", "venv", "--python", sys.executable, str(venv)],
            check=True,
            capture_output=True,
        )
        python = _venv_python(venv)
        own_pin = f"{_with_extras(name, _requested_extras(name))} @ {own.as_uri()}"
        install = subprocess.run(
            ["uv", "pip", "install", "--python", str(python), own_pin, *pins],
            capture_output=True,
            text=True,
        )
        assert install.returncode == 0, (
            f"{name} with {self.describe()} does not install:\n{install.stderr[-2000:]}"
        )
        elsewhere = base / f"cwd-{label}"
        elsewhere.mkdir()
        siblings = [canonicalize_name(r.name) for r in _internal(PROJECTS[name])]
        probe = subprocess.run(
            [str(python), "-I", "-c", PROBE, name, *siblings],
            cwd=elsewhere,
            capture_output=True,
            text=True,
            timeout=600,
        )
        assert probe.returncode == 0, f"the probe stopped:\n{probe.stderr[-2000:]}"
        report = json.loads(probe.stdout.strip().splitlines()[-1])
        assert report["modules"], f"{name}: no module found in the installed wheel"
        self.walk: dict[str, str] = report["walk"]
        self.refs: dict[str, str] = report["refs"]

    def _pin_what_only_the_tree_has(
        self, name: str, from_tree: list[str], base: Path, pins: list[str]
    ) -> None:
        """A sibling built from the tree may require a ``legesher-*`` version that
        no release carries yet: the pull request that starts a new
        ``legesher-packs`` minor line moves ``legesher-i18n``'s range to it
        before that release is on PyPI (CORE-3104). Each such requirement of a
        tree-built sibling, and of what that brings in, gets the tree's wheel.
        A requirement the package under test declares itself keeps the run's
        choice."""
        pinned = {name} | {canonicalize_name(r.name) for r in _internal(PROJECTS[name])}
        queue = list(from_tree)
        while queue:
            sibling = queue.pop(0)
            for requirement in _internal(PROJECTS[sibling]):
                needed = canonicalize_name(requirement.name)
                if needed in pinned or _allowed(requirement):
                    continue
                pinned.add(needed)
                wheel = _build_wheel(needed, base / "wheels" / needed)
                spec = _with_extras(requirement.name, requirement.extras)
                pins.append(f"{spec} @ {wheel.as_uri()}")
                self.chosen.append(
                    f"{requirement.name}=={PROJECTS[needed]['version']} "
                    f"(tree, for {sibling})"
                )
                queue.append(needed)

    def describe(self) -> str:
        return ", ".join(self.chosen)


def _lines(failures: dict[str, str], keys) -> str:
    return "\n  ".join(f"{key}  ({failures[key]})" for key in sorted(keys))


def test_every_package_with_sibling_requirements_is_checked():
    assert CASES, "no libs/*/pyproject.toml declares a legesher-* requirement"
    assert "legesher" in CASES and "legesher-core" in CASES


def test_every_awaiting_release_entry_names_a_checked_package():
    assert set(AWAITING_RELEASE) <= set(CASES), set(AWAITING_RELEASE) - set(CASES)


def test_the_foundation_is_among_the_checked_packages():
    with_siblings = {
        name
        for name in FOUNDATION
        if any(
            canonicalize_name(r.name) in FOUNDATION for r in _internal(PROJECTS[name])
        )
    }
    assert with_siblings, "no foundation package requires a foundation sibling"
    assert with_siblings <= set(CASES), with_siblings - set(CASES)


@pytest.mark.parametrize("name", CASES)
def test_the_package_works_against_its_lowest_allowed_siblings(name, tmp_path):
    for requirement in _internal(PROJECTS[name]):
        _allowed(requirement)  # reach PyPI before building: offline skips here
    own = _build_wheel(name, tmp_path / "wheels" / name)
    awaited = AWAITING_RELEASE.get(name, {})

    floors = _Run(name, own, tmp_path, "floors", _lowest)
    if not floors.walk and not floors.refs:
        assert not awaited, (
            f"{name} works against its floors ({floors.describe()}): remove its "
            f"AWAITING_RELEASE entries {sorted(awaited)}"
        )
        return

    tree = _Run(name, own, tmp_path, "tree", _tree)
    broken_refs = floors.refs.keys() & tree.refs.keys()
    broken_walk = floors.walk.keys() & tree.walk.keys()
    if broken_refs or broken_walk:
        pytest.fail(
            f"{name} fails even against its siblings in the tree ({tree.describe()}):\n  "
            + _lines({**floors.refs, **floors.walk}, broken_refs | broken_walk)
        )

    newest = _Run(name, own, tmp_path, "newest", _newest)
    too_low = (floors.refs.keys() - newest.refs.keys()) | (
        floors.walk.keys() - newest.walk.keys()
    )
    if too_low:
        pytest.fail(
            f"{name}'s floors are too low. Against {floors.describe()} these fail:\n  "
            + _lines({**floors.refs, **floors.walk}, too_low)
            + f"\nAgainst {newest.describe()}, which PyPI already has, they work: raise the floors."
        )

    # What is left fails against every published sibling and works with the
    # tree's: it needs sibling code that no release carries yet.
    same_cycle = set(floors.refs) | set(floors.walk)
    if name in FOUNDATION:
        # The foundation release sets this package's floors on its foundation
        # siblings to the version it cuts, so what those siblings cure needs
        # no entry. What still fails with every other sibling at its floor
        # needs code from a package with its own version line.
        siblings = {canonicalize_name(r.name) for r in _internal(PROJECTS[name])}
        release = (
            tree
            if siblings <= FOUNDATION
            else _Run(name, own, tmp_path, "release", _at_release)
        )
        same_cycle &= release.refs.keys() | release.walk.keys()
        if not same_cycle:
            assert not awaited, (
                f"{name}: what fails against its floors ({floors.describe()}) works with "
                f"its foundation siblings from the tree, and the foundation release writes "
                f"those floors: remove its AWAITING_RELEASE entries {sorted(awaited)}"
            )
            return

    # Every key left is listed on its own, imports and modules alike, so one
    # entry never stands in for another.
    unlisted = same_cycle - awaited.keys()
    if unlisted:
        pytest.fail(
            f"{name} needs sibling code that only the tree has. Against {floors.describe()}:\n  "
            + _lines({**floors.refs, **floors.walk}, unlisted)
            + f"\nNo floor can name the release that will carry it yet: add each key to "
            f"AWAITING_RELEASE[{name!r}] with the ticket whose release carries it, and raise "
            "the floor to that release's version once it is on PyPI."
        )
    stale = awaited.keys() - same_cycle
    assert not stale, (
        f"{name}: AWAITING_RELEASE entries no longer needed: {sorted(stale)}"
    )
    pytest.xfail(
        f"{name} needs sibling code no release carries yet: "
        + ", ".join(f"{key} ({ticket})" for key, ticket in sorted(awaited.items()))
    )
