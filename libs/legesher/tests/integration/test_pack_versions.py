"""A project names the pack release its code is written in (CORE-1893).

``pack_versions`` in ``.legesher/config.yml`` maps each language to the
release of its pack (``sv: 0.0.5``). ``legesher init`` records the installed
release; ``legesher config`` reads and sets it. A project's code does not
read back with another release's words, so ``legesher run``, ``translate``
and ``guard`` refuse when the installed release differs, and the git filter
warns. That comparison is switched off until ``legesher migrate`` exists;
these tests switch it on where they test it and prove that, off, nothing
changes.

Languages come from the registry and releases from each pack's own tree.
The runs use scripts with combining marks.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from click.testing import CliRunner
from legesher_core import TokenTranslator
from legesher_i18n import CANONICAL_LANGUAGE, LanguagePackLoader, word_history
from legesher_i18n.language_registry import get_active_language_codes, get_language_name

from legesher import pack_version_check
from legesher.cli.main import cli
from legesher.config import LegesherConfig, merge_config_data
from tests.interpreter_gaps import xfail_if_return_hop_is_inert

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

PACKS_ROOT = Path(__file__).resolve().parents[3] / "i18n" / "language-packs" / "python"

#: Every language with a pack of its own words: English is Python's.
LANGUAGES = [code for code in get_active_language_codes() if code != CANONICAL_LANGUAGE]

#: Scripts with combining marks: pointed Hebrew, Devanagari, Thai. Hebrew is
#: first because a pointed Hebrew program runs on every supported Python;
#: the other two meet tokenizer gap 1 before 3.12 (tests/interpreter_gaps.py).
MARKED = [code for code in ("he", "hi", "th") if code in LANGUAGES]


def released(code: str) -> str:
    """The release in the pack's ``pyproject.toml``, read without the loader."""
    with open(PACKS_ROOT / code / "pyproject.toml", "rb") as fh:
        return tomllib.load(fh)["project"]["version"]


def older(release: str) -> str:
    """A release before ``release``, for a project behind the installed pack."""
    assert release != "0.0.0"
    return "0.0.0"


def newer(release: str) -> str:
    """A release after ``release``, for a project ahead of the installed pack."""
    major, minor, patch_ = (int(part) for part in release.split("."))
    return f"{major}.{minor}.{patch_ + 1}"


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return home


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    )


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Path:
    """A git repository whose ``.py`` files are Legesher's, in a directory
    whose name needs quoting in a shell line."""
    root = tmp_path / "मेरी परियोजना"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")
    git(root, "config", "core.autocrlf", "false")
    (root / ".gitattributes").write_text("*.py filter=legesher\n", encoding="utf-8")
    git(root, "add", ".gitattributes")
    git(root, "commit", "-q", "-m", "attributes")
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def check_on(monkeypatch, tmp_path_factory):
    """The check on, with a word history in which ``older(release)`` has
    other words than the installed release, so a project behind it is
    refused; a newer release is one the history lacks."""
    monkeypatch.setattr(pack_version_check, "MISMATCH_CHECK_ENABLED", True)
    root = tmp_path_factory.mktemp("history")
    loader = LanguagePackLoader()
    for language in MARKED:
        module = loader._discover_packs()[f"python-{language}"]
        release, words = word_history.words_of_pack(module, language)
        other = json.loads(json.dumps(words))
        for tier in other:
            other[tier]["keywords"]["in"] = other[tier]["keywords"]["in"] * 2
        data = word_history.add_release(
            word_history.new_history(language), older(release), other
        )
        data = word_history.add_release(data, release, words)
        path = word_history.history_path(root, language)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(word_history.dump_history(data), encoding="utf-8")
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)


@pytest.fixture
def check_off(monkeypatch):
    monkeypatch.setattr(pack_version_check, "MISMATCH_CHECK_ENABLED", False)


