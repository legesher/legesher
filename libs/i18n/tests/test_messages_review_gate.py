"""The check on a filled-in messages review file (CORE-3232).

Every case starts from a pack's own messages template, rendered from the
pack's files the way the check renders it, and edits it the way a reviewer
does. The languages come from the registry and the pack tree, the signs from
the words review's table, the hidden direction characters from the pack rule:
nothing here is a list typed by hand, except the sample sentences, which are
in scripts that carry combining marks or joiners.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher_i18n.cli import cli
from legesher_i18n.intake import messages_gate as mg
from legesher_i18n.intake import messages_template as mt
from legesher_i18n.intake.review_parser import RESPONSES, UNANSWERED
from legesher_i18n.intake.review_template import (
    ReviewTemplateError,
    messages_review_file_name,
    review_file_name,
)
from legesher_i18n.pack_messages import (
    FORBIDDEN_BIDI,
    PLACEHOLDER,
    entry_problem,
    message_fingerprint,
    messages_structure_errors,
    used_placeholders,
)
from legesher_i18n.script_policy import ZWJ, ZWNJ, policy_for
from legesher_i18n.surface_validation import allowed_scripts_for
from tests.review_fixtures import CODES, PACKS_DIR, REGISTRY, pinned, reference_text
from tests.messages_review_fixtures import (
    AUTHOR,
    BLUE,
    GREEN,
    LATIN,
    LTR,
    NON_LATIN,
    ONE_PER_SCRIPT,
    PURPLE,
    RED,
    RTL,
    SAMPLES,
    WITH_MESSAGES,
    WITH_SAMPLE,
    YELLOW,
    another,
    check,
    clean,
    fill,
    filler,
    named,
    only,
    own_cell,
    path_for,
    rows,
    template,
    with_names,
)


# ---------------------------------------------------------------------------
# The lists the tests run over
# ---------------------------------------------------------------------------


def test_the_registry_and_the_pack_tree_drive_the_tests():
    assert len(WITH_MESSAGES) > 40
    assert "ar" in RTL and "fr" in LTR and "fr" in LATIN
    assert len(RTL) > 1 and len(NON_LATIN) > 10 and len(ONE_PER_SCRIPT) > 10
    assert {script for _, script in WITH_SAMPLE} == set(SAMPLES)
    assert len(RESPONSES) == 5 and len(FORBIDDEN_BIDI) == 12


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_fill_helper_changes_only_what_it_is_told_to(code):
    text = template(code)[0]
    assert fill(text, default=(UNANSWERED, None, "")) == text
    unanswered = [cells[4] for _, cells in mg._message_rows(text.split("\n"))]
    assert unanswered == [UNANSWERED] * len(rows(code))


# ---------------------------------------------------------------------------
# The template the check reads against
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_check_renders_the_file_the_generator_committed(code):
    committed = (PACKS_DIR / code / "MESSAGES.md").read_text(encoding="utf-8")
    assert template(code)[0] == committed, f"{code}: rendered template differs"
    meta = mt.parse_metadata_line(committed)
    assert meta.pack_version in template(code)[1] and meta.python in template(code)[2]


@pytest.mark.parametrize("code", ["ar", "fr"])
def test_the_pack_this_install_serves_is_the_one_in_the_tree(code):
    assert "ar" in RTL and "fr" in LTR
    assert mg.pack_messages_template(code)[0] == template(code)[0]


def test_a_language_with_no_pack_or_no_messages_cannot_be_rendered(tmp_path):
    without = sorted(set(CODES) - set(WITH_MESSAGES))
    assert without, "the registry is expected to hold a pack with no messages"
    for code in without:
        with pytest.raises(ReviewTemplateError, match="carries no error messages"):
            mg.pack_messages_template(code, packs_root=PACKS_DIR)
    with pytest.raises(ReviewTemplateError, match="no language pack"):
        mg.pack_messages_template(WITH_MESSAGES[0], packs_root=tmp_path)


def test_the_columns_and_roles_are_the_templates():
    text = template(WITH_MESSAGES[0])[0]
    header = next(line for line in text.split("\n") if line.startswith("| Key |"))
    assert len(mg._raw_cells(header)) == mg._COLUMNS
    assert mg._raw_cells(header)[5] == mt.OWN_COLUMN
    assert set(mg.WARNED_MARK_ROLES) <= {role for role, _, _ in mt._MARK_ROLES}


# ---------------------------------------------------------------------------
# A file with nothing wrong
# ---------------------------------------------------------------------------


def answered(code: str) -> str:
    """Every message answered, each of the five signs used with what it needs."""
    note = filler(code)
    answers = {}
    for position in range(len(rows(code))):
        answers[position] = (
            (GREEN, None, ""),
            (YELLOW, None, note),
            (BLUE, own_cell(code, another(code, position)), ""),
            (RED, None, f"#harmful {note}"),
            (PURPLE, None, note),
            (GREEN, own_cell(code, another(code, position)), f"#formal {note}"),
        )[position % 6]
    return fill(template(code)[0], answers)


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_fully_answered_file_passes_with_no_warning(code):
    report = check(code, answered(code))
    assert report.findings == [], report.to_markdown()
    assert report.passed
    total = len(rows(code))
    assert report.counts["message"] == total and report.counts["unanswered"] == 0
    assert report.counts["sentence"] == len(range(2, total, 6)) + len(
        range(5, total, 6)
    )
    assert (
        report.counts["endorsement"]
        + report.counts["preference"]
        + report.counts["flag"]
        + report.counts["unsure"]
        == total
    )
    assert report.pin == mt.parse_metadata_line(template(code)[0]).kit_version
    assert "**Passes.** No failing messages." in report.to_markdown()
    assert "####" not in report.to_markdown()


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_sentence_the_check_accepts_is_one_a_pack_could_carry(code):
    """The sentences of a file that passes go through the pack's own two rules."""
    assert check(code, answered(code)).passed
    seen = 0
    for (_, cells), row in zip(
        mg._message_rows(answered(code).split("\n")), rows(code), strict=True
    ):
        sentence = mg._own_sentence(cells[5])
        if not sentence:
            continue
        seen += 1
        entry = {"text": sentence, "src": message_fingerprint(row.english)}
        assert messages_structure_errors({"cpython": {row.key: entry}}) == []
        assert (
            entry_problem(
                entry,
                template_en=row.english,
                placeholders=used_placeholders(row.english),
            )
            is None
        )
    assert seen > 10


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_an_untouched_template_fails_on_every_message_and_names_each(code):
    report = check(code, template(code)[0])
    assert not report.passed
    assert [(f.check, f.severity) for f in report.findings] == [
        ("response", "fail")
    ] * len(rows(code))
    for finding, row in zip(report.findings, rows(code), strict=True):
        assert finding.key == row.key
        assert mg.code_span(row.english) in finding.detail
        assert UNANSWERED in finding.detail and GREEN in finding.detail
    assert report.counts["unanswered"] == len(rows(code))


