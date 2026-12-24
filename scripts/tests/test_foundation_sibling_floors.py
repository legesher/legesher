"""A foundation release publishes each package's floor on its siblings (CORE-3121).

``legesher``, ``legesher-core`` and ``legesher-i18n`` share one version. A
package that starts using a sibling's new API cannot name, in the pull request
that adds the use, the release that will carry it. ``legesher`` 0.29.0 went
out accepting ``legesher-core`` 0.28.3 that way and could not start
(CORE-3119). The release now writes the floors:
``scripts/write_foundation_sibling_floors.py`` runs as semantic-release's
build command, between the version bump and the release commit.

Three things are checked here.

* **The tree.** Every floor one foundation package places on another names the
  foundation's version. The release wrote it, and a hand edit fails.
* **The script**, on small trees built for each case: it rewrites the ``>=``
  clause of a foundation sibling requirement and no other byte, leaves a
  package with its own version line alone, and refuses, changing nothing,
  whatever it cannot rewrite safely.
* **The release.** The working tree is copied into a scratch repository,
  ``legesher`` is made to import a module that ``legesher-core`` gains in the
  same cycle, and the "Run Semantic Release" step of
  ``release-foundation.yml`` is run as the workflow writes it. The release
  commit must carry the floors at the version it cuts, and the wheels and
  sdists that the workflow's "Build packages" step then builds must declare
  them. Nothing is pushed, and no index is written to.

The release half needs ``git``, python-semantic-release and Python 3.11 or
later (the workflow step reads ``pyproject.toml`` with ``tomllib``); below
that it skips. Its build half also needs ``uv`` and PyPI, for the build
backend: offline, outside CI, that half skips; in CI it fails.
"""

from __future__ import annotations

import email
import importlib.util
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from email.message import Message
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "write_foundation_sibling_floors.py"
WORKFLOW = REPO / ".github" / "workflows" / "release-foundation.yml"
IN_CI = bool(os.environ.get("CI"))

# GitHub runs a `run:` block on Linux as `bash --noprofile --norc -eo pipefail`.
BASH = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"]


def _load() -> Any:
    spec = importlib.util.spec_from_file_location(
        "write_foundation_sibling_floors", SCRIPT
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


floors = _load()


def _project(pyproject: Path) -> dict[str, Any]:
    return tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]


def _sibling_requirements(root: Path) -> list[tuple[str, Requirement]]:
    """(package, requirement) for every requirement between foundation packages,
    read with ``packaging`` and without the script's own parsing."""
    projects = [_project(path) for path in floors.foundation_pyprojects(root)]
    names = {canonicalize_name(project["name"]) for project in projects}
    found = []
    for project in projects:
        listed = list(project.get("dependencies", []))
        for extra in project.get("optional-dependencies", {}).values():
            listed.extend(extra)
        for requirement in map(Requirement, listed):
            if canonicalize_name(requirement.name) in names:
                found.append((canonicalize_name(project["name"]), requirement))
    return found


# --------------------------------------------------------------------------
# The tree
# --------------------------------------------------------------------------

TREE_VERSION = _project(floors.foundation_pyprojects(REPO)[0])["version"]
TREE_SIBLINGS = _sibling_requirements(REPO)


def test_the_foundation_is_the_packages_the_release_config_versions() -> None:
    root = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    versioned = {
        entry.partition(":")[0]
        for entry in root["tool"]["semantic_release"]["version_toml"]
    }
    found = {
        path.relative_to(REPO).as_posix() for path in floors.foundation_pyprojects(REPO)
    }
    assert found == versioned - {"pyproject.toml"}
    assert len(found) >= 2


def test_the_discovery_found_the_sibling_floors() -> None:
    """The CLI builds on core and i18n, and core on i18n: at least those three."""
    pairs = {(package, canonicalize_name(r.name)) for package, r in TREE_SIBLINGS}
    assert {
        ("legesher", "legesher-core"),
        ("legesher", "legesher-i18n"),
        ("legesher-core", "legesher-i18n"),
    } <= pairs, pairs
    assert len(floors.plan(REPO)[2]) == len(TREE_SIBLINGS)


@pytest.mark.parametrize(
    ("package", "requirement"),
    TREE_SIBLINGS,
    ids=[f"{package}:{requirement.name}" for package, requirement in TREE_SIBLINGS],
)
def test_a_foundation_sibling_floor_names_the_foundation_version(
    package: str, requirement: Requirement
) -> None:
    lower = [clause for clause in requirement.specifier if clause.operator == ">="]
    # As versions: a prerelease is "0.33.0-rc.1" in the file and "0.33.0rc1" here.
    assert [Version(clause.version) for clause in lower] == [Version(TREE_VERSION)], (
        f"{package} requires {requirement}, but the foundation is at {TREE_VERSION}. The "
        "foundation release writes this floor with its version; do not edit it by hand. "
        "Restore it with: uv run python scripts/write_foundation_sibling_floors.py"
    )


