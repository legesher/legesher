"""Guard for the "Build packages" step of ``publish-pypi.yml`` (CORE-2313).

The workflow runs only on a manual dispatch, and it had never been dispatched.
Its ``foundation`` and ``vs-code`` branches built a member's path and then
copied from ``libs/<dir>/dist/``, which uv 0.11 never creates for those
members. A path build lands wherever uv's project discovery puts it: the
workspace root's ``dist/`` for ``libs/core``, but the pack's own ``dist/`` for
a pack under ``libs/i18n``. Both branches would have failed on their first
real run, and ``legesher-mcp`` had no target at all.

The step now names every distribution with ``--package`` and its output with
``--out-dir``. This module runs the step's script, as written in the workflow,
once for every target the dispatch form offers. A stub ``uv`` stands in for the
real one. For the forms it models it writes where uv 0.11 writes (``--out-dir`` when
given, otherwise the workspace root's ``dist/``, plus the ``.gitignore`` uv
adds there) and refuses what uv refuses (an unknown distribution, a repeated
``--package``). It refuses a path build outright, because where that lands
depends on project discovery the stub does not model. Each target must leave
exactly its own wheel and sdist in ``dist/``. Nothing is built and nothing is
uploaded.

It also checks that the publish set is closed: every workspace package a
published package requires is itself published by one of the set's targets
(CORE-2351), and that every package in the set has a target that builds it
alone, which a first publish to an index needs (CORE-2541). No target builds
or names a language pack: every pack ships in one package, ``legesher-packs``,
from ``release-packs.yml`` (CORE-2414).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "publish-pypi.yml"
LANGUAGES = REPO / "libs" / "i18n" / "legesher_i18n" / "languages.json"

# CORE-626's publish set, by dispatch option. `foundation` carries i18n, core
# and the CLI; `runtime` carries the tracebacks package the CLI requires.
PUBLISH_SET = frozenset({"foundation", "runtime", "mcp", "language-server"})

# Packages the publish set requires that another workflow publishes, with the
# step that builds each there. legesher-i18n requires legesher-packs
# (CORE-3104), which release-packs.yml builds and uploads (CORE-3102).
PUBLISHED_ELSEWHERE = {
    "legesher-packs": (
        REPO / ".github" / "workflows" / "release-packs.yml",
        "Build legesher-packs",
        "uv build libs/packs",
    ),
}

# GitHub runs a `run:` block on Linux as `bash --noprofile --norc -eo pipefail`.
BASH = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"]

# -I -S: the stub needs only the standard library, and skipping site setup
# takes each of the ~140 starts per run from about 90 ms to about 55 ms.
STUB_UV = '''#!{python} -IS
"""Stand-in for `uv build`. Builds nothing; writes where uv 0.11 writes."""
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
if args[:1] != ["build"]:
    sys.exit(f"stub uv: only `uv build` is modelled, got {{args}}")
packages, out_dir, source = [], None, None
rest = args[1:]
while rest:
    arg = rest.pop(0)
    if arg == "--package":
        packages.append(rest.pop(0))
    elif arg == "--out-dir":
        out_dir = rest.pop(0)
    elif arg.startswith("-"):
        sys.exit(f"stub uv: option {{arg}} is not modelled")
    else:
        source = arg
if len(packages) > 1:
    print(
        "error: the argument '--package <PACKAGE>' cannot be used multiple times",
        file=sys.stderr,
    )
    sys.exit(2)
if not packages:
    sys.exit(
        f"stub uv: a path build ({{source or '.'}}) lands wherever uv's project "
        "discovery puts it (the root dist/ for libs/core, its own dist/ for a "
        "pack under libs/i18n), which this stub does not model; name the "
        "distribution with --package"
    )
name = packages[0]
if name not in json.loads(os.environ["STUB_UV_MEMBERS"]):
    print(f"error: Package `{{name}}` not found in workspace", file=sys.stderr)
    sys.exit(2)
if name == os.environ.get("STUB_UV_FAIL"):
    print(f"stub uv: the build of {{name}} failed (injected)", file=sys.stderr)
    sys.exit(1)
target = Path(out_dir) if out_dir else Path("dist")
target.mkdir(parents=True, exist_ok=True)
(target / ".gitignore").write_text("*")
stem = name.replace("-", "_")
for filename in (f"{{stem}}-0.0.0-py3-none-any.whl", f"{{stem}}-0.0.0.tar.gz"):
    (target / filename).write_text("")
'''


def _workflow() -> dict[Any, Any]:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return document


def _dispatch_options(document: dict[Any, Any]) -> list[str]:
    # YAML 1.1 reads the bare key `on` as the boolean True.
    triggers = document["on"] if "on" in document else document[True]
    return list(triggers["workflow_dispatch"]["inputs"]["package"]["options"])


def _step_script(document: dict[Any, Any], name: str) -> str:
    steps = document["jobs"]["publish"]["steps"]
    matches = [step["run"] for step in steps if step.get("name") == name]
    assert len(matches) == 1, f"publish-pypi.yml has no single {name!r} step"
    return str(matches[0])


def _member_pyprojects() -> dict[str, Path]:
    """Every distribution the root workspace globs reach, with its pyproject."""
    root = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    block = re.search(r"\[tool\.uv\.workspace\]\s*members\s*=\s*\[(.*?)\]", root, re.S)
    assert block, "root pyproject.toml has no [tool.uv.workspace] members list"
    members: dict[str, Path] = {}
    for pattern in re.findall(r'"([^"]+)"', block.group(1)):
        for directory in sorted(REPO.glob(pattern)):
            pyproject = directory / "pyproject.toml"
            if not pyproject.is_file():
                continue
            name = re.search(
                r'^name\s*=\s*"([^"]+)"', pyproject.read_text(encoding="utf-8"), re.M
            )
            assert name, f"{pyproject} has no project name"
            members[name.group(1)] = pyproject
    return members


def _workspace_members() -> list[str]:
    """Every distribution name the root workspace globs reach."""
    return list(_member_pyprojects())


def _normalized(name: str) -> str:
    """A distribution name in its PEP 503 normalized form."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _internal_requirements(pyproject: Path, members: set[str]) -> set[str]:
    """The workspace packages a pyproject requires, its extras included."""
    project = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]
    requirements = list(project.get("dependencies", []))
    for extra in project.get("optional-dependencies", {}).values():
        requirements.extend(extra)
    names = set()
    for requirement in requirements:
        name = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
        assert name, f"{pyproject}: cannot read the requirement {requirement!r}"
        names.add(_normalized(name.group(1)))
    return names & members