# ---------------------------------------------------------------------------
# Each failure alone on an otherwise clean file
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize(
    ("cell", "says"),
    [
        (UNANSWERED, "not answered yet"),
        ("", "not answered yet"),
        ("endorse", "write the sign, not the name"),
        ("Flag", "write the sign, not the name"),
        (f"{GREEN}{RED}", "type the sign only"),
        ("yes", "is not a Response tag"),
        (f"{GREEN} flag", "Keep one sign"),
        (f"{UNANSWERED} endorse", "means not answered yet"),
    ],
)
def test_a_response_that_is_not_one_sign_fails(code, cell, says):
    position = with_names(code)
    report = check(code, fill(template(code)[0], {position: (cell, None, "")}))
    finding = only(report, "response")
    named(report, code, position)
    assert says in finding.detail, finding.detail
    assert "Suggested" not in report.to_markdown()
    assert "word you would teach" not in report.to_markdown()


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("tag", list(RESPONSES))
def test_each_of_the_five_signs_is_an_answer(code, tag):
    position = with_names(code)
    answer = (RESPONSES[tag], own_cell(code, another(code, position)), filler(code))
    assert check(code, fill(template(code)[0], {position: answer})).findings == []


def _placeholder_cases(code: str, position: int) -> dict[str, tuple[str, str, str]]:
    """Sentence, what the report must say and the name it must show, per defect."""
    row = rows(code)[position]
    name = PLACEHOLDER.search(row.text).group(1)
    local = re.search(r"[^\W\d_]+", filler(code)).group()
    sentence = another(code, position)
    return {
        "dropped": (sentence.replace(f"{{{name}}}", ""), "leaves out", name),
        "added": (f"{sentence} {{{local}}}", "which the English does not", local),
        "renamed": (
            sentence.replace(f"{{{name}}}", f"{{{local}}}"),
            "leaves out",
            name,
        ),
        "braces removed": (sentence.replace(f"{{{name}}}", name), "leaves out", name),
    }


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("defect", ["dropped", "added", "renamed", "braces removed"])
@pytest.mark.parametrize("sign", [GREEN, BLUE])
def test_a_sentence_that_changes_the_names_in_braces_fails(code, defect, sign):
    position = with_names(code)
    sentence, says, name = _placeholder_cases(code, position)[defect]
    text = fill(template(code)[0], {position: (sign, own_cell(code, sentence), "")})
    finding = only(check(code, text), "names-in-braces")
    named(check(code, text), code, position)
    assert says in finding.detail and mg.code_span("{" + name + "}") in finding.detail
    if defect == "renamed":
        local = re.search(r"[^\W\d_]+", filler(code)).group()
        assert mg.code_span("{" + local + "}") in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_sentence_a_pack_could_not_carry_fails(code):
    position = with_names(code)
    sentence = another(code, position) + "\x07"
    text = fill(template(code)[0], {position: (GREEN, own_cell(code, sentence), "")})
    finding = only(check(code, text), "sentence")
    assert "U+0007" in finding.detail


@pytest.mark.parametrize("code", [*RTL, "fr"])
@pytest.mark.parametrize("point", sorted(FORBIDDEN_BIDI))
@pytest.mark.parametrize("column", [mt.OWN_COLUMN, "Comments"])
def test_a_hidden_direction_character_fails_wherever_a_reviewer_writes(
    code, point, column
):
    position = with_names(code)
    sentence, comment = another(code, position), filler(code)
    if column == "Comments":
        comment = comment[:2] + chr(point) + comment[2:]
    else:
        sentence = sentence[:2] + chr(point) + sentence[2:]
    text = fill(
        template(code)[0], {position: (GREEN, own_cell(code, sentence), comment)}
    )
    finding = only(check(code, text), "direction")
    named(check(code, text), code, position)
    assert f"U+{point:04X}" in finding.detail and f"`{column}`" in finding.detail
    assert unicodedata.name(chr(point)) in finding.detail


@pytest.mark.parametrize("code", WITH_MESSAGES)
@pytest.mark.parametrize("joiner", [ZWJ, ZWNJ], ids=["ZWJ", "ZWNJ"])
def test_a_joiner_is_not_a_direction_character(code, joiner):
    position = with_names(code)
    sentence = another(code, position)
    sentence = sentence[:1] + joiner + sentence[1:]
    text = fill(
        template(code)[0],
        {position: (GREEN, own_cell(code, sentence), filler(code) + joiner)},
    )
    report = check(code, text)
    assert report.passed and report.findings == [], report.to_markdown()


def test_the_languages_that_need_a_joiner_are_among_those_tried():
    needing = [code for code in WITH_MESSAGES if policy_for(code).allowed_format_chars]
    assert {ZWJ, ZWNJ} <= {
        ch for code in needing for ch in policy_for(code).allowed_format_chars
    }


#: The legend's "Also fill in": the answer that lacks what its sign needs.
ALSO_FILL_IN = {
    "endorse + note": ((YELLOW, None, ""), "needs the limit in `Comments`"),
    "prefer another": (
        (BLUE, None, ""),
        f"needs the sentence you would show in `{mt.OWN_COLUMN}`",
    ),
    "flag": ((RED, None, ""), "needs the reason in `Comments`"),
    "unsure": ((PURPLE, None, ""), "needs the reason in `Comments`"),
}


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("tag", list(ALSO_FILL_IN))
def test_a_sign_without_what_it_needs_fails(code, tag):
    position = with_names(code)
    answer, says = ALSO_FILL_IN[tag]
    report = check(code, fill(template(code)[0], {position: answer}))
    finding = only(report, "also-fill-in")
    named(report, code, position)
    assert says in finding.detail and RESPONSES[tag] in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("comment", ["\u200b", "&nbsp;", "<!-- later -->", "\u200e"])
def test_a_comment_that_shows_nothing_is_no_comment(code, comment):
    """The words review's rule for an empty Comments cell, reused."""
    position = with_names(code)
    report = check(code, fill(template(code)[0], {position: (PURPLE, None, comment)}))
    checks = {finding.check for finding in report.findings}
    assert "also-fill-in" in checks and not report.passed


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("tag", [tag for tag in RESPONSES if tag != "flag"])
def test_the_flag_only_hashtag_fails_on_any_other_sign(code, tag):
    position = with_names(code)
    answer = (
        RESPONSES[tag],
        own_cell(code, another(code, position)),
        f"#harmful {filler(code)}",
    )
    report = check(code, fill(template(code)[0], {position: answer}))
    finding = only(report, "also-fill-in")
    assert "#harmful" in finding.detail and RED in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("tag", list(RESPONSES))
