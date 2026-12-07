"""``legesher migrate`` moves a project between releases of a pack's words (CORE-1893).

The releases here are made from each real pack: the installed words, and an
earlier release whose word for ``in`` was longer. Their words reach the
command through a word history the test writes, as the installed language
packs would carry it. No word is written into the tests.

Pointed Hebrew, a script with combining marks, runs on every supported
Python; Devanagari meets tokenizer gap 1 before 3.12 and is held to the
refusal the command gives there.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from legesher_core import TokenTranslator
from legesher_i18n import LanguagePackLoader, get_active_language_codes
from legesher_i18n import word_history
from legesher_i18n.language_registry import get_language_name
from legesher_i18n.word_history import (
    add_release,
    dump_history,
    history_path,
    new_history,
    words_of_pack,
)

from legesher import pack_version_check
from legesher.cli.main import cli

RUNNING = f"{sys.version_info.major}.{sys.version_info.minor}"
LANGUAGE = "he" if "he" in get_active_language_codes() else "sv"

#: An earlier release with other words, one with the installed words under
#: another number, and one no history carries.
OLD, SAME, UNKNOWN = "0.0.0", "0.0.1", "0.0.2"

PROGRAM = (
    '"""in, not, for: a docstring\'s words stay."""\n'
    "def count(items):\n"
    "    total = 0\n"
    "    for item in range(items):  # in a comment\n"
    "        total += len([item])\n"
    "    return total\n"
    "\n"
    "print(count(3))\n"
)


def installed(language: str = LANGUAGE) -> tuple[str, dict]:
    module = LanguagePackLoader()._discover_packs()[f"python-{language}"]
    return words_of_pack(module, language)


def renamed(words: dict, term: str, word: str, section: str = "keywords") -> dict:
    copy = json.loads(json.dumps(words))
    for tier in copy:
        copy[tier][section][term] = word
    return copy


def newest(words: dict) -> dict:
    return words[max(words, key=lambda t: tuple(map(int, t.split("."))))]


def write_history(root: Path, language: str, releases: list[tuple[str, dict]]) -> None:
    data = new_history(language)
    for release, words in releases:
        data = add_release(data, release, words)
    path = history_path(root, language)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_history(data), encoding="utf-8")


def old_word(language: str = LANGUAGE) -> str:
    _, words = installed(language)
    newest = max(words, key=lambda t: tuple(map(int, t.split("."))))
    word = words[newest]["keywords"]["in"]
    return word + word


def translator(words: dict, release: str, language: str = LANGUAGE) -> TokenTranslator:
    history = word_history.WordHistory(
        add_release(new_history(language), release, words), "<test>"
    )
    return TokenTranslator.from_pack(history.words(release, RUNNING).as_pack(), RUNNING)


@pytest.fixture(autouse=True)
def isolated_home(tmp_path_factory, monkeypatch):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture
def history(tmp_path, monkeypatch):
    """The installed packs' word history: OLD, SAME and the installed release."""
    root = tmp_path / "history"
    for language in {LANGUAGE, "hi"} & set(get_active_language_codes()):
        release, words = installed(language)
        data = add_release(
            new_history(language), OLD, renamed(words, "in", old_word(language))
        )
        data = add_release(data, SAME, words)
        data = add_release(data, release, words)
        path = history_path(root, language)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump_history(data), encoding="utf-8")
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    return root


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "פרויקט"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    monkeypatch.chdir(root)
    return root


def config(root: Path, release: str | None, language: str = LANGUAGE) -> Path:
    data: dict = {"language": language}
    if release is not None:
        data["pack_versions"] = {language: release}
    path = root / ".legesher" / "config.yml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def entry(root: Path, language: str = LANGUAGE) -> str | None:
    data = yaml.safe_load(
        (root / ".legesher" / "config.yml").read_text(encoding="utf-8")
    )
    return (data.get("pack_versions") or {}).get(language)


def write_old(
    root: Path, name: str, english: str = PROGRAM, language: str = LANGUAGE
) -> Path:
    _, words = installed(language)
    old = translator(renamed(words, "in", old_word(language)), OLD, language)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(old.translate_code(english), encoding="utf-8")
    return path


def read_as(path: Path, words: dict, release: str) -> str:
    return (
        translator(words, release)
        .reverse()
        .translate_code(path.read_text(encoding="utf-8"))
    )


def legesher(*args: str):
    return CliRunner().invoke(cli, list(args), input="")


