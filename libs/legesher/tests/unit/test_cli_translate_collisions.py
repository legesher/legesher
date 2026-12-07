"""`legesher translate` warns when a name does not survive the trip back.

A name in English source that is spelled like one of the target pack's words
is left alone on the way out and read as that word on the way back: Swedish
writes `in` as `i`, so `for i in range(3)` comes back as `for in in range(3)`.
The command names each such name on stderr, and `--fail-on-collision` turns
the warning into a failure that writes nothing.

Every case takes its colliding name from the pack's own table, for every
active language, so the suite follows the packs as they change.
"""

from __future__ import annotations

import io
import json
import keyword
import os
import subprocess
import sys
import tokenize
from pathlib import Path
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from legesher.cli.main import cli
from legesher.cli.translate import _CollisionCheck
from legesher_core import TokenTranslator
from legesher_core.round_trip import Layer, verify_round_trip
from legesher_core.utils import normalize_newlines
from legesher_i18n import LanguagePackLoader
from legesher_i18n.language_registry import get_active_language_codes
from tests.interpreter_gaps import xfail_if_name_is_fragmented

LANGUAGES = sorted(code for code in get_active_language_codes() if code != "en")


def _english_terms(translator: TokenTranslator) -> set[str]:
    mapper = translator.mapper
    return (
        set(mapper.keyword_map)
        | set(mapper.builtin_map)
        | set(mapper.implicit_param_map)
        | set(keyword.kwlist)
        | set(keyword.softkwlist)
    )


def _colliding_keyword(language: str) -> tuple[str, str]:
    """A name spelled like the pack's rendering of a hard keyword.

    Returns the native spelling and the English keyword it reads as. The
    first hard keyword, in English order, whose rendering is a valid name and
    not an English term itself.
    """
    translator = TokenTranslator.from_language_pack(language)
    english_terms = _english_terms(translator)
    for english, native in sorted(translator.mapper.keyword_map.items()):
        if (
            keyword.iskeyword(english)
            and native not in english_terms
            and native.isidentifier()
        ):
            return native, english
    raise AssertionError(f"{language}: no hard keyword renders as a usable name")


def _colliding_builtin(language: str) -> tuple[str, str] | None:
    """A name spelled like the pack's rendering of a builtin, or None when
    every builtin rendering is also an English term or a keyword rendering."""
    translator = TokenTranslator.from_language_pack(language)
    english_terms = _english_terms(translator)
    keyword_renderings = set(translator.mapper.keyword_map.values())
    for english, native in sorted(translator.mapper.builtin_map.items()):
        if (
            native not in english_terms
            and native not in keyword_renderings
            and native.isidentifier()
        ):
            return native, english
    return None


def _run(args: list[str], **kwargs):
    return CliRunner().invoke(cli, ["translate", *args], **kwargs)


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_pack_keyword_is_named_in_a_warning(
    language: str, tmp_path, request
) -> None:
    name, english = _colliding_keyword(language)
    # No other pack term on either line: on CPython 3.10 and 3.11 a rendering
    # with a combining mark does not come back, which would hide the name.
    source = f"{name} = 1\n{name} += 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"

    result = _run([str(source_file), "--to", language, "--output", str(output_file)])

    assert result.exit_code == 0, result.output
    assert f"{source_file}:1:1" in result.stderr
    assert f"'{name}'" in result.stderr
    assert f"keyword '{english}'" in result.stderr
    assert "2 places" in result.stderr
    assert "does not compile" in result.stderr
    # A warning does not change what is written.
    expected = TokenTranslator.from_language_pack(language).translate_code(
        source, "en", language
    )
    assert output_file.read_text(encoding="utf-8") == expected


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_pack_builtin_is_named_in_a_warning(
    language: str, tmp_path, request
) -> None:
    found = _colliding_builtin(language)
    if found is None:
        pytest.skip(f"{language}: no builtin rendering is free to use as a name")
    name, english = found
    source = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = _run([str(source_file), "--to", language])

    assert result.exit_code == 0, result.output
    assert f"{source_file}:1:1" in result.stderr
    assert f"'{name}'" in result.stderr
    assert f"built-in name '{english}'" in result.stderr
    assert "still compiles" in result.stderr