def test_a_sentence_that_repeats_the_packs_is_no_other_sentence(code, tag):
    position = with_names(code)
    repeat = own_cell(code, rows(code)[position].text)
    report = check(
        code,
        fill(template(code)[0], {position: (RESPONSES[tag], repeat, filler(code))}),
    )
    if tag in ("prefer another", "flag"):
        finding = only(report, "also-fill-in")
        assert "repeats the sentence already in the pack" in finding.detail
    else:
        finding = only(report, "note", "note")
        assert "read as no other sentence" in finding.detail
    assert report.counts["sentence"] == 0


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_change_of_capital_letter_or_of_a_marks_width_is_another_sentence(code):
    """The words review folds case and width to compare words; a sentence is compared exactly."""
    changed = 0
    for position, row in enumerate(rows(code)):
        for sentence in (
            row.text[:1].swapcase() + row.text[1:],
            unicodedata.normalize("NFKC", row.text),
        ):
            if sentence == row.text or "{" in sentence[:1]:
                continue
            changed += 1
            text = fill(
                template(code)[0], {position: (BLUE, own_cell(code, sentence), "")}
            )
            report = check(code, text)
            assert report.passed and report.counts["sentence"] == 1, (
                report.to_markdown()
            )
            assert "also-fill-in" not in {finding.check for finding in report.findings}
    if not changed:
        pytest.skip(f"no {code} sentence has a cased first letter or a wide mark")


def test_some_pack_has_cased_sentences_and_some_pack_has_wide_marks():
    cased = [
        c
        for c in WITH_MESSAGES
        if any(r.text[:1].swapcase() != r.text[:1] for r in rows(c))
    ]
    wide = [
        c
        for c in WITH_MESSAGES
        if any(unicodedata.normalize("NFKC", r.text) != r.text for r in rows(c))
    ]
    assert len(cased) > 20 and wide, (len(cased), wide)


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_hashtag_is_not_a_sentence(code):
    position = with_names(code)
    report = check(code, fill(template(code)[0], {position: (GREEN, "#formal", "")}))
    finding = only(report, "also-fill-in")
    assert "a hashtag" in finding.detail and "`Comments`" in finding.detail


# ---------------------------------------------------------------------------
# The structure a reviewer leaves alone
# ---------------------------------------------------------------------------


def _edit_row(code: str, position: int, change) -> str:
    """The clean file with one message row's cells changed by *change*."""
    out, seen = [], -1
    for line in clean(code).split("\n"):
        cells = mg._raw_cells(line) if line.startswith("| `") else []
        if len(cells) == 7 and mg._KEY_CELL_RE.fullmatch(cells[0]):
            seen += 1
            if seen == position:
                changed = change(list(cells))
                out += [changed] if isinstance(changed, str) else changed
                continue
        out.append(line)
    return "\n".join(out)


def _line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize(
    ("column", "name"),
    list(enumerate(mg._FIXED_COLUMNS))[1:],
    ids=mg._FIXED_COLUMNS[1:],
)
def test_a_changed_fixed_cell_fails_and_says_what_it_must_read(code, column, name):
    position = with_names(code)

    def change(cells):
        cells[column] = cells[column] + " x"
        return _line(cells)

    report = check(code, _edit_row(code, position, change))
    finding = only(report, "structure")
    assert f"the {name} cell was changed" in finding.detail
    assert finding.key == rows(code)[position].key


def _renormalized() -> list[tuple[str, int]]:
    """``(code, row)`` for each pack with a sentence an editor could rewrite to NFD."""
    cases = []
    for code in WITH_MESSAGES:
        for position, row in enumerate(rows(code)):
            if unicodedata.normalize("NFD", row.cells[2]) != row.cells[2]:
                cases.append((code, position))
                break
    return cases


RENORMALIZED = _renormalized()


def test_the_packs_decide_where_renormalization_is_tried():
    scripts = set().union(
        *(allowed_scripts_for(code) or set() for code, _ in RENORMALIZED)
    )
    assert len(RENORMALIZED) > 10 and len(scripts - {"Latin"}) > 3, scripts


@pytest.mark.parametrize(("code", "position"), RENORMALIZED)
def test_a_cell_an_editor_renormalized_is_named_as_that(code, position):
    """A pack sentence rewritten to another normal form is an edit, said kindly."""

    def change(cells):
        cells[2] = unicodedata.normalize("NFD", cells[2])
        return _line(cells)

    report = check(code, _edit_row(code, position, change))
    finding = only(report, "structure")
    named(report, code, position)
    assert "differs from the template only in Unicode normalization" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_missing_row_fails_by_key_and_english(code):
    position = with_names(code)
    report = check(code, _edit_row(code, position, lambda cells: []))
    finding = only(report, "structure")
    named(report, code, position)
    assert "missing from the file" in finding.detail
    assert f"line {rows(code)[position].line}" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_repeated_row_fails(code):
    position = with_names(code)
    report = check(code, _edit_row(code, position, lambda cells: [_line(cells)] * 2))
    finding = only(report, "structure")
    assert "more often than in the template" in finding.detail
    assert finding.key == rows(code)[position].key


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_an_added_row_fails(code):
    position = with_names(code)

    def change(cells):
        extra = list(cells)
        extra[0] = "`NameError.made_up_here`"
        return [_line(cells), _line(extra)]

    report = check(code, _edit_row(code, position, change))
    finding = only(report, "structure")
    assert finding.key == "NameError.made_up_here"
    assert "not a message of this template" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_an_unescaped_pipe_in_a_comment_fails_and_says_how_to_write_it(code):
    position = with_names(code)

    def change(cells):
        cells[6] = f"{filler(code)} | {filler(code)}"
        return _line(cells)

    finding = only(check(code, _edit_row(code, position, change)), "structure")
    assert (
        "8 cells where the template has 7" in finding.detail
        and "`\\|`" in finding.detail
    )

    def escaped(cells):
        cells[6] = f"{filler(code)} \\| {filler(code)}"
        return _line(cells)

    assert check(code, _edit_row(code, position, escaped)).findings == []


def test_a_key_with_two_wordings_is_matched_row_by_row():
    """Both rows of a reworded message are read, each against its own wording."""
    code = next(
        code
        for code in WITH_MESSAGES
        if len({row.key for row in rows(code)}) < len(rows(code))
    )
    keys = [row.key for row in rows(code)]
    twice = next(key for key in keys if keys.count(key) > 1)
    first, second = (index for index, key in enumerate(keys) if key == twice)
    assert check(code, clean(code)).findings == []
    report = check(code, fill(template(code)[0], {second: (UNANSWERED, None, "")}))
    finding = only(report, "response")
    assert rows(code)[second].applies_to in finding.detail
    assert mg.code_span(rows(code)[second].english) in finding.detail
    report = check(code, _edit_row(code, first, lambda cells: []))
    finding = only(report, "structure")
    assert mg.code_span(rows(code)[first].english) in finding.detail
    assert rows(code)[first].applies_to in finding.detail