def legesher(*args: str, ok: bool = True):
    result = CliRunner().invoke(cli, list(args), input="")
    if ok:
        assert result.exit_code == 0, result.output
    return result


def config_path(root: Path) -> Path:
    return root / ".legesher" / "config.yml"


def write_config(root: Path, language: str, pack_versions: dict | None) -> None:
    data: dict = {"language": language}
    if pack_versions is not None:
        data["pack_versions"] = pack_versions
    path = config_path(root)
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def read_config(root: Path) -> dict:
    return yaml.safe_load(config_path(root).read_text(encoding="utf-8"))


PROGRAM = 'def greet(x):\n    return x\n\nprint(greet("{marker}"))\n'


def native(language: str, marker: str = "ran") -> str:
    return TokenTranslator.from_language_pack(language).translate_code(
        PROGRAM.format(marker=marker)
    )


# --- recording -------------------------------------------------------------


def test_init_records_the_installed_release_of_every_language(repo):
    """One run with every language the registry has, in its order."""
    args = [arg for code in LANGUAGES for arg in ("-l", code)]
    result = legesher("init", *args, "-p", "3.13", "--no-git", "--no-ai-context")
    recorded = read_config(repo)["pack_versions"]
    assert list(recorded) == LANGUAGES
    assert recorded == {code: released(code) for code in LANGUAGES}
    assert f"{LANGUAGES[0]} {released(LANGUAGES[0])}" in result.output


def test_init_records_no_release_for_english(repo):
    legesher(
        "init", "-l", "en", "-l", MARKED[0], "-p", "3.13", "--no-git", "--no-ai-context"
    )
    assert read_config(repo)["pack_versions"] == {MARKED[0]: released(MARKED[0])}


def test_git_setup_records_a_missing_entry_and_never_moves_one(repo):
    first, second = MARKED[0], MARKED[1]
    write_config(repo, first, {first: older(released(first))})
    legesher("git", "setup", "--language", first)
    assert read_config(repo)["pack_versions"] == {first: older(released(first))}
    legesher("git", "setup", "--language", second)
    assert read_config(repo)["pack_versions"] == {
        first: older(released(first)),
        second: released(second),
    }


def test_the_user_config_never_supplies_or_receives_one(repo, isolated_home):
    language = MARKED[0]
    write_config(isolated_home, language, {language: "1.2.3"})
    assert LegesherConfig.load().pack_versions == {}
    assert "pack_versions" not in legesher("config", "list").output
    refused = legesher(
        "config", "set", "--global", f"pack_versions.{language}", "1.2.3", ok=False
    )
    assert refused.exit_code == 1
    assert "never read from the user config" in refused.output
    config_path(isolated_home).unlink()
    LegesherConfig(
        language=language, pack_versions={language: "1.2.3"}
    ).save_user_config()
    assert "pack_versions" not in read_config(isolated_home)


# --- config ------------------------------------------------------------------


def test_config_sets_and_gets_an_entry(repo):
    language = MARKED[0]
    write_config(repo, language, None)
    legesher("config", "set", f"pack_versions.{language}", "0.0.12")
    assert read_config(repo)["pack_versions"] == {language: "0.0.12"}
    assert (
        legesher("config", "get", f"pack_versions.{language}").output.strip()
        == "0.0.12"
    )
    assert LegesherConfig.load().pack_versions == {language: "0.0.12"}


def test_a_code_yaml_reads_as_false_is_written_and_read_back_as_the_code(repo):
    """Norwegian's code ``no`` is YAML 1.1's false when unquoted."""
    write_config(repo, "no", None)
    legesher("config", "set", "pack_versions.no", "0.0.3")
    assert "'no': 0.0.3" in config_path(repo).read_text(encoding="utf-8")
    assert LegesherConfig.load().pack_versions == {"no": "0.0.3"}