@pytest.mark.parametrize("language", LANGUAGES)
def test_fail_on_collision_exits_1_and_writes_nothing(
    language: str, tmp_path, request
) -> None:
    name, english = _colliding_keyword(language)
    source = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"

    result = _run(
        [
            str(source_file),
            "--to",
            language,
            "--output",
            str(output_file),
            "--fail-on-collision",
        ]
    )

    assert result.exit_code == 1
    assert f"'{name}'" in result.stderr
    assert f"keyword '{english}'" in result.stderr
    assert not output_file.exists()
    assert "✓" not in result.stdout


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_file_with_no_colliding_name_prints_no_warning(
    language: str, tmp_path
) -> None:
    source = (
        "def add_1(value_1, value_2):\n"
        "    for item_1 in range(3):\n"
        "        print(item_1)\n"
        "    return value_1 + value_2\n"
    )
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"

    result = _run(
        [
            str(source_file),
            "--to",
            language,
            "--output",
            str(output_file),
            "--fail-on-collision",
        ]
    )

    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    assert output_file.exists()


def test_stdin_warning_goes_to_stderr_and_stdout_is_only_the_translation(
    request,
) -> None:
    name, english = _colliding_keyword("hi")
    source = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "hi"], input=source)

    assert result.exit_code == 0, result.output
    expected = TokenTranslator.from_language_pack("hi").translate_code(
        source, "en", "hi"
    )
    assert result.stdout == expected
    assert "<stdin>:1:1" in result.stderr
    assert f"keyword '{english}'" in result.stderr


def test_stdin_fail_on_collision_writes_nothing_to_stdout(request) -> None:
    name, _ = _colliding_keyword("hi")
    source = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "hi", "--fail-on-collision"], input=source)

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "<stdin>:1:1" in result.stderr


def test_directory_warns_per_file_and_still_writes_every_file(
    tmp_path, request
) -> None:
    name, english = _colliding_keyword("th")
    colliding = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, colliding)
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "clean.py").write_text("value_1 = 1\n", encoding="utf-8")
    (source_dir / "colliding.py").write_text(colliding, encoding="utf-8")
    output_dir = tmp_path / "out"

    result = _run([str(source_dir), "--to", "th", "--output", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert f"{source_dir / 'colliding.py'}:1:1" in result.stderr
    assert f"keyword '{english}'" in result.stderr
    assert "clean.py:" not in result.stderr
    assert (output_dir / "clean.py").exists()
    assert (output_dir / "colliding.py").exists()


def test_directory_fail_on_collision_skips_the_file_and_exits_1(
    tmp_path, request
) -> None:
    name, _ = _colliding_keyword("th")
    colliding = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, colliding)
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "clean.py").write_text("value_1 = 1\n", encoding="utf-8")
    (source_dir / "colliding.py").write_text(colliding, encoding="utf-8")
    output_dir = tmp_path / "out"

    result = _run(
        [
            str(source_dir),
            "--to",
            "th",
            "--output",
            str(output_dir),
            "--fail-on-collision",
        ]
    )

    assert result.exit_code == 1
    assert (output_dir / "clean.py").exists()
    assert not (output_dir / "colliding.py").exists()
    assert "1 files failed" in result.stderr


def test_translating_to_english_runs_no_collision_check(tmp_path) -> None:
    """The check covers English source only. Read back, a colliding native
    file gives the same native text again, so the trip shows nothing.

    The English such a file reads as does not compile, and the note that
    names the keyword's word says so (CORE-3053,
    ``test_cli_keyword_names.py``); that note is not this check, and
    ``--fail-on-collision`` does not turn it into an error."""
    name, english = _colliding_keyword("hi")
    source = f"{name} = 1\n"
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = _run(
        [str(source_file), "--from", "hi", "--to", "en", "--fail-on-collision"]
    )

    assert result.exit_code == 0, result.output
    # Exactly the note, and nothing of the collision check. Where the old
    # tokenizer splits the word (tests/interpreter_gaps.py, gap 1) there is
    # no note either.
    tokens = list(tokenize.generate_tokens(io.StringIO(name).readline))
    split = sum(t.type == tokenize.NAME for t in tokens) != 1 or any(
        t.type == tokenize.ERRORTOKEN for t in tokens
    )
    note = (
        f"Warning: {source_file}:1:1: '{name}' is the Hindi word for the keyword "
        f"'{english}', so it cannot be used as a name.\n"
        f"  The English written for {source_file} does not compile.\n"
        f"  A keyword's word is reserved everywhere, as '{english}' is in English "
        "Python. Rename the name.\n"
    )
    assert result.stderr == ("" if split else note)


def _colliding_keywords(language: str, count: int) -> list[tuple[str, str]]:
    """The first ``count`` hard-keyword renderings usable as names."""
    translator = TokenTranslator.from_language_pack(language)
    english_terms = _english_terms(translator)
    found = [
        (native, english)
        for english, native in sorted(translator.mapper.keyword_map.items())
        if keyword.iskeyword(english)
        and native not in english_terms
        and native.isidentifier()
    ]
    assert len(found) >= count, f"{language}: fewer than {count} usable renderings"
    return found[:count]