def _first_line(code: str, change) -> str:
    first, rest = clean(code).split("\n", 1)
    return change(first) + "\n" + rest


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda line: line.replace(" bcp47=", " note=mine bcp47="), "carries note"),
        (lambda line: line.replace(" bcp47=", " mine bcp47="), "not a name=value"),
        (lambda line: re.sub(r" digest=\S+", "", line), "missing digest"),
        (lambda line: re.sub(r"( python=\S+)", r"\1\1", line), "repeats python"),
        (lambda line: line.replace("format=1", "format=9"), "format=9"),
        (
            lambda line: line.replace(mt.METADATA_PREFIX, "legesher-review-template"),
            "is not a",
        ),
        (lambda line: "# " + line, "is not a"),
    ],
    ids=[
        "unknown field",
        "stray word",
        "missing field",
        "repeated field",
        "format",
        "words line",
        "no line",
    ],
)
def test_a_first_line_that_does_not_parse_fails_at_line_1(code, change, says):
    report = check(code, _first_line(code, change))
    finding = only(report, "structure")
    assert finding.detail.startswith("line 1:") and says in finding.detail
    assert finding.key is None and report.pin is None


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_first_line_that_is_not_the_templates_fails(code):
    stale = "0" * 12
    report = check(
        code,
        _first_line(code, lambda line: re.sub(r"digest=\S+", f"digest={stale}", line)),
    )
    finding = only(report, "structure")
    meta = mt.parse_metadata_line(template(code)[0])
    assert (
        mg.code_span(stale) in finding.detail
        and mg.code_span(meta.digest) in finding.detail
    )
    assert "exact template it was copied from" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_pack_version_the_pack_never_carried_fails_the_pin(code):
    """The words review's pin rule: a version nothing ever pinned is refused."""
    text = _first_line(
        code, lambda line: re.sub(r"pack_version=\S+", "pack_version=9.9.9", line)
    )
    meta = mt.parse_metadata_line(text)
    path = f"reviews/{meta.bcp47}/" + messages_review_file_name(
        meta.bcp47, AUTHOR, "9.9.9"
    )
    report = check(code, text, path=path)
    assert [(f.check, f.severity) for f in report.findings] == [
        ("structure", "fail"),
        ("pin", "fail"),
    ]
    assert "has no version `9.9.9`" in report.findings[1].detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_second_template_line_fails(code):
    for extra in (
        template(code)[0].split("\n")[0],
        reference_text("fr").split("\n")[0],
    ):
        report = check(code, clean(code) + "\n" + extra + "\n")
        finding = only(report, "structure")
        assert "a second review template line" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_changed_table_header_fails(code):
    text = clean(code).replace(f"| {mt.OWN_COLUMN} |", "| Mine |", 1)
    finding = only(check(code, text), "structure")
    assert "a table header differs" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("replacement", ["", "| Clef |", "|Key|"])
def test_a_missing_table_header_fails(code, replacement):
    header = next(ln for ln in clean(code).split("\n") if ln.startswith("| Key |"))
    changed = header.replace("| Key |", replacement, 1) if replacement else ""
    finding = only(check(code, clean(code).replace(header, changed, 1)), "structure")
    assert "table headers starting" in finding.detail


def test_a_line_too_long_to_read_fails_at_once():
    code = "fr"
    position = with_names(code)
    text = fill(template(code)[0], {position: (GREEN, None, "a" * mg.MAX_LINE)})
    number = next(
        n for n, ln in enumerate(text.split("\n"), 1) if len(ln) > mg.MAX_LINE
    )
    finding = only(check(code, text), "structure")
    assert finding.detail.startswith(f"line {number}: ")
    longest = max(
        len(ln) for each in WITH_MESSAGES for ln in template(each)[0].split("\n")
    )
    assert longest * 5 < mg.MAX_LINE


def test_the_email_pattern_reads_a_long_run_once():
    """No match may start inside a run, or a long run is read once per letter."""
    assert mg._EMAIL_RE.findall("write to a.b+c@example.org, please") == [
        "a.b+c@example.org"
    ]
    assert mg._EMAIL_RE.match("aaaa@example.org", 1) is None


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("position", [0, -1])
def test_the_first_and_the_last_row_are_missed_too(code, position):
    position %= len(rows(code))
    report = check(code, _edit_row(code, position, lambda cells: []))
    assert "missing from the file" in only(report, "structure").detail
    named(report, code, position)


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("first", ["made.up", "`madeup`", "", "traceback.header"])
def test_a_row_with_no_message_key_is_never_dropped_silently(code, first):
    text = clean(code).rstrip("\n") + f"\n| {first} | x | y | z | {UNANSWERED} | | |\n"
    finding = only(check(code, text), "structure")
    assert f"line {len(text.splitlines())}: " in finding.detail
    assert "not a message key in backticks" in finding.detail


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_a_row_in_a_code_fence_is_not_an_answer(code):
    key = f"| `{rows(code)[0].key}` |"
    row = next(ln for ln in clean(code).split("\n") if ln.startswith(key))
    text = f"{clean(code)}\n```\n{row}\n| made.up | x |\n```\n"
    assert check(code, text).findings == []


def test_a_finding_gives_the_line_it_is_on():
    code = "fr"
    lines = clean(code).split("\n")
    position = with_names(code)
    report = check(code, fill(template(code)[0], {position: (UNANSWERED, None, "")}))
    key = f"| `{rows(code)[position].key}` |"
    line = next(n for n, ln in enumerate(lines, start=1) if ln.startswith(key))
    assert f"(line {line})" in only(report, "response").detail
    second = check(code, "\n".join([*lines, lines[0]]))
    assert only(second, "structure").detail.startswith(f"line {len(lines) + 1}: ")


def test_an_indented_changed_header_is_compared():
    text = clean("fr").replace("| Key |", " | Key |", 1)
    assert "a table header differs" in only(check("fr", text), "structure").detail


def test_a_byte_order_mark_does_not_change_which_check_reads_the_file():
    words_name = "reviews/fr/fr-v0.1.0-someone.md"
    for mark in ("", "\ufeff"):
        assert mg.review_file_kind(mark + clean("fr"), words_name) == (
            mg.MESSAGES,
            None,
        )


@pytest.mark.parametrize("closing", ["", " x", " -->"])
def test_a_first_line_of_spaces_is_read_once(closing):
    """Cubic before: 5,000 spaces took over a minute."""
    line = f"<!-- {mt.METADATA_PREFIX} " + " " * 200_000 + "x" + closing
    with pytest.raises(ReviewTemplateError):
        mt.parse_metadata_line(line)


# ---------------------------------------------------------------------------
# Where the file sits and whose name it carries
# ---------------------------------------------------------------------------