@pytest.mark.parametrize(
    ("key", "value", "says"),
    [
        ("pack_versions.sv", "latest", "not a pack release number"),
        ("pack_versions.sv", "1.0", "not a pack release number"),
        ("pack_versions.sv", "१.०.०", "not a pack release number"),
        ("pack_versions.sv", "0.0.05", "not a pack release number"),
        ("pack_versions. ", "0.0.5", "not a language code"),
        ("pack_versions.sv ", "0.0.5", "not a language code"),
        ("pack_versions.SV", "0.0.5", "not a language code"),
        ("pack_versions", "0.0.5", "one language's pack release at a time"),
        ("pack_versions.sv.x", "0.0.5", "one language's pack release at a time"),
    ],
)
def test_config_refuses_what_an_entry_cannot_hold(repo, key, value, says):
    write_config(repo, "sv", None)
    before = config_path(repo).read_bytes()
    refused = legesher("config", "set", key, value, ok=False)
    assert refused.exit_code == 1
    assert says in refused.output
    assert config_path(repo).read_bytes() == before


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("pack_versions: 0.0.5\n", "must map a language code"),
        ("pack_versions:\n  sv: 1.0\n", "not a pack release number"),
        ("pack_versions:\n  no: 0.0.3\n", "in quotes, such as 'no'"),
        ('pack_versions:\n  sv: "0.0.5\\n"\n', "not a pack release number"),
    ],
)
def test_an_entry_the_file_cannot_hold_is_not_used_and_the_rest_is(
    repo, text, says, caplog
):
    config_path(repo).parent.mkdir(exist_ok=True)
    config_path(repo).write_text("language: sv\n" + text, encoding="utf-8")
    with caplog.at_level("WARNING", logger="legesher.config"):
        config = LegesherConfig.load()
    assert config.language == "sv"
    assert config.pack_versions == {}
    assert config.left_out == []
    assert "pack_versions is not used" in caplog.text
    assert says in caplog.text


def test_init_force_keeps_the_releases_of_a_file_left_out(repo):
    first = MARKED[0]
    config_path(repo).parent.mkdir(exist_ok=True)
    config_path(repo).write_text(
        f"language: {first}\nmetadata:\n  directory: /absolute\n"
        f"pack_versions:\n  {first}: {older(released(first))}\n",
        encoding="utf-8",
    )
    assert LegesherConfig.load().left_out
    legesher(
        "init", "-l", first, "-p", "3.13", "--no-git", "--no-ai-context", "--force"
    )
    assert read_config(repo)["pack_versions"] == {first: older(released(first))}


def test_init_force_refuses_releases_it_cannot_read(repo):
    first = MARKED[0]
    config_path(repo).parent.mkdir(exist_ok=True)
    text = f"language: {first}\npack_versions:\n  no: 0.0.3\n"
    config_path(repo).write_text(text, encoding="utf-8")
    refused = legesher(
        "init",
        "-l",
        first,
        "-p",
        "3.13",
        "--no-git",
        "--no-ai-context",
        "--force",
        ok=False,
    )
    assert refused.exit_code == 1
    assert "names pack releases that cannot be read" in refused.output
    assert config_path(repo).read_text(encoding="utf-8") == text


# --- the check, off ----------------------------------------------------------


def test_with_the_check_off_a_mismatch_changes_nothing(repo, check_off):
    """Switched off, nothing is read or compared."""
    language = MARKED[0]
    write_config(repo, language, {language: older(released(language))})
    script = repo / "program.py"
    script.write_text(native(language), encoding="utf-8")
    assert pack_version_check.project_mismatches([language]) == ([], None)
    ran = run_cli("run", str(script))
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.decode("utf-8") == "ran\n"
    assert ran.stderr == b""
    translated = legesher("translate", str(script), "--from", language, "--to", "en")
    assert "greet" in translated.output
    git(repo, "add", "program.py")
    assert legesher("guard", "--staged").exit_code == 0


# --- the check, on -----------------------------------------------------------


