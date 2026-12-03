"""Code inside an f-string's braces, and the note CPython 3.10 and 3.11 print.

From CPython 3.12 the tokenizer hands the code inside ``{...}`` over as
tokens, and Legesher localizes it like any other code. On 3.10 and 3.11 an
f-string is one string token, so that code is left as written. The rule is
that it is localized on 3.12 and later; the older interpreters say so in a
note instead of leaving the author with a bare ``NameError``.

Each test states both sides, so the same suite holds the rule on every
interpreter the packages support.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from click.testing import CliRunner

from legesher.cli.main import cli
from legesher.fstring_fields import (
    READS_FSTRINGS_AS_ONE_STRING,
    field_words,
)
from legesher_core import TokenTranslator
from legesher_i18n.language_registry import (
    get_active_language_codes,
    get_language_name,
)

LANGUAGES = sorted(code for code in get_active_language_codes() if code != "en")


def _rendering(language: str, english: str) -> str | None:
    """The pack's word for an English builtin, when it has its own."""
    word = TokenTranslator.from_language_pack(language).mapper.get_builtin(english)
    return word if word and word != english else None


def _run(command: str, args: list[str], **kwargs):
    return CliRunner().invoke(cli, [command, *args], **kwargs)


# -- the words inside the braces of one f-string literal ----------------------


@pytest.mark.parametrize(
    ("literal", "expected"),
    [
        ('f"{len(x)} items"', ["len", "x"]),
        ('f"{{len}} is not code"', []),
        ('f"no fields here"', []),
        ('"{len} in a plain string"', []),
        ("f\"{d['len']} quoted\"", ["d"]),
        ('f"{x.len} after a dot"', ["x"]),
        ('f"{value:e} a format letter"', ["value"]),
        ('f"{value!r:>10}"', ["value"]),
        ('f"{a if b else c}"', ["a", "if", "b", "else", "c"]),
        ('rf"{len(x)}\\d"', ["len", "x"]),
        ('F"""first\n{len(x)}\n"""', ["len", "x"]),
        ('f"{x:{width}}"', ["x"]),
        ('f"{len(x) = }"', ["len", "x"]),
        # The name of a keyword argument is kept as written by the engine.
        ('f"{f(id=2)}"', ["f"]),
        ('f"{f(a == b)}"', ["f", "a", "b"]),
        # A named escape is a character, not a field; in a raw literal it is.
        ('f"\\N{not sign} {len(x)}"', ["len", "x"]),
        ('rf"\\N{not}"', ["not"]),
        # Not looked into: an f-string nested in the braces of another.
        ("f\"{f'{len(x)}'}\"", ["f"]),
        # Words that carry combining marks or a joiner are one word each.
        ('f"{लंबाई(मान)}"', ["लंबाई", "मान"]),
        ('f"{ความยาว(ค่า)}"', ["ความยาว", "ค่า"]),
        ('f"{طُول(قيمة)}"', ["طُول", "قيمة"]),
        ('f"{දිග(අගය)}"', ["දිග", "අගය"]),
    ],
)
def test_field_words_are_the_code_words_inside_the_braces(
    literal: str, expected: list[str]
) -> None:
    assert [word for _, word in field_words(literal)] == expected


def test_field_words_report_where_each_word_starts() -> None:
    literal = 'f"ab {len(x)}"'

    assert field_words(literal) == [(6, "len"), (10, "x")]


# -- localizing from English --------------------------------------------------