def _names(code: str) -> dict[str, tuple[str, str]]:
    meta = mt.parse_metadata_line(template(code)[0])
    tag, version = meta.bcp47, meta.pack_version
    good = messages_review_file_name(tag, AUTHOR, version)
    return {
        "another account": (
            f"reviews/{tag}/" + messages_review_file_name(tag, "someone-else", version),
            "was opened by",
        ),
        "another version": (
            f"reviews/{tag}/" + messages_review_file_name(tag, AUTHOR, "9.9.9"),
            "names pack version",
        ),
        "a words review name": (
            f"reviews/{tag}/" + review_file_name(tag, AUTHOR, version),
            "is a words review's",
        ),
        "a format 1 name": (f"reviews/{tag}/{tag}-{AUTHOR}.md", "is not where"),
        "another folder": (f"reviews/zz/{good}", "is not where"),
        "no folder": (good, "is not where"),
        "deeper": (f"reviews/{tag}/mine/{good}", "is not where"),
    }


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize("case", list(_names("fr")))
def test_a_file_in_the_wrong_place_or_under_another_name_fails(code, case):
    path, says = _names(code)[case]
    finding = only(check(code, clean(code), path=path), "submitter")
    assert says in finding.detail and mg.code_span(path) in finding.detail
    assert path_for(code) in finding.detail, "the report says where the file belongs"


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_the_name_is_matched_to_the_author_whatever_its_case(code):
    assert check(code, clean(code), author=AUTHOR.upper()).findings == []
    hyphens = "a-b-c"
    assert (
        check(code, clean(code), path=path_for(code, hyphens), author=hyphens).findings
        == []
    )


# ---------------------------------------------------------------------------
# Which check reads a file
# ---------------------------------------------------------------------------

#: Account names that look most like the messages mark.
LOOKALIKE_USERS = (
    "messages",
    "messages-v1",
    "messages-v0",
    "x-messages-v2",
    "v1-messages",
)


@pytest.mark.parametrize("code", CODES)
def test_a_words_review_is_never_read_as_a_messages_review(code):
    tag = REGISTRY[code]["bcp47"]
    words = reference_text(code)
    version = pinned(code, "pack_version")
    for user in (AUTHOR, *LOOKALIKE_USERS):
        for name in (
            review_file_name(tag, user, version),
            review_file_name(tag, user, format=1),
            review_file_name(tag, user, version, format=1),
        ):
            assert mg.review_file_kind(words, f"reviews/{tag}/{name}") == (
                mg.WORDS,
                None,
            ), name
            assert mg.review_file_kind("# no line\n", f"reviews/{tag}/{name}") == (
                mg.WORDS,
                None,
            ), name


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_messages_review_is_never_read_as_a_words_review(code):
    tag = REGISTRY[code]["bcp47"]
    text = template(code)[0]
    for user in (AUTHOR, *LOOKALIKE_USERS):
        for name in (
            path_for(code, user),
            f"reviews/{tag}/" + review_file_name(tag, user, "0.0.1"),
        ):
            assert mg.review_file_kind(text, name) == (mg.MESSAGES, None), name
        assert (
            mg.review_file_kind("# no line\n", path_for(code, user))[0] == mg.MESSAGES
        )


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_name_and_a_first_line_that_disagree_fail_by_name(code):
    path = path_for(code)
    kind, problem = mg.review_file_kind(reference_text(code), path)
    assert kind == mg.WORDS and problem is not None
    assert mg.code_span(path) in problem and "named as a messages review" in problem
    # The other way round is the messages check's own name rule.
    tag = REGISTRY[code]["bcp47"]
    words_name = f"reviews/{tag}/" + review_file_name(
        tag, AUTHOR, pinned(code, "pack_version")
    )
    finding = only(check(code, clean(code), path=words_name), "submitter")
    assert mg.code_span(words_name) in finding.detail and path in finding.detail


# ---------------------------------------------------------------------------
# Right to left
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("code", RTL)
def test_an_answer_counts_with_the_pair_without_it_and_half_deleted(code):
    position = with_names(code)
    sentence = another(code, position)
    cells = {
        "inside the pair": f"{mt.RTL_OPEN} {sentence} {mt.RTL_CLOSE}",
        "tight in the pair": f"{mt.RTL_OPEN}{sentence}{mt.RTL_CLOSE}",
        "pair deleted": sentence,
        "closing part deleted": f"{mt.RTL_OPEN} {sentence}",
        "opening part deleted": f"{sentence} {mt.RTL_CLOSE}",
    }
    for case, cell in cells.items():
        assert mg._own_sentence(cell) == unicodedata.normalize("NFC", sentence), case
        report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
        assert report.findings == [] and report.counts["sentence"] == 1, case


@pytest.mark.parametrize("code", RTL)
def test_the_empty_pair_is_no_sentence(code):
    position = with_names(code)
    assert mg._own_sentence(mt.RTL_EMPTY) == ""
    report = check(code, fill(template(code)[0], {position: (BLUE, None, "")}))
    only(report, "also-fill-in")


@pytest.mark.parametrize("code", RTL)
def test_a_sentence_beside_the_empty_pair_is_read_without_it(code):
    position = with_names(code)
    sentence = another(code, position)
    for cell in (
        f"{mt.RTL_EMPTY} {sentence}",
        f"{sentence} {mt.RTL_EMPTY}",
        f"{mt.RTL_OPEN}{mt.RTL_CLOSE}{sentence}",
    ):
        assert mg._own_sentence(cell) == unicodedata.normalize("NFC", sentence), cell
        report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
        assert report.findings == [] and report.counts["sentence"] == 1, cell


@pytest.mark.parametrize("code", RTL)
def test_a_tag_left_in_the_sentence_fails(code):
    position = with_names(code)
    sentence = another(code, position)
    for cell in (
        f"{mt.RTL_OPEN}{sentence}{mt.RTL_CLOSE} {sentence}",
        f"{sentence} {mt.RTL_OPEN} {sentence}",
        f"{sentence} </DIV> {sentence}",
    ):
        report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
        assert "part of a `<div>` tag" in only(report, "sentence").detail, cell


@pytest.mark.parametrize("code", RTL)
def test_a_code_span_reads_the_same_with_the_pair_and_without(code):
    position = with_names(code)
    span = f"`{rows(code)[position].text}`"
    for cell in (
        span,
        f"{mt.RTL_OPEN} {span} {mt.RTL_CLOSE}",
        f"{mt.RTL_OPEN} {span}",
        f"{span} {mt.RTL_CLOSE}",
    ):
        report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
        assert "repeats the sentence" in only(report, "also-fill-in").detail, cell


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
@pytest.mark.parametrize(
    "nothing", ["-", "&nbsp;", "\u200b", ZWJ, "<!-- later -->", "<br>", "..."]
)
def test_a_cell_that_shows_no_sentence_is_empty(code, nothing):
    position = with_names(code)
    for cell in (nothing, own_cell(code, nothing)):
        text = fill(template(code)[0], {position: (BLUE, cell, "")})
        assert "needs the sentence" in only(check(code, text), "also-fill-in").detail


