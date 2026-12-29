"""The set-up page for coding agents names only commands and files that exist.

``docs/public/agent-setup.md`` is served at docs.legesher.io/agent-setup.md. A
person's coding agent reads it and runs what it says on that person's computer,
so a renamed option or a moved file breaks their set-up. This module reads the
page and fails, naming the line, when

- a ``legesher`` command on it does not parse with the command line in this
  repository;
- a package it installs, a server it starts or an editor extension it names is
  not one this repository builds;
- the way it connects Claude Code differs from the MCP server's README;
- a file or a heading it links to in this repository is not there;
- an option it names alone is not an option of any ``legesher`` command;
- it asks for an API key, or has the agent run ``sudo``, ``--force``, ``pip`` or
  a command that throws work away;
- one of the rules that protect a person's work, or a stop before a set-up that
  would harm the project, is no longer on it.

The docs site's own tests (``docs/tests/onboarding.spec.ts``) check that the
page is served and that the docs pages it links to exist.
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

import click
import pytest
from legesher.cli.main import cli

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "public" / "agent-setup.md"
TEXT = PAGE.read_text(encoding="utf-8")
REPOSITORY = "https://github.com/legesher/legesher"

#: What stands in for each placeholder the page asks the agent to fill in. A
#: placeholder that is not here fails, so a new one is given a value on purpose.
PLACEHOLDERS = {
    "<first>": "ar",
    "<next>": "fr",
    "<code>": "ar",
    "<file>": "greeting",
    "<new file>": "greeting_en",
    "<temporary file>": "draft.py",
}


def _command_lines(text: str) -> list[str]:
    """Every line of a ``bash`` or ``sh`` block, and every inline code span."""
    blocks = re.findall(r"^[ \t]*```(?:bash|sh)\n(.*?)^[ \t]*```", text, re.M | re.S)
    lines = [
        line.strip() for block in blocks for line in block.splitlines() if line.strip()
    ]
    prose = re.sub(r"^[ \t]*```.*?^[ \t]*```", "", text, flags=re.M | re.S)
    return lines + re.findall(r"`([^`\n]+)`", prose)


def _legesher_commands(text: str) -> list[str]:
    """The ``legesher`` commands with arguments, wherever they start in a line."""
    found = []
    for line in _command_lines(text):
        for part in re.split(
            r"\|\||&&|;|\bthen\b", re.sub(r"\S*>/dev/null|2>&1", "", line)
        ):
            part = part.strip()
            if re.match(r"legesher [a-z-]", part):
                found.append(part)
    return list(dict.fromkeys(found))


def _fill(command: str) -> list[str]:
    for placeholder, value in PLACEHOLDERS.items():
        command = command.replace(placeholder, value)
    assert "<" not in command, f"no value for a placeholder in: {command}"
    return shlex.split(command)


def _parse(args: list[str]) -> click.Command:
    """Parse as the command line would, without running anything.

    A command named alone (``legesher run``, in a sentence about it) only has to
    exist: its arguments are not on the page to check.
    """
    named_alone = len(args) == 1
    command: click.Command = cli
    context = click.Context(cli, info_name="legesher")
    while isinstance(command, click.Group):
        if args == ["--version"]:
            return command
        if not args:
            raise click.UsageError("a group with no command")
        name = args[0]
        found = command.get_command(context, name)
        if found is None:
            raise click.UsageError(f"no such command: {name}")
        command, args = found, args[1:]
        if named_alone:
            return command
        if not isinstance(command, click.Group):
            command.make_context(name, args, parent=context)
        else:
            context = click.Context(command, info_name=name, parent=context)
    return command


COMMANDS = _legesher_commands(TEXT)


def test_the_page_has_commands_to_check():
    names = {shlex.split(command)[1] for command in COMMANDS}
    assert {"init", "translate", "run", "guard", "config", "git"} <= names


@pytest.mark.parametrize("command", COMMANDS)
def test_a_legesher_command_parses(command, tmp_path, monkeypatch):
    for name in ("draft.py", "greeting.py"):
        (tmp_path / name).write_text("print('hi')\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    _parse(_fill(command)[1:])


@pytest.mark.parametrize(
    "command",
    [
        "legesher init --lang ar",
        "legesher setup",
        "legesher translate draft.py --into ar",
        "legesher git setup --hookless",
    ],
)
def test_a_command_that_does_not_exist_is_caught(command, tmp_path, monkeypatch):
    (tmp_path / "draft.py").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(click.UsageError):
        _parse(shlex.split(command)[1:])


def _options(command: click.Command) -> set[str]:
    options = {name for param in command.params for name in param.opts}
    options |= {name for param in command.params for name in param.secondary_opts}
    if isinstance(command, click.Group):
        for child in command.commands.values():
            options |= _options(child)
    return options


def test_an_option_named_alone_exists():
    named = {span for span in _command_lines(TEXT) if re.fullmatch(r"--[a-z-]+", span)}
    assert {"--no-ai-context", "--python-version", "--no-git"} <= named
    assert named <= _options(cli)


def _projects() -> dict[str, dict]:
    files = sorted(ROOT.glob("libs/*/pyproject.toml"))
    projects = [
        tomllib.loads(path.read_text(encoding="utf-8"))["project"] for path in files
    ]
    return {project["name"]: project for project in projects}


def test_it_installs_packages_this_repository_builds():
    projects = _projects()
    installs = re.findall(r"uv tool install --python (\d+\.\d+) (\S+?)[`\s]", TEXT)
    assert {name for _, name in installs} == {"legesher", "legesher-language-server"}
    for python, name in installs:
        floor = re.search(r">=(\d+)\.(\d+)", projects[name]["requires-python"])
        assert tuple(map(int, python.split("."))) >= tuple(map(int, floor.groups())), (
            name
        )


def test_it_connects_the_mcp_server_the_readme_documents():
    readme = (ROOT / "libs/mcp/README.md").read_text(encoding="utf-8")
    [line] = re.findall(r"`(claude mcp add [^`]+)`", TEXT)
    assert line in readme
    server = line.split()[-1]
    assert server in _projects()[server]["scripts"]
    assert f"the argument `{server}`" in TEXT


def test_it_names_the_extension_and_its_command():
    manifest = json.loads(
        (ROOT / "libs/vs-code/package.json").read_text(encoding="utf-8")
    )
    extension = f"{manifest['publisher']}.{manifest['name']}"
    assert re.findall(r"code --install-extension (\S+)", TEXT) == [extension]
    titles = {command["title"] for command in manifest["contributes"]["commands"]}
    named = set(re.findall(r'"(Legesher: [^"]+)"', TEXT))
    assert named and named <= titles


def _slug(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")


def test_its_links_into_this_repository_lead_somewhere():
    trees = re.findall(
        rf"{re.escape(REPOSITORY)}/(?:tree|blob)/main/([^\s#)]+)(?:#([\w-]+))?", TEXT
    )
    raw = re.findall(
        r"https://raw\.githubusercontent\.com/legesher/legesher/main/([^\s,)]+)", TEXT
    )
    assert trees and raw
    for path in raw:
        assert (ROOT / path).is_file(), path
    for path, anchor in trees:
        assert (ROOT / path).exists(), path
        if anchor:
            readme = (ROOT / path / "README.md").read_text(encoding="utf-8")
            assert anchor in {
                _slug(h) for h in re.findall(r"^#+ (.+)$", readme, re.M)
            }, anchor


def test_the_agent_note_has_the_blank_the_page_fills_in():
    template = (ROOT / "libs/mcp/templates/AGENTS-template.md").read_text(
        encoding="utf-8"
    )
    [blank] = set(re.findall(r"\{\{\w+\}\}", TEXT))
    assert blank in template
    [replaced] = re.findall(r'replace "([^"]+)" in rule 1', TEXT)
    assert replaced in " ".join(template.split())
    assert template.lstrip().startswith("<!--"), (
        "the page tells the agent to delete the comment at the top"
    )


def test_it_runs_nothing_it_forbids():
    commands = _command_lines(TEXT)
    allowed_mentions = {"sudo", "--force"}
    for line in commands:
        if line in allowed_mentions:
            continue
        assert not re.search(r"\bsudo\b|--force\b|\bpip3? install\b", line), line
        assert not re.search(r"api[-_ ]?key|token", line, re.I), line
        assert not re.search(
            r"\brm\b|--hard\b|--no-verify\b|\bgit (?:push|clean|reset|checkout|restore|stash|add|commit)\b"
            r"|git config --global",
            line,
        ), line
    assert "**No account or API key is needed.**" in TEXT


@pytest.mark.parametrize(
    "words",
    [
        "**Ask first, then act.**",
        "**Protect their work.** Never overwrite a file, convert code they already have",
        "Committing, pushing and creating an online repository each need their own yes.",
        "## 2. Show the plan and wait for a yes",
        "Shall I go ahead?",
        # The folder is chosen after the first look, so these two come after the choice.
        "**When you know the folder, check it before you show the plan.**",
        # `legesher init` takes the place of a filter that is already there.
        "look from its top folder for a `filter=` other than `filter=legesher` in every",
        "If you find one, do not set up Legesher in that repository, unless it is limited to other file types",
        # A folder inside a repository sets up the whole repository.
        "a new folder outside any git repository",
        "suggest a new folder outside that repository.",
        "suggest a new folder of their own, outside this repository, to start in.",
        "so name its top folder in the plan.",
        "Never set up their home folder itself: if it is the top folder, stop and say so.",
        # The check is installed where git looks for hooks, which other projects may share.
        "Run `git config core.hooksPath`, even where there is no repository yet.",
        "`--no-git` in place of `--git`, then run `legesher git setup --no-hook",
        # The agent note does not reach into files that were there first.
        "None of the rules in this note apply to a file that was here before Legesher:",
    ],
)
def test_it_keeps_the_words_that_protect_a_project(words):
    assert words in TEXT


@pytest.mark.parametrize(
    "check",
    [
        "Never set up their home folder itself",
        "- **Another git filter.**",
        "- **Shared hooks.**",
    ],
)
def test_the_folder_is_checked_before_the_plan(check):
    """A yes to the plan covers what the plan says, so a check after it comes too late."""
    assert TEXT.index(check) < TEXT.index("## 2. Show the plan and wait for a yes")
