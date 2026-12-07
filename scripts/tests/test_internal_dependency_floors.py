"""Each published package starts against the oldest sibling versions it accepts.

In the workspace, ``[tool.uv.sources]`` resolves every ``legesher-*``
requirement to the sibling checkout, so no other test runs a package against
the versions its metadata lets an installer choose. ``legesher`` 0.29.0
declared ``legesher-core>=0.28.3`` while its CLI imported
``legesher_core.keyword_names``, new in 0.29.0: pip accepted the pair and the
CLI could not start (CORE-3119). 0.28.0 had the same defect one module over.

For each package with ``legesher-*`` requirements, this builds the package's
wheel from the tree and installs it into a new environment with every
``legesher-*`` requirement at the lowest version PyPI has that the
requirement allows. When PyPI has none, the sibling's wheel from the tree is
used. It then imports every module of the package and loads every console
script it declares.

What it proves is import-time: a package whose floor lacks a module, or a
name a module imports, fails here. A call that reaches a function a newer
sibling added, inside a module the floor already has, still passes.

Needs ``uv`` and the network (PyPI), as the CI job that runs it has.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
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

#: ``libs/vs-code``'s ``pyproject.toml`` is a dependency bundle for the editor
#: extension that is never published, so no installer ever sees its floors.
NOT_PUBLISHED = {"legesher-vs-code"}

PROBE = """
import importlib, importlib.metadata, json, pkgutil, sys

failures = []
dist = importlib.metadata.distribution(sys.argv[1])
tops = sorted({
    f.parts[0].removesuffix(".py")
    for f in dist.files
    if f.parts and f.parts[0] != ".." and f.suffix == ".py"
    and not f.parts[0].endswith((".dist-info", ".data"))
})
for top in tops:
    try:
        package = importlib.import_module(top)
    except Exception as error:
        failures.append(f"{top}: {type(error).__name__}: {error}")
        continue
    walk = pkgutil.walk_packages(
        getattr(package, "__path__", []),
        top + ".",
        onerror=lambda name: failures.append(f"{name}: failed while walking"),
    )
    for info in walk:
        if info.name.rsplit(".", 1)[-1] == "__main__":
            continue
        try:
            importlib.import_module(info.name)
        except Exception as error:
            failures.append(f"{info.name}: {type(error).__name__}: {error}")
for entry in dist.entry_points:
    if entry.group == "console_scripts":
        try:
            entry.load()
        except Exception as error:
            failures.append(f"console script {entry.name}: {type(error).__name__}: {error}")
print(json.dumps({"modules": tops, "failures": failures}))
"""


def _projects() -> dict[str, dict]:
    projects = {}
    for pyproject in sorted((ROOT / "libs").glob("*/pyproject.toml")):
        project = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project")
        if project and "name" in project:
            projects[canonicalize_name(project["name"])] = project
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
    url = f"https://pypi.org/pypi/{name}/json"
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - fixed https URL
        releases = json.load(response)["releases"]
    return sorted(
        Version(version)
        for version, files in releases.items()
        if files and not all(file.get("yanked") for file in files)
    )


def _lowest_allowed(requirement: Requirement) -> str | None:
    for version in _published(requirement.name):
        if requirement.specifier.contains(version, prereleases=False):
            return str(version)
    return None


def _build_wheel(name: str, out_dir: Path) -> Path:
    subprocess.run(
        ["uv", "build", "--package", name, "--wheel", "--out-dir", str(out_dir)],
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


def test_every_package_with_sibling_requirements_is_checked():
    assert CASES, "no libs/*/pyproject.toml declares a legesher-* requirement"
    assert "legesher" in CASES and "legesher-core" in CASES


@pytest.mark.parametrize("name", CASES)
def test_the_package_starts_against_its_lowest_allowed_siblings(name, tmp_path):
    wheels = tmp_path / "wheels"
    own = _build_wheel(name, wheels)
    pins = [f"{_with_extras(name, _requested_extras(name))} @ {own.as_uri()}"]
    chosen = []
    for requirement in _internal(PROJECTS[name]):
        dependency = _with_extras(requirement.name, requirement.extras)
        lowest = _lowest_allowed(requirement)
        if lowest is not None:
            pins.append(f"{dependency}=={lowest}")
            chosen.append(f"{requirement.name}=={lowest} (PyPI)")
            continue
        local = PROJECTS[canonicalize_name(requirement.name)]["version"]
        assert requirement.specifier.contains(local, prereleases=True), (
            f"{name}: nothing on PyPI or in the tree satisfies {requirement}"
        )
        sibling = _build_wheel(requirement.name, wheels / requirement.name)
        pins.append(f"{dependency} @ {sibling.as_uri()}")
        chosen.append(f"{requirement.name}=={local} (tree)")

    venv = tmp_path / "venv"
    subprocess.run(
        ["uv", "venv", "--python", sys.executable, str(venv)],
        check=True,
        capture_output=True,
    )
    python = _venv_python(venv)
    install = subprocess.run(
        ["uv", "pip", "install", "--python", str(python), *pins],
        capture_output=True,
        text=True,
    )
    assert install.returncode == 0, (
        f"{name} with {chosen} does not install:\n{install.stderr[-2000:]}"
    )

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    probe = subprocess.run(
        [str(python), "-I", "-c", PROBE, name],
        cwd=elsewhere,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert probe.returncode == 0, probe.stderr[-2000:]
    report = json.loads(probe.stdout.strip().splitlines()[-1])
    assert report["modules"], f"{name}: no module found in the installed wheel"
    assert not report["failures"], (
        f"{name} against {', '.join(chosen)}:\n  " + "\n  ".join(report["failures"])
    )