def run_cli(*args: str, check_on: bool = False, cwd: Path | None = None):
    """The CLI in a subprocess, with the comparison switched on or off."""
    switch = (
        "import legesher.pack_version_check as c; "
        f"c.MISMATCH_CHECK_ENABLED = {check_on}; "
    )
    return subprocess.run(
        [
            sys.executable,
            "-c",
            switch + "from legesher.cli.main import cli; cli()",
            *args,
        ],
        capture_output=True,
        cwd=cwd,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )


@pytest.mark.parametrize("language", MARKED)
def test_run_reads_a_project_whose_release_matches(repo, language, request):
    write_config(repo, language, {language: released(language)})
    script = repo / "program.py"
    script.write_text(native(language), encoding="utf-8")
    xfail_if_return_hop_is_inert(
        request, PROGRAM.format(marker="ran"), native(language)
    )
    ran = run_cli("run", str(script), check_on=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.decode("utf-8") == "ran\n"


@pytest.mark.parametrize("language", MARKED)
def test_run_refuses_a_project_behind_the_installed_pack(repo, language, check_on):
    named, installed = older(released(language)), released(language)
    write_config(repo, language, {language: named})
    script = repo / "program.py"
    script.write_text(native(language, marker="चलाया-गया"), encoding="utf-8")
    refused = legesher("run", str(script), ok=False)
    assert refused.exit_code == 1
    name = get_language_name(language)
    assert (
        f"legesher: this project's code is written with the {name} pack {named} "
        f"(pack_versions in {os.path.join('.legesher', 'config.yml')}), but the installed {name} pack "
        f"is {installed} with other words." in refused.output
    )
    assert (
        f"legesher: nothing was run; move the project with: legesher migrate . "
        f"--lang {language} --to {installed}" in refused.output
    )
    assert "चलाया-गया" not in refused.output


def test_the_migrate_line_names_the_project_from_where_it_runs(
    repo, check_on, monkeypatch
):
    language = MARKED[0]
    installed = released(language)
    write_config(repo, language, {language: older(installed)})
    nested = repo / "src" / "पैकेज"
    nested.mkdir(parents=True)
    script = nested / "program.py"
    script.write_text(native(language), encoding="utf-8")
    monkeypatch.chdir(nested)
    refused = legesher("run", str(script), ok=False)
    assert f"legesher migrate ../.. --lang {language} --to {installed}" in (
        refused.output
    )


def test_the_migrate_line_quotes_what_a_shell_would_split(tmp_path):
    root = tmp_path / "मेरी परियोजना"
    mismatch = pack_version_check.PackVersionMismatch("hi", "0.0.1", "0.0.2")
    line = pack_version_check.migrate_command(
        mismatch, root / ".legesher" / "config.yml", cwd=tmp_path
    )
    assert line == "legesher migrate 'मेरी परियोजना' --lang hi --to 0.0.2"
    assert shlex.split(line)[2] == root.name
    option_like = pack_version_check.migrate_command(
        mismatch, tmp_path / "-x" / ".legesher" / "config.yml", cwd=tmp_path
    )
    assert shlex.split(option_like)[2] == "./-x"


def test_a_project_ahead_of_the_installed_pack_is_told_to_upgrade(
    repo, check_on, request
):
    """The installed history cannot know a newer release's words, so the
    command warns, says to upgrade, and reads with the installed words."""
    language = MARKED[0]
    named = newer(released(language))
    write_config(repo, language, {language: named})
    script = repo / "program.py"
    script.write_text(native(language), encoding="utf-8")
    xfail_if_return_hop_is_inert(
        request, PROGRAM.format(marker="ran"), native(language)
    )
    warned = run_cli("run", str(script), check_on=True)
    assert warned.returncode == 0, warned.stderr
    assert warned.stdout.decode("utf-8") == "ran\n"
    err = warned.stderr.decode("utf-8")
    assert f"is {released(language)}, which is older." in err
    assert "warning:" in err
    assert "upgrade Legesher's language packs to a release that has" in err
    assert "legesher migrate" not in err


def test_english_and_languages_with_no_entry_are_never_compared(repo, check_on):
    language, other = MARKED[0], MARKED[1]
    write_config(repo, language, {other: older(released(other))})
    script = repo / "program.py"
    script.write_text(native(language), encoding="utf-8")
    assert pack_version_check.project_mismatches([language, "en"])[0] == []
    ran = run_cli("run", str(script), check_on=True)
    assert ran.returncode == 0, ran.stderr
    write_config(repo, "en", {"en": "0.0.0"})
    assert pack_version_check.project_mismatches(["en"])[0] == []


@pytest.mark.parametrize("direction", ["from", "to"])
def test_translate_refuses_either_language_and_writes_nothing(
    repo, check_on, direction
):
    language = MARKED[0]
    installed = released(language)
    write_config(repo, language, {language: older(installed)})
    source = repo / "program.py"
    output = repo / "out.py"
    if direction == "from":
        source.write_text(native(language), encoding="utf-8")
        args = ["--from", language, "--to", "en"]
    else:
        source.write_text(PROGRAM.format(marker="x"), encoding="utf-8")
        args = ["--to", language]
    refused = legesher(
        "translate", str(source), *args, "--output", str(output), ok=False
    )
    assert refused.exit_code == 1
    assert "nothing was translated" in refused.output
    assert f"--lang {language} --to {installed}" in refused.output
    assert not output.exists()


def test_the_guard_refuses_and_says_it_did_not_run(repo, check_on):
    language = MARKED[0]
    installed = released(language)
    write_config(repo, language, {language: older(installed)})
    (repo / "program.py").write_text(native(language), encoding="utf-8")
    git(repo, "add", "program.py")
    refused = legesher("guard", "--staged", ok=False)
    assert refused.exit_code == 2
    lines = [line for line in refused.output.splitlines() if line]
    assert lines[0].startswith("legesher guard: this project's code is written")
    assert lines[1] == (
        f"legesher guard: the guard did not run; move the project with: "
        f"legesher migrate . --lang {language} --to {installed}"
    )


def test_the_pull_request_check_reads_the_release_head_names(repo, check_on):
    """The files read are HEAD's, so HEAD's config names their release."""
    language = MARKED[0]
    installed = released(language)
    write_config(repo, language, {language: installed})
    git(repo, "add", ".legesher/config.yml")
    git(repo, "commit", "-q", "-m", "config")
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "program.py").write_text(native(language), encoding="utf-8")
    git(repo, "add", "program.py")
    git(repo, "commit", "-q", "-m", "program")
    assert legesher("guard", "--diff", base, "--language", language).exit_code == 0
    write_config(repo, language, {language: older(installed)})
    git(repo, "commit", "-q", "-am", "names an older release")
    refused = legesher("guard", "--diff", base, "--language", language, ok=False)
    assert refused.exit_code == 2
    assert f"--to {installed}" in refused.output
    assert "(pack_versions in .legesher/config.yml at HEAD)" in refused.output
    # The working tree's file is not what --diff reads.
    write_config(repo, language, {language: installed})
    assert (
        legesher("guard", "--diff", base, "--language", language, ok=False).exit_code
        == 2
    )


