"""Each published package works against the oldest sibling versions it accepts.

In the workspace, ``[tool.uv.sources]`` resolves every ``legesher-*``
requirement to the sibling checkout, so no other test runs a package against
the versions its metadata lets an installer choose. ``legesher`` 0.29.0
declared ``legesher-core>=0.28.3`` while its CLI imported names that core first
released in 0.29.0: pip accepted the pair and the CLI could not start
(CORE-3119). 0.28.0 had the same defect one module over.

For each published package with ``legesher-*`` requirements, the package's
wheel is built from the tree and installed into a new environment with every
``legesher-*`` requirement at the lowest version PyPI has that it allows (the
sibling's wheel from the tree when PyPI has none). Then, in that environment:

* every module of the package is imported, and every console script loaded;
* every ``import`` of a sibling anywhere in the package's files, including
  the ones inside functions, under ``__main__`` and in folders without an
  ``__init__.py``, is resolved: the module must import, and each name taken
  from it (``from m import name``, or ``alias.name`` on an imported module)
  must exist. Imports under ``if TYPE_CHECKING:`` or inside a ``try`` that
  handles ``ImportError`` are not required.

When that fails, the outcome depends on where the missing code is:

* in a sibling version already on PyPI: the floor is too low, and the test
  fails until it is raised;
* only in the tree (a sibling API added in this release cycle): no floor can
  name the version that will carry it, so the package must have an
  ``AWAITING_RELEASE`` entry naming the ticket whose release carries it, and
  the floor is raised once that release is out (CORE-3121 is the release-side
  fix);
* nowhere: the package is broken against its own siblings, and the test fails.

What it does not check: attributes used on objects (a method added to a class
the floor already has), and behaviour beyond import.

Needs ``uv`` and PyPI. Offline, outside CI, it skips; in CI it fails.
"""

from __future__ import annotations

import hashlib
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

#: Packages whose code needs sibling code that no release carries yet, each
#: with the ticket whose release carries it. When that release is on PyPI,
#: raise the floor to its version and remove the entry: the test fails on an
#: entry that is no longer needed.
AWAITING_RELEASE: dict[str, str] = {}