def test_the_check_mode_agrees_with_the_tree() -> None:
    assert floors.stale_floors(REPO) == []
    assert floors.main(["--check"]) == 0


def test_the_release_config_runs_the_script() -> None:
    root = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    command = root["tool"]["semantic_release"].get("build_command", "")
    assert command.split() == ["python", SCRIPT.relative_to(REPO).as_posix()], (
        f"[tool.semantic_release] build_command is {command!r}: the foundation release "
        "would cut a version without writing the sibling floors"
    )


# --------------------------------------------------------------------------
# The script
# --------------------------------------------------------------------------

ROOT_TOML = """\
[project]
name = "workspace"
version = "{version}"
dependencies = ["legesher-core[treesitter]", "legesher-i18n", "legesher"]

[tool.semantic_release]
version_toml = [
    "pyproject.toml:project.version",
    "libs/core/pyproject.toml:project.version",
    "libs/i18n/pyproject.toml:project.version",
    "libs/legesher/pyproject.toml:project.version",
]
"""

I18N_TOML = """\
[project]
name = "legesher-i18n"
version = "{version}"
dependencies = [
    "pyyaml>=6.0",
    # legesher-packs has its own version line.
    "legesher-packs>=0.1.0,<0.2.0",
]
"""

CORE_TOML = """\
[project]
name = "legesher-core"
version = "{version}"
dependencies = [
    "click>=8.0.0",
    # The floor below is written by the release.
    "legesher-i18n>=0.28.0,<1.0.0",
]
"""

CLI_TOML = """\
[project]
name = "legesher"
version = "{version}"
dependencies = [
    "click>=8.0.0",
    "legesher-core[treesitter]>=0.30.0,<1.0.0",
    "legesher-i18n >= 0.30.0, < 1.0.0 ; python_version >= '3.10'",
    "legesher-runtime>=0.1.0,<1.0.0",
]

[project.optional-dependencies]
full = ['legesher_core[treesitter]<1.0.0,>=0.30.0']
"""


def _tree(tmp_path: Path, version: str = "0.33.0", **overrides: str | bytes) -> Path:
    root = tmp_path / "tree"
    files: dict[str, str | bytes] = {
        "pyproject.toml": ROOT_TOML,
        "libs/i18n/pyproject.toml": I18N_TOML,
        "libs/core/pyproject.toml": CORE_TOML,
        "libs/legesher/pyproject.toml": CLI_TOML,
    }
    keys = {
        "root": "pyproject.toml",
        "i18n": "libs/i18n/pyproject.toml",
        "core": "libs/core/pyproject.toml",
        "cli": "libs/legesher/pyproject.toml",
    }
    for key, text in overrides.items():
        files[keys[key]] = text
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # Bytes are written as given: a file that is not UTF-8 has no text.
        if isinstance(text, str):
            text = text.replace("{version}", version).encode("utf-8")
        path.write_bytes(text)
    return root


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("pyproject.toml"))
    }


def _run(
    root: Path, *arguments: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    environment = {k: v for k, v in os.environ.items() if k != "NEW_VERSION"}
    environment.update(env or {})
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *arguments],
        capture_output=True,
        text=True,
        env=environment,
    )