STRAY = "def greet(x):\n    if x:\n        return x\n"


def test_the_git_filter_only_warns_and_still_filters(repo, check_on, capsys, request):
    """A stray English keyword is still normalized on a mismatch: the
    filter warns and goes on, so ``git add`` never fails inside git."""
    language = MARKED[0]
    installed = released(language)
    with patch("logging.basicConfig"):
        from legesher_core.__main__ import _filter

    stored = TokenTranslator.from_language_pack(language).translate_code(STRAY)
    xfail_if_return_hop_is_inert(request, STRAY, stored)
    lines = stored.splitlines(keepends=True)
    lines[1] = STRAY.splitlines(keepends=True)[1]
    typed = "".join(lines).encode("utf-8")
    assert typed != stored.encode("utf-8")

    write_config(repo, language, {language: installed})
    aligned = _filter(typed, "clean", "program.py", None, None)
    assert aligned == stored.encode("utf-8")
    assert capsys.readouterr().err == ""
    write_config(repo, language, {language: older(installed)})
    filtered = _filter(typed, "clean", "program.py", None, None)
    assert filtered == aligned
    err = capsys.readouterr().err
    assert "legesher-filter: warning: this project's code is written" in err
    assert f"legesher migrate . --lang {language} --to {installed}" in err


def test_the_pack_release_compared_is_the_one_the_loader_serves(repo, check_on):
    language = MARKED[0]
    loader = LanguagePackLoader()
    assert (
        pack_version_check.mismatches(
            {language: released(language)}, [language], loader
        )
        == []
    )
    (found,) = pack_version_check.mismatches({language: "0.0.0"}, [language], loader)
    assert (
        found.installed == loader.load(language, "python", "3.13").metadata.pack_version
    )