# --- the move -------------------------------------------------------------------


def test_a_dry_run_lists_the_move_and_writes_nothing(history, project):
    release, _ = installed()
    config(project, OLD)
    path = write_old(project, "src/program.py")
    before = path.read_bytes()
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release)
    assert result.exit_code == 0, result.output
    assert "src/program.py: 1 word(s) change" in result.output
    assert "Dry run: nothing written" in result.output
    assert f"set pack_versions.{LANGUAGE} to {release}" in result.output
    assert path.read_bytes() == before
    assert entry(project) == OLD


def test_write_moves_every_file_and_the_entry_keeping_the_english(history, project):
    release, words = installed()
    config(project, OLD)
    paths = [write_old(project, name) for name in ("a.py", "pkg/b.py")]
    english = {p: read_as(p, renamed(words, "in", old_word()), OLD) for p in paths}
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", "latest", "--write")
    assert result.exit_code == 0, result.output
    assert (
        f"wrote 2 file(s); set pack_versions.{LANGUAGE} to {release}" in result.output
    )
    assert entry(project) == release
    for path in paths:
        assert read_as(path, words, release) == english[path] == PROGRAM
        assert old_word() not in path.read_text(encoding="utf-8")
        assert "in, not, for: a docstring's words stay." in path.read_text(
            encoding="utf-8"
        )
    back = legesher("migrate", ".", "--lang", LANGUAGE, "--to", OLD, "--write")
    assert back.exit_code == 0, back.output
    assert all(
        read_as(p, renamed(words, "in", old_word()), OLD) == PROGRAM for p in paths
    )


def test_a_name_spelled_like_a_new_word_is_a_conflict_and_nothing_is_written(
    history, project
):
    release, words = installed()
    newest = max(words, key=lambda t: tuple(map(int, t.split("."))))
    new_word = words[newest]["keywords"]["in"]
    config(project, OLD)
    clean = write_old(project, "clean.py")
    _, old_words = OLD, renamed(words, "in", old_word())
    old = translator(old_words, OLD)
    conflicted = project / "conflicted.py"
    conflicted.write_text(
        old.translate_code(f"{new_word} = 1\nprint({new_word})\n"), encoding="utf-8"
    )
    before = {p: p.read_bytes() for p in (clean, conflicted)}
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 1, result.output
    name = get_language_name(LANGUAGE)
    assert (
        f"conflicted.py:1:1: the name '{new_word}' would read as the keyword 'in' "
        f"with {name} {release}; rename it, for example to '{new_word}_'"
    ) in result.output
    second = conflicted.read_text(encoding="utf-8").splitlines()[1]
    assert f"conflicted.py:2:{second.index(new_word) + 1}:" in result.output
    assert "nothing written" in result.output
    assert {p: p.read_bytes() for p in before} == before
    assert entry(project) == OLD


def test_latest_is_written_as_a_number(history, project):
    release, _ = installed()
    config(project, OLD)
    write_old(project, "a.py")
    assert (
        legesher(
            "migrate", ".", "--lang", LANGUAGE, "--to", "latest", "--write"
        ).exit_code
        == 0
    )
    assert entry(project) == release != "latest"


def test_a_release_this_installation_does_not_carry_is_refused(history, project):
    config(project, OLD)
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", "9.9.9")
    assert result.exit_code == 2
    assert f"no words for {get_language_name(LANGUAGE)} 9.9.9" in result.output


def test_with_nothing_naming_the_release_it_is_found_from_the_files(history, project):
    release, _ = installed()
    config(project, None)
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 0, result.output
    assert f"{OLD} (found from the files)" in result.output
    assert entry(project) == release


def test_two_releases_reading_a_file_differently_is_ambiguous(
    tmp_path, project, monkeypatch
):
    release, words = installed()
    swapped = json.loads(json.dumps(words))
    for tier in swapped:
        keywords = swapped[tier]["keywords"]
        keywords["in"], keywords["is"] = keywords["is"], keywords["in"]
    root = tmp_path / "history"
    data = add_release(new_history(LANGUAGE), OLD, swapped)
    data = add_release(data, release, words)
    path = history_path(root, LANGUAGE)
    path.parent.mkdir(parents=True)
    path.write_text(dump_history(data), encoding="utf-8")
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, None)
    (project / "a.py").write_text(
        TokenTranslator.from_language_pack(LANGUAGE).translate_code("x = 1 in [1]\n"),
        encoding="utf-8",
    )
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release)
    assert result.exit_code == 1, result.output
    assert "more than one release, differently" in result.output
    assert "pass --from" in result.output


