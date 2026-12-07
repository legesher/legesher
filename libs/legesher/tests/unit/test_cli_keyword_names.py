"""A localized file that uses a keyword's word as a name says which word (CORE-3053).

A pack word is exactly as reserved as the English word it stands for, so a
hard keyword's word cannot be a name: Swedish ``i`` is ``in``. A file that
uses one as a name reads as English that does not compile. ``legesher run``
names the word after Python's error, and ``legesher translate`` into
English names it in a warning and still writes the file.

The word comes from each active pack's own keyword table: the first hard
keyword, in English order, whose word is a valid name and not an English
term itself. The localized file holds no other pack word, so on CPython
3.10 and 3.11 only a word the tokenizer splits (gap 1) is out of reach,
and that case is a strict xfail.

``legesher run`` installs process-wide hooks, so it runs in a subprocess.
"""

from __future__ import annotations

import keyword
import os
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher.cli.main import cli
from legesher_core import TokenTranslator
from legesher_i18n.language_registry import get_active_language_codes, get_language_name
from tests.interpreter_gaps import xfail_if_name_is_fragmented

LANGUAGES = sorted(code for code in get_active_language_codes() if code != "en")

#: The console script's body (see test_cli_run.py).
CLI = "from legesher.cli.main import cli; cli()"


def _keyword_word(language: str) -> tuple[str, str]:
    """The pack's word for a hard keyword that English source can hold as a
    name, and the keyword."""
    translator = TokenTranslator.from_language_pack(language)
    mapper = translator.mapper
    english_terms = (
        set(mapper.keyword_map)
        | set(mapper.builtin_map)
        | set(mapper.implicit_param_map)
        | set(keyword.kwlist)
        | set(keyword.softkwlist)
    )
    for english, native in sorted(mapper.keyword_map.items()):
        if (
            keyword.iskeyword(english)
            and native not in english_terms
            and native.isidentifier()
        ):
            return native, english
    raise AssertionError(f"{language}: no hard keyword's word can be a name")


def _localized(language: str) -> tuple[str, str, str]:
    """A localized file that uses the word as a name, the word, the keyword."""
    word, english = _keyword_word(language)
    return f"{word} = 1\n{word} += 1\n", word, english


def _named(label: str, word: str, english: str, language: str) -> str:
    name = get_language_name(language)
    return (
        f"{label}:1:1: '{word}' is the {name} word for the keyword '{english}', "
        "so it cannot be used as a name."
    )


def _warning(label: str, word: str, english: str, language: str) -> str:
    """Exactly what ``legesher translate`` prints for one such file."""
    return (
        f"Warning: {_named(label, word, english, language)}\n"
        f"  The English written for {label} does not compile.\n"
        f"  A keyword's word is reserved everywhere, as '{english}' is in English "
        "Python. Rename the name.\n"
    )


def _run_script(
    tmp_path: Path, script: Path, *args: str
) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(
        [sys.executable, "-c", CLI, "run", str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        env=env,
        check=False,
    )


def _translate(args: list[str], **kwargs):
    return CliRunner().invoke(cli, ["translate", *args], **kwargs)


@pytest.mark.parametrize("language", LANGUAGES)
def test_run_names_the_keywords_word_used_as_a_name(language, tmp_path, request):
    source, word, english = _localized(language)
    xfail_if_name_is_fragmented(request, source)
    script = tmp_path / "programa.py"
    script.write_text(source, encoding="utf-8")
    result = _run_script(tmp_path, script, "--lang", language)
    assert result.returncode == 1
    lines = result.stderr.splitlines()
    assert f"legesher: {_named(str(script), word, english, language)}" in lines
    assert (
        f"  A keyword's word is reserved everywhere, as '{english}' is in English "
        "Python. Rename the name."
    ) in lines
    # After Python's own report of the error, never instead of it.
    assert lines[0].startswith("  ")
    assert lines.index(f"legesher: {_named(str(script), word, english, language)}") > 0


@pytest.mark.parametrize("language", LANGUAGES)
def test_translate_to_english_warns_and_still_writes(language, tmp_path, request):
    source, word, english = _localized(language)
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "programa.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "program_en.py"
    result = _translate(
        [
            str(source_file),
            "--from",
            language,
            "--to",
            "en",
            "--output",
            str(output_file),
        ]
    )
    assert result.exit_code == 0, result.output
    # Exactly the note, once: nothing more on stderr.
    assert result.stderr == _warning(str(source_file), word, english, language)
    assert output_file.read_text(encoding="utf-8") == f"{english} = 1\n{english} += 1\n"


def test_translate_to_english_names_the_file_in_a_directory(tmp_path, request):
    language = LANGUAGES[0]
    source, word, english = _localized(language)
    xfail_if_name_is_fragmented(request, source)
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "clean.py").write_text("x = 1\n", encoding="utf-8")
    (folder / "named.py").write_text(source, encoding="utf-8")
    result = _translate(
        [
            str(folder),
            "--from",
            language,
            "--to",
            "en",
            "--output",
            str(tmp_path / "out"),
        ]
    )
    assert result.exit_code == 0, result.output
    assert result.stderr == _warning(str(folder / "named.py"), word, english, language)