def _corpus() -> list[tuple[str, str]]:
    """The shared corpus (``libs/core/tests/fixtures/corpus``), each file the
    running interpreter's grammar parses."""
    for parent in Path(__file__).resolve().parents:
        directory = parent / "libs" / "core" / "tests" / "fixtures" / "corpus"
        if directory.is_dir():
            break
    else:
        raise AssertionError("the shared corpus directory was not found")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    return [
        (name, (directory / name).read_text(encoding="utf-8"))
        for name, minimum in sorted(manifest.items())
        if tuple(int(part) for part in minimum.split(".")) <= sys.version_info[:2]
    ]


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_lines_warned_about_are_the_round_trip_checks_collision_lines(
    language: str,
) -> None:
    """One contract, two readers: on the shared corpus the command names
    exactly the lines ``verify_round_trip`` puts in the collision layer."""
    translator = TokenTranslator.from_language_pack(language)
    back = translator.reverse()
    pack = LanguagePackLoader().load(
        language, target="python", version=translator.python_version
    )

    def hop(text, source_lang, target_lang, python_version):
        engine = translator if source_lang == "en" else back
        return engine.translate_code(text, source_lang, target_lang), False

    corpus = _corpus()
    assert corpus
    check = _CollisionCheck(translator, language)
    for name, source in corpus:
        read = normalize_newlines(source)
        report = verify_round_trip(
            read,
            "en",
            language,
            translator.python_version,
            translate=hop,
            pack=pack,
            max_divergences=read.count("\n") + 1,
        )
        expected = {
            divergence.line
            for divergence in report.divergences
            if divergence.layer is Layer.COLLISION
        }

        found = check.find(source, translator.translate_code(source, "en", language))

        lines = {line for item in found.names for line, _ in item.places}
        assert lines == expected, f"{language} {name}"

        result = _run(["--to", language, "--fail-on-collision"], input=source)

        assert result.exit_code == (1 if expected else 0), f"{language} {name}"
        # Before Python 3.12 a corpus file with code inside an f-string also
        # prints a note (CORE-3029), so look for the warning, not any output.
        assert ("Warning:" in result.stderr) == bool(expected), f"{language} {name}"


@pytest.mark.parametrize(
    ("separator", "what"),
    [
        ("\x0c", "a form feed"),
        ("\x0b", "a vertical tab"),
        ("\x1c", "a file separator"),
        ("\u2028", "a line separator"),
    ],
)
def test_a_line_boundary_character_inside_a_string_does_not_hide_a_name(
    separator: str, what: str, request
) -> None:
    """``str.splitlines`` splits on more characters than Python's tokenizer
    does. A name after such a character is still found, on its own line."""
    name, english = _colliding_keyword("th")
    source = f"value_1 = 'a{separator}b'\n{name} = 2\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "th", "--fail-on-collision"], input=source)

    assert result.exit_code == 1, what
    assert "<stdin>:2:1" in result.stderr
    assert f"keyword '{english}'" in result.stderr


def test_carriage_return_line_endings_do_not_hide_a_name(request) -> None:
    name, english = _colliding_keyword("hi")
    source = f"{name} = 1\r{name} += 1\r"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "hi", "--fail-on-collision"], input=source)

    assert result.exit_code == 1
    assert "<stdin>:1:1" in result.stderr
    assert "2 places" in result.stderr
    assert f"keyword '{english}'" in result.stderr


def test_windows_line_endings_alone_are_not_a_collision() -> None:
    result = _run(
        ["--to", "hi", "--fail-on-collision"], input="value_1 = 1\r\nvalue_2 = 2\r\n"
    )

    assert result.exit_code == 0, result.output
    assert result.stderr == ""


def test_a_byte_order_mark_does_not_shift_the_column(tmp_path, request) -> None:
    name, _ = _colliding_keyword("hi")
    source = f"\ufeff{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = _run([str(source_file), "--to", "hi"])

    assert f"{source_file}:1:1:" in result.stderr


def test_two_names_on_one_line_are_both_named(request) -> None:
    (first, first_english), (second, second_english) = _colliding_keywords("th", 2)
    source = f"{first}, {second} = 1, 2\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "th"], input=source)

    assert f"'{first}'" in result.stderr and f"'{first_english}'" in result.stderr
    assert f"'{second}'" in result.stderr and f"'{second_english}'" in result.stderr