def test_a_file_written_with_another_release_than_the_entry_is_a_problem(
    history, project
):
    release, _ = installed()
    config(project, release)
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", OLD)
    assert result.exit_code == 1, result.output
    assert (
        f"reads as {get_language_name(LANGUAGE)} {OLD}, not {release}" in result.output
    )


def test_english_files_and_unreadable_bytes_are_left_as_they_are(history, project):
    release, _ = installed()
    config(project, OLD)
    english = project / "english.py"
    english.write_text(PROGRAM, encoding="utf-8")
    latin = project / "latin.py"
    latin.write_bytes(b"x = '\xe9'\n")
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 0, result.output
    assert "english.py" not in result.output
    assert "latin.py: not read" in result.output
    assert english.read_text(encoding="utf-8") == PROGRAM


def test_line_endings_and_a_byte_order_mark_survive(history, project):
    release, words = installed()
    config(project, OLD)
    path = write_old(project, "a.py")
    text = path.read_text(encoding="utf-8")
    path.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode("utf-8"))
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 0, result.output
    data = path.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert data.count(b"\r\n") == text.count("\n")


def test_a_write_that_fails_part_way_leaves_every_file_as_it_was(
    history, project, monkeypatch
):
    release, _ = installed()
    config(project, OLD)
    paths = [write_old(project, name) for name in ("a.py", "b.py")]
    before = {p: p.read_bytes() for p in paths}
    real_replace = os.replace
    calls = []

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == 2:
            raise OSError("disk full")
        real_replace(src, dst)

    monkeypatch.setattr("legesher.cli.migrate.os.replace", flaky)
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 1
    assert "every file and the project's entry are as they were" in result.output
    assert {p: p.read_bytes() for p in paths} == before
    assert not list(project.glob(".*.legesher-migrate"))
    assert entry(project) == OLD


def test_a_word_inside_fstring_braces(history, project):
    """Named and nothing written before 3.12; moved like any word from 3.12."""
    release, words = installed()
    config(project, OLD)
    path = write_old(project, "a.py", 'items = [1]\nprint(f"{1 in items}")\n')
    # Before 3.12 the localizer leaves braces as written, so put the earlier
    # release's word there by hand, as a file written on 3.12 holds it.
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace("{1 in items}", f"{{1 {old_word()} items}}"), encoding="utf-8"
    )
    assert old_word() in path.read_text(encoding="utf-8").splitlines()[1]
    before = path.read_bytes()
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    if sys.version_info < (3, 12):
        assert result.exit_code == 1, result.output
        assert f"'{old_word()}' (in) is inside an f-string's braces" in result.output
        assert path.read_bytes() == before
    else:
        assert result.exit_code == 0, result.output
        assert read_as(path, words, release) == 'items = [1]\nprint(f"{1 in items}")\n'


def test_a_script_this_python_reads_in_pieces_is_refused_not_guessed(history, project):
    if "hi" not in get_active_language_codes():
        pytest.skip("no Devanagari pack")
    release, _ = installed("hi")
    config(project, OLD, "hi")
    path = write_old(project, "a.py", language="hi")
    before = path.read_bytes()
    result = legesher("migrate", ".", "--lang", "hi", "--to", release, "--write")
    if sys.version_info < (3, 12):
        assert result.exit_code == 1, result.output
        assert "run the migration on Python 3.12 or later" in result.output
        assert path.read_bytes() == before
    else:
        assert result.exit_code == 0, result.output


def test_english_has_nothing_to_move(history, project):
    result = legesher("migrate", ".", "--lang", "en", "--to", "0.0.1")
    assert result.exit_code == 2
    assert "Python's own words" in result.output


# --- the commands, with the check on -----------------------------------------------


def run_script(path: Path) -> subprocess.CompletedProcess:
    """``legesher run`` in a subprocess that reads the test's history."""
    code = (
        "import sys; from pathlib import Path; "
        "from legesher_i18n import word_history; "
        f"word_history.installed_history_root = lambda: Path({str(path.parent.parent / 'history')!r}); "
        "from legesher.cli.main import cli; cli()"
    )
    return subprocess.run(
        [sys.executable, "-c", code, "run", str(path)],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )


def test_the_check_is_on():
    assert pack_version_check.MISMATCH_CHECK_ENABLED is True