# --- review follow-ups --------------------------------------------------------


def test_a_user_file_with_an_entry_it_cannot_hold_is_still_used(repo, isolated_home):
    """The user file's pack_versions is never read, so it cannot spoil it."""
    path = config_path(isolated_home)
    path.parent.mkdir(exist_ok=True)
    path.write_text("language: he\npack_versions:\n  no: 0.0.3\n", encoding="utf-8")
    config = LegesherConfig.load()
    assert config.language == "he"
    assert config.left_out == []
    assert legesher("config", "get", "language").output.strip() == "he"


def test_init_force_keeps_a_recorded_release(repo):
    first, second = MARKED[0], MARKED[1]
    write_config(repo, first, {first: older(released(first))})
    legesher(
        "init",
        "-l",
        first,
        "-l",
        second,
        "-p",
        "3.13",
        "--no-git",
        "--no-ai-context",
        "--force",
    )
    assert read_config(repo)["pack_versions"] == {
        first: older(released(first)),
        second: released(second),
    }


def test_a_linked_legesher_directory_still_names_its_project(repo, check_on, tmp_path):
    language = MARKED[0]
    installed = released(language)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    write_config(elsewhere, language, {language: older(installed)})
    try:
        (repo / ".legesher").symlink_to(
            elsewhere / ".legesher", target_is_directory=True
        )
    except OSError:
        pytest.skip("this platform does not let the test create symlinks")
    script = repo / "program.py"
    script.write_text(native(language), encoding="utf-8")
    refused = legesher("run", str(script), ok=False)
    assert f"legesher migrate . --lang {language} --to {installed}" in refused.output


def mismatched_project(repo: Path) -> tuple[str, bytes, bytes]:
    """A repository at a committed base whose HEAD names an older release
    than the installed one, with a staged file holding a stray keyword."""
    language = MARKED[0]
    write_config(repo, language, {language: older(released(language))})
    git(repo, "add", ".legesher/config.yml")
    git(repo, "commit", "-q", "-m", "config")
    stored = TokenTranslator.from_language_pack(language).translate_code(STRAY)
    lines = stored.splitlines(keepends=True)
    lines[1] = STRAY.splitlines(keepends=True)[1]
    return language, "".join(lines).encode("utf-8"), stored.encode("utf-8")


def test_with_the_check_off_the_pull_request_check_and_the_filter_say_nothing(
    repo, capsys, check_off
):
    language, typed, stored = mismatched_project(repo)
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "program.py").write_text(native(language), encoding="utf-8")
    git(repo, "add", "program.py")
    git(repo, "commit", "-q", "-m", "program")
    passed = legesher("guard", "--diff", base, "--language", language)
    assert "pack_versions" not in passed.output
    with patch("logging.basicConfig"):
        from legesher_core.__main__ import _filter, _serve_process

    assert _filter(typed, "clean", "program.py", None, None) == stored
    with patch("legesher_core.filter_process.FilterProcess.serve", return_value=0):
        assert _serve_process(None, None, False) == 0
    assert capsys.readouterr().err == ""