PROBE = r"""
import ast, importlib, importlib.metadata, json, pkgutil, sys

failures = []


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

# 1. Import every module, load every console script.
for top in tops:
    try:
        package = importlib.import_module(top)
    except Exception as error:
        failures.append(f"import {top}: {type(error).__name__}: {error}")
        continue
    walk = pkgutil.walk_packages(
        getattr(package, "__path__", []),
        top + ".",
        onerror=lambda name: failures.append(f"import {name}: failed while walking"),
    )
    for info in walk:
        if info.name.rsplit(".", 1)[-1] == "__main__":
            continue
        try:
            importlib.import_module(info.name)
        except Exception as error:
            failures.append(f"import {info.name}: {type(error).__name__}: {error}")
for entry in dist.entry_points:
    if entry.group == "console_scripts":
        try:
            entry.load()
        except Exception as error:
            failures.append(f"console script {entry.name}: {type(error).__name__}: {error}")


# 2. Resolve every sibling import in the package's files, wherever it sits.
GUARDS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def guarded(handler):
    if handler.type is None:
        return True
    names = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any(getattr(n, "id", getattr(n, "attr", None)) in GUARDS for n in names)


def type_checking(test):
    return getattr(test, "id", None) == "TYPE_CHECKING" or getattr(test, "attr", None) == "TYPE_CHECKING"


class Uses(ast.NodeVisitor):
    def __init__(self, where):
        self.where, self.aliases, self.found = where, {}, []

    def visit_If(self, node):
        if type_checking(node.test):
            for child in node.orelse:
                self.visit(child)
            return
        self.generic_visit(node)

    def visit_Try(self, node):
        if any(guarded(h) for h in node.handlers):
            for child in node.handlers + node.orelse + node.finalbody:
                self.visit(child)
            return
        self.generic_visit(node)

    visit_TryStar = visit_Try

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name.split(".")[0] in sibling_tops:
                self.found.append((node.lineno, alias.name, None))
                local = alias.asname or alias.name.split(".")[0]
                self.aliases[local] = alias.name if alias.asname else local

    def visit_ImportFrom(self, node):
        if node.level == 0 and node.module and node.module.split(".")[0] in sibling_tops:
            for alias in node.names:
                if alias.name != "*":
                    self.found.append((node.lineno, node.module, alias.name))

    def visit_Attribute(self, node):
        chain, cur = [], node
        while isinstance(cur, ast.Attribute):
            chain.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name) and cur.id in self.aliases:
            self.found.append((node.lineno, self.aliases[cur.id], ".".join(reversed(chain))))
            return
        self.generic_visit(node)


def resolve(module, name):
    obj = importlib.import_module(module)
    dotted = module
    for part in (name or "").split(".") if name else []:
        if not isinstance(obj, type(sys)):
            return  # an attribute of an object, not a module: not checked
        if hasattr(obj, part):
            obj = getattr(obj, part)
        else:
            obj = importlib.import_module(f"{dotted}.{part}")
        dotted = f"{dotted}.{part}"


seen = set()
for record in dist.files or ():
    if record.suffix != ".py" or not record.parts or record.parts[0] == "..":
        continue
    source = record.locate()
    uses = Uses(str(record))
    uses.visit(ast.parse(source.read_text(encoding="utf-8"), filename=str(record)))
    for line, module, name in uses.found:
        if (module, name) in seen:
            continue
        seen.add((module, name))
        try:
            resolve(module, name)
        except Exception as error:
            what = f"{module}.{name}" if name else module
            failures.append(f"{record}:{line} needs {what}: {type(error).__name__}: {error}")

print(json.dumps({"modules": tops, "failures": failures}))
"""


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