def test_run_refuses_a_release_with_other_words(history, project):
    release, _ = installed()
    config(project, OLD)
    path = write_old(project, "a.py")
    result = legesher("run", str(path))
    assert result.exit_code == 1
    assert (
        f"the installed {get_language_name(LANGUAGE)} pack is {release} with other words"
        in result.output
    )
    assert f"legesher migrate . --lang {LANGUAGE} --to {release}" in result.output


def test_a_release_with_the_same_words_says_nothing(history, project, capsys):
    config(project, SAME)
    found, _ = pack_version_check.project_mismatches([LANGUAGE])
    assert found == []
    with __import__("unittest.mock").mock.patch("logging.basicConfig"):
        from legesher_core.__main__ import _warn_on_pack_version_mismatch

    _warn_on_pack_version_mismatch(LANGUAGE)
    assert capsys.readouterr().err == ""


def test_a_release_the_history_lacks_warns_and_carries_on(history, project):
    release, _ = installed()
    config(project, UNKNOWN)
    found, path = pack_version_check.project_mismatches([LANGUAGE])
    assert [m.words_differ for m in found] == [None]
    assert not pack_version_check.refuses(found)
    lines = pack_version_check.uncertain_lines(found, path, prefix="legesher: ")
    assert lines[0].startswith("legesher: warning: ")
    assert f"legesher config set pack_versions.{LANGUAGE} {release}" in lines[1]
    script = project / "a.py"
    script.write_text(
        TokenTranslator.from_language_pack(LANGUAGE).translate_code("print(1)\n"),
        encoding="utf-8",
    )
    ran = run_script(script)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.decode("utf-8") == "1\n"
    assert "warning:" in ran.stderr.decode("utf-8")


def test_the_filter_warns_only_on_other_words(history, project, capsys):
    with __import__("unittest.mock").mock.patch("logging.basicConfig"):
        from legesher_core.__main__ import _warn_on_pack_version_mismatch

    config(project, UNKNOWN)
    _warn_on_pack_version_mismatch(LANGUAGE)
    assert capsys.readouterr().err == ""
    config(project, OLD)
    _warn_on_pack_version_mismatch(LANGUAGE)
    assert "legesher-filter: warning:" in capsys.readouterr().err


def test_an_empty_pack_versions_section_names_no_release(history, project):
    release, _ = installed()
    path = config(project, None)
    path.write_text(
        path.read_text(encoding="utf-8") + "pack_versions:\n", encoding="utf-8"
    )
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release)
    assert result.exit_code == 0, result.output
    assert "(found from the files)" in result.output


# --- review follow-ups ------------------------------------------------------------


@pytest.fixture
def print_history(tmp_path, monkeypatch):
    """OLD differs from the installed release in the word for ``print``,
    which reads as a plain name under the installed words."""
    release, words = installed()
    old_print = newest(words)["builtins"]["print"] * 2
    root = tmp_path / "history"
    write_history(
        root,
        LANGUAGE,
        [(OLD, renamed(words, "print", old_print, "builtins")), (release, words)],
    )
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    return release, words, old_print


def test_the_declared_release_wins_over_a_second_reading(print_history, project):
    release, words, old_print = print_history
    config(project, OLD)
    old = translator(renamed(words, "print", old_print, "builtins"), OLD)
    path = project / "a.py"
    path.write_text(old.translate_code("print(1)\n"), encoding="utf-8")
    assert legesher("run", str(path)).exit_code == 1
    moved = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert moved.exit_code == 0, moved.output
    assert old_print not in path.read_text(encoding="utf-8")
    assert entry(project) == release


def test_write_takes_the_whole_project(history, project):
    release, _ = installed()
    config(project, OLD)
    write_old(project, "src/a.py")
    write_old(project, "tests/b.py")
    dry = legesher("migrate", "src", "--lang", LANGUAGE, "--to", release)
    assert dry.exit_code == 0, dry.output
    refused = legesher("migrate", "src", "--lang", LANGUAGE, "--to", release, "--write")
    assert refused.exit_code == 2
    assert "--write moves the whole project" in refused.output
    assert entry(project) == OLD
    assert old_word() in (project / "src" / "a.py").read_text(encoding="utf-8")