@pytest.mark.parametrize("code", ["ar", "fr"])
def test_only_a_right_to_left_file_is_told_about_the_pair(code):
    position = with_names(code)
    cell = own_cell(code, another(code, position) + "\u202e")
    report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
    detail = (
        only(report, "direction").detail
        if code == "fr"
        else "".join(f.detail for f in report.findings if f.check == "direction")
    )
    assert ("pair around a sentence" in detail) is (code in RTL)


@pytest.mark.parametrize("code", [c for c in ONE_PER_SCRIPT if c in LATIN] or ["fr"])
def test_a_latin_script_sentence_of_names_and_marks_gets_no_script_warning(code):
    position = with_names(code)
    names = " ".join(
        f"'{{{n}}}'" for n in PLACEHOLDER.findall(rows(code)[position].english)
    )
    text = fill(template(code)[0], {position: (BLUE, names + " !", "")})
    assert check(code, text).findings == []


# ---------------------------------------------------------------------------
# Sentences in scripts with combining marks and joiners
# ---------------------------------------------------------------------------


def _sample_sentence(code: str, script: str, position: int) -> str:
    names = " ".join(
        f"'{{{name}}}'" for name in PLACEHOLDER.findall(rows(code)[position].english)
    )
    return f"{SAMPLES[script]} {names}"


@pytest.mark.parametrize(("code", "script"), WITH_SAMPLE)
def test_a_sentence_with_combining_marks_reads_back_exactly_and_passes(code, script):
    position = with_names(code)
    sentence = _sample_sentence(code, script, position)
    assert (
        any(unicodedata.category(ch) in ("Mn", "Mc", "Cf") for ch in sentence)
        or script == "Han"
    )
    cell = own_cell(code, sentence)
    assert mg._own_sentence(cell) == unicodedata.normalize("NFC", sentence)
    report = check(code, fill(template(code)[0], {position: (BLUE, cell, "")}))
    assert report.findings == [], report.to_markdown()
    assert report.counts["sentence"] == 1 and report.counts["preference"] == 1


@pytest.mark.parametrize(("code", "script"), WITH_SAMPLE)
def test_a_name_in_braces_written_in_the_languages_script_is_a_renamed_name(
    code, script
):
    position = with_names(code)
    name = PLACEHOLDER.search(rows(code)[position].english).group(1)
    local = re.search(r"\w+", SAMPLES[script]).group()
    sentence = _sample_sentence(code, script, position).replace(
        f"{{{name}}}", f"{{{local}}}"
    )
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, sentence), "")})
    finding = only(check(code, text), "names-in-braces")
    assert mg.code_span("{" + name + "}") in finding.detail
    assert mg.code_span("{" + local + "}") in finding.detail


# ---------------------------------------------------------------------------
# The two warnings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("code", NON_LATIN)
def test_a_sentence_with_no_letter_of_the_languages_script_warns(code):
    position = with_names(code)
    english = rows(code)[position].english
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, english), "")})
    report = check(code, text)
    finding = only(report, "script", "warn")
    named(report, code, position)
    for script in allowed_scripts_for(code):
        assert script in finding.detail
    assert report.passed and "#### Warnings" in report.to_markdown()
    assert "#### To fix" not in report.to_markdown()


@pytest.mark.parametrize("code", NON_LATIN)
def test_letters_in_braces_or_in_quotes_are_no_evidence_of_the_script(code):
    """Only the sentence's own words count: a value or a quoted word proves nothing."""
    position = with_names(code)
    row = rows(code)[position]
    local = re.search(r"[^\W\d_]+", filler(code)).group()
    quoted = f"{row.english} '{local}' \"{local}\" `{local}`"
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, quoted), "")})
    only(check(code, text), "script", "warn")
    spoken = f"{row.english} {local}"
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, spoken), "")})
    assert check(code, text).findings == []


@pytest.mark.parametrize("code", LATIN)
def test_a_latin_script_language_never_gets_the_script_warning(code):
    position = with_names(code)
    english = rows(code)[position].english + " also"
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, english), "")})
    assert check(code, text).findings == []


def _mark_cases() -> list[tuple[str, str, str, str]]:
    """``(code, role, Latin mark, the pack's mark)`` wherever the pack never uses the Latin one."""
    cases = []
    for code in WITH_MESSAGES:
        marks = mt.sentence_marks(
            mg.load_messages_view(code, packs_root=PACKS_DIR).rows
        )
        used = {ch for _, _, local in marks for ch in local}
        cases += [
            (code, role, mark, local[0])
            for role, mark, local in marks
            if role in mg.WARNED_MARK_ROLES and local and mark not in used
        ]
    return cases


MARK_CASES = _mark_cases()


def _row_with_mark(code: str, mark: str) -> int:
    """A message whose pack sentence uses *mark* after a word and away from any name in braces."""

    def between_words(text: str) -> bool:
        return any(
            char == mark
            and index
            and mg._wordish(text[index - 1])
            and text[index + 1 : index + 2] not in tuple("{'\"`")
            for index, char in enumerate(text)
        )

    return next(
        position for position, row in enumerate(rows(code)) if between_words(row.text)
    )


def test_the_warned_marks_are_the_comma_the_semicolon_and_the_question_mark():
    """A full stop or a colon is never warned about, whatever the pack uses."""
    own_stop = []
    for code in WITH_MESSAGES:
        marks = mt.sentence_marks(
            mg.load_messages_view(code, packs_root=PACKS_DIR).rows
        )
        warned = {mark for role, mark, _ in marks if role in mg.WARNED_MARK_ROLES}
        assert warned == set(",;?"), code
        used = {ch for _, _, local in marks for ch in local}
        own_stop += [
            (code, mark)
            for role, mark, local in marks
            if role not in mg.WARNED_MARK_ROLES and local and mark not in used
        ]
    assert len({code for code, _ in own_stop}) > 3, own_stop
    for code, mark in own_stop:
        position = with_names(code)
        word = re.search(r"[^\W\d_]+", filler(code)).group()
        sentence = f"{another(code, position)} {word}{mark} {word}"
        text = fill(template(code)[0], {position: (BLUE, own_cell(code, sentence), "")})
        assert check(code, text).findings == [], (code, mark)


def test_the_packs_decide_where_the_punctuation_warning_can_fire():
    assert len({code for code, *_ in MARK_CASES}) > 4
    assert {role for _, role, *_ in MARK_CASES} == set(mg.WARNED_MARK_ROLES)
    assert all(ord(local) > 127 or local != mark for _, _, mark, local in MARK_CASES)
    assert not [case for case in MARK_CASES if case[0] in ("fr", "es")]


@pytest.mark.parametrize(("code", "role", "mark", "local"), MARK_CASES)
def test_a_latin_mark_where_the_pack_uses_its_own_warns(code, role, mark, local):
    position = _row_with_mark(code, local)
    sentence = rows(code)[position].text.replace(local, mark)
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, sentence), "")})
    report = check(code, text)
    finding = only(report, "punctuation", "warn")
    named(report, code, position)
    assert role.lower() in finding.detail
    assert (
        mg.code_span(mark) in finding.detail and mg.code_span(local) in finding.detail
    )
    assert report.passed