def _published(name: str) -> list[Version]:
    """Every non-yanked version with files on PyPI, oldest first; [] if none."""
    url = f"https://pypi.org/pypi/{name}/json"
    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - fixed https URL
            releases = json.load(response)["releases"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return []
        raise
    except urllib.error.URLError as error:
        if IN_CI:
            raise
        pytest.skip(f"PyPI is unreachable ({error.reason}); this check needs it")
    return sorted(
        Version(version)
        for version, files in releases.items()
        if files and not all(file.get("yanked") for file in files)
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
        subprocess.run(
            [
                "uv",
                "build",
                str(PROJECTS[name]["dir"]),
                "--wheel",
                "--out-dir",
                str(out_dir),
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
    (wheel,) = out_dir.glob(f"{name.replace('-', '_')}-*.whl")
    return wheel


def _venv_python(venv: Path) -> Path:
    if sys.platform == "win32":  # pragma: no cover - CI runs this on Linux
        return venv / "Scripts" / "python.exe"
    return venv / "bin" / "python"


def _with_extras(name: str, extras: set[str]) -> str:
    return f"{name}[{','.join(sorted(extras))}]" if extras else name


class _Env:
    """One environment: the package's wheel plus its siblings at chosen versions."""

    def __init__(self, name: str, own_wheel: Path, base: Path, label: str):
        self.name, self.own_wheel, self.base, self.label = name, own_wheel, base, label
        self.pins: list[str] = []
        self.chosen: list[str] = []

    def sibling(self, requirement: Requirement, version: str | None) -> None:
        """``version`` from PyPI, or the tree's wheel when ``version`` is None."""
        spec = _with_extras(requirement.name, requirement.extras)
        if version is not None:
            self.pins.append(f"{spec}=={version}")
            self.chosen.append(f"{requirement.name}=={version}")
            return
        sibling = canonicalize_name(requirement.name)
        wheel = _build_wheel(sibling, self.base / "wheels" / sibling)
        self.pins.append(f"{spec} @ {wheel.as_uri()}")
        self.chosen.append(f"{requirement.name}=={PROJECTS[sibling]['version']} (tree)")

    def failures(self) -> list[str]:
        venv = self.base / f"venv-{self.label}"
        subprocess.run(
            ["uv", "venv", "--python", sys.executable, str(venv)],
            check=True,
            capture_output=True,
        )
        python = _venv_python(venv)
        own = f"{_with_extras(self.name, _requested_extras(self.name))} @ {self.own_wheel.as_uri()}"
        install = subprocess.run(
            ["uv", "pip", "install", "--python", str(python), own, *self.pins],
            capture_output=True,
            text=True,
        )
        if install.returncode:
            return [f"does not install: {install.stderr.strip()[-1500:]}"]
        elsewhere = self.base / f"cwd-{self.label}"
        elsewhere.mkdir()
        siblings = [canonicalize_name(r.name) for r in _internal(PROJECTS[self.name])]
        probe = subprocess.run(
            [str(python), "-I", "-c", PROBE, self.name, *siblings],
            cwd=elsewhere,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if probe.returncode:
            return [f"the probe stopped: {probe.stderr.strip()[-1500:]}"]
        report = json.loads(probe.stdout.strip().splitlines()[-1])
        if not report["modules"]:
            return ["no module found in the installed wheel"]
        return report["failures"]

    def describe(self) -> str:
        return ", ".join(self.chosen)


def _environment(name: str, own: Path, base: Path, label: str, pick) -> _Env:
    env = _Env(name, own, base, label)
    for requirement in _internal(PROJECTS[name]):
        env.sibling(requirement, pick(requirement))
    return env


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


def test_every_package_with_sibling_requirements_is_checked():
    assert CASES, "no libs/*/pyproject.toml declares a legesher-* requirement"
    assert "legesher" in CASES and "legesher-core" in CASES


def test_every_awaiting_release_entry_names_a_checked_package():
    assert set(AWAITING_RELEASE) <= set(CASES), set(AWAITING_RELEASE) - set(CASES)


@pytest.mark.parametrize("name", CASES)
def test_the_package_works_against_its_lowest_allowed_siblings(name, tmp_path):
    own = _build_wheel(name, tmp_path / "wheels" / name)

    at_floors = _environment(name, own, tmp_path, "floors", _lowest)
    floor_failures = at_floors.failures()
    if not floor_failures:
        assert name not in AWAITING_RELEASE, (
            f"{name} works against its floors ({at_floors.describe()}): "
            f"remove its AWAITING_RELEASE entry ({AWAITING_RELEASE.get(name)})"
        )
        return

    listed = "\n  ".join(floor_failures)
    newest = _environment(name, own, tmp_path, "newest", _newest)
    if not newest.failures():
        pytest.fail(
            f"{name}'s floors are too low. Against {at_floors.describe()}:\n  {listed}\n"
            f"It works against {newest.describe()}, which PyPI already has: raise the floors."
        )

    tree = _environment(name, own, tmp_path, "tree", lambda requirement: None)
    tree_failures = tree.failures()
    if tree_failures:
        pytest.fail(
            f"{name} fails even against its siblings in the tree ({tree.describe()}):\n  "
            + "\n  ".join(tree_failures)
        )

    if name in AWAITING_RELEASE:
        pytest.xfail(
            f"{name} needs sibling code no release carries yet; "
            f"{AWAITING_RELEASE[name]} releases it, then raise the floors"
        )
    pytest.fail(
        f"{name} needs sibling code that only the tree has. Against {at_floors.describe()}:\n  "
        f"{listed}\nNo floor can name the release that will carry it yet: add {name} to "
        "AWAITING_RELEASE with the ticket whose release carries it, and raise the floor "
        "to that release's version once it is on PyPI (CORE-3121)."
    )