def test_the_filter_process_warns_once_and_serves(repo, check_on, capsys):
    language, _typed, _stored = mismatched_project(repo)
    with patch("logging.basicConfig"):
        from legesher_core.__main__ import _serve_process

    with patch(
        "legesher_core.filter_process.FilterProcess.serve", return_value=0
    ) as serve:
        assert _serve_process(None, None, False) == 0
    serve.assert_called_once()
    err = capsys.readouterr().err
    assert err.count("legesher-filter: warning:") == 1
    assert f"--lang {language} --to {released(language)}" in err


def test_the_merge_takes_pack_versions_from_the_project_file_only():
    """The rule itself, for any caller that merges two files' data."""
    user = {"language": "he", "pack_versions": {"he": "1.2.3"}}
    assert "pack_versions" not in merge_config_data(user, {"language": "hi"})
    project = {"pack_versions": {"hi": "0.0.1"}}
    assert merge_config_data(user, project)["pack_versions"] == {"hi": "0.0.1"}


def test_one_bad_entry_leaves_the_others_in_use(repo):
    first = MARKED[0]
    config_path(repo).parent.mkdir(exist_ok=True)
    config_path(repo).write_text(
        f"language: {first}\npack_versions:\n  {first}: 0.0.1\n  no: 0.0.3\n",
        encoding="utf-8",
    )
    assert LegesherConfig.load().pack_versions == {first: "0.0.1"}
    listed = legesher("config", "list")
    assert f"pack_versions.{first} = 0.0.1" in listed.output
    assert "pack_versions.False" not in listed.output
    assert "Note:" in listed.output and "in quotes, such as 'no'" in listed.output


def test_setup_and_set_refuse_a_section_with_an_entry_they_cannot_read(repo):
    first, second = MARKED[0], MARKED[1]
    config_path(repo).parent.mkdir(exist_ok=True)
    text = f"language: {first}\npack_versions:\n  {first}: 0.0.1\n  no: 0.0.3\n"
    config_path(repo).write_text(text, encoding="utf-8")
    setup = legesher("git", "setup", "--language", second, ok=False)
    assert setup.exit_code == 1
    assert "Cannot use pack_versions" in setup.output
    for key, value in (
        (f"pack_versions.{second}", "0.0.2"),
        ("python_version", "3.12"),
    ):
        refused = legesher("config", "set", key, value, ok=False)
        assert refused.exit_code == 1
        assert "entries that cannot be read" in refused.output
    assert config_path(repo).read_text(encoding="utf-8") == text


def test_config_set_can_fix_an_entry_whose_release_cannot_be_read(repo):
    first = MARKED[0]
    config_path(repo).parent.mkdir(exist_ok=True)
    config_path(repo).write_text(
        f"language: {first}\npack_versions:\n  {first}: latest\n", encoding="utf-8"
    )
    assert LegesherConfig.load().pack_versions == {}
    legesher("config", "set", f"pack_versions.{first}", "0.0.1")
    assert LegesherConfig.load().pack_versions == {first: "0.0.1"}
    # A release YAML reads as a number would be respelled by any other write
    # (1.10 as 1.1), so only setting that entry itself is allowed.
    text = f"language: {first}\npack_versions:\n  {first}: 1.10\n"
    config_path(repo).write_text(text, encoding="utf-8")
    refused = legesher("config", "set", "python_version", "3.12", ok=False)
    assert refused.exit_code == 1
    assert config_path(repo).read_text(encoding="utf-8") == text
    legesher("config", "set", f"pack_versions.{first}", "0.0.2")
    assert LegesherConfig.load().pack_versions == {first: "0.0.2"}
