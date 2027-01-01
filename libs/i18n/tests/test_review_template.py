"""The review template's hidden metadata line and the review-pin check (CORE-1702).

One module serves three callers: the generator stamps the line, the future
markdown parser reads it back, and the pull-request check refuses a review
whose pin names a version that does not exist. The values on the line are the
only version strings a review carries, so the parse must be exact and every
refusal must name what it refused.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

import pytest

from legesher_i18n.intake.review_template import (
    FORMAT_VERSION,
    MAX_LINE,
    READ_FORMATS,
    ReviewTemplateError,
    TemplateMetadata,
    check_review_pin,
    code_span,
    first_line,
    known_pack_versions,
    known_pins_from_template,
    parse_metadata_line,
    printable,
    render_metadata_line,
    review_file_name,
    review_folder,
    split_lines,
)
from legesher_i18n.script_policy import BIDI_CONTROLS
from tests.timing import assert_within

ROOT = Path(__file__).resolve().parents[3]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
REGISTRY = json.loads(
    (ROOT / "libs" / "i18n" / "legesher_i18n" / "languages.json").read_text(
        encoding="utf-8"
    )
)["languages"]

#: A format 1 line, the shape the reviews copied before CORE-3137 carry. The
#: format 2 line is pinned by the tests after the format 1 ones.
SI = TemplateMetadata(
    format=1,
    pack="legesher-i18n-python-si",
    pack_version="0.0.3",
    python="3.14",
    code="si",
    bcp47="si",
    digest="0123456789ab",
)


def test_metadata_line_round_trips() -> None:
    line = render_metadata_line(SI)
    assert line.startswith("<!-- legesher-review-template format=1 ")
    assert line.endswith(" -->")
    assert parse_metadata_line(line + "\n# Sinhala\n") == SI


def test_kit_version_names_pack_version_python_and_digest() -> None:
    assert (
        SI.kit_version
        == "reference-md/legesher-i18n-python-si@0.0.3+py3.14#0123456789ab"
    )


def test_parse_refuses_a_file_without_the_line() -> None:
    with pytest.raises(ReviewTemplateError, match="first line"):
        parse_metadata_line("# Sinhala review\n")


def test_parse_names_a_missing_field() -> None:
    line = render_metadata_line(SI).replace(" bcp47=si", "")
    with pytest.raises(ReviewTemplateError, match="bcp47"):
        parse_metadata_line(line)


def test_parse_refuses_an_unknown_format_version() -> None:
    line = render_metadata_line(SI).replace("format=1", "format=99")
    with pytest.raises(ReviewTemplateError, match="format=`99`"):
        parse_metadata_line(line)


def test_the_generator_stamps_format_2_and_the_reader_reads_both() -> None:
    assert FORMAT_VERSION == 2
    assert READ_FORMATS == (1, 2)
    current = TemplateMetadata(**{**SI.__dict__, "format": FORMAT_VERSION})
    line = render_metadata_line(current)
    assert line.startswith("<!-- legesher-review-template format=2 ")
    assert parse_metadata_line(line) == current
    assert parse_metadata_line(render_metadata_line(SI)).format == 1


def test_a_format_2_kit_version_names_its_format_and_format_1_keeps_its_own() -> None:
    current = TemplateMetadata(**{**SI.__dict__, "format": 2})
    assert (
        current.kit_version
        == "reference-md/format-2/legesher-i18n-python-si@0.0.3+py3.14#0123456789ab"
    )
    assert SI.kit_version.startswith("reference-md/legesher-i18n-python-si@")


@pytest.mark.parametrize("value", ["0", "3", "02", "2.0", "two"])
def test_parse_refuses_every_format_it_does_not_read(value: str) -> None:
    line = render_metadata_line(SI).replace("format=1", f"format={value}")
    with pytest.raises(ReviewTemplateError, match="reads format=1 and format=2"):
        parse_metadata_line(line)


def test_pin_accepts_a_known_version() -> None:
    problems = check_review_pin(
        SI,
        known_versions={"0.0.2", "0.0.3"},
        python_versions={"3.10", "3.11", "3.12", "3.13", "3.14"},
        registry_entry=REGISTRY["si"],
    )
    assert problems == []


def test_pin_refuses_a_version_that_never_existed() -> None:
    meta = TemplateMetadata(**{**SI.__dict__, "pack_version": "0.0.9"})
    problems = check_review_pin(
        meta,
        known_versions={"0.0.2", "0.0.3"},
        python_versions={"3.10", "3.14"},
        registry_entry=REGISTRY["si"],
    )
    assert any("0.0.9" in p and "legesher-i18n-python-si" in p for p in problems), (
        problems
    )


def test_pin_refuses_a_python_version_the_pack_has_no_file_for() -> None:
    meta = TemplateMetadata(**{**SI.__dict__, "python": "3.9"})
    problems = check_review_pin(
        meta,
        known_versions={"0.0.3"},
        python_versions={"3.10", "3.14"},
        registry_entry=REGISTRY["si"],
    )
    assert any("3.9" in p for p in problems), problems


def test_pin_refuses_a_bcp47_that_disagrees_with_the_registry() -> None:
    meta = TemplateMetadata(**{**SI.__dict__, "bcp47": "si-LK"})
    problems = check_review_pin(
        meta,
        known_versions={"0.0.3"},
        python_versions={"3.14"},
        registry_entry=REGISTRY["si"],
    )
    assert any("si-LK" in p for p in problems), problems


def test_pin_refuses_a_code_the_registry_does_not_have() -> None:
    problems = check_review_pin(
        SI, known_versions={"0.0.3"}, python_versions={"3.14"}, registry_entry=None
    )
    assert any("si" in p and "registry" in p for p in problems), problems


def test_known_pack_versions_reads_pyproject_and_changelog() -> None:
    # Read without git, so a shallow checkout and a full one give one answer:
    # the release pyproject.toml states today, and the 0.0.2 and 0.0.1 the
    # stamped CHANGELOG lists.
    pyproject = (PACKS_DIR / "si" / "pyproject.toml").read_text(encoding="utf-8")
    (current,) = re.findall(r'^version = "([^"]+)"$', pyproject, flags=re.MULTILINE)
    versions = known_pack_versions(PACKS_DIR / "si", use_git=False)
    assert versions == {current, "0.0.2", "0.0.1"}
    assert current not in {"0.0.2", "0.0.1"}


@pytest.mark.parametrize("code", sorted(REGISTRY))
def test_review_folder_is_the_bcp47_tag(code: str) -> None:
    assert review_folder(code, REGISTRY[code]["bcp47"]) == REGISTRY[code]["bcp47"]


def test_review_file_name_format_1_first_review_and_after_a_bump() -> None:
    assert review_file_name("si", "supunTE", format=1) == "si-supunTE.md"
    assert (
        review_file_name("si", "supunTE", pack_version="0.0.4", format=1)
        == "si-supunTE-0.0.4.md"
    )
    assert review_file_name("zh-Hans", "madiedgar", format=1) == "zh-Hans-madiedgar.md"


def test_review_file_name_format_2_carries_the_version_first() -> None:
    assert review_file_name("si", "supunTE", "0.0.4") == "si-v0.0.4-supunTE.md"
    assert (
        review_file_name("zh-Hans", "rev-2-ana9", "0.1.0", format=2)
        == "zh-Hans-v0.1.0-rev-2-ana9.md"
    )
    with pytest.raises(ValueError, match="pack version"):
        review_file_name("si", "supunTE", format=2)


def test_parse_tolerates_a_byte_order_mark() -> None:
    assert parse_metadata_line("\ufeff" + render_metadata_line(SI)) == SI


def test_parse_refuses_a_duplicated_field() -> None:
    line = render_metadata_line(SI).replace(
        "pack_version=0.0.3", "pack_version=0.0.3 pack_version=9.9.9"
    )
    with pytest.raises(ReviewTemplateError, match="pack_version"):
        parse_metadata_line(line)


def test_known_pack_versions_reads_the_git_history_of_pyproject(tmp_path: Path) -> None:
    import subprocess

    pack = tmp_path / "xx"
    pack.mkdir()
    env = {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
    }
    git = ["git", "-C", str(tmp_path)]
    subprocess.run([*git, "init", "-q"], check=True, env=env)
    for version in ("0.0.1", "0.0.2", "0.0.3"):
        (pack / "pyproject.toml").write_text(
            f'[project]\nname = "legesher-i18n-python-xx"\nversion = "{version}"\n',
            encoding="utf-8",
        )
        subprocess.run([*git, "add", "xx/pyproject.toml"], check=True, env=env)
        subprocess.run([*git, "commit", "-q", "-m", version], check=True, env=env)
    # No CHANGELOG.md at all: the earlier bumps exist only in git.
    assert known_pack_versions(pack) == {"0.0.1", "0.0.2", "0.0.3"}
    assert known_pack_versions(pack, use_git=False) == {"0.0.3"}


# --- the pin index where no pack tree exists (CORE-2508) ---------------------


def _git(cwd: Path, *args: str) -> None:
    import subprocess

    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def test_pins_from_a_template_outside_git_are_its_own_line(tmp_path: Path) -> None:
    template = tmp_path / "si.md"
    template.write_text(
        (PACKS_DIR / "si" / "REFERENCE.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    versions, pythons = known_pins_from_template(template)
    meta = parse_metadata_line(template.read_text(encoding="utf-8"))
    assert (versions, pythons) == ({meta.pack_version}, {meta.python})


def test_pins_from_a_template_include_every_pin_its_history_carried(
    tmp_path: Path,
) -> None:
    text = (PACKS_DIR / "si" / "REFERENCE.md").read_text(encoding="utf-8")
    meta = parse_metadata_line(text)
    old = text.replace(
        f"pack_version={meta.pack_version}", "pack_version=0.0.1", 1
    ).replace(f"python={meta.python}", "python=3.12", 1)
    _git(tmp_path, "init", "-q")
    template = tmp_path / "si.md"
    template.write_text(old, encoding="utf-8")
    _git(tmp_path, "add", "si.md")
    _git(tmp_path, "commit", "-q", "-m", "old pin")
    template.write_text(text, encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "new pin")
    versions, pythons = known_pins_from_template(template)
    assert versions == {"0.0.1", meta.pack_version}
    assert pythons == {"3.12", meta.python}
    assert known_pins_from_template(template, use_git=False) == (
        {meta.pack_version},
        {meta.python},
    )


def test_templates_at_takes_the_path_literally_never_as_a_glob(tmp_path: Path) -> None:
    from legesher_i18n.intake.review_template import ReviewTemplateError, templates_at

    _git(tmp_path, "init", "-q")
    (tmp_path / "reference").mkdir()
    (tmp_path / "reference" / "si.md").write_text("template\n", encoding="utf-8")
    _git(tmp_path, "add", "reference/si.md")
    _git(tmp_path, "commit", "-q", "-m", "template")
    assert templates_at(tmp_path, "HEAD", "reference/si.md") == ["template\n"]
    for pattern in ("reference/s?.md", "reference/*.md", "reference/[s]i.md"):
        with pytest.raises(ReviewTemplateError):
            templates_at(tmp_path, "HEAD", pattern)


def test_a_template_that_is_not_utf_8_is_named_inside_a_code_span(
    tmp_path: Path,
) -> None:
    from legesher_i18n.intake.review_template import ReviewTemplateError, templates_at

    name = "reference/x`y @legesher-probe.md"
    _git(tmp_path, "init", "-q")
    (tmp_path / "reference").mkdir()
    (tmp_path / name).write_bytes(b"\xff\xfe")
    _git(tmp_path, "add", name)
    _git(tmp_path, "commit", "-q", "-m", "template")
    with pytest.raises(ReviewTemplateError) as caught:
        templates_at(tmp_path, "HEAD", name)
    assert str(caught.value).startswith(f"``{name}`` at ")
    assert " is not UTF-8: " in str(caught.value)


# --- the first line is a contributor's -------------------------------------------
#
# The line is read in a pull-request check before anyone has looked at the
# file, and before the check knows who wrote it.

_PREFIX = "<!-- legesher-review-template"
#: Each under :data:`MAX_LINE`, so the patterns read all of it.
HOSTILE_FIRST_LINES = {
    "spaces-after-the-prefix": _PREFIX + " " * 4000,
    "tabs-after-the-prefix": _PREFIX + "\t" * 4000,
    "no-break-spaces-after-the-prefix": _PREFIX + "\u00a0" * 4000,
    "spaces-then-a-word": _PREFIX + " " * 4000 + "x",
    "spaces-inside-a-closed-line": _PREFIX + " format=1" + " " * 4000 + "x -->",
    "a-name-with-no-equals": _PREFIX + " " + "a" * 4900 + " -->",
    "digits-with-no-equals": _PREFIX + " " + "1" * 4900 + " -->",
    "closers-then-spaces": _PREFIX + " " + "-->  " * 800 + "x",
}


@pytest.mark.parametrize("line", HOSTILE_FIRST_LINES.values(), ids=HOSTILE_FIRST_LINES)
@pytest.mark.timing
def test_a_hostile_first_line_is_refused_in_one_pass(line: str) -> None:
    """The line is read one way only, so the time grows with its length and no faster."""
    assert len(line) <= MAX_LINE
    start = time.perf_counter()
    with pytest.raises(ReviewTemplateError):
        parse_metadata_line(line + "\n# Sinhala\n")
    assert_within((time.perf_counter() - start) * 1000, 20, "a hostile first line")


@pytest.mark.parametrize(
    "change",
    [
        lambda line: line,
        lambda line: line.replace(" -->", "-->"),
        lambda line: line.replace(" -->", " \t  -->  \t"),
        lambda line: line.replace("<!-- ", "<!--"),
        lambda line: line.replace("<!-- ", "<!--\t  "),
        lambda line: line.replace("template ", "template \t "),
        lambda line: line.replace(" python=", "   python="),
        lambda line: line.replace("template ", "template\u00a0"),
        # A file saved with Windows line endings: the line ends in a carriage return.
        lambda line: line + "\r",
    ],
    ids=[
        "as-stamped",
        "no-space-before-the-closer",
        "spaces-around-the-closer",
        "no-space-after-the-opener",
        "spaces-after-the-opener",
        "spaces-after-the-prefix",
        "spaces-between-fields",
        "a-no-break-space-after-the-prefix",
        "a-carriage-return",
    ],
)
def test_the_first_line_reads_the_same_however_it_is_spaced(change) -> None:
    assert parse_metadata_line(change(render_metadata_line(SI)) + "\n# Sinhala\n") == SI


@pytest.mark.parametrize(
    "change",
    [
        lambda line: line.replace("template ", "template"),
        lambda line: line.replace(" -->", ""),
        lambda line: line + " x",
        lambda line: line.replace(" -->", " --> -- >"),
        lambda line: " " + line,
        lambda line: line.replace("<!--", "<!-"),
    ],
    ids=[
        "no-space-after-the-prefix",
        "no-closer",
        "text-after-the-closer",
        "a-broken-closer-last",
        "a-space-first",
        "a-broken-opener",
    ],
)
def test_a_first_line_that_is_not_the_line_is_refused(change) -> None:
    with pytest.raises(ReviewTemplateError, match="not a legesher-review-template"):
        parse_metadata_line(change(render_metadata_line(SI)))


def test_a_value_may_hold_the_closer_and_the_last_closer_ends_the_line() -> None:
    line = render_metadata_line(SI).replace("digest=0123456789ab", "digest=a-->b")
    assert parse_metadata_line(line).digest == "a-->b"


def test_a_field_name_is_read_whole_never_from_its_middle() -> None:
    # ``xformat=2`` is a field named ``xformat``, not a second ``format``.
    line = render_metadata_line(SI).replace(" -->", " xformat=2 -->")
    assert parse_metadata_line(line) == SI


def test_every_repeated_field_is_named_once() -> None:
    line = render_metadata_line(SI).replace(
        " -->", " python=3.13 code=xx code=yy python=3.12 -->"
    )
    with pytest.raises(ReviewTemplateError, match="repeats code, python:"):
        parse_metadata_line(line)


def test_a_first_line_at_the_longest_length_is_read_and_one_longer_is_not() -> None:
    line = render_metadata_line(SI)
    longest = line.replace(" -->", " " * (MAX_LINE - len(line) + 1) + "-->")
    assert len(longest) == MAX_LINE
    assert parse_metadata_line(longest + "\n# Sinhala\n") == SI
    with pytest.raises(ReviewTemplateError) as caught:
        parse_metadata_line(longest.replace(" -->", "  -->") + "\n# Sinhala\n")
    message = str(caught.value)
    assert f"longer than {MAX_LINE} characters" in message
    # Nothing of the line is repeated.
    assert "legesher-i18n-python-si" not in message and len(message) < 200


def test_a_refused_first_line_is_repeated_only_in_part() -> None:
    with pytest.raises(ReviewTemplateError) as caught:
        parse_metadata_line("# Sinhala " + "x" * 2000)
    message = str(caught.value)
    assert "x" * 200 + "...`" in message and "x" * 400 not in message
    # A line of ordinary length is repeated whole.
    with pytest.raises(ReviewTemplateError, match="`# Sinhala review`"):
        parse_metadata_line("# Sinhala review\n")


@pytest.mark.parametrize(
    "value", ["![x](https://example.org/x.png)", "@legesher/maintainers", "<b>3</b>"]
)
def test_a_format_the_reader_does_not_read_is_named_inside_a_code_span(
    value: str,
) -> None:
    line = render_metadata_line(SI).replace("format=1", f"format={value}")
    with pytest.raises(ReviewTemplateError) as caught:
        parse_metadata_line(line)
    assert f"format={code_span(value)};" in str(caught.value)


# --- what a report prints ---------------------------------------------------------

#: Every control character but the line feed and the tab, which a report keeps.
CONTROLS = sorted(
    chr(point)
    for point in range(0x100)
    if unicodedata.category(chr(point)) == "Cc" and chr(point) not in "\n\t"
)
#: Words whose marks and joiners a report must leave as they are: Sinhala with
#: U+200D, Malayalam with U+200C, Devanagari, pointed Hebrew, vocalised Arabic,
#: Thai, CJK.
MARKED_WORDS = [
    "ශ්\u200dරී",
    "അവന്\u200c",
    "छापिए",
    "שָׁלוֹם",
    "اِطْبَعْ",
    "พิมพ์",
    "打印",
]


def test_the_controls_are_every_one_unicode_has_but_the_two_kept() -> None:
    # C0 and C1, and DEL, less the two a report keeps.
    assert len(CONTROLS) == 32 + 1 + 32 - 2
    assert {"\x1b", "\x07", "\x00", "\x7f", "\x9b", "\r"} <= set(CONTROLS)


@pytest.mark.parametrize(
    "char", [*CONTROLS, *sorted(BIDI_CONTROLS)], ids=lambda char: f"U+{ord(char):04X}"
)
def test_a_control_or_direction_character_is_printed_as_its_code_point(
    char: str,
) -> None:
    name = f"U+{ord(char):04X}"
    assert printable(f"හොත්{char}x") == f"හොත්{name}x"
    span = code_span(f"හොත්{char}x")
    # A line-break control is a space in a code span, as a line feed is.
    assert char not in span and (name in span or span == "`හොත් x`")


@pytest.mark.parametrize("word", MARKED_WORDS)
def test_a_word_keeps_its_marks_and_joiners(word: str) -> None:
    assert printable(word) == word
    assert code_span(word) == f"`{word}`"


def test_line_feeds_and_tabs_stay_and_text_without_controls_is_returned_as_it_is() -> (
    None
):
    text = "| a |\tb\n| c |\n"
    assert printable(text) is text
    assert printable("a\x1b[2Jb\n\u202ec") == "aU+001B[2Jb\nU+202Ec"


# --- what a line is (CORE-3137) -------------------------------------------------------------
#
# The check reads a review from the working tree and the import reads it from a
# commit. Both split it here, as GitHub's page does.

LINE_ENDS = {
    "line-feed": "\n",
    "carriage-return-line-feed": "\r\n",
    "carriage-return": "\r",
}
#: Three lines a word of each script stands on, joiners and marks included.
THREE_LINES = ["ශ්\u200dරී", "שָׁלוֹם", "พิมพ์ 打印"]


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_every_line_ending_github_draws_ends_a_line(end: str) -> None:
    text = end.join(THREE_LINES)
    assert split_lines(text) == THREE_LINES
    assert split_lines(text + end) == [*THREE_LINES, ""]
    assert first_line(text) == THREE_LINES[0]


def test_line_endings_may_be_mixed_and_a_pair_is_one_ending() -> None:
    assert split_lines("a\r\nb\rc\nd\n\re") == ["a", "b", "c", "d", "", "e"]


@pytest.mark.parametrize(
    "char",
    ["\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"],
    ids=lambda char: f"U+{ord(char):04X}",
)
def test_a_character_github_does_not_end_a_line_at_ends_none(char: str) -> None:
    # ``str.splitlines`` would break at each of these; the page does not.
    text = f"ක{char}ඛ"
    assert len(text.splitlines()) == 2
    assert split_lines(text) == [text] and first_line(text) == text


def test_the_lines_and_the_first_line_leave_out_a_byte_order_mark() -> None:
    assert split_lines("\ufeffa\nb") == ["a", "b"] and first_line("\ufeffa\nb") == "a"
    assert split_lines("") == [""] and first_line("") == ""


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_the_metadata_line_is_read_whatever_ends_it(end: str) -> None:
    line = render_metadata_line(SI)
    assert parse_metadata_line(f"{line}{end}# a heading{end}") == SI
    # A second line is never read as part of the first.
    with pytest.raises(ReviewTemplateError, match="is not a .* metadata line"):
        parse_metadata_line(f"not the line{end}{line}{end}")


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_pins_from_a_template_are_read_whatever_ends_its_first_line(
    end: str, tmp_path: Path
) -> None:
    template = tmp_path / "si.md"
    template.write_bytes(f"{render_metadata_line(SI)}{end}# x{end}".encode())
    assert known_pins_from_template(template, use_git=False) == (
        {SI.pack_version},
        {SI.python},
    )