def _expected(option: str) -> set[str]:
    if option == "foundation":
        return {"legesher-core", "legesher-i18n", "legesher"}
    if option == "cli":
        return {"legesher"}
    return {f"legesher-{option}"}


def _built(workspace: Path) -> list[str]:
    # What `twine check dist/*` and the upload see: the shell glob skips the
    # .gitignore uv writes.
    return sorted(
        p.name for p in (workspace / "dist").iterdir() if not p.name.startswith(".")
    )


DOCUMENT = _workflow()
OPTIONS = _dispatch_options(DOCUMENT)
MEMBERS = json.dumps(_workspace_members())

#: The language packs' own directories are workspace members, because their
#: pyproject carries each language's release number, but none is published on
#: its own: every pack ships in legesher-packs (CORE-2414). Read from the
#: workspace, as normalized names, so a pack added later is covered.
PACK_MEMBERS = frozenset(
    _normalized(name)
    for name, pyproject in _member_pyprojects().items()
    if pyproject.is_relative_to(REPO / "libs" / "i18n" / "language-packs")
)

needs_bash = pytest.mark.skipif(
    shutil.which("bash") is None, reason="the workflow steps are bash scripts"
)


@pytest.fixture(scope="module")
def stub_bin(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A directory holding the stub ``uv``, written once for the module.

    Once, because macOS checks every newly written executable on its first
    run, at about 0.3 s each.
    """
    stub_dir = tmp_path_factory.mktemp("bin")
    stub = stub_dir / "uv"
    stub.write_text(STUB_UV.format(python=sys.executable), encoding="utf-8")
    stub.chmod(0o755)
    return stub_dir


def _run_build(
    option: str, stub_bin: Path, workspace: Path, fail: str = ""
) -> subprocess.CompletedProcess[str]:
    workspace.mkdir()
    env = {
        **os.environ,
        "PATH": f"{stub_bin}{os.pathsep}{os.environ.get('PATH', '')}",
        "PACKAGE": option,
        "STUB_UV_MEMBERS": MEMBERS,
        "STUB_UV_FAIL": fail,
    }
    return subprocess.run(
        [*BASH, _step_script(DOCUMENT, "Build packages")],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_every_publish_set_package_has_a_target() -> None:
    missing = sorted(PUBLISH_SET - set(OPTIONS))
    assert not missing, f"publish-pypi.yml offers no dispatch option for {missing}"


def test_the_publish_set_carries_every_package_it_requires() -> None:
    """Installing a published package never needs a sibling nobody publishes.

    ``legesher`` came to require legesher-runtime (CORE-1679) after the publish
    set was fixed, and no target published it (CORE-2351). PyPI checks
    requirements only at install, after every version number is spent.
    """
    # Normalized on both sides: a member named legesher_runtime is still the
    # legesher-runtime the CLI requires.
    pyprojects = {
        _normalized(name): path for name, path in _member_pyprojects().items()
    }
    published = set().union(*(_expected(option) for option in PUBLISH_SET))
    unpublished: dict[str, list[str]] = {}
    for name in sorted(published):
        required = _internal_requirements(pyprojects[name], set(pyprojects))
        for requirement in sorted(required - published - set(PUBLISHED_ELSEWHERE)):
            unpublished.setdefault(requirement, []).append(name)
    assert not unpublished, (
        f"required by the publish set but published by none of its targets: {unpublished}"
    )


@pytest.mark.parametrize("name", sorted(PUBLISHED_ELSEWHERE))
def test_a_package_published_elsewhere_is_built_there(name: str) -> None:
    """The exemption above holds only while that workflow builds the package
    and uploads to PyPI."""
    workflow, step_name, command = PUBLISHED_ELSEWHERE[name]
    document = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    steps = [
        step for job in document["jobs"].values() for step in job.get("steps", [])
    ]
    runs = [str(step.get("run", "")) for step in steps if step.get("name") == step_name]
    assert len(runs) == 1, f"{workflow.name} has no single {step_name!r} step"
    assert command in runs[0], (
        f"{workflow.name}'s {step_name!r} step no longer runs {command!r}, so "
        f"nothing may publish {name}, which the publish set requires"
    )
    uploads = [
        step
        for step in steps
        if str(step.get("uses", "")).startswith("pypa/gh-action-pypi-publish@")
        and "== 'pypi'" in str(step.get("if", ""))
    ]
    assert uploads, (
        f"{workflow.name} has no step that uploads to PyPI, so nothing may "
        f"publish {name}, which the publish set requires"
    )
    assert name in _workspace_members(), (
        f"{name} is not a workspace member, so the closure check cannot see "
        "who requires it"
    )


def test_every_published_package_has_a_target_of_its_own() -> None:
    """A first publish to an index uploads one package per run.

    A pending publisher creates exactly one project when its token is minted,
    and PyPI accepts only one pending publisher per repository, workflow and
    environment, so `foundation`'s first run would create one of its three
    projects and have the other two uploads refused (CORE-2541).
    """
    published = set().union(*(_expected(option) for option in PUBLISH_SET))
    single = [_expected(option) for option in OPTIONS]
    alone = set().union(*(names for names in single if len(names) == 1))
    missing = sorted(published - alone)
    assert not missing, (
        f"no publish-pypi.yml target builds these alone, so a first publish "
        f"cannot create their projects: {missing}"
    )


def test_every_registry_language_is_a_pack_member() -> None:
    """The guards below read the pack members; a language missing from them
    would pass those guards unseen, and an empty set would pass them all."""
    registry = json.loads(LANGUAGES.read_text(encoding="utf-8"))["languages"]
    expected = {_normalized(f"legesher-i18n-python-{code}") for code in registry}
    missing = sorted(expected - PACK_MEMBERS)
    extra = sorted(PACK_MEMBERS - expected)
    assert not missing and not extra, (
        f"registry languages with no pack member: {missing}; pack members with "
        f"no registry language: {extra}"
    )


@needs_bash
@pytest.mark.parametrize("option", OPTIONS)
def test_target_builds_into_dist(option: str, stub_bin: Path, tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    proc = _run_build(option, stub_bin, workspace)

    assert proc.returncode == 0, (
        f"'Build packages' failed for target {option!r}:\n{proc.stdout}{proc.stderr}"
    )
    built = _built(workspace)
    stems = {name.split("-0.0.0", 1)[0] for name in built}
    expected = {name.replace("-", "_") for name in _expected(option)}
    assert stems == expected, f"target {option!r} left {built} in dist/"
    assert len(built) == 2 * len(expected), f"target {option!r} left {built} in dist/"
    packs = sorted(stems & {name.replace("-", "_") for name in PACK_MEMBERS})
    assert not packs, (
        f"target {option!r} builds the language packs {packs} on their own; "
        "they ship in legesher-packs, from release-packs.yml (CORE-2414)"
    )


#: Every package each target builds, so a failure in any one package of a
#: target that builds several is covered.
BUILDS = [(option, name) for option in OPTIONS for name in sorted(_expected(option))]


@needs_bash
@pytest.mark.parametrize(("option", "package"), BUILDS)
def test_a_failed_build_fails_the_step(
    option: str, package: str, stub_bin: Path, tmp_path: Path
) -> None:
    """A build that fails stops the step, so nothing is uploaded after it.

    Every target relies on the shell's ``-e``: an ``|| true``, or a loop that
    swallows a status, would leave the step green and upload a partial set.
    """
    proc = _run_build(option, stub_bin, tmp_path / "workspace", fail=package)

    assert proc.returncode != 0, (
        f"target {option!r} stayed green when the build of {package} failed:\n"
        f"{proc.stdout}{proc.stderr}"
    )


@needs_bash
@pytest.mark.parametrize(
    "step", ["Verify installation (TestPyPI)", "Verify installation (PyPI)"]
)
@pytest.mark.parametrize("option", OPTIONS)
def test_install_hint_names_the_built_distributions(option: str, step: str) -> None:
    """The install line a run prints names what that run uploaded."""
    proc = subprocess.run(
        [*BASH, _step_script(DOCUMENT, step)],
        cwd=REPO,
        env={**os.environ, "PACKAGE": option},
        capture_output=True,
        text=True,
        check=True,
    )
    named = {
        line.split()[-1]
        for line in proc.stdout.splitlines()
        if line.strip().startswith("pip install")
    }
    assert named == _expected(option), (
        f"{step!r} for target {option!r} names {sorted(named)}"
    )
    assert not {_normalized(name) for name in named} & PACK_MEMBERS, (
        f"{step!r} for target {option!r} tells people to install a language pack "
        f"on its own: {sorted(named)}"
    )