def test_translate_to_english_sets_a_byte_order_mark_aside(tmp_path, request):
    # The engine leaves a word glued to the mark as written, so the name on
    # line 2 is the first that reads as the keyword; the check must see the
    # same lines Python does once the mark is set aside.
    language = LANGUAGES[0]
    _, word, english = _localized(language)
    source = f"zqx = 1\n{word} = 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "programa.py"
    source_file.write_text("\ufeff" + source, encoding="utf-8")
    result = _translate([str(source_file), "--from", language, "--to", "en"])
    assert result.exit_code == 0, result.output
    assert f"Warning: {source_file}:2:1: '{word}' is the " in result.stderr


def test_translate_to_english_from_stdin_names_stdin(request):
    language = LANGUAGES[0]
    source, word, english = _localized(language)
    xfail_if_name_is_fragmented(request, source)
    result = _translate(["--from", language, "--to", "en"], input=source)
    assert result.exit_code == 0, result.output
    assert result.stderr == _warning("<stdin>", word, english, language)


#: Errors where no keyword's word is used as a name.
ORDINARY_ERRORS = (
    "for zqk in range(3)\n    print(zqk)\n",
    "zqx = 1\nif (zqx > 0)\n    print(zqx)\n",
    "for zqk in range(3):\n    print(zqk)\nbreak\n",
    "zqx = 1\nreturn (zqx)\n",
)


def _missing_colon(language: str) -> str:
    """A missing colon, in the pack's own words."""
    native = TokenTranslator.from_language_pack(language).translate_code(
        ORDINARY_ERRORS[0]
    )
    assert isinstance(native, str)
    return native


@pytest.mark.parametrize("language", LANGUAGES)
def test_an_ordinary_syntax_error_gets_no_keyword_note_from_translate(
    language, tmp_path
):
    translator = TokenTranslator.from_language_pack(language)
    for number, source in enumerate(ORDINARY_ERRORS):
        script = tmp_path / f"programa{number}.py"
        script.write_text(translator.translate_code(source), encoding="utf-8")
        translated = _translate([str(script), "--from", language, "--to", "en"])
        assert translated.exit_code == 0, translated.output
        assert "word for the keyword" not in translated.stderr, (
            source,
            translated.stderr,
        )


def test_an_ordinary_syntax_error_gets_no_keyword_note_from_run(tmp_path):
    # Every pack is covered in-process by the test above and by
    # libs/core/tests/unit/test_keyword_names.py; one subprocess shows run
    # prints Python's error and nothing more.
    language = LANGUAGES[0]
    script = tmp_path / "programa.py"
    script.write_text(_missing_colon(language), encoding="utf-8")
    result = _run_script(tmp_path, script, "--lang", language)
    assert result.returncode == 1
    assert result.stderr.splitlines()[0].startswith("  ")
    assert "word for the keyword" not in result.stderr


def test_translate_from_english_prints_no_keyword_note(tmp_path):
    # The other direction is the collision warning's (CORE-3022), not this.
    language = LANGUAGES[0]
    word, _ = _keyword_word(language)
    source_file = tmp_path / "program.py"
    source_file.write_text(f"{word} = 1\n", encoding="utf-8")
    result = _translate([str(source_file), "--to", language])
    assert "so it cannot be used as a name" not in result.stderr