def test_a_file_with_english_keywords_and_the_languages_words_moves(history, project):
    release, words = installed()
    config(project, OLD)
    old = translator(renamed(words, "in", old_word()), OLD)
    path = project / "mixed.py"
    path.write_text("if True:\n    x = 1 " + old_word() + " [1]\n", encoding="utf-8")
    assert old.reverse().translate_code(path.read_text(encoding="utf-8")) == (
        "if True:\n    x = 1 in [1]\n"
    )
    moved = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert moved.exit_code == 0, moved.output
    assert read_as(path, words, release) == "if True:\n    x = 1 in [1]\n"


def test_a_file_in_another_language_is_left_as_it_is(history, project):
    other = next(c for c in ("sv", "es", "de") if c != LANGUAGE)
    release, _ = installed()
    config(project, OLD)
    write_old(project, "a.py")
    foreign = project / "other.py"
    foreign.write_text(
        TokenTranslator.from_language_pack(other).translate_code(PROGRAM),
        encoding="utf-8",
    )
    before = foreign.read_bytes()
    moved = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert moved.exit_code == 0, moved.output
    assert f"other.py: written in {get_language_name(other)}; left as it is" in (
        moved.output
    )
    assert foreign.read_bytes() == before


def test_a_release_without_this_pythons_tier_is_named_not_a_crash(
    tmp_path, project, monkeypatch
):
    release, words = installed()
    lone = {"3.99": newest(words)}
    root = tmp_path / "history"
    write_history(root, LANGUAGE, [(OLD, lone), (release, words)])
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, OLD)
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release)
    assert result.exit_code == 2
    assert f"{OLD} has no words for Python {RUNNING}" in result.output
    config(project, release)
    assert legesher("migrate", ".", "--lang", LANGUAGE, "--to", release).exit_code == 0


def test_a_file_with_lone_carriage_returns_is_not_a_crash(history, project):
    release, _ = installed()
    config(project, OLD)
    path = write_old(project, "a.py")
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r"))
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exception is None or isinstance(result.exception, SystemExit)


def test_a_failed_entry_write_leaves_the_files_as_they_were(
    history, project, monkeypatch
):
    release, _ = installed()
    config(project, OLD)
    paths = [write_old(project, name) for name in ("a.py", "b.py")]
    before = {p: p.read_bytes() for p in paths}

    def refuse(*_args):
        raise PermissionError("read-only config")

    monkeypatch.setattr("legesher.cli.migrate.set_pack_version", refuse)
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 1
    assert "every file and the project's entry are as they were" in result.output
    assert {p: p.read_bytes() for p in paths} == before
    assert not list(project.glob(".*.legesher-migrate"))
    assert entry(project) == OLD


def test_latest_is_the_installed_release(tmp_path, project, monkeypatch):
    release, words = installed()
    root = tmp_path / "history"
    later = "9.9.9"
    write_history(
        root,
        LANGUAGE,
        [(OLD, renamed(words, "in", old_word())), (release, words), (later, words)],
    )
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, OLD)
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", "latest", "--write")
    assert result.exit_code == 0, result.output
    assert entry(project) == release


def test_moving_to_the_same_release_changes_no_byte(history, project):
    import unicodedata

    release, _ = installed()
    config(project, release)
    path = project / "a.py"
    stored = TokenTranslator.from_language_pack(LANGUAGE).translate_code(PROGRAM)
    path.write_text(unicodedata.normalize("NFD", stored), encoding="utf-8")
    before = path.read_bytes()
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 0, result.output
    assert path.read_bytes() == before


def test_a_builtin_inside_fstring_braces(tmp_path, project, monkeypatch, request):
    """Before 3.12 a builtin's word inside braces still reads (a name) but
    cannot change: named, nothing written. From 3.12 it moves."""
    release, words = installed()
    old_len = newest(words)["builtins"]["len"] * 2
    old_words = renamed(words, "len", old_len, "builtins")
    root = tmp_path / "history"
    write_history(root, LANGUAGE, [(OLD, old_words), (release, words)])
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, OLD)
    english = 'items = [1]\nprint(f"{len(items)}")\n'
    path = project / "a.py"
    text = translator(old_words, OLD).translate_code(english)
    text = text.replace("{len(items)}", f"{{{old_len}(items)}}")
    path.write_text(text, encoding="utf-8")
    before = path.read_bytes()
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    if sys.version_info < (3, 12):
        assert result.exit_code == 1, result.output
        assert f"'{old_len}' (len) is inside an f-string's braces" in result.output
        assert path.read_bytes() == before
    else:
        assert result.exit_code == 0, result.output
        assert read_as(path, words, release) == english