def test_it_writes_every_sibling_floor_and_no_other_byte(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    before = _snapshot(root)
    result = _run(root)
    assert result.returncode == 0, result.stderr

    def text(name: str) -> str:
        return before[name].decode("utf-8").replace("{version}", "0.33.0")

    assert _snapshot(root) == {
        "pyproject.toml": before["pyproject.toml"],
        "libs/i18n/pyproject.toml": before["libs/i18n/pyproject.toml"],
        "libs/core/pyproject.toml": text("libs/core/pyproject.toml")
        .replace('"legesher-i18n>=0.28.0,<1.0.0"', '"legesher-i18n>=0.33.0,<1.0.0"')
        .encode("utf-8"),
        "libs/legesher/pyproject.toml": text("libs/legesher/pyproject.toml")
        .replace(
            "legesher-core[treesitter]>=0.30.0,<1.0.0",
            "legesher-core[treesitter]>=0.33.0,<1.0.0",
        )
        .replace(
            "legesher-i18n >= 0.30.0, < 1.0.0 ; python_version >= '3.10'",
            "legesher-i18n >=0.33.0, < 1.0.0 ; python_version >= '3.10'",
        )
        .replace(
            "legesher_core[treesitter]<1.0.0,>=0.30.0",
            "legesher_core[treesitter]<1.0.0,>=0.33.0",
        )
        .encode("utf-8"),
    }
    for package, requirement in _sibling_requirements(root):
        assert requirement.specifier.contains(
            "0.33.0"
        ) and not requirement.specifier.contains("0.32.9"), (package, str(requirement))


def test_it_leaves_packages_with_their_own_version_line_alone(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    assert _run(root).returncode == 0
    i18n = _project(root / "libs/i18n/pyproject.toml")["dependencies"]
    cli = _project(root / "libs/legesher/pyproject.toml")["dependencies"]
    assert "legesher-packs>=0.1.0,<0.2.0" in i18n
    assert "legesher-runtime>=0.1.0,<1.0.0" in cli
    # The root workspace package lists its members bare; it is never published.
    assert _project(root / "pyproject.toml")["dependencies"] == [
        "legesher-core[treesitter]",
        "legesher-i18n",
        "legesher",
    ]


def test_a_second_run_changes_nothing(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    assert _run(root).returncode == 0
    once = _snapshot(root)
    again = _run(root)
    assert again.returncode == 0 and "(unchanged)" in again.stdout
    assert _snapshot(root) == once


# Comments are prose, and prose here is not Latin. A rewrite that decoded with
# the locale's codec, normalised, or re-ended lines would show in these bytes.
SCRIPTS = {
    "devanagari": "क्षत्रिय श्रृंखला",
    "sinhala-zwj": "ශ්‍රී ලංකා",
    "pointed-hebrew": "בְּרֵאשִׁית",
    "vocalised-arabic": "مُحَمَّد",
    "thai": "ภาษาไทย น้ำ",
    "cjk": "漢字かな交じり文",
    "decomposed": "cafe\u0301",
}


@pytest.mark.parametrize("script", sorted(SCRIPTS), ids=str)
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_every_other_byte_survives(tmp_path: Path, script: str, newline: str) -> None:
    sample = SCRIPTS[script]
    cli = CLI_TOML.replace(
        '    "click>=8.0.0",\n',
        f'    "click>=8.0.0",  # {sample}\n    # {sample}: "{sample}>=0.30.0"\n',
    ).replace("\n", newline)
    root = _tree(tmp_path, cli=cli)
    path = root / "libs/legesher/pyproject.toml"
    before = path.read_bytes()
    assert sample.encode("utf-8") in before and newline.encode() in before
    assert _run(root).returncode == 0
    # The three requirements, and nothing else: the comment that looks like a
    # floor keeps its 0.30.0.
    expected = before
    for old, new in (
        (
            b'"legesher-core[treesitter]>=0.30.0,<1.0.0"',
            b'"legesher-core[treesitter]>=0.33.0,<1.0.0"',
        ),
        (
            b"\"legesher-i18n >= 0.30.0, < 1.0.0 ; python_version >= '3.10'\"",
            b"\"legesher-i18n >=0.33.0, < 1.0.0 ; python_version >= '3.10'\"",
        ),
        (
            b"'legesher_core[treesitter]<1.0.0,>=0.30.0'",
            b"'legesher_core[treesitter]<1.0.0,>=0.33.0'",
        ),
    ):
        assert expected.count(old) == 1
        expected = expected.replace(old, new)
    assert path.read_bytes() == expected
    assert f'"{sample}>=0.30.0"'.encode() in expected


def test_check_names_each_stale_floor_and_writes_nothing(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    before = _snapshot(root)
    result = _run(root, "--check")
    assert result.returncode == 1
    assert _snapshot(root) == before
    for line in (
        "libs/core/pyproject.toml: 'legesher-i18n>=0.28.0,<1.0.0' should be "
        "'legesher-i18n>=0.33.0,<1.0.0'",
        "libs/legesher/pyproject.toml: 'legesher-core[treesitter]>=0.30.0,<1.0.0' should be "
        "'legesher-core[treesitter]>=0.33.0,<1.0.0'",
    ):
        assert line in result.stdout, result.stdout
    assert _run(root).returncode == 0
    assert _run(root, "--check").returncode == 0


def test_new_version_must_match_the_files(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    before = _snapshot(root)
    wrong = _run(root, env={"NEW_VERSION": "0.34.0"})
    assert (
        wrong.returncode == 1
        and "NEW_VERSION is 0.34.0 but the files hold 0.33.0" in wrong.stderr
    )
    assert _snapshot(root) == before
    unreadable = _run(root, env={"NEW_VERSION": "next"})
    assert unreadable.returncode == 1
    assert unreadable.stderr.startswith("error: NEW_VERSION is next but the files hold")
    assert _snapshot(root) == before
    assert _run(root, env={"NEW_VERSION": "0.33.0"}).returncode == 0


def test_a_prerelease_is_one_version_in_either_spelling(tmp_path: Path) -> None:
    """semantic-release writes ``0.33.0-rc.1``; read back, that is ``0.33.0rc1``."""
    root = _tree(tmp_path, version="0.33.0-rc.1")
    result = _run(root, env={"NEW_VERSION": "0.33.0-rc.1"})
    assert result.returncode == 0, result.stderr
    for package, requirement in _sibling_requirements(root):
        assert [c.version for c in requirement.specifier if c.operator == ">="] == [
            "0.33.0rc1"
        ], (package, str(requirement))
    assert _run(root, "--check", env={"NEW_VERSION": "0.33.0-rc.1"}).returncode == 0


def test_a_requirement_held_in_two_lists_is_written_in_both(tmp_path: Path) -> None:
    """The same string in ``dependencies`` and in an extra is two requirements,
    and the file holds it twice: both are written, and the next run agrees."""
    requirement = "legesher-core[treesitter]>=0.30.0,<1.0.0"
    cli = CLI_TOML + f'everything = [\n    "{requirement}",\n]\n'
    root = _tree(tmp_path, cli=cli)
    path = root / "libs/legesher/pyproject.toml"
    assert path.read_text(encoding="utf-8").count(f'"{requirement}"') == 2
    result = _run(root)
    assert result.returncode == 0, result.stderr
    written = requirement.replace("0.30.0", "0.33.0")
    assert path.read_text(encoding="utf-8").count(f'"{written}"') == 2
    assert requirement not in path.read_text(encoding="utf-8")
    project = _project(path)
    assert written in project["dependencies"]
    assert project["optional-dependencies"]["everything"] == [written]
    assert _run(root, "--check").returncode == 0
    assert _run(root).returncode == 0


def test_check_refuses_a_current_floor_the_next_release_could_not_write(
    tmp_path: Path,
) -> None:
    """Every floor names the version, so nothing is stale. A comment that
    quotes one of them would stop the next release, so it stops the check."""
    root = _tree(tmp_path)
    assert _run(root).returncode == 0
    assert _run(root, "--check").returncode == 0
    path = root / "libs/core/pyproject.toml"
    current = '"legesher-i18n>=0.33.0,<1.0.0"'
    text = path.read_text(encoding="utf-8")
    assert text.count(current) == 1
    path.write_text(
        text.replace(
            "# The floor below is written by the release.",
            f"# The release wrote {current} here.",
        ),
        encoding="utf-8",
    )
    before = _snapshot(root)
    for arguments in (("--check",), ()):
        result = _run(root, *arguments)
        assert result.returncode == 1, result.stdout
        assert (
            "'legesher-i18n>=0.33.0,<1.0.0' is required in 1 place(s), and the file "
            "holds that string 2 time(s)" in result.stderr
        ), result.stderr
        assert _snapshot(root) == before


def test_check_refuses_a_current_floor_whose_text_is_another_string(
    tmp_path: Path,
) -> None:
    """The requirement is spelled with an escape, and another key holds its
    plain text once. The count agrees by accident, and nothing is stale, but
    the next release would write the other key: the check refuses it now."""
    root = _tree(tmp_path)
    assert _run(root).returncode == 0
    path = root / "libs/core/pyproject.toml"
    current = '"legesher-i18n>=0.33.0,<1.0.0"'
    text = path.read_text(encoding="utf-8")
    assert text.count(current) == 1
    path.write_text(
        text.replace(current, current.replace(">=", "\\u003E="))
        + f"\n[tool.example]\nnote = {current}\n",
        encoding="utf-8",
    )
    assert "legesher-i18n>=0.33.0,<1.0.0" in _project(path)["dependencies"]
    before = _snapshot(root)
    for arguments in (("--check",), ()):
        result = _run(root, *arguments)
        assert result.returncode == 1, result.stdout
        assert (
            "error: libs/core/pyproject.toml: a string that holds a sibling "
            "requirement is not the requirement itself" in result.stderr
        ), result.stderr
        assert _snapshot(root) == before


REFUSALS = {
    "versions-differ": (
        {"core": CORE_TOML.replace("{version}", "0.32.0")},
        "the foundation packages do not share one version",
    ),
    "pinned": (
        {
            "cli": CLI_TOML.replace(
                "legesher-core[treesitter]>=0.30.0,<1.0.0",
                "legesher-core[treesitter]==0.30.0",
            )
        },
        "needs exactly one '>=' clause to hold the floor, and has 0",
    ),
    "bare": (
        {"core": CORE_TOML.replace("legesher-i18n>=0.28.0,<1.0.0", "legesher-i18n")},
        "'legesher-i18n' needs exactly one '>=' clause to hold the floor, and has 0",
    ),
    "two-floors": (
        {
            "core": CORE_TOML.replace(
                "legesher-i18n>=0.28.0,<1.0.0", "legesher-i18n>=0.28.0,>=0.29.0"
            )
        },
        "needs exactly one '>=' clause to hold the floor, and has 2",
    ),
    "upper-bound-refuses-the-release": (
        {
            "core": CORE_TOML.replace(
                "legesher-i18n>=0.28.0,<1.0.0", "legesher-i18n>=0.28.0,<0.33.0"
            )
        },
        "'legesher-i18n>=0.33.0,<0.33.0' would refuse the version being released",
    ),
    "the-same-string-twice": (
        {
            "core": CORE_TOML.replace(
                "# The floor below is written by the release.",
                '# It was "legesher-i18n>=0.28.0,<1.0.0" before.',
            )
        },
        "'legesher-i18n>=0.28.0,<1.0.0' is required in 1 place(s), and the file holds "
        "that string 2 time(s)",
    ),
    # A local version cannot follow ">=", so there is no floor to write.
    "a-local-version": (
        {
            key: text.replace("{version}", "0.33.0+build.1")
            for key, text in (
                ("root", ROOT_TOML),
                ("i18n", I18N_TOML),
                ("core", CORE_TOML),
                ("cli", CLI_TOML),
            )
        },
        "is not a requirement",
    ),
    "a-byte-order-mark": (
        {"core": "\ufeff" + CORE_TOML},
        "libs/core/pyproject.toml: not valid TOML",
    ),
    "not-utf-8": (
        {
            "core": CORE_TOML.replace("{version}", "0.33.0").encode("utf-8")
            + "# café\n".encode("latin-1")
        },
        "libs/core/pyproject.toml: not UTF-8",
    ),
    "not-toml": (
        {"core": CORE_TOML + "dependencies = [\n"},
        "libs/core/pyproject.toml: not valid TOML",
    ),
    "no-version-toml": (
        {"root": '[project]\nname = "workspace"\nversion = "{version}"\n'},
        "[tool.semantic_release] has no version_toml",
    ),
    "a-listed-file-is-missing": (
        {"root": ROOT_TOML.replace("libs/i18n/", "libs/gone/")},
        "no such file",
    ),
    # The requirement is spelled with an escape, so its text is nowhere in the
    # file as written.
    "the-requirement-is-escaped": (
        {
            "core": CORE_TOML.replace(
                '"legesher-i18n>=0.28.0,<1.0.0"', '"legesher-i18n\\u003E=0.28.0,<1.0.0"'
            )
        },
        "'legesher-i18n>=0.28.0,<1.0.0' is required in 1 place(s), and the file holds "
        "that string 0 time(s)",
    ),
    # The same, with the text held once by another key: replacing that string
    # would change something that is not the requirement.
    "the-one-string-is-not-the-requirement": (
        {
            "core": CORE_TOML.replace(
                '"legesher-i18n>=0.28.0,<1.0.0"', '"legesher-i18n\\u003E=0.28.0,<1.0.0"'
            )
            + '\n[tool.example]\nnote = "legesher-i18n>=0.28.0,<1.0.0"\n'
        },
        "a string that holds a sibling requirement is not the requirement itself",
    ),
}


@pytest.mark.parametrize("case", sorted(REFUSALS), ids=str)
def test_it_refuses_and_changes_nothing(tmp_path: Path, case: str) -> None:
    overrides, message = REFUSALS[case]
    root = _tree(tmp_path, **overrides)
    before = _snapshot(root)
    result = _run(root)
    assert result.returncode == 1, result.stdout
    assert message in result.stderr, result.stderr
    # One line that says why, never a traceback: the release log shows it.
    assert result.stderr.startswith("error: ") and result.stderr.count("\n") == 1, (
        result.stderr
    )
    assert _snapshot(root) == before
    checked = _run(root, "--check")
    assert checked.returncode == 1 and message in checked.stderr
    assert checked.stderr == result.stderr


# --------------------------------------------------------------------------
# The release
# --------------------------------------------------------------------------

PROBE_MODULE = "same_cycle_probe"
PROBE_IMPORT = f"from legesher_core.{PROBE_MODULE} import SAME_CYCLE  # noqa: F401"

# `uv run semantic-release` in the workflow runs it from the synced workspace
# environment. Here it runs from this interpreter, which has it installed, so
# the scratch repository needs no environment of its own. Anything else the
# step asked of uv would fail the run.
UV_SHIM = """#!/bin/sh
if [ "$1" = run ] && [ "$2" = semantic-release ]; then
    shift 2
    exec "{python}" -m semantic_release "$@"
fi
echo "the step ran an unexpected uv command: $*" >&2
exit 97
"""


def _git(repo: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        env=_env(),
    ).stdout.strip()


def _env(**extra: str) -> dict[str, str]:
    """This process's environment without anything that points at GitHub, a
    token, or the user's git configuration."""
    dropped = ("GH_", "GITHUB_", "GIT_", "NEW_VERSION", "PSR_", "CI")
    environment = {k: v for k, v in os.environ.items() if not k.startswith(dropped)}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", **extra)
    return environment


def _step(name: str) -> str:
    """The ``run`` script of a step of the release job, as the workflow writes it."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    (job,) = document["jobs"].values()
    (step,) = [step for step in job["steps"] if step.get("name") == name]
    return step["run"]


def _copy_working_tree(destination: Path) -> None:
    """Every file git tracks or would track, as it is on disk now."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO,
        capture_output=True,
        check=True,
    ).stdout
    for name in filter(None, listed.decode("utf-8").split("\0")):
        source = REPO / name
        if not source.is_file() and not source.is_symlink():
            continue  # deleted in the working tree, or a submodule
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)


@pytest.fixture(scope="module")
def cycle(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """A scratch repository: the working tree tagged as its own release, then
    one commit in which ``legesher`` imports a module core has just gained."""
    if sys.version_info < (3, 11):
        pytest.skip(
            "the release step reads pyproject.toml with tomllib, which needs Python 3.11"
        )
    repo = tmp_path_factory.mktemp("cycle") / "repo"
    repo.mkdir()
    _copy_working_tree(repo)
    baseline = _project(repo / "libs/legesher/pyproject.toml")["version"]
    _git(repo, "init", "--quiet", "--initial-branch", "main")
    for key, value in {
        "user.name": "release probe",
        "user.email": "release-probe@example.invalid",
        "commit.gpgsign": "false",
        "tag.gpgsign": "false",
        "core.hooksPath": os.devnull,
        "core.autocrlf": "false",
        # No background repack while the repository is being copied.
        "gc.auto": "0",
        "maintenance.auto": "false",
    }.items():
        _git(repo, "config", key, value)
    # semantic-release reads the remote's address to build links. Nothing is
    # ever sent to it: the step passes --no-push, and the name does not resolve.
    _git(
        repo, "remote", "add", "origin", "https://example.invalid/legesher/legesher.git"
    )
    _git(repo, "add", "--all")
    _git(repo, "commit", "--quiet", "-m", "chore: the tree as it is")
    _git(repo, "tag", "-a", f"v{baseline}", "-m", f"v{baseline}")

    core = repo / "libs/core/legesher_core" / f"{PROBE_MODULE}.py"
    core.write_text('SAME_CYCLE = "only the next release of legesher-core has this"\n')
    cli = repo / "libs/legesher/legesher/__init__.py"
    cli.write_text(
        cli.read_text(encoding="utf-8") + f"\n{PROBE_IMPORT}\n", encoding="utf-8"
    )
    _git(repo, "add", "--all")
    _git(
        repo,
        "commit",
        "--quiet",
        "-m",
        "feat(core): a module the CLI imports in the same cycle",
    )
    return {"repo": repo, "baseline": baseline}


def _release(
    repo: Path, work: Path
) -> tuple[subprocess.CompletedProcess, dict[str, str]]:
    """Run the workflow's semantic-release step in ``repo``."""
    shim = work / "shim"
    shim.mkdir()
    (shim / "uv").write_text(UV_SHIM.format(python=sys.executable))
    (shim / "uv").chmod(0o755)
    output = work / "github-output"
    output.touch()
    path = os.pathsep.join(
        [str(shim), str(Path(sys.executable).parent), os.environ["PATH"]]
    )
    result = subprocess.run(
        [*BASH, _step("Run Semantic Release")],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_env(PATH=path, GITHUB_OUTPUT=str(output)),
        timeout=600,
    )
    outputs = dict(
        line.split("=", 1) for line in output.read_text().splitlines() if "=" in line
    )
    return result, outputs


def _why(result: subprocess.CompletedProcess) -> str:
    """What to show when a step fails: the script's own ``error:`` lines
    first, since semantic-release ends its output with a traceback of its own."""
    output = f"{result.stdout}\n{result.stderr}"
    errors = [line for line in output.splitlines() if line.startswith("error: ")]
    return "\n".join([*errors, "", output[-3000:]])


@pytest.fixture(scope="module")
def released(
    cycle: dict[str, Any], tmp_path_factory: pytest.TempPathFactory
) -> dict[str, Any]:
    work = tmp_path_factory.mktemp("released")
    repo = work / "repo"
    shutil.copytree(cycle["repo"], repo, symlinks=True)
    before = _git(repo, "rev-parse", "HEAD")
    result, outputs = _release(repo, work)
    assert result.returncode == 0, _why(result)
    return {
        **cycle,
        "repo": repo,
        "before": before,
        "outputs": outputs,
        "log": result.stdout,
    }


def test_the_release_step_cuts_the_next_version(released: dict[str, Any]) -> None:
    outputs = released["outputs"]
    assert outputs.get("release_created") == "true", released["log"][-2000:]
    assert Version(outputs["version"]) > Version(released["baseline"])
    assert outputs["tag"] == f"v{outputs['version']}"


def test_the_release_commit_carries_the_floors(released: dict[str, Any]) -> None:
    repo, version = released["repo"], released["outputs"]["version"]
    commit = _git(repo, "rev-parse", f"v{version}^{{commit}}")
    assert _git(repo, "rev-list", "--count", f"{released['before']}..{commit}") == "1"
    assert (
        _git(repo, "log", "-1", "--format=%s", commit) == f"chore(release): {version}"
    )
    assert _git(repo, "status", "--porcelain") == "", (
        "the release left changes uncommitted"
    )

    changed = set(_git(repo, "show", "--name-only", "--format=", commit).splitlines())
    for path in floors.foundation_pyprojects(repo):
        assert path.relative_to(repo).as_posix() in changed
        assert _project(path)["version"] == version

    # The working tree is the release commit: nothing is uncommitted.
    siblings = _sibling_requirements(repo)
    assert len(siblings) == len(TREE_SIBLINGS)
    assert ("legesher", "legesher-core") in {
        (package, canonicalize_name(r.name)) for package, r in siblings
    }
    for package, requirement in siblings:
        assert [c.version for c in requirement.specifier if c.operator == ">="] == [
            version
        ], f"{package} was released requiring {requirement}"
        assert not requirement.specifier.contains(released["baseline"])


def test_the_release_changes_no_other_requirement(released: dict[str, Any]) -> None:
    """A package with its own version line keeps the range it had."""
    repo, version = released["repo"], released["outputs"]["version"]
    names = {
        canonicalize_name(_project(p)["name"])
        for p in floors.foundation_pyprojects(REPO)
    }
    for path in floors.foundation_pyprojects(REPO):
        relative = path.relative_to(REPO).as_posix()
        before = tomllib.loads(_git(repo, "show", f"{released['before']}:{relative}"))[
            "project"
        ]
        after = tomllib.loads(_git(repo, "show", f"v{version}:{relative}"))["project"]

        def others(project: dict[str, Any]) -> list[str]:
            listed = list(project.get("dependencies", []))
            for extra in project.get("optional-dependencies", {}).values():
                listed.extend(extra)
            return [
                r for r in listed if canonicalize_name(Requirement(r).name) not in names
            ]

        assert others(after) == others(before), relative


def test_a_floor_the_script_cannot_write_stops_the_release(
    cycle: dict[str, Any], tmp_path_factory: pytest.TempPathFactory
) -> None:
    """No release commit and no tag: main and the tags stay as they were."""
    work = tmp_path_factory.mktemp("refused")
    repo = work / "repo"
    shutil.copytree(cycle["repo"], repo, symlinks=True)
    pyproject = repo / "libs/legesher/pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    (declared,) = [
        requirement
        for requirement in _project(pyproject)["dependencies"]
        if canonicalize_name(Requirement(requirement).name) == "legesher-core"
    ]
    # Whichever quotes the file uses, and wherever else it holds the same
    # requirement: its text, pinned.
    assert declared in text
    pinned = f"{declared.split('>=')[0]}=={cycle['baseline']}"
    pyproject.write_text(text.replace(declared, pinned), encoding="utf-8")
    assert pinned in _project(pyproject)["dependencies"]
    _git(repo, "commit", "--quiet", "--all", "-m", "fix(legesher): pin core by hand")
    before = _git(repo, "rev-parse", "HEAD")
    tags = _git(repo, "tag", "--list")

    result, outputs = _release(repo, work)
    assert result.returncode != 0, result.stdout[-2000:]
    assert (
        "needs exactly one '>=' clause to hold the floor"
        in _why(result).split("\n\n")[0]
    ), _why(result)
    assert _git(repo, "rev-parse", "HEAD") == before
    assert _git(repo, "tag", "--list") == tags
    assert outputs.get("release_created") != "true"


def _index_reachable() -> bool:
    """Three tries, so one dropped connection does not decide it."""
    for _ in range(3):
        try:
            with urllib.request.urlopen(  # noqa: S310 - fixed https URL
                "https://pypi.org/simple/pdm-backend/", timeout=30
            ):
                return True
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2)
    return False


@pytest.fixture(scope="module")
def built(released: dict[str, Any]) -> dict[str, Any]:
    """The workflow's "Build packages" step, run on the released tree."""
    if shutil.which("uv") is None or not _index_reachable():
        if IN_CI:
            pytest.fail("building the released packages needs uv and PyPI")
        pytest.skip("building the released packages needs uv and PyPI")
    repo = released["repo"]
    result = subprocess.run(
        [*BASH, _step("Build packages")],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_env(PATH=os.environ["PATH"]),
        timeout=1800,
    )
    assert result.returncode == 0, f"{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
    wheels, sdists = {}, {}
    for path in floors.foundation_pyprojects(repo):
        name = canonicalize_name(_project(path)["name"])
        (wheels[name],) = (path.parent / "dist").glob("*.whl")
        (sdists[name],) = (path.parent / "dist").glob("*.tar.gz")
    return {**released, "wheels": wheels, "sdists": sdists}


def _wheel_metadata(wheel: Path) -> Message:
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        return email.message_from_bytes(archive.read(name))


def _sdist_metadata(sdist: Path) -> Message:
    with tarfile.open(sdist) as archive:
        (member,) = [
            m
            for m in archive.getmembers()
            if m.name.count("/") == 1 and m.name.endswith("/PKG-INFO")
        ]
        handle = archive.extractfile(member)
        assert handle is not None
        return email.message_from_bytes(handle.read())


def _requires(metadata: Message, sibling: str) -> list[Requirement]:
    """Every requirement on ``sibling``: one from ``dependencies``, and one
    more for each extra that names it."""
    found = [
        requirement
        for requirement in map(Requirement, metadata.get_all("Requires-Dist") or [])
        if canonicalize_name(requirement.name) == sibling
    ]
    assert found, f"no requirement on {sibling}"
    return found


def test_the_cli_that_uses_a_same_cycle_core_api_is_published_requiring_that_core(
    built: dict[str, Any],
) -> None:
    """The ticket's case: a held-back core from before the cycle is refused."""
    version, baseline = built["outputs"]["version"], built["baseline"]
    with zipfile.ZipFile(built["wheels"]["legesher"]) as archive:
        assert PROBE_IMPORT in archive.read("legesher/__init__.py").decode("utf-8")
    with zipfile.ZipFile(built["wheels"]["legesher-core"]) as archive:
        assert f"legesher_core/{PROBE_MODULE}.py" in archive.namelist()

    metadata = _wheel_metadata(built["wheels"]["legesher"])
    assert metadata["Version"] == version
    published = _requires(metadata, "legesher-core")
    declared = [
        requirement
        for package, requirement in _sibling_requirements(built["repo"])
        if (package, canonicalize_name(requirement.name))
        == ("legesher", "legesher-core")
    ]
    assert len(published) == len(declared)
    assert {frozenset(r.extras) for r in published} == {
        frozenset(r.extras) for r in declared
    }
    for core in published:
        assert f">={version}" in {str(clause) for clause in core.specifier}, str(core)
        assert core.specifier.contains(version)
        assert not core.specifier.contains(baseline), (
            f"legesher {version} accepts legesher-core {baseline}, which has no "
            f"{PROBE_MODULE}"
        )


def test_every_built_package_declares_the_released_floors(
    built: dict[str, Any],
) -> None:
    version, baseline = built["outputs"]["version"], built["baseline"]
    siblings = _sibling_requirements(built["repo"])
    assert siblings
    for package, declared in siblings:
        sibling = canonicalize_name(declared.name)
        for kind, metadata in (
            ("wheel", _wheel_metadata(built["wheels"][package])),
            ("sdist", _sdist_metadata(built["sdists"][package])),
        ):
            assert metadata["Version"] == version, (package, kind)
            published = _requires(metadata, sibling)
            shown = (package, kind, [str(requirement) for requirement in published])
            assert declared.specifier in [r.specifier for r in published], shown
            for requirement in published:
                assert requirement.specifier.contains(version), shown
                assert not requirement.specifier.contains(baseline), shown