@pytest.mark.parametrize(("code", "role", "mark", "local"), MARK_CASES)
def test_a_mark_that_touches_a_name_in_braces_or_sits_in_code_does_not_warn(
    code, role, mark, local
):
    position = with_names(code)
    row = rows(code)[position]
    name = PLACEHOLDER.search(row.text).group(1)
    for sentence in (
        another(code, position).replace(f"{{{name}}}", f"{{{name}}}{mark}"),
        another(code, position).replace(f"{{{name}}}", f"{mark}{{{name}}}"),
        another(code, position).replace(f"{{{name}}}", f"'{{{name}}}'{mark}"),
        f"{another(code, position)} '{mark}'",
        f"{another(code, position)} 'a{mark} b'",
        f"{another(code, position)} `a{mark} b`",
    ):
        text = fill(template(code)[0], {position: (BLUE, own_cell(code, sentence), "")})
        assert check(code, text).findings == [], sentence


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_packs_own_sentences_draw_no_warning(code):
    """The rules never warn about what the pack already ships."""
    answers = {
        position: (GREEN, own_cell(code, f"{row.text} {filler(code)}"), "")
        for position, row in enumerate(rows(code))
    }
    assert check(code, fill(template(code)[0], answers)).findings == []


@pytest.mark.parametrize("code", ONE_PER_SCRIPT)
def test_an_email_address_in_comments_warns(code):
    position = with_names(code)
    answer = (YELLOW, None, f"{filler(code)} someone@example.org")
    report = check(code, fill(template(code)[0], {position: answer}))
    finding = only(report, "privacy", "warn")
    assert mg.code_span("someone@example.org") in finding.detail


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------


def test_the_report_puts_problems_first_and_warnings_under_their_own_heading():
    code = MARK_CASES[0][0]
    mark, local = MARK_CASES[0][2], MARK_CASES[0][3]
    bad, warned = with_names(code), _row_with_mark(code, local)
    assert bad != warned
    answers = {
        bad: (UNANSWERED, None, ""),
        warned: (
            BLUE,
            own_cell(code, rows(code)[warned].text.replace(local, mark)),
            "",
        ),
    }
    report = check(code, fill(template(code)[0], answers))
    markdown = report.to_markdown()
    assert not report.passed
    assert markdown.index("**Fails.** 1 problem on 1 message") < markdown.index(
        "#### To fix"
    )
    assert markdown.index("#### To fix") < markdown.index("#### Warnings")
    assert "None of these fails the check" in markdown
    fix, warnings = markdown.split("#### Warnings")
    assert "punctuation" not in fix and "response" not in warnings
    data = report.to_dict()
    assert data["kind"] == mg.MESSAGES and data["passed"] is False
    assert {f["severity"] for f in data["findings"]} == {"fail", "warn"}
    json.dumps(data, ensure_ascii=False)


def test_what_a_reviewer_typed_reaches_the_report_inert():
    code = "fr"
    position = with_names(code)
    answers = {position: ("![x](https://example.org/x.png) @someone", None, "")}
    report = check(code, fill(template(code)[0], answers))
    detail = only(report, "response").detail
    assert "`![x](https://example.org/x.png) @someone`" in detail


def test_what_the_first_line_says_reaches_the_report_inert():
    code = "fr"
    image = "![x](https://example.org/x.png)@some-org/team"
    pin = mt.parse_metadata_line(clean(code)).pack_version
    text = clean(code).replace(f"pack_version={pin}", f"pack_version={image}", 1)
    details = [f.detail for f in check(code, text).findings if f.check == "submitter"]
    assert details
    for detail in details:
        assert image in detail
        assert image not in re.sub(r"`[^`]*`", "", detail)