def test_a_history_that_cannot_be_used_is_named(tmp_path, project, monkeypatch):
    release, words = installed()
    root = tmp_path / "history"
    write_history(
        root, LANGUAGE, [(OLD, renamed(words, "in", old_word())), (release, words)]
    )
    path = history_path(root, LANGUAGE)
    path.write_text(
        path.read_text(encoding="utf-8").replace(old_word(), old_word() + "x", 1),
        encoding="utf-8",
    )
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, OLD)
    found, where = pack_version_check.project_mismatches([LANGUAGE])
    assert [m.words_differ for m in found] == [None]
    lines = pack_version_check.uncertain_lines(found, where, prefix="")
    assert "the installed word history cannot be used" in lines[1]


def test_a_history_from_another_installation_cannot_vouch(
    tmp_path, project, monkeypatch
):
    """A history whose installed release holds other words than the loaded
    pack cannot say the project's words are the same."""
    release, words = installed()
    other = renamed(words, "in", old_word())
    root = tmp_path / "history"
    write_history(root, LANGUAGE, [(SAME, other), (release, other)])
    monkeypatch.setattr(word_history, "installed_history_root", lambda: root)
    config(project, SAME)
    found, where = pack_version_check.project_mismatches([LANGUAGE])
    assert [m.words_differ for m in found] == [None]
    assert "not the installed pack's" in (found[0].history_problem or "")


def test_a_section_with_an_entry_it_cannot_read_stops_the_move(history, project):
    release, _ = installed()
    path = config(project, OLD)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "pack_versions:\n", "pack_versions:\n  no: 0.0.3\n"
        ),
        encoding="utf-8",
    )
    text = path.read_text(encoding="utf-8")
    assert "no: 0.0.3" in text
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 2
    assert "entries that cannot be read" in result.output
    assert path.read_text(encoding="utf-8") == text


def test_write_takes_the_project_named_through_a_link(history, project, tmp_path):
    release, _ = installed()
    config(project, OLD)
    write_old(project, "a.py")
    link = tmp_path / "link"
    try:
        link.symlink_to(project, target_is_directory=True)
    except OSError:
        pytest.skip("this platform does not let the test create symlinks")
    for named in (str(link), str(project.resolve()) + os.sep):
        config(project, OLD)
        write_old(project, "a.py")
        result = legesher(
            "migrate", named, "--lang", LANGUAGE, "--to", release, "--write"
        )
        assert result.exit_code == 0, (named, result.output)
        assert entry(project) == release


def test_a_config_write_that_fails_part_way_leaves_the_config(
    history, project, monkeypatch
):
    release, _ = installed()
    path = config(project, OLD)
    before = path.read_bytes()
    write_old(project, "a.py")

    def full_disk(_data):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("legesher.config.dump_config", full_disk)
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 1
    assert path.read_bytes() == before
    assert not list(path.parent.glob(".*.legesher-write"))


def test_a_conflict_in_a_file_already_moved_says_so(print_history, project):
    release, words, old_print = print_history
    config(project, OLD)
    path = project / "a.py"
    path.write_text(
        TokenTranslator.from_language_pack(LANGUAGE).translate_code("print(1)\n"),
        encoding="utf-8",
    )
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release)
    assert result.exit_code == 1
    assert f"run again with --from {release}" in result.output


@pytest.mark.skipif(os.name == "nt", reason="file modes and links")
def test_the_config_keeps_its_mode_and_link_and_a_read_only_one_is_refused(
    history, project, tmp_path
):
    import stat

    release, _ = installed()
    shared = tmp_path / "shared.yml"
    path = config(project, OLD)
    shared.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(shared)
    shared.chmod(0o600)
    write_old(project, "a.py")
    result = legesher("migrate", ".", "--lang", LANGUAGE, "--to", release, "--write")
    assert result.exit_code == 0, result.output
    assert path.is_symlink()
    assert stat.S_IMODE(shared.stat().st_mode) == 0o600
    assert entry(project) == release

    path.unlink()
    config(project, OLD)
    a = write_old(project, "a.py")
    before = a.read_bytes()
    path.chmod(0o444)
    try:
        refused = legesher(
            "migrate", ".", "--lang", LANGUAGE, "--to", release, "--write"
        )
    finally:
        path.chmod(0o644)
    assert refused.exit_code == 1
    assert a.read_bytes() == before
    assert entry(project) == OLD