def test_a_name_inside_a_statement_spread_over_lines_is_placed_on_its_line(
    request,
) -> None:
    name, _ = _colliding_keyword("th")
    source = f"value_1 = [\n    1,\n    {name},\n]\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "th"], input=source)

    assert "<stdin>:3:5:" in result.stderr


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_warning_says_whether_the_english_still_compiles(
    language: str, request
) -> None:
    """``True`` is a keyword that can stand where a name stands, so a name
    spelled like its rendering comes back as English that compiles and means
    something else. The warning reports what was checked, not a guess."""
    translator = TokenTranslator.from_language_pack(language)
    name = translator.mapper.keyword_map.get("True")
    if name is None or name in _english_terms(translator) or not name.isidentifier():
        pytest.skip(f"{language}: the rendering of True is not usable as a name")
    source = f"value_1 = {name}\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", language], input=source)

    assert "keyword 'True'" in result.stderr
    assert "still compiles" in result.stderr
    assert "does not compile" not in result.stderr


def test_fail_on_collision_says_when_an_earlier_output_is_left_in_place(
    tmp_path, request
) -> None:
    name, _ = _colliding_keyword("hi")
    source = f"{name} = 1\n"
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")
    output_file = tmp_path / "out.py"
    output_file.write_text("earlier\n", encoding="utf-8")

    result = _run(
        [
            str(source_file),
            "--to",
            "hi",
            "--output",
            str(output_file),
            "--fail-on-collision",
        ]
    )

    assert result.exit_code == 1
    assert output_file.read_text(encoding="utf-8") == "earlier\n"
    assert "left as it was" in result.stderr


def test_a_directory_run_builds_the_reverse_translator_once(tmp_path) -> None:
    """Structural, not timed: the check reuses one reverse translator, so a
    directory costs one reverse translation per file and nothing per file to
    set up."""
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    for index in range(3):
        (source_dir / f"file_{index}.py").write_text(
            f"value_{index} = {index}\n", encoding="utf-8"
        )
    reverse = TokenTranslator.reverse

    with patch.object(
        TokenTranslator, "reverse", autospec=True, side_effect=reverse
    ) as counted:
        result = _run(
            [str(source_dir), "--to", "sv", "--output", str(tmp_path / "out")]
        )

    assert result.exit_code == 0, result.output
    assert counted.call_count == 1


def test_a_pack_word_that_comes_back_wrong_is_not_reported_as_a_name() -> None:
    """Only a name that went out as written can collide. A pack word the
    forward step translated and the return step gave back as something else
    is a defect of the pack or the engine, and is not put on the author."""
    out = TokenTranslator(keyword_map={"if": "om"}, builtin_map={"print": "visa"})
    check = _CollisionCheck(out, "xx")
    check.back = TokenTranslator(keyword_map={"om": "if"}, builtin_map={"visa": "show"})
    source = "print(1)\n"
    translated = out.translate_code(source, "en", "xx")
    assert translated == "visa(1)\n"

    found = check.find(source, translated)

    assert not found


def test_the_compile_check_keeps_pythons_own_warnings_off_the_terminal(
    tmp_path, request
) -> None:
    """The check compiles what comes back. A warning Python raises while
    doing so (an invalid escape in the author's own string) is not this
    command's to print. Run as the real command, since pytest holds warnings."""
    name, _ = _colliding_keyword("hi")
    source = f'pattern_1 = "\\d+"\n{name} = 1\n'
    xfail_if_name_is_fragmented(request, source)
    source_file = tmp_path / "program.py"
    source_file.write_text(source, encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from legesher.cli.main import cli; cli()",
            "translate",
            str(source_file),
            "--to",
            "hi",
            "--output",
            str(tmp_path / "out.py"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert f"'{name}'" in result.stderr
    assert "SyntaxWarning" not in result.stderr
    assert "invalid escape" not in result.stderr


def test_source_that_never_compiled_is_not_said_to_stop_compiling(request) -> None:
    name, english = _colliding_keyword("th")
    source = f"value_1 = 1 +\n{name} = 2\n"
    xfail_if_name_is_fragmented(request, source)

    result = _run(["--to", "th"], input=source)

    assert f"keyword '{english}'" in result.stderr
    assert "does not compile" not in result.stderr
    assert "still compiles" not in result.stderr


def test_a_file_too_deep_to_compile_is_reported_not_crashed_on(request) -> None:
    translator = TokenTranslator.from_language_pack("es")
    name = translator.mapper.keyword_map["True"]
    source = "value_1 = " + "+".join(["1"] * 60000) + f"\nvalue_2 = {name}\n"

    result = _run(["--to", "es"], input=source)

    assert result.exit_code == 0, result.output[-300:]
    assert f"'{name}'" in result.stderr
    assert "Unexpected error" not in result.stderr