@pytest.mark.parametrize(
    "char", ["\x1b", "\x07", "\x9b", *map(chr, sorted(FORBIDDEN_BIDI))]
)
def test_a_report_prints_no_control_or_direction_character(char):
    code = "ar"
    position = with_names(code)
    answers = {position: (f"{char}[2Jgreen", None, "")}
    report = check(code, fill(template(code)[0], answers))
    only(report, "response")
    for shown in (
        report.to_markdown(),
        json.dumps(report.to_dict(), ensure_ascii=False),
    ):
        assert char not in shown
        assert f"U+{ord(char):04X}[2Jgreen" in shown


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A throwaway in-your-language checkout: the words templates on ``main``, no messages template."""
    root = tmp_path / "in-your-language"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    for code in ("ar", "fr"):
        path = root / "reference" / f"{REGISTRY[code]['bcp47']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(reference_text(code), encoding="utf-8")
    git(root, "add", "reference")
    git(root, "commit", "-q", "-m", "templates")
    return root


def run(repo: Path, relative: str, text: str, *extra: str):
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return CliRunner().invoke(
        cli,
        [
            "check-review-files",
            str(path),
            "--author",
            AUTHOR,
            "--base-ref",
            "main",
            *extra,
        ],
    )


@pytest.mark.parametrize("code", ["ar", "fr"])
def test_the_command_passes_a_fully_answered_file(code, repo, tmp_path):
    """One right-to-left and one left-to-right file, end to end, with nothing to report."""
    assert "ar" in RTL and "fr" in LTR
    report, data = tmp_path / "report.md", tmp_path / "report.json"
    result = run(
        repo,
        path_for(code),
        answered(code),
        "--report",
        str(report),
        "--json-report",
        str(data),
    )
    assert result.exit_code == 0, result.output
    assert f"### Messages review file check: `{path_for(code)}`" in result.output
    assert "**Passes.** No failing messages." in result.output
    assert "####" not in result.output
    assert report.read_text(encoding="utf-8") == result.output.rstrip("\n") + "\n" or (
        report.read_text(encoding="utf-8") in result.output
    )
    (loaded,) = json.loads(data.read_text(encoding="utf-8"))
    assert (
        loaded["kind"] == mg.MESSAGES and loaded["passed"] and loaded["findings"] == []
    )


@pytest.mark.parametrize("code", ["ar", "fr"])
def test_the_command_fails_an_unanswered_file_and_names_the_message(code, repo):
    position = with_names(code)
    text = fill(template(code)[0], {position: (UNANSWERED, None, "")})
    result = run(repo, path_for(code), text)
    assert result.exit_code == 1, result.output
    row = rows(code)[position]
    assert f"`{row.key}`" in result.output and row.english in result.output
    assert "#### To fix" in result.output


def test_the_command_passes_a_file_that_only_draws_a_warning(repo):
    code, _, mark, local = MARK_CASES[0]
    position = _row_with_mark(code, local)
    sentence = rows(code)[position].text.replace(local, mark)
    text = fill(template(code)[0], {position: (BLUE, own_cell(code, sentence), "")})
    result = run(repo, path_for(code), text)
    assert result.exit_code == 0, result.output
    assert "**Passes.**" in result.output and "#### Warnings" in result.output


def test_the_command_reads_a_words_file_with_the_words_check(repo):
    code = "fr"
    tag = REGISTRY[code]["bcp47"]
    name = review_file_name(tag, AUTHOR, pinned(code, "pack_version"))
    result = run(repo, f"reviews/{tag}/{name}", reference_text(code))
    assert result.exit_code == 1
    assert "### Review file check:" in result.output
    assert "Messages review file check" not in result.output
    assert "have no answer yet" in result.output


def test_the_command_fails_a_messages_file_under_a_words_name(repo):
    code = "fr"
    tag = REGISTRY[code]["bcp47"]
    name = review_file_name(tag, AUTHOR, pinned(code, "pack_version"))
    result = run(repo, f"reviews/{tag}/{name}", clean(code))
    assert result.exit_code == 1
    assert "### Messages review file check:" in result.output
    assert "is a words review's" in result.output and path_for(code) in result.output


def test_the_command_fails_a_words_file_under_a_messages_name(repo):
    code = "fr"
    result = run(repo, path_for(code), reference_text(code))
    assert result.exit_code == 1
    assert "named as a messages review" in result.output and "| kind |" in result.output
    assert f"`{path_for(code)}`" in result.output


def test_the_command_refuses_a_file_with_no_template_line_by_its_name(repo):
    code = "fr"
    tag = REGISTRY[code]["bcp47"]
    headless = clean(code).split("\n", 1)[1]
    result = run(repo, path_for(code), headless)
    assert result.exit_code == 1
    assert f"is not a {mt.METADATA_PREFIX} metadata line" in result.output
    words_name = review_file_name(tag, AUTHOR, pinned(code, "pack_version"))
    result = run(repo, f"reviews/{tag}/{words_name}", headless)
    assert result.exit_code == 1
    assert "is not a legesher-review-template metadata line" in result.output


def test_the_command_checks_against_a_given_template(repo, tmp_path):
    code = "fr"
    given = tmp_path / "MESSAGES.md"
    given.write_text(template(code)[0], encoding="utf-8")
    result = run(repo, path_for(code), answered(code), "--template", str(given))
    assert result.exit_code == 0, result.output
    older = re.sub(r"digest=\S+", "digest=" + "0" * 12, template(code)[0], count=1)
    given.write_text(older, encoding="utf-8")
    result = run(repo, path_for(code), answered(code), "--template", str(given))
    assert (
        result.exit_code == 1 and "exact template it was copied from" in result.output
    )


def test_a_given_template_wins_over_a_pack_tree(repo, tmp_path):
    given = tmp_path / "MESSAGES.md"
    older = re.sub(r"digest=\S+", "digest=" + "0" * 12, template("fr")[0], count=1)
    given.write_text(older, encoding="utf-8")
    options = ("--template", str(given), "--packs-root", str(PACKS_DIR))
    result = run(repo, path_for("fr"), answered("fr"), *options)
    assert result.exit_code == 1
    assert "exact template it was copied from" in result.output


def test_the_command_needs_no_messages_template_in_the_checkout(repo):
    """Nothing under the checkout describes the messages: the pack does."""
    assert not list(repo.rglob("MESSAGES.md"))
    result = run(repo, path_for("fr"), answered("fr"), "--base-ref", "no-such-ref")
    assert result.exit_code == 0, result.output


def test_a_code_the_registry_does_not_hold_never_reaches_the_pack_loader(repo):
    text = _first_line("fr", lambda line: line.replace(" code=fr ", " code=../x "))
    result = run(repo, path_for("fr"), text)
    assert result.exit_code == 1
    assert "is not in the language registry" in result.output


def _pack_copy(tmp_path: Path, code: str) -> tuple[Path, str]:
    """A pack tree holding *code* alone, one of its sentences reworded; and the new sentence."""
    root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / code, root / code)
    old, new = filler(code), f"{filler(code)} {filler(code)}"
    changed = 0
    for path in sorted((root / code).rglob("*.yml")):
        text = path.read_text(encoding="utf-8")
        if old in text:
            path.write_text(text.replace(old, new), encoding="utf-8")
            changed += 1
    assert changed, f"no {code} pack file holds {old!r}"
    return root, new


@pytest.mark.parametrize("code", ["ar", "fr"])
def test_the_command_reads_the_pack_under_the_packs_root(code, repo, tmp_path):
    """The template is the pack's: a reworded pack sentence changes what a review must match."""
    root, reworded = _pack_copy(tmp_path, code)
    stale = run(repo, path_for(code), answered(code), "--packs-root", str(root))
    assert stale.exit_code == 1, stale.output
    assert "exact template it was copied from" in stale.output
    current, _, _ = mg.pack_messages_template(code, packs_root=root)
    assert reworded in current and current != template(code)[0]
    fresh = run(repo, path_for(code), fill(current), "--packs-root", str(root))
    assert fresh.exit_code == 0, fresh.output
    same = run(repo, path_for(code), answered(code), "--packs-root", str(PACKS_DIR))
    assert same.exit_code == 0, same.output


def test_a_packs_root_without_the_language_falls_back_to_the_installed_pack(
    repo, tmp_path
):
    root, _ = _pack_copy(tmp_path, "ar")
    assert not (root / "fr").exists()
    result = run(repo, path_for("fr"), answered("fr"), "--packs-root", str(root))
    assert result.exit_code == 0, result.output


def test_a_pack_with_no_messages_is_a_failing_report_not_a_crash(repo):
    without = sorted(set(CODES) - set(WITH_MESSAGES))
    assert without
    for code in without:
        tag = REGISTRY[code]["bcp47"]
        line = (
            f"<!-- {mt.METADATA_PREFIX} format={mt.FORMAT_VERSION} "
            f"pack=legesher-i18n-python-{code} pack_version=0.0.1 python=3.13 "
            f"code={code} bcp47={tag} digest={'0' * 12} -->"
        )
        mt.parse_metadata_line(line)
        path = f"reviews/{tag}/" + messages_review_file_name(tag, AUTHOR, "0.0.1")
        result = run(repo, path, line + "\n")
        assert result.exit_code == 1, result.output
        assert "carries no error messages" in result.output
        assert "Traceback" not in result.output


def test_a_template_file_that_is_not_a_messages_template_is_a_failing_report(
    repo, tmp_path
):
    given = tmp_path / "words.md"
    given.write_text(reference_text("fr"), encoding="utf-8")
    result = run(repo, path_for("fr"), answered("fr"), "--template", str(given))
    assert result.exit_code == 1, result.output
    assert f"is not a {mt.METADATA_PREFIX} metadata line" in result.output
    assert "Traceback" not in result.output