@pytest.mark.parametrize("language", LANGUAGES)
def test_localizing_reads_the_code_inside_an_f_string_on_3_12_and_notes_it_before(
    language: str, tmp_path
) -> None:
    native_len = _rendering(language, "len")
    if native_len is None:
        pytest.skip(f"{language}: len keeps its English spelling")
    source = 'values_1 = [1]\nlabel_1 = f"{len(values_1)} items"\n'
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"

    result = _run(
        "translate", [str(source_file), "--to", language, "--output", str(output_file)]
    )

    assert result.exit_code == 0, result.output
    written = output_file.read_text(encoding="utf-8")
    if READS_FSTRINGS_AS_ONE_STRING:
        assert 'f"{len(values_1)} items"' in written
        assert f"{source_file}:2:14" in result.stderr
        assert "'len'" in result.stderr
        assert f"'{native_len}'" in result.stderr
        assert "Python 3.12" in result.stderr
    else:
        assert f'f"{{{native_len}(values_1)}} items"' in written
        assert result.stderr == ""


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_file_without_code_in_an_f_string_prints_no_note(
    language: str, tmp_path
) -> None:
    source = (
        'label_1 = f"plain text"\n'
        'label_2 = "{len} in a plain string"\n'
        'label_3 = f"{{len}} doubled"\n'
        'label_4 = f"{value_1} only a name"\n'
        "value_1 = 1\n"
    )
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = _run(
        "translate",
        [str(source_file), "--to", language, "--output", str(tmp_path / "o.py")],
    )

    assert result.exit_code == 0, result.output
    assert result.stderr == ""


# -- reading a localized file -------------------------------------------------


#: `legesher run` installs process-wide hooks, so each case is a subprocess.
#: Every pack's words are covered in-process by the translate tests above and
#: below, which call the same finder; these cases prove the run command is
#: wired to it, in one Latin pack and four whose words carry combining marks.
RUN_LANGUAGES = ["es", "ar", "hi", "th", "si"]

CLI = "from legesher.cli.main import cli; cli()"


@pytest.mark.parametrize("language", RUN_LANGUAGES)
def test_running_a_file_written_on_3_12_notes_the_words_it_cannot_read_before(
    language: str, tmp_path
) -> None:
    native_len = _rendering(language, "len")
    assert native_len is not None
    # As a 3.12 or later author's file holds it: the pack's word in the braces.
    source = f'values_1 = [1]\nlabel_1 = f"{{{native_len}(values_1)}} items"\n'
    script = tmp_path / "program.py"
    script.write_text(source, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, "-c", CLI, "run", str(script), "--lang", language],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=tmp_path,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )

    if READS_FSTRINGS_AS_ONE_STRING:
        assert f"{script}:2:14" in result.stderr
        assert f"'{native_len}'" in result.stderr
        assert "'len'" in result.stderr
        assert "Python 3.12" in result.stderr
        assert get_language_name(language) in result.stderr
        assert result.returncode == 1
    else:
        assert result.returncode == 0, result.stderr
        assert "Note:" not in result.stderr


@pytest.mark.parametrize("language", LANGUAGES)
def test_translating_back_notes_the_words_it_cannot_read_before_3_12(
    language: str, tmp_path
) -> None:
    native_len = _rendering(language, "len")
    if native_len is None:
        pytest.skip(f"{language}: len keeps its English spelling")
    source = f'values_1 = [1]\nlabel_1 = f"{{{native_len}(values_1)}} items"\n'
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = _run("translate", [str(source_file), "--from", language, "--to", "en"])

    assert result.exit_code == 0, result.output
    if READS_FSTRINGS_AS_ONE_STRING:
        assert f'f"{{{native_len}(values_1)}} items"' in result.stdout
        assert f"{source_file}:2:14" in result.stderr
        assert f"'{native_len}'" in result.stderr
        assert "'len'" in result.stderr
    else:
        assert 'f"{len(values_1)} items"' in result.stdout
        assert result.stderr == ""


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_packs_word_for_self_inside_an_f_string_is_noted_too(
    language: str, tmp_path
) -> None:
    translator = TokenTranslator.from_language_pack(language)
    native_self = translator.mapper.get_implicit_param("self")
    if not native_self or native_self == "self":
        pytest.skip(f"{language}: self keeps its English spelling")
    source = (
        'class Thing_1:\n    def label_1(self):\n        return f"{self.name_1} item"\n'
    )
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"

    result = _run(
        "translate", [str(source_file), "--to", language, "--output", str(output_file)]
    )

    assert result.exit_code == 0, result.output
    written = output_file.read_text(encoding="utf-8")
    if READS_FSTRINGS_AS_ONE_STRING:
        assert 'f"{self.name_1} item"' in written
        assert f"{source_file}:3:19" in result.stderr
        assert "'self'" in result.stderr
        assert f"'{native_self}'" in result.stderr
    else:
        assert f'f"{{{native_self}.name_1}} item"' in written
        assert result.stderr == ""
