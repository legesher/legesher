"""The reviewer's declarations live in the pull request description (CORE-3167).

The statements are written once, in ``legesher_i18n.intake.review_declarations``,
and the Required ones must be the words format 1 templates printed, byte for
byte. A format 2 review asks no research question: the block has no research
box or line, and one pasted in is not read. The pull request block is generated from them into one tracked file. The reader takes
a description as GitHub sends it: CRLF line endings, ``[x]`` or ``[X]``, HTML
comments, other text around the block, boxes in another order. It names each
Required statement that is missing, unticked or reworded, and says so once
when the block is missing altogether. A typed credit name is kept as typed,
in NFC, in combining-mark and right-to-left scripts too.

``read_declarations`` refuses a description that holds a less-than sign or a
footnote marker before reading it ("the refusal" below). Every test that reads
such a description calls ``_read``, the reader behind the refusal, which keeps
its own rules for HTML and footnotes; the others read through
``read_declarations``, as the check and the import do.
"""

from __future__ import annotations

import random
import re
import time
import unicodedata
from pathlib import Path

import pytest

from legesher_i18n.intake import review_declarations as declarations_module
from legesher_i18n.intake.review_declarations import (
    CREDIT_HEADING,
    CREDITS,
    NAME_PLACEHOLDER,
    RELATIONSHIP_HEADING,
    Declarations,
    RELATIONSHIPS,
    REQUIRED,
    TEMPLATE_FILE,
    _read,
    editor_problems,
    pull_request_block,
    read_declarations,
)
from legesher_i18n.intake.review_parser import _checkboxes, _headings, _lines, _sections
from tests.review_fixtures import (
    COMBINING_CODES,
    FORMAT_1_CODES,
    FORMAT_1_RESEARCH_STATEMENT,
    REGISTRY,
    as_format_1,
    description,
    format_1_snapshot,
    reference_text,
    shown_as_markdown,
)
from tests.timing import assert_within

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOTS = FORMAT_1_CODES


def _section(text: str, title: str) -> list[str]:
    lines = _lines(text)
    spans, missing = _sections(lines, _headings(lines))
    assert not missing, title
    start, end = spans[title]
    return lines[start:end]


# --- one source, the words format 1 printed ----------------------------------------------


@pytest.mark.parametrize("code", SNAPSHOTS)
def test_the_statements_are_the_format_1_boxes_byte_for_byte(code: str) -> None:
    labels = [
        label
        for _, label in _checkboxes(
            _section(format_1_snapshot(code), "Before you submit")
        )
    ]
    assert labels == [*REQUIRED.values(), FORMAT_1_RESEARCH_STATEMENT]


@pytest.mark.parametrize("code", SNAPSHOTS)
def test_the_choices_are_the_format_1_choices(code: str) -> None:
    text = format_1_snapshot(code)
    (relationship,) = [
        line for line in _section(text, "About you") if "relationship" in line
    ]
    assert relationship.split("(keep one): ", 1)[1].split(" · ") == list(RELATIONSHIPS)
    (credit,) = [
        line
        for line in _section(text, "Before you submit")
        if line.startswith("Credit me as")
    ]
    # Format 1 wrote the name placeholder in angle brackets; the block may hold no `<`.
    assert credit.split("(keep one): ", 1)[1].split(" · ") == [
        *CREDITS[:2],
        CREDITS[2].replace(f"`{NAME_PLACEHOLDER}`", "`<name>`"),
    ]
    assert CREDITS[2] == f"this name: `{NAME_PLACEHOLDER}`"


@pytest.mark.parametrize("code", SNAPSHOTS)
def test_the_format_1_shape_rendered_from_the_library_is_the_shipped_block(
    code: str,
) -> None:
    """The fixture's format 1 view, built from the library, is the shipped template's block."""

    def block(text: str) -> list[str]:
        lines = text.split("\n")
        start = lines.index("## About you")
        end = next(i for i, line in enumerate(lines) if line.startswith("Credit me as"))
        return lines[start : end + 1]

    assert block(as_format_1(reference_text(code))) == block(format_1_snapshot(code))


# --- the pull request block -----------------------------------------------------------------


def test_the_tracked_block_is_the_generated_block() -> None:
    assert (ROOT / TEMPLATE_FILE).read_text(encoding="utf-8") == pull_request_block()


def test_the_block_carries_every_statement_once_and_only_the_new_lines() -> None:
    block = pull_request_block()
    for statement in REQUIRED.values():
        assert block.count(f"- [ ] {statement}\n") == 1, statement
    for choice in [*RELATIONSHIPS, *CREDITS]:
        assert block.count(f"- [ ] {choice}\n") == 1, choice
    assert RELATIONSHIP_HEADING == "Your relationship to the language (tick one):"
    assert CREDIT_HEADING == "Credit me as (tick one):"
    words = [
        line for line in block.splitlines() if line and not line.startswith("- [ ] ")
    ]
    assert words == [RELATIONSHIP_HEADING, CREDIT_HEADING, "Required:"]
    # Nothing about research use: the privacy notice the fifth statement agrees
    # to carries it.
    assert "Optional" not in block and "research" not in block.casefold()
    assert block.endswith(f"- [ ] {list(REQUIRED.values())[-1]}\n")
    assert "—" not in block and "\r" not in block


def test_an_untouched_block_reads_as_nothing_ticked() -> None:
    read = read_declarations(pull_request_block())
    assert not read.missing_block
    assert not any(read.ticked.values())
    assert len(read.problems) == len(REQUIRED)
    assert all("is not ticked" in problem for problem in read.problems)


# --- the refusal: no less-than sign, no footnote marker --------------------------------

REFUSED = {characters: name for characters, name, _, _ in declarations_module._REFUSED}
LESS_THAN = "a less-than sign (`<`)"
FOOTNOTE = "a footnote marker (`[^`)"


def refused(read: Declarations) -> bool:
    """Nothing was read: no tick, no choice, no note; every problem is a refusal."""
    return (
        set(read.ticked) == set(REQUIRED)
        and not any(read.ticked.values())
        and read.relationship is None
        and read.credit is None
        and read.notes == ()
        and not read.missing_block
        and bool(read.problems)
        and all(
            problem.startswith("The pull request description has ")
            and "is not read" in problem
            for problem in read.problems
        )
    )


def test_the_refused_characters_are_the_two_decided() -> None:
    assert REFUSED == {"<": LESS_THAN, "[^": FOOTNOTE}


@pytest.mark.parametrize("characters", REFUSED)
def test_the_block_holds_nothing_the_refusal_names(characters: str) -> None:
    assert characters not in pull_request_block()
    assert characters not in (ROOT / TEMPLATE_FILE).read_text(encoding="utf-8")
    assert characters not in NAME_PLACEHOLDER
    assert not refused(read_declarations(description()))


# One line added to the ticked block. Without its less-than signs each of
# these descriptions reads with no problem.
WITH_A_LESS_THAN_SIGN = {
    "comment-above": "<!-- Thank you for reviewing. -->\n\n{block}",
    "comment-left-open": "<!-- a note\n\n{block}",
    "fold": "<details>\n\n{block}\n\n</details>\n",
    "strike-above": "<del>\n\n{block}",
    "line-break": "{block}\nAI help: none.<br>\n",
    "link-in-angle-brackets": "{block}\nSee <https://example.org/review>.\n",
    "prose": "{block}\nThe old word has 3 < 5 letters.\n",
    "code-span": "{block}\nI kept `<name>` as it was.\n",
    "fenced-code": "{block}\n```\n<b>\n```\n",
    "indented-code": "{block}\n\n    <b>\n",
    "escaped": "{block}\nA \\<b> in text.\n",
    "alone-on-the-last-line": "{block}\n<",
    "devanagari": "{block}\nसमीक्षा <b>पूर्ण</b> है।\n",
    "sinhala-zwj": "{block}\nශ්\u200dරී <i>ලංකා</i>\n",
    "thai": "{block}\nตรวจแล้ว<br>ครบทุกคำ\n",
    "hebrew-pointed": "{block}\n<b>שָׁלוֹם</b>\n",
    "arabic-vocalised": "{block}\n<span>مُحَمَّد</span>\n",
    "cjk": "{block}\n已审阅<br>全部\n",
}


@pytest.mark.parametrize(
    "text", WITH_A_LESS_THAN_SIGN.values(), ids=WITH_A_LESS_THAN_SIGN
)
def test_a_less_than_sign_anywhere_is_refused(text: str) -> None:
    body = text.replace("{block}", description())
    read = read_declarations(body)
    assert refused(read)
    (problem,) = read.problems
    assert LESS_THAN in problem and "Remove each one" in problem
    assert read_declarations(body.replace("<", "")).problems == ()


# One line added to the ticked block. With ``[`` for each ``[^`` each of these
# descriptions reads with no problem.
WITH_A_FOOTNOTE_MARKER = {
    "reference": "{block}\nSee the note[^1].\n",
    "definition": "{block}\n\n[^1]: - [x] I agree to the Code of Conduct.\n",
    "definition-above": "[^1]: a note\n\n{block}",
    "code-span": "{block}\nWrite `[^1]` for a note.\n",
    "fenced-code": "{block}\n```\n[^1]: a note\n```\n",
    "no-label": "{block}\n[^]\n",
    "alone-on-the-last-line": "{block}\n[^",
    "devanagari": "{block}\nटिप्पणी[^१] देखें।\n",
    "thai": "{block}\nดูหมายเหตุ[^ก]\n",
    "arabic-vocalised": "{block}\nمُلَاحَظَة[^١]\n",
}


@pytest.mark.parametrize(
    "text", WITH_A_FOOTNOTE_MARKER.values(), ids=WITH_A_FOOTNOTE_MARKER
)
def test_a_footnote_marker_anywhere_is_refused(text: str) -> None:
    body = text.replace("{block}", description())
    read = read_declarations(body)
    assert refused(read)
    (problem,) = read.problems
    assert FOOTNOTE in problem and "Remove each footnote and its marker" in problem
    assert read_declarations(body.replace("[^", "[")).problems == ()


@pytest.mark.parametrize(
    "body",
    [
        description().replace(REQUIRED["dco"], f"<b>{REQUIRED['dco']}</b>"),
        description(name="<Ana>"),
        description(name="<प्रिया>"),
        description().replace(REQUIRED["dco"], REQUIRED["dco"] + "[^1]"),
    ],
    ids=["tag-in-a-box", "name-in-angle-brackets", "devanagari-name", "note-in-a-box"],
)
def test_a_refused_character_inside_the_block_is_refused(body: str) -> None:
    assert refused(read_declarations(body))


def test_both_characters_are_two_problems_and_still_nothing_is_read() -> None:
    block = description()
    last = block.count("\n")  # the block's last line; the next line is blank
    read = read_declarations(block + "\nA note[^1].\n\n<br>\n")
    assert refused(read)
    first, second = read.problems
    assert LESS_THAN in first and f"on line {last + 4}." in first
    assert FOOTNOTE in second and f"on line {last + 2}." in second


@pytest.mark.parametrize("ending", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
@pytest.mark.parametrize(
    ("lines", "named"),
    [
        ((3,), "on line 3."),
        ((1, 4), "on lines 1 and 4."),
        ((2, 3, 9), "on lines 2, 3 and 9."),
        ((1, 2, 5, 8), "on lines 1, 2, 5 and 1 more."),
        (tuple(range(1, 41)), "on lines 1, 2, 3 and 37 more."),
    ],
    ids=["one", "two", "three", "four", "forty"],
)
@pytest.mark.parametrize("characters", REFUSED)
def test_the_refusal_names_the_lines_and_counts_the_rest(
    characters: str, lines: tuple[int, ...], named: str, ending: str
) -> None:
    text = ending.join(
        f"a {characters} b {characters}" if number in lines else "plain"
        for number in range(1, 41)
    )
    (problem,) = read_declarations(text).problems
    assert f"{REFUSED[characters]} {named}" in problem


@pytest.mark.parametrize("characters", REFUSED)
def test_the_refusal_prints_nothing_from_the_description(characters: str) -> None:
    """The message depends on the character and its lines alone."""
    hostile = (
        f"@legesher/maintainers ![x](https://example.org/x.png) {characters}"
        "img src=x onerror=alert(1)> \x1b[31m \u202e\u2066 प्रिया ศรี\u200d"
    )
    quiet = f"a {characters}"
    read = read_declarations("first\n" + hostile + "\n" + description())
    assert refused(read)
    assert read.problems == read_declarations("first\n" + quiet + "\n").problems
    (problem,) = read.problems
    assert problem.isascii() and problem.isprintable()
    for word in ("@legesher", "example.org", "onerror", "img"):
        assert word not in problem


@pytest.mark.parametrize("characters", REFUSED)
def test_a_refused_character_past_what_github_keeps_is_still_refused(
    characters: str,
) -> None:
    """The reader reads 65,536 characters; the refusal searches all it is given."""
    kept = declarations_module._MAX_DESCRIPTION
    block = description()
    body = block + "\n" + "x" * kept + "\n" + characters
    assert _read(body).problems == ()
    read = read_declarations(body)
    assert refused(read)
    assert f"on line {block.count(chr(10)) + 3}." in read.problems[0]


@pytest.mark.parametrize(
    "line",
    [
        "A ＜b＞ in full width.",
        "A ‹b› in single guillemets.",
        "A ﹤b﹥ in small forms.",
        "A 〈b〉 in angle brackets.",
        "A &lt;b&gt; and &#60;b&#62; as references.",
        "A note［^1］ in full width.",
        "A note &#91;^1] and [&#94;1] as references.",
        "A note [ ^1] and [\\^1] apart.",
    ],
    ids=[
        "full-width",
        "guillemets",
        "small-forms",
        "cjk-brackets",
        "references",
        "full-width-note",
        "note-references",
        "note-apart",
    ],
)
def test_only_the_two_characters_are_refused(line: str) -> None:
    """Only ``<`` opens HTML and only ``[^`` a footnote; what looks like them is text."""
    read = read_declarations(description() + "\n" + line + "\n")
    assert read.problems == () and all(read.ticked.values())


@pytest.mark.parametrize("description_given", [None, ""], ids=["none", "empty"])
def test_no_description_is_a_missing_block_not_a_refusal(description_given) -> None:
    read = read_declarations(description_given)
    assert read.missing_block and not refused(read)


#: The pattern the reader found math with before. The pattern in use tries
#: only where a run of dollar signs starts, and must find the same math.
ONE_MATH_PATTERN = re.compile(r"\$+[^$]+\$+", re.ASCII)


def test_generated_text_gives_the_math_the_one_pattern_finds() -> None:
    parts = ["$", "$$", "a", " ", "\\text", "ക", "\n", "$a$", "1", "{", "}"]
    rng = random.Random(3167)
    found = 0
    for _ in range(12000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 12)))
        expected = [m.span() for m in ONE_MATH_PATTERN.finditer(text)]
        assert [m.span() for m in declarations_module._MATH_RE.finditer(text)] == (
            expected
        ), text
        found += bool(expected)
    assert found > 4000


@pytest.mark.parametrize(
    "line",
    ["$" * 60_000, "$" * 30_000 + " " + "$" * 30_000, "$a" * 30_000, "a$" * 30_000],
    ids=["dollar-signs", "two-runs", "signs-and-letters", "letters-and-signs"],
)
@pytest.mark.timing
def test_a_description_of_dollar_signs_is_read_in_one_pass(line: str) -> None:
    """Math is looked for in a box's words; a description that is not refused may hold any run of signs."""
    coc = REQUIRED["coc_agreed"]
    for text in (
        description() + line + "\n",
        description().replace(f"- [x] {coc}", f"- [x] {coc} {line}"),
        line,
    ):
        assert len(text) <= declarations_module._MAX_DESCRIPTION
        start = time.perf_counter()
        read = read_declarations(text)
        elapsed = (time.perf_counter() - start) * 1000
        assert not refused(read)
        assert_within(elapsed, 1500, "a description of 60,000 dollar signs")


@pytest.mark.timing
def test_the_refusal_is_one_pass_over_the_description() -> None:
    text = "<[^\n" * 65_536
    start = time.perf_counter()
    read = read_declarations(text)
    elapsed = (time.perf_counter() - start) * 1000
    assert refused(read) and len(read.problems) == 2
    assert "on lines 1, 2, 3 and 65533 more." in read.problems[0]
    assert_within(elapsed, 200, "65,536 refused lines")


# --- reading a description as GitHub sends it ------------------------------------------


def test_a_ticked_block_reads_every_answer() -> None:
    read = read_declarations(description())
    assert read.problems == ()
    assert all(read.ticked.values())
    assert read.relationship == RELATIONSHIPS.index("native speaker")
    assert read.credit == ("anonymous", None)
    assert read.consent_version == "1.0"
    assert set(read.ticked) == set(REQUIRED)


@pytest.mark.parametrize("mark", ["x", "X"])
@pytest.mark.parametrize("ending", ["\r\n", "\r"], ids=["crlf", "cr"])
def test_crlf_line_endings_and_either_tick_read_the_same(
    mark: str, ending: str
) -> None:
    text = description().replace("- [x]", f"- [{mark}]").replace("\n", ending)
    read = read_declarations(text)
    assert read.problems == () and all(read.ticked.values())


def test_text_around_the_block_and_html_comments_are_not_read() -> None:
    commented = "\n".join(f"- [x] {statement}" for statement in REQUIRED.values())
    text = (
        "<!--\nThank you for reviewing.\n"
        + commented
        + "\n-->\n\nAdds the Malayalam review.\n\n"
        + description(required=())
        + "\n\nAI help: none.\n<!-- - [x] I agree to the Code of Conduct. -->\n"
    )
    read = _read(text)
    assert not any(read.ticked[field] for field in REQUIRED)
    # Each statement is read once, from the block: unticked, never "listed twice".
    assert len(read.problems) == len(REQUIRED)
    assert all("is not ticked" in problem for problem in read.problems)


def test_a_box_inside_a_code_fence_is_not_read() -> None:
    text = (
        description(required=())
        + "\n\n```markdown\n- [x] I agree to the Code of Conduct.\n```\n"
        + "\n~~~\n- [x] I sign off under the Developer Certificate of Origin.\n~~~\n"
    )
    read = read_declarations(text)
    assert read.ticked["coc_agreed"] is False and read.ticked["dco"] is False
    # Each statement is read once, from the block: unticked, never "listed twice".
    assert len(read.problems) == len(REQUIRED)
    assert all("is not ticked" in problem for problem in read.problems)


def test_an_unterminated_html_comment_hides_the_rest() -> None:
    text = "<!-- a note the template left open\n" + description()
    assert _read(text).missing_block


def test_boxes_in_another_order_still_read() -> None:
    lines = description().split("\n")
    boxes = [line for line in lines if line.startswith("- [")]
    others = [line for line in lines if not line.startswith("- [")]
    read = read_declarations("\n".join(others + list(reversed(boxes))))
    assert read.problems == () and all(read.ticked.values())
    assert read.relationship == 0 and read.credit == ("anonymous", None)


@pytest.mark.parametrize("field", sorted(REQUIRED))
def test_each_unticked_required_box_is_named(field: str) -> None:
    read = read_declarations(description(required=set(REQUIRED) - {field}))
    (problem,) = read.problems
    assert "is not ticked" in problem and REQUIRED[field] in problem


@pytest.mark.parametrize("field", sorted(REQUIRED))
def test_each_missing_required_box_is_named(field: str) -> None:
    text = "\n".join(
        line for line in description().split("\n") if line != f"- [x] {REQUIRED[field]}"
    )
    (problem,) = read_declarations(text).problems
    assert "is missing" in problem and REQUIRED[field] in problem


@pytest.mark.parametrize("field", sorted(REQUIRED))
def test_each_reworded_required_box_is_named(field: str) -> None:
    statement = REQUIRED[field]
    reworded = (
        statement.replace(" the ", " this ", 1)
        if " the " in statement
        else statement[:-1] + "!"
    )
    assert reworded != statement
    text = description().replace(f"- [x] {statement}", f"- [x] {reworded}")
    (problem,) = read_declarations(text).problems
    assert "reworded" in problem and statement in problem


def test_a_reworded_box_with_a_comment_is_quoted_as_github_shows_it() -> None:
    """The comment shows nothing on the page, so the quote leaves it out."""
    coc = REQUIRED["coc_agreed"]
    typo = coc.replace("agree", "agre")
    text = description().replace(f"- [x] {coc}", f"- [x] {typo}<!-- c -->")
    (problem,) = _read(text).problems
    assert f"it reads `{typo}`)" in problem


def test_a_reworded_box_is_quoted_inside_a_code_span() -> None:
    """The words are the contributor's, and the report is posted where GitHub renders it."""
    statement = max(REQUIRED.values(), key=len)
    planted = "x`y @legesher-probe ![p](https://probe.invalid/p.png)"
    text = description().replace(f"- [x] {statement}", f"- [x] {statement} {planted}")
    (problem,) = read_declarations(text).problems
    assert f"(it reads ``{statement} {planted}``)" in problem
    assert "legesher-probe" not in shown_as_markdown(problem)


def test_a_required_box_listed_twice_is_named() -> None:
    statement = REQUIRED["dco"]
    text = description() + f"\n- [ ] {statement}\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem and statement in problem
    assert "HTML" not in problem


def test_a_copy_only_html_can_make_is_named_as_such() -> None:
    """The reviewer may have written the statement once: the problem says why it counts twice."""
    dco, coc = REQUIRED["dco"], REQUIRED["coc_agreed"]
    text = description() + f"\n- [x] I <!-- a ---> {coc[2:]}\n"
    problems = _read(text).problems
    (problem,) = [each for each in problems if dco in each]
    assert "2 times" in problem and "HTML in or above" in problem


def test_spacing_inside_a_statement_is_not_a_rewording() -> None:
    statement = REQUIRED["original_work"]
    text = description().replace(
        f"- [x] {statement}", "- [x]  " + statement.replace(" ", "  ") + "  "
    )
    assert read_declarations(text).problems == ()


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Adds the Malayalam review.",
        "- [x] Every suggestion has my reasoning in Comments.",
    ],
)
def test_a_missing_block_is_one_problem(text: str) -> None:
    read = read_declarations(text)
    assert read.missing_block
    (problem,) = read.problems
    assert "Paste" in problem


# --- relationship and credit: notes, never failures ----------------------------------------


@pytest.mark.parametrize("relationship", [None, ("native speaker", "fluent")])
def test_relationship_none_or_several_is_a_note(relationship) -> None:
    read = read_declarations(description(relationship=relationship))
    assert read.problems == ()
    assert read.relationship is None
    assert any("relationship" in note for note in read.notes)


@pytest.mark.parametrize("credit", [None, ("anonymous", "my GitHub handle")])
def test_credit_none_or_several_is_a_note(credit) -> None:
    read = read_declarations(description(credit=credit))
    assert read.problems == ()
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


def test_the_name_choice_without_a_name_is_a_note() -> None:
    read = read_declarations(description(credit=CREDITS[2]))
    assert read.credit is None and any("credit" in note for note in read.notes)


@pytest.mark.parametrize("code", COMBINING_CODES + ["he", "ar"])
def test_a_typed_name_keeps_every_byte(code: str) -> None:
    """The registry's own name for the language, as the typed credit name."""
    name = unicodedata.normalize("NFC", REGISTRY[code]["native"])
    read = read_declarations(description(name=name))
    assert read.credit == ("name", name)
    assert read.problems == ()


def test_a_typed_name_with_a_joiner_and_pointing_keeps_them() -> None:
    names = [
        "\u0dc1\u0dca\u200d\u0dbb\u0dd3 \u0dbd\u0d82\u0d9a\u0dcf",  # Sinhala with ZWJ
        "\u05e9\u05b8\u05c1\u05dc\u05d5\u05b9\u05dd",  # pointed Hebrew
        "\u0646\u064e\u0627\u062f\u0650\u064a\u064e\u0629",  # vocalised Arabic
    ]
    for name in names:
        assert read_declarations(description(name=name)).credit == ("name", name)


@pytest.mark.parametrize("mark", [" ", "x"])
def test_a_research_box_pasted_in_is_not_read(mark: str) -> None:
    """The format 1 research box, pasted into a description, is neither read nor noted."""
    text = description() + f"\nOptional:\n\n- [{mark}] {FORMAT_1_RESEARCH_STATEMENT}\n"
    read = read_declarations(text)
    assert read.problems == () and read.notes == ()
    assert set(read.ticked) == set(REQUIRED)


# --- who saved the description last ----------------------------------------------------------


def test_a_description_last_saved_by_someone_else_is_refused() -> None:
    (problem,) = editor_problems("a-maintainer", "native-reviewer")
    assert "a-maintainer" in problem and "native-reviewer" in problem


def test_the_author_in_another_case_is_the_author() -> None:
    assert editor_problems("Native-Reviewer", "native-reviewer") == []


def test_an_unknown_editor_is_refused() -> None:
    (problem,) = editor_problems(None, "native-reviewer")
    assert "native-reviewer" in problem


@pytest.mark.parametrize("editor", [None, "", "x`y@legesher-probe"])
def test_a_login_in_the_editor_s_refusal_is_inside_a_code_span(editor) -> None:
    """A login reaches the check as an argument; the report is posted where GitHub renders it."""
    (problem,) = editor_problems(editor, "a`b@legesher-probe")
    assert problem.count("``a`b@legesher-probe``") == 2
    assert "legesher-probe" not in shown_as_markdown(problem)
    if editor:
        assert "was last edited by ``x`y@legesher-probe``, not by" in problem


def test_the_privacy_version_is_read_from_the_statement() -> None:
    assert re.search(r"version (\d+(?:\.\d+)*)", REQUIRED["privacy"]).group(1) == "1.0"


# --- the reader agrees with how GitHub renders a description (CORE-3167 review: F10) ------

COC = REQUIRED["coc_agreed"]


def without(statement: str) -> str:
    """A ticked description with the ticked box for *statement* taken out."""
    text = description()
    assert f"- [x] {statement}\n" in text
    return text.replace(f"- [x] {statement}\n", "", 1)


@pytest.mark.parametrize(
    "code",
    [
        "````markdown\n```\n- [x] {coc}\n````",
        "```\n    ```\n- [x] {coc}\n```",
        "```\n```python\n- [x] {coc}\n```",
        "~~~~\n~~~\n- [x] {coc}\n~~~~",
        # A paragraph first: a fence indented to the last box's words would be
        # inside that box's item and end with it.
        "Notes:\n\n  ```\n- [x] {coc}\n   ```",
        "<pre>\n- [x] {coc}\n</pre>",
        '<PRE class="x">\n- [x] {coc}\n</PRE>',
    ],
    ids=[
        "longer-fence",
        "indented-backticks",
        "info-string",
        "tildes",
        "indented-fence",
        "pre",
        "pre-upper",
    ],
)
def test_a_box_github_shows_as_code_is_not_read(code: str) -> None:
    text = without(COC) + "\n" + code.format(coc=COC) + "\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_an_inline_code_span_at_the_start_of_a_line_is_not_a_fence() -> None:
    text = "```legesher``` reviewers: thanks!\n\n" + description()
    assert read_declarations(text).problems == ()


@pytest.mark.parametrize(
    "indent", ["      ", "  ", ""], ids=["format-1", "two", "lazy"]
)
def test_a_statement_wrapped_onto_a_continuation_line_reads(indent: str) -> None:
    own = REQUIRED["original_work"]
    wrapped = own.replace(" linguistic judgment", "\n" + indent + "linguistic judgment")
    text = description().replace(f"- [x] {own}", f"- [x] {wrapped}")
    read = read_declarations(text)
    assert read.problems == () and read.ticked["original_work"]


def test_a_change_of_case_is_reworded_not_missing() -> None:
    text = description().replace(
        f"- [x] {COC}", "- [x] " + COC.replace("Conduct", "conduct")
    )
    (problem,) = read_declarations(text).problems
    assert "reworded" in problem and COC in problem


@pytest.mark.parametrize(
    "line",
    ["> - [x] {coc}", "1. [x] {coc}", "    - [x] {coc}", "1. zzz\n   - [x] {coc}"],
    ids=["quote", "numbered", "nested", "in-a-numbered-item"],
)
def test_a_box_moved_out_of_the_list_says_to_keep_the_block(line: str) -> None:
    text = description().replace(f"- [x] {COC}", line.format(coc=COC))
    (problem,) = read_declarations(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


#: A second copy of a statement GitHub shows as a box of its own, numbered,
#: indented into another item or in a footnote, ticked or not (`{}`: the
#: statement).
SET_ELSEWHERE = {
    "numbered": "1. [ ] {}",
    "numbered-ticked": "1. [x] {}",
    "numbered-emphasis": "1. [ ] *{}*",
    "numbered-strong": "1. [ ] **{}**",
    "numbered-link": "1. [ ] [{}](x)",
    "numbered-comment": "1. [ ] {}<!-- -->",
    "numbered-trailing-space": "1. [ ] {} ",
    "nested": "- zzz\n\n    - [ ] *{}*",
    "in-a-numbered-item": "1. zzz\n   - [ ] {}",
    "footnote": "Notes[^1]\n\n[^1]:\n    - [ ] {}",
}


@pytest.mark.parametrize("line", SET_ELSEWHERE.values(), ids=SET_ELSEWHERE.keys())
def test_a_second_copy_github_shows_elsewhere_is_counted(line: str) -> None:
    """GitHub shows both boxes, so the statement is listed twice, whichever is ticked."""
    read = _read(description() + "\n" + line.format(COC) + "\n")
    assert read.ticked["coc_agreed"] is False
    (problem,) = read.problems
    assert "2 times" in problem and COC in problem


#: A second copy GitHub shows elsewhere with HTML the reader cannot see
#: through, which may leave the statement shown there too.
SET_ELSEWHERE_WITH_HTML = {
    "numbered-image": f"1. [ ] {COC} <img src=x>",
    "numbered-ticked-quotation": f"1. [x] {COC}<q></q>",
    "numbered-paragraph-mid-word": f"1. [ ] {COC[:4]}<p>{COC[4:]}",
    "numbered-run-on": f"1. [ ] {COC.rsplit(' ', 3)[0]}<div>zzz",
    "footnote-image": f"Notes[^1]\n\n[^1]:\n    - [ ] {COC}<img src=x>",
}


@pytest.mark.parametrize(
    "line", SET_ELSEWHERE_WITH_HTML.values(), ids=SET_ELSEWHERE_WITH_HTML.keys()
)
def test_a_second_copy_elsewhere_html_may_show_as_the_statement_is_counted(
    line: str,
) -> None:
    read = _read(description() + "\n" + line + "\n")
    assert read.ticked["coc_agreed"] is False
    (problem,) = read.problems
    assert "2 times, counting boxes that HTML" in problem and COC in problem


@pytest.mark.parametrize("item", ["- [ ]", "1. [ ]"], ids=["plain", "numbered"])
def test_a_copy_that_may_run_on_into_the_statement_is_counted_once(item: str) -> None:
    """Its words may run on into the statement and look like it too: one copy."""
    head, tail = COC.rsplit(" ", 3)[0], COC.split(" ", 4)[4]
    read = _read(description() + f"\n{item} {head}<div>{tail}\n")
    (problem,) = read.problems
    assert "appears 2 times" in problem and COC in problem


#: Where GitHub shows a copy set elsewhere (`{}`: the box, then the line under
#: it in its item): a numbered list, a nested one, a list inside a numbered
#: item, a footnote, a numbered list whose tag a tag left open swallows, and
#: after a line tabulation, where GitHub's words start with the bracket's
#: ``]`` and look like the choice.
COPY_PLACES = {
    "numbered": "1. {}",
    "nested": "- zzz\n\n    - {}",
    "in-a-numbered-item": "1. zzz\n   - {}",
    "footnote": "Notes[^1]\n\n[^1]:\n    - {}",
    "unwrapped": "<div title='x'\n\n1. {}",
    "unplaced": "- \v{}",
}


def _placed(where: str, box: str, under: str = "") -> str:
    place = COPY_PLACES[where]
    item = " " * len(place.split("{}")[0].rsplit("\n", 1)[-1])
    return place.format(box + (f"\n{item}{under}" if under else ""))


@pytest.mark.parametrize("where", COPY_PLACES)
@pytest.mark.parametrize(
    "box",
    ["[x] <![CDATA[--!>{}<h2>]]>", "[x] <!----!>{}<!-->\n-"],
    ids=["cdata-ended-early", "comment-ended-early"],
)
def test_a_choice_in_a_copy_elsewhere_a_browser_may_show_leaves_no_choice(
    where: str, box: str
) -> None:
    """A browser ends the HTML at the first ``>`` or at ``--!>``, and shows the words after it."""
    line, _, under = box.partition("\n")
    text = description() + "\n" + _placed(where, line.format("fluent"), under) + "\n"
    assert read_declarations(text).relationship is None
    handle = _placed(where, line.format("my GitHub handle"), under)
    assert read_declarations(description() + "\n" + handle + "\n").credit is None


@pytest.mark.parametrize("where", COPY_PLACES)
def test_a_copy_elsewhere_an_html_block_breaks_into_is_counted(where: str) -> None:
    """In a tight list GitHub shows the block's text right after the copy's words."""
    head, tail = COC.rsplit(" ", 3)[0], COC.split(" ", 4)[4]
    box = _placed(where, f"[ ] {head}", f"<!-- x -->{tail}")
    read = _read(description() + "\n" + box + "\n")
    assert read.ticked["coc_agreed"] is False
    (problem,) = read.problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize("where", COPY_PLACES)
@pytest.mark.parametrize(
    "start", ["![a](x){}", "[{}](x)"], ids=["image-first", "linked"]
)
def test_a_linked_copy_elsewhere_an_html_block_breaks_into_is_counted(
    where: str, start: str
) -> None:
    """Its words read past the image or link run on into the block's text too."""
    head, tail = COC.rsplit(" ", 3)[0], COC.split(" ", 4)[4]
    box = _placed(where, "[ ] " + start.format(head), f"<!-- -->{tail}")
    read = _read(description() + "\n" + box + "\n")
    assert read.ticked["coc_agreed"] is False
    (problem,) = read.problems
    assert "2 times" in problem and COC in problem


def test_a_second_copy_quoted_shows_no_box_and_counts_for_nothing() -> None:
    """cmark-gfm draws no box on a quoted line: it is text."""
    read = read_declarations(description() + f"\n> - [ ] {COC}\n")
    assert read.ticked["coc_agreed"] and read.problems == ()


def test_an_escaped_character_reads_as_itself() -> None:
    privacy = REQUIRED["privacy"]
    text = description().replace(
        f"- [x] {privacy}",
        "- [x] " + privacy.replace('"', '\\"').replace(".md", "\\.md"),
    )
    assert read_declarations(text).problems == ()


def test_a_character_reference_reads_as_its_character() -> None:
    privacy = REQUIRED["privacy"]
    text = description().replace(
        f"- [x] {privacy}", "- [x] " + privacy.replace('"', "&quot;")
    )
    assert read_declarations(text).problems == ()


def test_an_escape_inside_a_code_span_is_kept() -> None:
    read = read_declarations(description(name="Ana\\_Maria"))
    assert read.credit == ("name", "Ana\\_Maria")


@pytest.mark.parametrize("comment", ["<!-->", "<!--->"])
def test_an_empty_html_comment_hides_nothing(comment: str) -> None:
    assert _read(comment + "\n" + description()).problems == ()


def test_a_typed_name_is_kept_in_nfc() -> None:
    read = read_declarations(description(name="Jose\u0301 Mari\u0301a"))
    assert read.credit == ("name", "Jos\u00e9 Mar\u00eda")


def test_a_very_long_description_bounds_the_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """However many boxes a description holds, few are compared with the statements."""
    import legesher_i18n.intake.review_declarations as module

    calls = []
    real = module.difflib.SequenceMatcher

    class Counting(real):
        def set_seq1(self, a):
            calls.append(1)
            super().set_seq1(a)

    monkeypatch.setattr(module.difflib, "SequenceMatcher", Counting)
    noise = "\n".join(
        f"- [ ] another line {number}, not a statement" for number in range(30000)
    )
    read = read_declarations(description() + "\n" + noise)
    assert read.problems == ()
    assert len(calls) <= 1000


def test_only_what_github_keeps_of_a_description_is_read() -> None:
    """GitHub keeps 65,536 characters of a description; a block past them is not read."""
    assert read_declarations("x" * 65_536 + "\n" + description()).missing_block
    assert read_declarations("x" * 60_000 + "\n" + description()).problems == ()


# --- a box's list item, as GitHub renders it (CORE-3167 review 2: N3) ----------------------
#
# Each case was rendered with GitHub's Markdown API or with cmark-gfm, the
# engine GitHub's rendering is built on.

PRIVACY = REQUIRED["privacy"]


def after(statement: str, lines: str) -> str:
    """A ticked description with *lines* right under the box for *statement*."""
    text = description()
    assert f"- [x] {statement}\n" in text
    return text.replace(f"- [x] {statement}\n", f"- [x] {statement}\n{lines}\n", 1)


def test_a_numbered_line_from_2_inside_the_box_continues_its_words() -> None:
    """Inside the item a numbered line from 2 cannot interrupt the words: GitHub joins them."""
    (problem,) = read_declarations(after(COC, "  2. Except section 3.")).problems
    assert "reworded" in problem and COC in problem


def test_a_numbered_line_from_2_at_the_margin_starts_a_list_of_its_own() -> None:
    assert read_declarations(after(COC, "2. Next.")).problems == ()


@pytest.mark.parametrize("line", ["  1. A list in the box.", "  - A list in the box."])
def test_a_list_with_words_inside_the_box_ends_its_words(line: str) -> None:
    assert read_declarations(after(COC, line)).problems == ()


@pytest.mark.parametrize(
    ("opening", "closing", "named"),
    [
        ("<div>", "</div>", "is missing"),
        ('<DIV class="x">', "</DIV>", "is missing"),
        # After an opening that is not safe the box line counts as a copy.
        ("<table>", "</table>", "HTML in or above the box"),
        ("<details>", "</details>", "HTML in or above the box"),
    ],
)
def test_a_box_inside_an_html_block_is_not_read(
    opening: str, closing: str, named: str
) -> None:
    """GitHub shows the lines of an HTML block as they are, up to the next blank line."""
    text = without(COC) + f"\n{opening}\n- [x] {COC}\n\n{closing}\n"
    (problem,) = _read(text).problems
    assert named in problem and COC in problem


def test_an_html_block_line_after_a_box_ends_its_words() -> None:
    assert _read(after(PRIVACY, "<details>\n\n</details>")).problems == ()


def test_a_fence_indented_into_a_box_holds_code_not_words() -> None:
    text = after(PRIVACY, "    ```\n    - [x] not a box\n    ```")
    assert read_declarations(text).problems == ()


@pytest.mark.parametrize("opening", ["  ```", "  <div>", "  <pre>"])
def test_a_block_opened_inside_a_box_ends_with_its_item(opening: str) -> None:
    """The next line not indented to the box's words ends the item and the block in it."""
    text = without(COC).replace(
        f"- [x] {PRIVACY}\n", f"- [x] {PRIVACY}\n{opening}\n- [x] {COC}\n", 1
    )
    assert _read(text).problems == ()


def test_a_fence_after_a_blank_line_inside_a_box_ends_with_its_item() -> None:
    text = without(COC) + f"\n  ```\n- [x] {COC}\n   ```\n"
    assert read_declarations(text).problems == ()


def test_a_comment_left_open_inside_a_box_makes_the_rest_doubtful() -> None:
    """GitHub passes the comment on as HTML, and a browser reads the rest inside it."""
    text = without(COC).replace(
        f"- [x] {PRIVACY}\n", f"- [x] {PRIVACY}\n  <!-- a note\n- [x] {COC}\n", 1
    )
    problems = _read(text).problems
    # The box whose item holds the comment is doubtful: a later ``-->`` a
    # browser reads would put what follows into its words. The box after it is
    # read too, doubtful: a browser may end the comment before it (at ``--!>``).
    assert len(problems) == 2
    for statement in (COC, PRIVACY):
        assert any(
            "HTML in or above the box" in problem and statement in problem
            for problem in problems
        )


def test_words_after_a_comment_closed_later_never_pass_as_the_box_alone() -> None:
    """GitHub shows "except my comments" inside the box's item, after the statement."""
    text = description().replace(
        f"- [x] {LICENSE}\n",
        f"- [x] {LICENSE}\n  <!--\n<!-- a note -->\nexcept my comments\n\n",
    )
    problems = _read(text).problems
    assert any(LICENSE in problem for problem in problems)
    assert all("HTML in or above the box" in problem for problem in problems)


@pytest.mark.parametrize("underline", ["  ===", "  ---", "  -"])
def test_an_underline_inside_a_box_makes_a_heading_and_keeps_the_box(
    underline: str,
) -> None:
    """GitHub's task list takes the box when its item opens, before the heading."""
    assert read_declarations(after(COC, underline)).problems == ()


def test_a_rule_at_the_margin_leaves_the_box() -> None:
    assert read_declarations(after(COC, "---")).problems == ()


def test_a_box_five_spaces_after_its_marker_is_code() -> None:
    text = description().replace(f"- [x] {COC}", f"-     [x] {COC}")
    (problem,) = read_declarations(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


@pytest.mark.parametrize(
    "comment",
    ["<!-- one -- two -->", "<!-->", "<!--->", "\\<!-- -->"],
    ids=["two-dashes", "short", "dash", "escaped"],
)
def test_a_comment_in_a_box_s_words_makes_it_doubtful(comment: str) -> None:
    """GitHub shows an escaped one as text, and how a browser ends others varies."""
    text = description().replace(f"- [x] {COC}", f"- [x] {COC[:-1]}{comment}.")
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


# --- the reader's work grows with a line's length, never faster (CORE-3167 review 2) -----
#
# Timing tests: they run their code in every run, and ``make bench`` (``--timing``)
# enforces the bound (tests/timing.py).


def timed(text: str):
    start = time.perf_counter()
    read = _read(text)
    return read, (time.perf_counter() - start) * 1000


@pytest.mark.parametrize(
    "line",
    ["> " * 24 + "x", ">\t" * 24 + "x", "> " * 24 + "- x"],
    ids=["spaces", "tabs", "list-marker"],
)
@pytest.mark.timing
def test_a_line_of_nested_quote_markers_is_read_in_one_pass(line: str) -> None:
    """24 markers took eight seconds when a space could belong to either side of one."""
    read, elapsed = timed(description() + line + "\n")
    assert read.problems == ()
    assert_within(elapsed, 1000, "24 nested quote markers")


@pytest.mark.timing
def test_unclosed_comment_openers_in_a_box_are_read_in_one_pass() -> None:
    """16,000 openers took fifteen seconds when each searched the rest of the line."""
    text = description().replace(f"- [x] {COC}", f"- [x] {COC} " + "<!--" * 16_000)
    read, elapsed = timed(text)
    (problem,) = read.problems
    assert COC in problem
    assert_within(elapsed, 1000, "16,000 comment openers")


LICENSE = REQUIRED["license_grant"]


@pytest.mark.parametrize(
    ("box", "line"),
    [
        (
            f"- [x] {LICENSE}",
            "   2) [x] except my comments, which stay all rights reserved",
        ),
        (
            f"-    [x] {LICENSE}",
            "    - [x] except my comments, which stay all rights reserved",
        ),
    ],
    ids=["numbered-inside", "lazy"],
)
def test_a_box_shaped_line_that_continues_a_box_is_its_words(
    box: str, line: str
) -> None:
    """GitHub joins it to the box above, so the statement reads as qualified."""
    text = description().replace(f"- [x] {LICENSE}", f"{box}\n{line}")
    (problem,) = read_declarations(text).problems
    assert "reworded" in problem and LICENSE in problem


def test_a_tag_alone_on_a_line_opens_raw_html_where_it_interrupts_nothing() -> None:
    text = without(COC) + f"\n<span>\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_a_tag_alone_on_a_line_after_a_paragraph_is_text() -> None:
    assert _read(without(COC) + f"\nNotes:\n<span>\n- [x] {COC}\n").problems == ()


def test_a_fence_in_an_item_without_a_box_ends_with_that_item() -> None:
    """The fence closes with the empty item; the next fence opens at the margin."""
    text = without(PRIVACY) + f"\n-\n  ```\n```\n- [x] {PRIVACY}\n"
    (problem,) = read_declarations(text).problems
    assert "is missing" in problem and PRIVACY in problem


def test_an_html_block_in_an_item_without_a_box_ends_with_that_item() -> None:
    assert _read(without(COC) + f"\n- note\n  <div>\n- [x] {COC}\n").problems == ()


@pytest.mark.parametrize(
    "words",
    [
        "I agree to the <span>Code</span> of Conduct.",
        'I agree to the <a href="https://example.org/coc">Code of Conduct</a>.',
        "I agree to the <code>Code</code> of <b>Conduct</b>.",
    ],
    ids=["span", "link", "styles"],
)
def test_plain_inline_tags_show_nothing(words: str) -> None:
    text = description().replace(f"- [x] {COC}", f"- [x] {words}")
    assert _read(text).problems == ()


def test_a_closing_tag_inside_a_box_is_inline_html() -> None:
    assert _read(after(COC, "  </pre>")).problems == ()


def test_a_tag_githubs_filter_shows_is_text() -> None:
    text = description().replace(
        f"- [x] {COC}", "- [x] I agree to the <title>Code</title> of Conduct."
    )
    (problem,) = _read(text).problems
    assert "reworded" in problem and COC in problem


@pytest.mark.parametrize(
    ("box", "shown"),
    [("-\t[x] ", True), ("-\t\t[x] ", False), ("  - \t[x] ", False)],
    ids=["one-tab", "two-tabs", "space-and-tab"],
)
def test_tabs_after_the_marker_count_as_columns(box: str, shown: bool) -> None:
    """Five columns or more before the box make the rest code."""
    read = read_declarations(description().replace(f"- [x] {COC}", box + COC))
    if shown:
        assert read.problems == ()
    else:
        (problem,) = read.problems
        assert COC in problem
        assert "keep the block as the pull request template gives it" in problem


def test_a_fence_indented_by_a_tab_inside_a_box_holds_code() -> None:
    text = after(PRIVACY, "\t```\n\t- [x] not a box\n\t```")
    assert read_declarations(text).problems == ()


@pytest.mark.parametrize(
    "line",
    ["* " * 30_000 + "x", "* " * 30_000 + "+ *", "- " * 2 + "1. " * 15_000 + "x"],
    ids=["stars-then-text", "stars-then-a-plus", "numbers"],
)
@pytest.mark.timing
def test_a_line_of_list_markers_is_read_in_one_pass(line: str) -> None:
    """30,000 markers took 47 seconds when each one looked for a break to the line's end."""
    read, elapsed = timed(description() + "\n" + line + "\n")
    assert read.problems == ()
    assert_within(elapsed, 2000, "a line of list markers")


@pytest.mark.parametrize(
    "words",
    ["<a" + " b" * 20_000, "<a b='" * 10_000, '<a b="' * 10_000],
    ids=["attributes", "single-quotes", "double-quotes"],
)
@pytest.mark.timing
def test_unfinished_tags_in_a_box_are_read_in_one_pass(words: str) -> None:
    text = description().replace(f"- [x] {COC}", f"- [x] {COC} {words}")
    read, elapsed = timed(text)
    (problem,) = read.problems
    assert COC in problem
    assert_within(elapsed, 1000, "unfinished tags in a box")


def test_a_box_three_spaces_in_inside_a_bulleted_item_is_read() -> None:
    """GitHub shows a nested box; one indented less than four spaces still counts."""
    text = without(COC) + f"\n- note\n   - [x] {COC}\n"
    assert read_declarations(text).problems == ()


def test_a_box_three_spaces_in_inside_a_numbered_item_is_set_elsewhere() -> None:
    """HTML in the numbered item can end its list early, and GitHub then shows the box numbered."""
    text = without(COC) + f"\n1. one\n   - [x] {COC}\n"
    (problem,) = read_declarations(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


def test_a_tag_line_after_a_quote_opens_raw_html() -> None:
    """The quote does not go on, so the tag opens an HTML block, as it would after an item."""
    text = without(COC) + f"\n> quote\n<span>\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_a_plain_line_after_a_quote_continues_it() -> None:
    assert (
        read_declarations(without(COC) + f"\n> quote\nmore\n- [x] {COC}\n").problems
        == ()
    )


def test_a_box_after_a_comment_left_open_is_doubtful_once_it_closes() -> None:
    """GitHub shows it; a browser may also end the comment where the reader cannot tell."""
    text = without(COC) + f"\n- note\n  <!-- a\n<!-- b -->\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


# --- CORE-3167 review 4: what GitHub shows in a box's item ---------------------------


@pytest.mark.parametrize(
    "space",
    ["\u00a0", "\u3000", "\u2003", "\u000c"],
    ids=["nbsp", "ideographic", "em", "ff"],
)
def test_a_line_of_other_space_is_not_blank(space: str) -> None:
    """CommonMark blanks a line only with spaces and tabs: GitHub joins the next words."""
    (problem,) = read_declarations(
        after(LICENSE, space + "\nexcept my comments")
    ).problems
    assert "reworded" in problem and LICENSE in problem


@pytest.mark.parametrize(
    "line",
    [
        "  <!-- --> except my comments.",
        "  <?x?> except my comments.",
        "  <link> except my comments.",
    ],
    ids=["comment", "instruction", "link-tag"],
)
def test_an_html_block_breaking_into_a_box_makes_it_doubtful(line: str) -> None:
    """In a tight list GitHub shows the block's text right after the box's words."""
    (problem,) = _read(after(LICENSE, line)).problems
    assert "HTML in or above the box" in problem and LICENSE in problem


def test_an_html_block_never_completes_a_statement() -> None:
    """In a loose list GitHub shows the block's text on a line of its own."""
    text = without(COC) + "\n- [x] I\n  <!-- c --> agree to the Code of Conduct.\n"
    (problem,) = _read(text).problems
    assert COC in problem


def test_a_statement_an_html_block_may_complete_counts_as_a_copy() -> None:
    """In a tight list GitHub shows "I" and the block's words as one statement."""
    text = description().replace(
        f"- [x] {LICENSE}\n",
        "- [x] I\n  <!-- c --> license my suggestions and comments under Apache-2.0.\n"
        f"- [x] {LICENSE}\n",
    )
    (problem,) = _read(text).problems
    assert "2 times" in problem and LICENSE in problem


def test_a_block_element_in_a_box_s_item_leaves_its_words() -> None:
    assert _read(after(COC, "  <div>a note</div>")).problems == ()


def test_boxes_after_a_quote_s_comment_closes_are_in_the_quote() -> None:
    """The comment swallowed the quote's closing tag, so GitHub shows the box quoted."""
    text = without(COC) + f"\n> <!--\n<!--\n-->\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


def test_a_quote_holding_code_takes_no_lazy_line() -> None:
    """After quoted code the next line is a paragraph of its own, which a fence interrupts."""
    text = without(COC) + f"\n>     code\nmore\n<x-tag a=1>\n  ```\n\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_a_quote_s_paragraph_takes_a_line_four_spaces_in() -> None:
    """The quoted line goes on the paragraph, so the next is lazy, and a tag line after it opens a block."""
    text = without(COC) + f"\n> words\n>     more\nlazy\n<x-tag a=1>\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_a_comment_left_open_in_a_quote_makes_the_rest_doubtful() -> None:
    read = _read("> <!-- quoting the template\n\n" + description())
    assert len(read.problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in read.problems)


def test_a_doubtful_second_copy_still_counts_as_a_copy() -> None:
    text = description() + f"\n- [x] {COC}\n  <!--\n<!-- a note -->\nmore\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


def test_a_pre_block_runs_across_blank_lines() -> None:
    text = without(COC) + f"\n<pre>\n\n- [x] {COC}\n</pre>\n"
    (problem,) = _read(text).problems
    assert "is missing" in problem and COC in problem


def test_an_empty_item_ends_at_a_blank_line() -> None:
    """The fence that follows opens at the margin, and holds the box."""
    text = without(COC) + f"\n-\n\n  ```\n- [x] {COC}\n"
    (problem,) = read_declarations(text).problems
    assert "is missing" in problem and COC in problem


def test_a_rule_closing_an_item_s_words_is_no_break_at_the_marker() -> None:
    """``- note * * *`` is an item whose words end in stars, not a thematic break."""
    text = without(COC) + f"\n- note * * *\n  <div>\n- [x] {COC}\n"
    assert _read(text).problems == ()


def test_a_numbered_box_whose_list_lost_its_tag_is_a_copy() -> None:
    """``<?php`` runs to the next ``>``, the numbered list's own tag: its box shows plain."""
    text = description() + f"\n</script>\n<?php\n\n1. [ ] {COC}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


def test_a_comment_spanning_lines_ends_one_left_open() -> None:
    """Its ``-->`` ends the comment left open before, so GitHub shows the box after."""
    text = (
        without(COC)
        + f"\n- note\n  <!--\ntext <!-- open\nclose --> text\n- [x] {COC}\n"
    )
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


# --- CORE-3167 review 5 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "block",
    ["  <!-- -->", "  <!--\n  -->", "  <?x?>", "  <!X>", "  <![CDATA[x]]>"],
    ids=["comment", "two-line-comment", "instruction", "declaration", "cdata"],
)
def test_html_without_text_breaking_into_a_box_makes_it_doubtful(block: str) -> None:
    """In a tight list the paragraph after the block shows on the box's line."""
    (problem,) = _read(after(LICENSE, block + "\n  except my comments")).problems
    assert "HTML in or above the box" in problem and LICENSE in problem


def test_a_bogus_comment_left_open_in_a_quote_keeps_what_follows_quoted() -> None:
    """It runs to the end of the quote's closing tag, so the box after shows quoted."""
    text = without(COC) + f"\n> <!X\n\n- [x] {COC}\n"
    (problem,) = _read(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


@pytest.mark.parametrize("opening", ["<del>", "<s>", "<strike>", "<details>"])
def test_a_strike_or_fold_left_open_makes_every_box_after_it_doubtful(
    opening: str,
) -> None:
    problems = _read(opening + "\n\n" + description()).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


def test_a_closed_fold_before_the_block_still_makes_every_box_doubtful() -> None:
    """Where a browser closes a fold is not followed: the check asks for it to go."""
    text = (
        "<details><summary>Notes</summary>\n\nA note.\n\n</details>\n\n" + description()
    )
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


def test_a_strikethrough_in_a_box_s_words_makes_it_doubtful() -> None:
    text = description().replace(
        f"- [x] {COC}", "- [x] I agree to the <del>Code of Conduct</del>."
    )
    problems = _read(text).problems
    assert any(
        "HTML in or above the box" in problem and COC in problem for problem in problems
    )
    # Every box after the opening is doubtful: the reader does not follow
    # where a browser closes it.
    assert any(
        "HTML in or above the box" in problem and PRIVACY in problem
        for problem in problems
    )


@pytest.mark.parametrize(
    "words",
    [
        "</li>~~{}<h2>~~\n  -",
        "</li>~{}<h2>~",
        "</ul>~~{}<h2>~~",
        "</li>~~{}<div>~~",
        "</li>~~{}<p>~~",
        "{}</li>~~zzz\n  q<h2>\n  r~~",
    ],
    ids=[
        "item-end-heading",
        "single-tilde",
        "list-end",
        "item-end-block",
        "item-end-paragraph",
        "across-lines",
    ],
)
def test_a_strikethrough_beside_a_block_tag_makes_every_box_after_it_doubtful(
    words: str,
) -> None:
    """A browser may leave GitHub's strikethrough open past the box, over the ones after it."""
    text = description().replace(f"- [x] {COC}", "- [x] " + words.format(COC))
    read = _read(text)
    assert read.ticked["privacy"] is False
    assert any(
        "HTML in or above the box" in problem and PRIVACY in problem
        for problem in read.problems
    )


@pytest.mark.parametrize(
    "words",
    ["zzz ~~x<br>y~~", "zzz ~~x<hr>y~~", "- zzz ~~x</li>y~~", "zzz ~~x~~\n\nzzz <p>y"],
    ids=["line-break", "rule", "closing-tag", "apart"],
)
def test_a_strikethrough_beside_a_tag_that_starts_no_block_in_it_is_safe(
    words: str,
) -> None:
    """A line break or a rule holds nothing, a closing tag starts nothing, and a blank line ends the paragraph."""
    read = _read(words + "\n\n" + description())
    assert all(read.ticked.values()) and read.problems == ()


#: An ordered list left open in a list item (`{}`: the Code of Conduct
#: statement): a browser takes the items after it into that list.
OPEN_ORDERED_LISTS = {
    "in-its-words": "- [x] {}<ol>",
    "after-its-item": "- [x] {}</li><ol>",
    "after-its-list": "- [x] {}</li></ul><ol>",
    "numbered-from-three": "- [x] {} <ol start=3>",
    "upper-case": "- [x] {}<OL>",
    "hidden": "- [x] {}<ol hidden>",
    "tab-before-an-attribute": "- [x] {}<ol\tstart=2>",
    "form-feed": "- [x] {}<ol\f>",
    "an-html-block-in-an-item": "- zzz\n  <ol>\n\n- [x] {}",
    "a-line-of-an-item": "- [ ] zzz\n  q<ol>\n- [x] {}",
}


@pytest.mark.parametrize(
    "layout", OPEN_ORDERED_LISTS.values(), ids=OPEN_ORDERED_LISTS.keys()
)
def test_an_ordered_list_left_open_in_an_item_makes_every_box_after_it_doubtful(
    layout: str,
) -> None:
    """GitHub shows the boxes after it numbered."""
    text = description().replace(f"- [x] {COC}", layout.format(COC))
    read = _read(text)
    assert read.ticked["privacy"] is False
    assert any(
        "HTML in or above the box" in problem and PRIVACY in problem
        for problem in read.problems
    )


@pytest.mark.parametrize(
    ("field", "before", "choice"),
    [
        ("relationship", "native speaker", "fluent"),
        ("credit", "anonymous", "my GitHub handle"),
    ],
)
def test_a_choice_after_an_ordered_list_left_open_keeps_its_default(
    field: str, before: str, choice: str
) -> None:
    text = description(**{field: choice}).replace(
        f"- [ ] {before}\n", f"- [ ] {before}<ol>\n"
    )
    assert getattr(read_declarations(text), field) is None


def test_a_bulleted_list_left_open_leaves_the_boxes_after_it_as_boxes() -> None:
    """A browser nests the items after it a level deeper, still bulleted."""
    read = _read(description().replace(f"- [x] {COC}", f"- [x] {COC}<ul>"))
    assert read.ticked["privacy"] is True


def _in_a_list_inside(text: str, first: str, last: str, lead: str = "1. zzz") -> str:
    """The lines from the one holding *first* to the one holding *last*, as a list inside the item *lead* opens."""
    start = text.rindex("\n", 0, text.index(first)) + 1
    end = text.index("\n", text.index(last))
    block = "\n".join(
        "   " + line if line else line for line in text[start:end].split("\n")
    )
    return text[:start] + lead + "\n" + block + text[end:]


def _named(read: Declarations, statement: str) -> bool:
    return any(statement in problem for problem in read.problems)


#: Numbered items a list may sit in.
NUMBERED_LEADS = {"point": "1. zzz", "from-seven": "7. zzz", "parenthesis": "1) zzz"}


@pytest.mark.parametrize("lead", NUMBERED_LEADS.values(), ids=NUMBERED_LEADS.keys())
def test_boxes_in_a_list_inside_a_numbered_item_are_never_ticked(lead: str) -> None:
    """HTML in the item can end the list early, and GitHub then shows the boxes numbered: set where the template never puts them."""
    text = _in_a_list_inside(description(), REQUIRED["original_work"], PRIVACY, lead)
    read = read_declarations(text)
    assert not any(read.ticked.values())
    for statement in REQUIRED.values():
        assert any(
            statement in problem
            and "keep the block as the pull request template gives it" in problem
            for problem in read.problems
        )


def test_boxes_in_a_list_inside_a_bulleted_item_are_ticked() -> None:
    """GitHub shows them bulleted, a level in."""
    text = _in_a_list_inside(description(), REQUIRED["original_work"], PRIVACY, "- zzz")
    read = read_declarations(text)
    assert all(read.ticked.values()) and read.problems == ()


#: HTML in a numbered item that ends the list inside it early, so that the
#: items after it join the numbered list (lead, then a box before the
#: statements, both written as in the list, or ``None``): a block element's
#: end tag, which a browser closes up to through the list, and a tag,
#: ``<?…`` or ``<!…`` an HTML block leaves open, which takes the list's own
#: opening tag.
LIST_BREAKERS = {
    "end-tag-in-a-box": ("1. zzz<div>", "- [ ] q</div>"),
    "end-tag-on-a-line-of-an-item": ("1. zzz<section>", "- [ ] q\n  r</section>"),
    "end-tag-of-another-heading": ("1. zzz<h4>", "- [ ] q</h6>"),
    "end-tag-in-an-html-block": ("1. zzz<address>", "- q\n  </address>\n"),
    "opened-in-an-html-block": ("1. zzz\n   <figure>\n", "- [ ] q</figure>"),
    "numbered-from-seven": ("7. zzz<dl>", "- [ ] q</dl>"),
    "numbered-with-a-parenthesis": ("1) zzz<main>", "- [ ] q</main>"),
    "processing-instruction": ("1. zzz\n   <div><?\n", None),
    "processing-instruction-after-a-void-element": ("1. zzz\n   <source><?\n", None),
    "declaration": ("1. zzz\n   <div><!X\n", None),
    "end-tag-of-a-digit": ("1. zzz\n   <div></3\n", None),
    "dash": ("1. zzz\n   <div><!-x\n", None),
    "cdata": ("1. zzz\n   <div><![CDATA[\n", None),
    "tag": ("1. zzz\n   <div\n", None),
    "tag-with-an-attribute": ("1. zzz\n   <div title=x\n", None),
}


@pytest.mark.parametrize(
    ("lead", "before"), LIST_BREAKERS.values(), ids=LIST_BREAKERS.keys()
)
def test_boxes_a_numbered_item_can_take_in_are_never_ticked(
    lead: str, before: str | None
) -> None:
    own = f"- [x] {REQUIRED['original_work']}"
    text = description()
    first = REQUIRED["original_work"]
    if before is not None:
        text, first = text.replace(own, before + "\n" + own), "q"
    read = _read(_in_a_list_inside(text, first, PRIVACY, lead))
    assert not any(read.ticked.values())
    assert all(_named(read, statement) for statement in REQUIRED.values())


@pytest.mark.parametrize(
    ("field", "before", "choice", "last"),
    [
        ("relationship", "native speaker", "fluent", "learning"),
        ("credit", "anonymous", "my GitHub handle", "this name"),
    ],
)
@pytest.mark.parametrize(
    ("lead", "closer"),
    [("1. zzz", ""), ("1. zzz<div>", "</div>")],
    ids=["plain", "div"],
)
def test_a_choice_in_a_list_inside_a_numbered_item_keeps_its_default(
    field: str, before: str, choice: str, last: str, lead: str, closer: str
) -> None:
    text = description(**{field: choice}).replace(
        f"- [ ] {before}\n", f"- [ ] {before}{closer}\n"
    )
    read = read_declarations(_in_a_list_inside(text, before, last, lead))
    assert getattr(read, field) is None


#: A bulleted list's end tag before the statements (`{}`: the first
#: statement's box). Where a browser closes the list is not followed.
LIST_ENDS = {
    "in-a-box": "- [ ] q</ul>\n{}",
    "after-an-item-end": "- [ ] q</li></ul>\n{}",
    "on-a-line-of-an-item": "- [ ] q\n  r</ul>\n{}",
    "an-html-block-in-an-item": "- q\n  </ul>\n\n{}",
    "in-the-statement": "{}</ul>",
    "upper-case": "- [ ] q</UL>\n{}",
    "space": "- [ ] q</ul >\n{}",
    "tab": "- [ ] q</ul\t>\n{}",
    "form-feed": "- [ ] q</ul\f>\n{}",
    "slash": "<div>\n</ul/>\n\n{}",
    "at-a-line-end": "<div>\n</ul\n>\n\n{}",
}


@pytest.mark.parametrize("layout", LIST_ENDS.values(), ids=LIST_ENDS.keys())
def test_a_list_end_tag_makes_every_box_after_it_doubtful(layout: str) -> None:
    """A browser closes an open list there, and the items after it leave it; where the tag stands is not followed."""
    own = f"- [x] {REQUIRED['original_work']}"
    read = _read(description().replace(own, layout.format(own)))
    assert not any(read.ticked[field] for field in REQUIRED if field != "original_work")
    assert any(
        "HTML in or above the box" in problem and PRIVACY in problem
        for problem in read.problems
    )


@pytest.mark.parametrize("tag", ["</ulx>", "</ul-x>"])
def test_a_longer_end_tag_name_is_no_list_end(tag: str) -> None:
    """A browser reads another element's end tag, which closes nothing here."""
    own = f"- [x] {REQUIRED['original_work']}"
    read = _read(description().replace(own, f"<div>\n{tag}\n\n{own}"))
    assert all(read.ticked.values()) and read.problems == ()


@pytest.mark.parametrize(
    ("field", "before", "choice"),
    [
        ("relationship", "native speaker", "fluent"),
        ("credit", "anonymous", "my GitHub handle"),
    ],
)
def test_a_choice_after_a_list_end_tag_keeps_its_default(
    field: str, before: str, choice: str
) -> None:
    text = description(**{field: choice}).replace(
        f"- [ ] {before}\n", f"- [ ] {before}</ul>\n"
    )
    assert getattr(read_declarations(text), field) is None


@pytest.mark.timing
def test_a_long_paragraph_is_read_in_one_pass() -> None:
    """30,000 one-letter lines took two seconds when each line re-read the paragraph."""
    read, elapsed = timed(description() + "\nnote\n" + "x\n" * 30_000)
    assert read.problems == ()
    assert_within(elapsed, 1000, "a paragraph of 30,000 lines")


@pytest.mark.parametrize("tag", ["<del>", "<details>"])
def test_a_strike_or_fold_tag_in_a_code_span_still_makes_every_box_doubtful(
    tag: str,
) -> None:
    """Code spans are not followed: GitHub's rule for their ends is not the reader's."""
    text = f"Write `{tag}` to fold or strike a note.\n\n" + description()
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


def test_a_box_after_a_comment_left_open_is_doubtful_however_it_closes() -> None:
    """A code span's ``<!--`` and ``-->`` are text: GitHub hides the box after."""
    text = (
        without(COC)
        + f"\n- note\n  <!--\ntext `<!-- open` and `close -->` text\n- [x] {COC}\n"
    )
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


# --- CORE-3167 review 5: a comment a browser ends where the reader cannot tell -----


@pytest.mark.parametrize(
    "line",
    [
        "text <!X <!-- > and --> more",
        "text \\<!-- a --> more",
        'text <a title="<!--"> and --> more',
    ],
    ids=["declaration", "escaped", "attribute"],
)
def test_no_box_after_a_comment_left_open_passes(line: str) -> None:
    """GitHub hides every box after ``<div><!--``; the reader reads the line as closing it."""
    text = f"<div><!--\n\n{line}\n\n" + description()
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


@pytest.mark.parametrize(
    "closer",
    [
        "<!X -->",
        "<?x --> ?>",
        '<a title="-->">',
        "<![CDATA[ --> ]]>",
    ],
    ids=["declaration", "instruction", "attribute", "cdata"],
)
def test_a_comment_closed_inside_other_html_never_passes_the_box(closer: str) -> None:
    """A browser ends the comment at that ``-->``; the words land in the box's item."""
    text = (
        without(LICENSE)
        + f"\n- [x] {LICENSE}\n  <!--\n\ntext {closer} except my comments\n"
    )
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and LICENSE in problem


def test_a_comment_opener_inside_a_declaration_never_hides_a_copy() -> None:
    """A browser reads ``<!X`` to the first ``>``, so GitHub shows the unticked copy."""
    text = f"<!X\n<!--\n>\n\n- [ ] {LICENSE}\n\n<!--\n-->\n\n" + description()
    assert read_declarations(text).problems


def test_a_numbered_box_after_a_bogus_comment_left_open_in_a_quote_stays_quoted() -> (
    None
):
    """``<!X`` runs to the end of the quote's closing tag, never into the list's opening tag."""
    text = without(COC) + f"\n> <!X\n\n1. [x] {COC}\n"
    (problem,) = _read(text).problems
    assert COC in problem
    assert "keep the block as the pull request template gives it" in problem


# --- CORE-3167 review 6: HTML a browser reads where GitHub passes on text or other HTML ---


def every_box_doubtful(text: str) -> None:
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED), problems
    assert all("HTML in or above the box" in problem for problem in problems)


@pytest.mark.parametrize(
    "line",
    [
        "note <?x > <!-- ?>",
        "note <![CDATA[ > <!-- ]]>",
        "note <?x > <a title=' ?>",
        "note <?x\nmore > <!-- ?>",
        "# A heading <?x > <!-- ?>",
        "> A quote <?x > <!-- ?>",
        "| a | <?x > <!-- ?> |\n| - | - |",
        "note `<?x > <!-- ?>` in code",
    ],
    ids=[
        "instruction",
        "cdata",
        "attribute",
        "spanning-lines",
        "heading",
        "quote",
        "table",
        "code-span",
    ],
)
def test_html_a_browser_reads_inside_an_instruction_makes_every_box_doubtful(
    line: str,
) -> None:
    """GitHub passes ``<?…?>`` on whole; a browser ends it at the first ``>``."""
    every_box_doubtful(f"{line}\n\n" + description())


@pytest.mark.parametrize(
    "line", ["note <?x ?>", "note <![CDATA[ x ]]>", "note <?x a?b ?>"]
)
def test_an_instruction_a_browser_ends_where_github_does_changes_nothing(
    line: str,
) -> None:
    assert _read(f"{line}\n\n" + description()).problems == ()


def test_html_inside_an_instruction_in_a_box_s_words_makes_every_box_after_doubtful() -> (
    None
):
    """The box's own words read as reworded: GitHub shows the instruction as text."""
    text = description().replace(f"- [x] {COC}", f"- [x] {COC} <?x > <!-- ?>")
    read = _read(text)
    assert read.ticked["coc_agreed"] is False
    assert any(
        "HTML in or above the box" in problem and PRIVACY in problem
        for problem in read.problems
    )


@pytest.mark.parametrize(
    "line",
    [
        "note <!-- x ---> <a title=' -->",
        "note <!-- x --!> <a title=' -->",
        "note <!-- a\nb ---> <a title=' -->",
    ],
    ids=["dash-before-end", "bang-end", "spanning-lines"],
)
def test_a_comment_a_browser_ends_before_github_makes_every_box_doubtful(
    line: str,
) -> None:
    """GitHub runs ``<!-- x --->`` on to the next ``-->``; a browser ends it at once."""
    every_box_doubtful(f"{line}\n\n" + description())


@pytest.mark.parametrize("comment", ["<!-- a --->", "<!-- a --!> b -->"])
def test_a_comment_in_a_box_s_words_that_github_may_show_makes_it_doubtful(
    comment: str,
) -> None:
    text = description().replace(
        f"- [x] {COC}", f"- [x] I agree {comment} to the Code of Conduct."
    )
    problems = _read(text).problems
    assert any(
        "HTML in or above the box" in problem and COC in problem for problem in problems
    )


@pytest.mark.parametrize(
    "opening",
    [
        "<div title='",
        '<div title="',
        "<p class=x title='",
        "<div a = '",
        "> <div title='",
        "<div\ntitle='",
        "<!--\n--!> <a title='\n-->",
        "<!--> <div title=' -->",
        "<!---> <div title=' -->",
    ],
    ids=[
        "single",
        "double",
        "second-attribute",
        "spaced",
        "in-a-quote",
        "next-line",
        "after-a-comment",
        "after-an-empty-comment",
        "after-a-dash-comment",
    ],
)
def test_an_attribute_value_left_open_makes_every_box_doubtful(opening: str) -> None:
    """It runs on to the next such quote mark in GitHub's HTML, hiding what lies between."""
    every_box_doubtful(f"{opening}\n\n" + description())


@pytest.mark.parametrize(
    "block", ["<div title='x'>", '<div title="x" data-a=b>', "<div title='>'>"]
)
def test_an_attribute_value_closed_in_its_block_changes_nothing(block: str) -> None:
    assert _read(f"{block}\n\n" + description()).problems == ()


@pytest.mark.parametrize("opening", ["<div", "<div title=x", "</div"])
def test_a_tag_left_open_before_a_numbered_box_shows_it_plain(opening: str) -> None:
    """The tag runs to the end of the list's own opening tag: the box shows plain."""
    text = description() + f"\n{opening}\n\n1. [ ] {COC}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize(
    "html",
    [
        "note </s> <s>",
        "note ` <s> `` b",
        "note \\` <s> ` b",
        "``x <s>``",
        "```<s>\n```",
        "    <s>",
        "<!-- <s> -->",
        '<a title="<s>">x</a>',
        'note <s\ntitle="x">',
        "<details\n>",
        "<details open>",
        "<DEL>",
        "note <strike\ttitle=x>",
        '<bdo dir="rtl">',
        "<noscript>",
        "<template>",
        "<object>",
        "<dialog>",
        # CORE-3167 review 7: every element that is not safe.
        "<svg>\n<![CDATA[",
        "<math>",
        "<rp>",
        "<ruby>",
        "<blockquote>",
        "<table>",
        "<tr>",
        "<caption>",
        "<bdi>",
        "<video>",
        "<select>",
        "<label>",
        "<sub>" * 12,
        "<small title=1>" * 3,
        "<code>a</code> <code>b</code> <tt>c</tt>",
    ],
)
def test_an_opening_that_is_not_safe_anywhere_makes_every_box_doubtful(
    html: str,
) -> None:
    """A browser may close it or not: where is not followed, so the check asks for it to go."""
    every_box_doubtful(f"{html}\n\n" + description())


@pytest.mark.parametrize(
    "html",
    [
        "<span>x</span>",
        "<sup>1</sup>",
        "<sup>1</sup> <sub>2</sub>",
        "<code>x</code>",
        "<summary>x</summary>",
        "<section>",
        "<link>",
        '<img src="x.png" alt="x">',
        "<delta>",
        "<sx>",
        "List<T> and Map<K, V>",
    ],
)
def test_other_tags_before_the_block_change_nothing(html: str) -> None:
    assert _read(f"{html}\n\n" + description()).problems == ()


def test_every_safe_or_shrinking_name_is_an_element() -> None:
    """A misspelt name would leave the element it meant among the ones refused, or safe by mistake."""
    from legesher_i18n.intake import review_declarations as module

    assert module._SAFE_ELEMENTS <= module._ELEMENTS
    assert module._SHRINKING_ELEMENTS <= module._ELEMENTS
    assert not module._SAFE_ELEMENTS & module._SHRINKING_ELEMENTS


@pytest.mark.parametrize("tag", ['<bdo dir="rtl">', "<bdi>"])
def test_a_direction_tag_in_a_box_s_words_makes_it_doubtful(tag: str) -> None:
    """``<bdo dir="rtl">`` shows the statement's letters in reverse."""
    text = description().replace(f"- [x] {COC}", f"- [x] {tag}{COC}</b>")
    read = _read(text)
    assert read.ticked["coc_agreed"] is False
    assert any(
        "HTML in or above the box" in problem and COC in problem
        for problem in read.problems
    )


@pytest.mark.parametrize(
    "opening",
    ['<a title="<!--">', "<!X <!-- >", "- note\n  <!-- x --!>"],
    ids=["attribute", "declaration", "bang-end"],
)
def test_a_box_the_reader_takes_as_hidden_still_counts_as_a_copy(opening: str) -> None:
    """A browser ends none of these as the reader does: GitHub shows the box after."""
    text = description() + f"\n{opening}\n\n- [ ] {COC}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize(
    ("choices", "field", "extra"),
    [
        ({"credit": "my GitHub handle"}, "credit", "anonymous"),
        ({"relationship": "fluent"}, "relationship", "native speaker"),
    ],
    ids=["credit", "relationship"],
)
def test_a_ticked_choice_the_reader_doubts_leaves_no_choice(
    choices: dict, field: str, extra: str
) -> None:
    """GitHub may show both ticked: the safe default stands, never the other tick."""
    picks = {"relationship": None, "credit": None, **choices}
    text = description(**picks) + f'\n<a title="<!--">\n\n- [x] {extra}\n'
    read = _read(text)
    assert getattr(read, field) is None
    assert any(f"{field} boxes" in note for note in read.notes)


@pytest.mark.parametrize(
    "line",
    [
        "<s " * 21_000,
        "<div title=x " * 5_000,
        "<!-- x -->" * 6_000,
        "<?x ?>" * 10_000,
        "x <!-- a -- b -->" * 4_000,
        "<!---->" * 9_000,
        "x " + "<?" * 30_000 + "?>",
    ],
    ids=[
        "wrap-openings",
        "tag",
        "comments",
        "instructions",
        "inline-comments",
        "dashes",
        "nested-instructions",
    ],
)
@pytest.mark.timing
def test_html_of_many_parts_is_read_in_one_pass(line: str) -> None:
    """64,000 characters of ``<s `` took half a second when each opening searched for its ``>``.

    Each takes a few milliseconds read in one pass, and a search to the end
    per part takes a tenth of a second or more.
    """
    read, elapsed = timed(line + "\n\n" + description())
    assert read.problems is not None
    assert_within(elapsed, 100, "64,000 characters of HTML parts")


@pytest.mark.timing
def test_bogus_comment_openers_in_a_box_s_item_are_read_in_one_pass() -> None:
    """30,000 ``<!`` took two thirds of a second when each searched the rest for a ``>``."""
    text = description().replace(f"- [x] {COC}", f"- [x] {COC}\n  <?x " + "<!" * 30_000)
    read, elapsed = timed(text)
    assert any(COC in problem for problem in read.problems)
    assert_within(elapsed, 100, "30,000 bogus comment openers")


def test_html_a_browser_reads_inside_an_instruction_in_a_box_s_item_makes_it_doubtful() -> (
    None
):
    """A later ``-->`` a browser reads would put what follows into the box's item."""
    text = without(COC) + f"\n- [x] {COC}\n\n  note <?x > <!-- ?>\n"
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


def test_an_attribute_value_left_open_in_a_box_s_item_makes_it_doubtful() -> None:
    text = without(COC) + f"\n- [x] {COC}\n\n  <div title='\n"
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and COC in problem


def test_a_choice_github_may_show_with_more_words_leaves_no_choice() -> None:
    """GitHub shows "native" and the comment's text after it: "native speaker", ticked."""
    text = description(relationship="fluent") + "\n- [x] native\n  <!-- x -->speaker\n"
    read = read_declarations(text)
    assert read.relationship is None


# --- CORE-3167 review 7: lines the reader never read, and HTML in a box's words ------


@pytest.mark.parametrize(
    "quote",
    [
        "> - a\n>     <!--",
        "> - a\n>\n>     <div title='",
        "> I checked the forms:\n>     <?x > <!-- ?>",
        "> > a\n>     <?x > <!-- ?>",
        "> 1.  a\n>\n>     <!--",
        "> # A quoted heading <?x > <!-- ?>",
    ],
    ids=[
        "item-comment",
        "item-attribute",
        "paragraph",
        "nested-quote",
        "numbered",
        "heading",
    ],
)
def test_html_four_spaces_in_a_quote_makes_every_box_doubtful(quote: str) -> None:
    """GitHub reads the line as the item's or the paragraph's words, never as code."""
    every_box_doubtful(f"{quote}\n\n" + description())


def test_a_line_four_spaces_in_a_quote_s_item_makes_the_boxes_after_doubtful() -> None:
    """GitHub takes ``b`` into the item and ``c`` lazily; the tag line then opens a block holding the box."""
    text = without(LICENSE) + f'\n> - a\n>     b\nc\n<a title="x">\n- [x] {LICENSE}\n'
    (problem,) = _read(text).problems
    assert "HTML in or above the box" in problem and LICENSE in problem


@pytest.mark.parametrize(
    "tag", ["table", "tr", "td", "th", "tbody", "thead", "tfoot", "caption", "section"]
)
def test_a_tag_that_is_no_block_on_github_runs_its_text_on_from_a_box(tag: str) -> None:
    """A browser drops a table's tags outside a table, and GitHub drops ``<section>``."""
    problems = _read(after(LICENSE, f"  <{tag}>\n  except my comments")).problems
    assert any(
        "HTML in or above the box" in problem and LICENSE in problem
        for problem in problems
    )


def test_text_after_a_table_in_a_box_s_item_makes_it_doubtful() -> None:
    """A browser moves text after an open table to before it: onto the box's line."""
    text = description().replace(
        f"- [x] {COC}\n", f"- [x] {COC}\n  <table>\n\n<span>\nexcept my comments\n\n"
    )
    problems = _read(text).problems
    assert any(
        "HTML in or above the box" in problem and COC in problem for problem in problems
    )


@pytest.mark.parametrize(
    "html",
    [
        "<q>anonymous</q>",
        "<?x?>anonymous",
        "<![CDATA[x]]>anonymous",
        "<img src=x>anonymous",
        "<foo>anonymous</foo>",
    ],
)
def test_a_ticked_choice_whose_words_hold_html_leaves_no_credit(html: str) -> None:
    """GitHub shows "anonymous" ticked beside the handle: the safe default stands."""
    text = description(credit="my GitHub handle") + f"\n- [x] {html}\n"
    read = _read(text)
    assert read.credit is None
    assert any("credit boxes" in note for note in read.notes)


def test_a_ticked_relationship_whose_words_hold_html_leaves_none() -> None:
    text = description(relationship="native speaker") + "\n- [x] <q>learning</q>\n"
    assert read_declarations(text).relationship is None


@pytest.mark.parametrize(
    "words", ["I <?x?> agree to the Code of Conduct.", f"{COC}<svg>"]
)
def test_a_statement_whose_words_hold_html_counts_as_a_copy(words: str) -> None:
    """GitHub shows the statement twice, one box unticked."""
    text = without(COC) + f"\n- [ ] {words}\n- [x] {COC}\n"
    problems = _read(text).problems
    assert any("2 times" in problem and COC in problem for problem in problems)


def test_a_ticked_box_github_shows_without_words_is_no_choice() -> None:
    text = description(credit="my GitHub handle") + "\n- [x] <img src=x>\n"
    read = _read(text)
    assert read.credit == ("handle", None)
    assert read.problems == ()


def test_a_box_line_in_an_html_block_after_an_unsafe_opening_counts_as_ticked() -> None:
    """Once the reader is unsure what follows, GitHub may show the line as a box."""
    text = description(credit="my GitHub handle") + "\n<table>\n- [x] anonymous\n"
    assert read_declarations(text).credit is None


def test_a_box_line_in_a_fence_after_an_irregular_comment_counts_as_a_copy() -> None:
    """A browser ends the comment early: what GitHub shows after it is not known."""
    text = description() + f"\nnote <!-- x ---> y\n\n```\n- [ ] {COC}\n```\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.timing
def test_html_in_a_box_s_words_is_read_in_one_pass() -> None:
    """Each kind of ``<?…``, ``<![CDATA[…`` and ``<!…`` searches for its end at most once."""
    words = "<?" * 10_000 + "<![CDATA[" * 3_000 + "<!x" * 10_000 + "<b " * 5_000
    text = description().replace(f"- [x] {COC}", f"- [x] {COC} {words}")
    read, elapsed = timed(text)
    assert any(COC in problem for problem in read.problems)
    assert_within(elapsed, 100, "HTML of many parts in a box's words")


def test_html_in_a_code_span_in_a_box_s_words_is_read_as_it_is() -> None:
    """GitHub shows a code span's characters as they are: the typed name keeps them."""
    text = description(credit=None) + "\n- [x] this name: `<q>Madi</q>`\n"
    assert _read(text).credit == ("name", "<q>Madi</q>")


def test_a_box_without_words_github_shows_with_a_statement_counts_as_a_copy() -> None:
    """GitHub drops ``<section>`` and shows its words on the empty box's line."""
    text = description() + f"\n- [ ] <span></span>\n  <section>{COC}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize(
    "words",
    [
        "I agree to the <q>Code of Conduct</q>.",
        "I agree to the <img src=x>Code of Conduct.",
        "I agree to the\n  <bdo dir=rtl>Code of Conduct.</bdo>",
        "I agree to the\n  <del>Code of Conduct.</del>",
    ],
    ids=["quote-marks", "image", "direction-next-line", "strike-next-line"],
)
def test_a_tag_that_is_not_plain_in_a_box_s_words_makes_it_doubtful(words: str) -> None:
    """GitHub shows the words otherwise; on the box's second line no opening before it applies."""
    text = description().replace(f"- [x] {COC}", f"- [x] {words}")
    problems = _read(text).problems
    assert any(
        "HTML in or above the box" in problem and COC in problem for problem in problems
    )


# --- CORE-3167 review 8: GitHub's task list, words that look alike, the tag filter -------


@pytest.mark.parametrize(
    "form", ["<{}/x>", "<{}//>", "<{}/ >"], ids=["x", "slashes", "space"]
)
@pytest.mark.parametrize("name", sorted(declarations_module._FILTERED_TAGS))
def test_a_filtered_tag_github_passes_on_makes_every_box_after_it_doubtful(
    name: str, form: str
) -> None:
    """GitHub's tag filter shows ``<title>`` as text, but not ``<title/x>``: a browser reads the rest as its text."""
    text = f"<div>{form.format(name)}\n\n" + description()
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


@pytest.mark.parametrize(
    "form", ["<{}>", "<{}/>", "<{} x>"], ids=["plain", "self-closing", "attribute"]
)
@pytest.mark.parametrize("name", sorted(declarations_module._FILTERED_TAGS))
def test_a_filtered_tag_github_shows_as_text_changes_nothing(
    name: str, form: str
) -> None:
    text = f"<div>{form.format(name)}\n\n" + description()
    assert _read(text).problems == ()


@pytest.mark.parametrize(
    "words",
    [
        "anonymous <!-- [x] -->",
        '<a title="[x]">anonymous</a>',
        '[anonymous](#x "[x]")',
        "<![CDATA[x]]>anonymous",
        'anonymous <span title="[X]"></span>',
    ],
    ids=["comment", "attribute", "link-title", "cdata", "capital"],
)
def test_an_x_anywhere_on_an_unticked_box_s_line_leaves_no_choice(words: str) -> None:
    """cmark-gfm ticks a box when ``[x]`` or ``[X]`` stands anywhere on its line."""
    text = description(credit="my GitHub handle") + f"\n- [ ] {words}\n"
    assert read_declarations(text).credit is None


def test_an_x_anywhere_on_an_unticked_relationship_line_leaves_no_relationship() -> (
    None
):
    text = description() + "\n- [ ] learning <!-- [x] -->\n"
    assert read_declarations(text).relationship is None


def test_a_statement_ticked_only_by_an_x_later_on_its_line_is_doubtful() -> None:
    """GitHub shows it ticked; another task list reader may not."""
    text = description().replace(
        f"- [x] {COC}", f'- [ ] {COC} <span title="[x]"></span>'
    )
    (problem,) = _read(text).problems
    assert "HTML" in problem and COC in problem


def test_a_box_line_in_an_html_block_ticked_by_an_x_later_on_it_leaves_no_choice() -> (
    None
):
    text = (
        description(credit="my GitHub handle")
        + "\n<table>\n- [ ] anonymous <!-- [x] -->\n"
    )
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "box",
    ["- [x]\n  {}", "- - [x] {}", "* + [x] {}", "1. - [x] {}"],
    ids=["line-end", "two-bullets", "star-plus", "number-bullet"],
)
def test_a_box_github_shows_as_text_is_set_where_the_template_never_puts_it(
    box: str,
) -> None:
    """GitHub's task list needs a space after the box, and the box right after the line's first marker."""
    text = description().replace(f"- [x] {COC}\n", box.format(COC) + "\n")
    (problem,) = read_declarations(text).problems
    assert COC in problem and "never puts it" in problem


@pytest.mark.parametrize(
    "box",
    ["- [x]\n{}", "- [x]\n  {}", "- - [x] {}", "1. - [x] {}"],
    ids=["lazy", "indented", "two-bullets", "number-bullet"],
)
def test_a_choice_github_shows_as_text_is_no_choice(box: str) -> None:
    text = (
        description(credit="my GitHub handle") + "\n" + box.format("anonymous") + "\n"
    )
    read = read_declarations(text)
    assert read.credit == ("handle", None)
    assert read.problems == ()


def test_a_box_with_nothing_after_it_on_its_line_takes_no_lazy_line() -> None:
    """GitHub shows an empty box, then the next line as a paragraph of its own."""
    text = description(credit="my GitHub handle") + "\n- [x] \nanonymous\n"
    assert read_declarations(text).credit == ("handle", None)
    text = description().replace(f"- [x] {COC}\n", f"- [x] \n{COC}\n")
    (problem,) = read_declarations(text).problems
    assert COC in problem and "missing" in problem


def test_a_box_with_nothing_after_it_on_its_line_takes_an_indented_line() -> None:
    text = description(credit=None) + "\n- [x] \n  anonymous\n"
    assert read_declarations(text).credit == ("anonymous", None)


@pytest.mark.parametrize(
    "box",
    ["- \v[x] anonymous", "- \f[x] anonymous", "- [x]\vanonymous"],
    ids=["tabulation-before", "form-feed-before", "tabulation-after"],
)
def test_a_box_github_shows_with_a_control_beside_it_leaves_no_choice(box: str) -> None:
    """GitHub ticks the box and shows ``] anonymous`` or a tabulation before the word."""
    text = description(credit="my GitHub handle") + f"\n{box}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "words",
    [
        "anonymous",
        "[anonymous](u)",
        "anon<?z?>ymous",
        "[anonymous](u)<?z?>",
        "<q>anonymous</q>",
        "<!--[anonymous](u)-->",
    ],
    ids=[
        "plain",
        "linked",
        "instruction-inside",
        "linked-before-an-instruction",
        "quoted",
        "link-in-a-comment-read-as-text-too",
    ],
)
def test_a_ticked_box_github_shows_numbered_leaves_no_choice(words: str) -> None:
    """GitHub shows ``1. [x] [anonymous](u)`` as a ticked ``anonymous``: links and HTML are read there too."""
    text = description(credit="my GitHub handle") + f"\n1. [x] {words}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "words",
    [
        "*anonymous*",
        "`anonymous`",
        "[anonymous](https://example.org)",
        "anonymous\u200b",
        "anony\u00admous",
        "\u2060anonymous",
        "\u200eanonymous",
        "\ufeffanonymous",
        "\u0430nonymous",
        "\uff41\uff4e\uff4f\uff4e\uff59\uff4d\uff4f\uff55\uff53",
        "\u202esuomynona",
        "anon\u202esuomy",
        "anonymous.",
        "anonyrnous",
        "&#97;nonymous",
    ],
    ids=[
        "emphasis",
        "code",
        "link",
        "zero-width-space",
        "soft-hyphen",
        "word-joiner",
        "left-to-right-mark",
        "byte-order-mark",
        "cyrillic-a",
        "fullwidth",
        "reversed",
        "half-reversed",
        "full-stop",
        "r-n",
        "reference",
    ],
)
def test_words_github_shows_as_a_choice_leave_no_choice(words: str) -> None:
    """A ticked box that looks like ``anonymous`` on the page may be read as that choice."""
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    read = read_declarations(text)
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


@pytest.mark.parametrize(
    "words",
    ["*learning*", "Iearning", "1earning", "|earning", "fluent", "flu\u0435nt"],
    ids=["emphasis", "capital-i", "digit-one", "bar", "plain", "cyrillic-e"],
)
def test_words_github_shows_as_a_relationship_leave_no_relationship(
    words: str,
) -> None:
    """A second ticked relationship, word for word or only alike, leaves none."""
    text = description() + f"\n- [x] {words}\n"
    assert read_declarations(text).relationship is None


@pytest.mark.parametrize(
    "words", ["an0nymous", "AN0NYM0US"], ids=["digit-zero", "capitals-and-zeros"]
)
def test_a_digit_that_looks_like_a_letter_leaves_no_choice(words: str) -> None:
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "words",
    [
        "\u0928\u092e\u0938\u094d\u0924\u0947",
        "\u0645\u064e\u062c\u0652\u0647\u064f\u0648\u0644",
        "\u0dc1\u0dca\u200d\u0dbb\u0dd3",
        "\u0e44\u0e21\u0e48\u0e23\u0e30\u0e1a\u0e38",
        # As many letters as the name choice's opening words, or more.
        "\u0905\u0928\u093e\u092e \u092f\u094b\u0917\u0926\u093e\u0928\u0915\u0930\u094d\u0924\u093e",
        "\u533f\u540d\u306e\u8ca2\u732e\u8005\u3067\u3059",
    ],
    ids=[
        "devanagari",
        "vocalised-arabic",
        "sinhala-zwj",
        "thai",
        "devanagari-long",
        "cjk",
    ],
)
def test_words_in_another_script_are_no_lookalike(words: str) -> None:
    """Only a box with a Latin letter can look like a choice: other scripts are words of their own."""
    text = (
        description(credit="my GitHub handle")
        + f"\n- [x] {words}\n- [x] {words}\u200b\n"
    )
    read = read_declarations(text)
    assert read.credit == ("handle", None)
    assert read.problems == ()


@pytest.mark.parametrize(
    "copy",
    [
        f"*{COC}*",
        f"{COC}\u200b",
        COC.replace("Conduct", "C\u043enduct"),
        COC.replace("Code", "Co\u00adde"),
    ],
    ids=["emphasis", "zero-width-space", "cyrillic-o", "soft-hyphen"],
)
def test_a_statement_github_shows_twice_is_named_when_one_copy_looks_alike(
    copy: str,
) -> None:
    text = description() + f"\n- [ ] {copy}\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem and COC in problem


def test_a_reworded_statement_names_the_characters_that_show_nothing() -> None:
    text = description().replace(f"- [x] {COC}", f"- [x] {COC}\u200b")
    (problem,) = read_declarations(text).problems
    assert "reworded" in problem and "[U+200B]" in problem


@pytest.mark.parametrize(
    "copy",
    [
        COC.replace("Code of", "Code\x1fof"),
        COC.replace("Code of", "Code\x85of"),
        COC.replace("Code of", "Code\u2028of"),
        f"{COC}\n  \x85",
    ],
    ids=["unit-separator", "next-line", "line-separator", "next-line-alone"],
)
def test_a_control_character_is_not_a_space(copy: str) -> None:
    """A browser shows no space for it, so the words are not the statement's."""
    text = description().replace(f"- [x] {COC}", f"- [x] {copy}")
    (problem,) = read_declarations(text).problems
    assert COC in problem


@pytest.mark.parametrize(
    "space", ["\u00a0", "\u3000", "\u202f"], ids=["no-break", "ideographic", "narrow"]
)
def test_a_unicode_space_is_a_space(space: str) -> None:
    text = description().replace(f"- [x] {COC}", f"- [x] {COC.replace(' ', space)}")
    assert read_declarations(text).problems == ()


def test_a_source_tag_starts_an_html_block_and_a_search_tag_does_not() -> None:
    """cmark-gfm keeps CommonMark 0.29's block tags: ``source``, not ``search``."""
    swallowed = without(COC) + f"\nnote\n<source>\n- [x] {COC}\n"
    (problem,) = _read(swallowed).problems
    assert COC in problem and "missing" in problem
    shown = without(COC) + f"\nnote\n<search>\n- [x] {COC}\n"
    assert _read(shown).problems == ()


def test_a_declaration_in_a_box_s_words_leaves_no_choice() -> None:
    """GitHub hides ``<!DOCTYPE html>`` and shows ``anonymous`` ticked."""
    text = description(credit="my GitHub handle") + "\n- [x] <!DOCTYPE html>anonymous\n"
    assert read_declarations(text).credit is None


# --- CORE-3167 review 9: cmark-gfm's ASCII rules, and words that show as a choice ----------

FIRST = REQUIRED["original_work"]


@pytest.mark.parametrize(
    "after",
    ["\u00a0", "\x85", "\v", "\f", "\u2028", "\u3000", "\u2000", "\x1f"],
    ids=[
        "no-break-space",
        "next-line",
        "tabulation",
        "form-feed",
        "line-separator",
        "ideographic-space",
        "en-quad",
        "unit-separator",
    ],
)
def test_a_fence_closer_with_more_than_spaces_or_tabs_after_it_closes_nothing(
    after: str,
) -> None:
    """cmark-gfm lets only spaces and tabs follow a closing fence: the rest stays code."""
    read = read_declarations(f"```\nx\n```{after}\n\n" + description())
    assert read.missing_block
    assert not any(read.ticked.values())


def test_a_fence_closer_with_spaces_and_tabs_after_it_closes_the_fence() -> None:
    assert read_declarations("```\nx\n``` \t\n\n" + description()).problems == ()


@pytest.mark.parametrize(
    "opening",
    [
        "<span\f>",
        "<div\v>",
        "<pre\f>",
        "</span\f>",
        "<span id\f=x>",
        "<span>\f",
        "<x-y\v>",
        "<p\v>",
    ],
    ids=[
        "span-form-feed",
        "div-tabulation",
        "pre-form-feed",
        "closing-form-feed",
        "attribute-form-feed",
        "form-feed-after",
        "custom-tabulation",
        "p-tabulation",
    ],
)
def test_a_tag_with_a_tabulation_or_form_feed_starts_an_html_block(
    opening: str,
) -> None:
    """cmark-gfm counts a line tabulation and a form feed as space in a tag."""
    text = description().replace(f"- [x] {FIRST}", f"{opening}\n- [x] {FIRST}")
    problems = _read(text).problems
    assert len(problems) == len(REQUIRED)
    assert all("missing" in problem for problem in problems)


@pytest.mark.parametrize("line", ["<span>\v", "<span\v"], ids=["after", "unclosed"])
def test_a_tabulation_after_a_tag_or_in_an_unclosed_one_starts_no_block(
    line: str,
) -> None:
    """Only a space, tab or form feed may follow the tag of a block that starts with it."""
    text = description().replace(f"- [x] {FIRST}", f"{line}\n- [x] {FIRST}")
    assert _read(text).problems == ()


def test_an_attribute_after_a_form_feed_left_open_makes_every_box_doubtful() -> None:
    problems = _read("<div\ftitle='\n\n" + description()).problems
    assert len(problems) == len(REQUIRED)
    assert all("HTML in or above the box" in problem for problem in problems)


@pytest.mark.parametrize(
    "marker",
    ["\u0661.", "\u0967.", "\uff11.", "\u0e51)"],
    ids=["arabic-indic", "devanagari", "fullwidth", "thai"],
)
def test_a_digit_of_another_script_starts_no_list(marker: str) -> None:
    """cmark-gfm's list markers take ASCII digits only: the fence after one is not in an item."""
    read = read_declarations(f"{marker} note\n   ```\n" + description())
    assert read.missing_block
    assert not any(read.ticked.values())


def test_an_ascii_digit_starts_a_list_that_holds_the_fence() -> None:
    assert read_declarations("1. note\n   ```\n" + description()).problems == ()


def test_a_line_that_starts_with_a_digit_of_another_script_continues_the_box() -> None:
    """GitHub shows ``anonymous ١. x`` ticked, which is no choice."""
    text = description(credit="my GitHub handle") + "\n- [x] anonymous\n\u0661. x\n"
    assert read_declarations(text).credit == ("handle", None)


@pytest.mark.parametrize("opening", ["<pre>", "<textarea>"])
@pytest.mark.parametrize(
    "closing", ["</\u017fcript>", "</\u017ftyle>"], ids=["script", "style"]
)
def test_a_long_s_ends_no_block(opening: str, closing: str) -> None:
    """``ſ`` folds to ``s`` in Python, never in cmark-gfm: the block runs on."""
    read = _read(f"{opening}\n{closing}\n" + description())
    assert read.missing_block
    assert not any(read.ticked.values())


def test_a_lowercase_declaration_starts_no_block() -> None:
    """cmark-gfm's declaration block needs an uppercase letter after ``<!``."""
    text = description(credit="my GitHub handle") + "\n<!x y\n- [x] anonymous\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "box",
    [
        "- [x] [anonymous](a(b)c)",
        '- [x] [anonymous](x "a)b")',
        "- [x] [anonymous](<a)b>)",
        "- [x] ![a](https://example.invalid/1.png)anonymous",
        "- [x] anonymous\u3164",
        "- [x] \u1d00\u0274\u1d0f\u0274\u028f\u1d0d\u1d0f\u1d1c\ua731",
        "- [x] \u0430\u0578\u043e\u0578\u0443\u217f\u043e\u057d\u0455",
        "- [x] $\\text{anonymous}$",
        "- [x] $\\phantom{x}$anonymous",
        "- [x] anonymous[^1]\n\n[^1]: x",
        "- [x] [anonymous][r]\n\n[r]: https://example.org",
    ],
    ids=[
        "nested-parentheses",
        "title",
        "angle-destination",
        "image",
        "hangul-filler",
        "small-capitals",
        "no-latin-letter",
        "math-text",
        "math-phantom",
        "footnote",
        "reference",
    ],
)
def test_words_github_shows_as_a_choice_by_markdown_or_lookalikes_leave_no_choice(
    box: str,
) -> None:
    text = description(credit="my GitHub handle") + f"\n{box}\n"
    read = _read(text)
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


def test_words_of_lookalikes_alone_leave_no_relationship() -> None:
    text = description() + "\n- [x] \u04cf\u0435\u0430\uab87\u0578\u0456\u0578\u0261\n"
    assert read_declarations(text).relationship is None


@pytest.mark.parametrize(
    "words",
    ["*this name:* `Ana`", "th\u0131s name: `Ana`"],
    ids=["emphasis", "dotless-i"],
)
def test_a_name_choice_github_shows_beside_another_choice_leaves_no_choice(
    words: str,
) -> None:
    text = description() + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "words",
    ["\u202e`anA` :eman siht", "\u202e`anA` :eman s\u0456ht"],
    ids=["reversed", "reversed-cyrillic-i"],
)
def test_a_reversed_name_choice_beside_another_choice_leaves_no_choice(
    words: str,
) -> None:
    text = description() + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "words",
    [
        "\u092e\u0948\u0902\u0928\u0947 \u0938\u092d\u0940 \u092b\u093c\u093e\u0907\u0932\u0947\u0902 \u0926\u0947\u0916\u0940\u0902 (56)",
        "\u0631\u0627\u062c\u0639\u062a\u064f \u0627\u0644\u0645\u0644\u0641\u200f README \u0643\u0627\u0645\u0644\u0627\u064b",
        "\u6211\u68c0\u67e5\u4e86\u6240\u6709\u6587\u4ef6 56 \u4e2a",
        "\u041f\u0440\u043e\u0432\u0435\u0440\u0438\u043b \u0432\u0441\u0435 \u0444\u0430\u0439\u043b\u044b: 56",
    ],
    ids=["devanagari", "vocalised-arabic", "cjk", "russian"],
)
def test_a_ticked_box_in_another_script_with_ascii_in_it_is_no_choice(
    words: str,
) -> None:
    """Letters of another script that look like no ASCII letter keep the words apart."""
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    read = read_declarations(text)
    assert read.credit == ("handle", None)
    assert not any("credit" in note for note in read.notes)


@pytest.mark.parametrize(
    "box",
    [
        "- [x] this name: `Ana` `Bob`",
        "- [x] this name: `Ana` please",
        "- [x] this name: `Ana`\nBob",
    ],
    ids=["two-code-spans", "words-after", "lazy-line"],
)
def test_a_name_choice_with_more_than_one_code_span_is_no_name(box: str) -> None:
    """GitHub shows every word after the code span; the reader would record only the span."""
    text = description(credit=None) + f"\n{box}\n"
    read = read_declarations(text)
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


def test_a_name_typed_without_a_code_span_is_the_name() -> None:
    text = description(credit=None) + "\n- [x] this name: Ana Bob\n"
    assert read_declarations(text).credit == ("name", "Ana Bob")


def test_a_name_choice_with_words_after_its_code_span_beside_another_leaves_none() -> (
    None
):
    text = description() + "\n- [x] this name: `Ana` `Bob`\n"
    assert read_declarations(text).credit is None


def test_a_nested_box_four_spaces_in_is_a_task() -> None:
    """GitHub ticks a box in a list item nested in another, whatever its indent."""
    text = description(credit="my GitHub handle") + "\n- a\n    - [x] anonymous\n"
    assert read_declarations(text).credit is None


def test_a_ticked_numbered_box_after_an_attribute_left_open_leaves_no_choice() -> None:
    """A browser reads the attribute to its quote's end, and GitHub shows the box ticked after it."""
    text = (
        description(credit="my GitHub handle")
        + "\n<div title='x'\n\n1. [x] anonymous\n"
    )
    assert read_declarations(text).credit is None


def test_a_numbered_box_ticked_by_an_x_later_on_its_line_leaves_no_choice() -> None:
    text = description(credit="my GitHub handle") + "\n1. [ ] anonymous <!-- [x] -->\n"
    assert read_declarations(text).credit is None


def _destination_end(words: str, start: int) -> int | None:
    """A destination's end found as cmark-gfm finds it, one character at a time.

    cmark-gfm's ``manual_scan_link_url_2``: a backslash hides ASCII
    punctuation after it, and ``cmark_isspace`` ends the destination.
    """
    depth, position = 0, start
    while position < len(words):
        character = words[position]
        if character == "\\" and words[position + 1 : position + 2] in PUNCTUATION:
            position += 2
            continue
        if character == "(":
            depth += 1
            if depth > declarations_module._LINK_DEPTH:
                return None
        elif character == ")":
            if depth == 0:
                break
            depth -= 1
        elif character in " \t\n\r":
            break
        position += 1
    return min(position, len(words))


PUNCTUATION = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")


def test_a_destination_s_end_looked_up_is_the_one_found_by_reading() -> None:
    import random

    generator = random.Random(3167)
    for _ in range(3_000):
        words = "".join(
            generator.choice("](((()))\\ a\t\v\f\r!")
            for _ in range(generator.randint(0, 90))
        )
        scan = declarations_module._LinkScan(words)
        for start in range(len(words) + 1):
            if start and words[start - 1] in "( \t\v\f":
                assert scan.destination_end(start) == _destination_end(words, start), (
                    words,
                    start,
                )


def _angle_end(words: str, start: int) -> int:
    """Where a ``<…>`` destination closes, as cmark-gfm's ``manual_scan_link_url`` finds it."""
    position = start
    while position < len(words):
        if words[position] == ">":
            return position
        if words[position] == "\\":
            position += 2
        elif words[position] in "<\n":
            return -1
        else:
            position += 1
    return -1


def _title_end(words: str, start: int, opening: str) -> int:
    """Where a title closes, as cmark-gfm's ``scan_link_title`` finds it: its longest match."""
    close = ")" if opening == "(" else opening
    inside = "()" if opening == "(" else close
    title = re.compile(
        re.escape(opening)
        + r"(?:\\[!-/:-@\[-`{-~]|[^"
        + re.escape(inside)
        + r"\x00])*"
        + re.escape(close)
    )
    ends = [
        end
        for end in range(start, len(words))
        if words[end] == close and title.fullmatch(words, start - 1, end + 1)
    ]
    return max(ends, default=-1)


def test_a_closing_mark_looked_up_is_the_one_found_by_reading() -> None:
    import random

    generator = random.Random(3167)
    for _ in range(3_000):
        words = "".join(
            generator.choice("<>\\a\"'()\n") for _ in range(generator.randint(0, 40))
        )
        scan = declarations_module._LinkScan(words)
        for start in range(1, len(words) + 1):
            opening = words[start - 1]
            if opening == "<":
                assert scan.angle_end(start) == _angle_end(words, start), (words, start)
            elif opening in "\"'(":
                assert scan.title_end(start, opening) == _title_end(
                    words, start, opening
                ), (words, start)


@pytest.mark.parametrize(
    "words",
    [
        "anony\u043cous",
        "anony\u0433\u0578ous",
        "anonyr\u0578ous",
        "\u202esuo\u0578\u0433ynona",
    ],
    ids=["one-for-m", "two-for-m", "one-for-n", "reversed-two-for-m"],
)
def test_a_lookalike_stands_for_a_letter_or_the_two_that_make_one(words: str) -> None:
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


def test_a_reordered_box_with_a_letter_more_than_a_choice_is_no_choice() -> None:
    text = description(credit="my GitHub handle") + "\n- [x] \u202esuomynona\u0456\n"
    assert read_declarations(text).credit == ("handle", None)


def test_an_m_for_r_and_n_leaves_no_relationship() -> None:
    text = description() + "\n- [x] leaming\n"
    assert read_declarations(text).relationship is None


@pytest.mark.parametrize(
    "html",
    ["<div>\n<del\v>\n\n", "<div>\n<span\vtitle='\n\n"],
    ids=["element", "attribute"],
)
def test_a_tabulation_ends_no_tag_name_in_a_browser(html: str) -> None:
    """A browser reads ``<del\\v>`` as an element named ``del\\v``, which wraps nothing."""
    assert _read(html + description()).problems == ()


@pytest.mark.parametrize(
    ("depth", "credit"),
    [(32, None), (33, ("handle", None))],
    ids=["32-deep", "33-deep"],
)
def test_a_destination_nested_more_than_32_deep_is_no_link(
    depth: int, credit: tuple[str, None] | None
) -> None:
    """cmark-gfm shows ``[anonymous](((x)))`` as text past 32 parentheses deep."""
    box = "- [x] [anonymous](" + "(" * depth + "x" + ")" * depth + ")"
    text = description(credit="my GitHub handle") + f"\n{box}\n"
    assert read_declarations(text).credit == credit


@pytest.mark.parametrize(
    "box",
    ['- [x] [anon](x "t")[ymous](y "u")', "- [x] [anon](x)[ymous](y)"],
    ids=["titles", "plain"],
)
def test_two_links_github_shows_as_a_choice_leave_no_choice(box: str) -> None:
    """GitHub shows ``anonymous``: each title's closing quote is sought after its own opening."""
    text = description(credit="my GitHub handle") + f"\n{box}\n"
    assert read_declarations(text).credit is None


def test_a_pre_tag_with_a_form_feed_runs_past_a_blank_line() -> None:
    """``<pre\\f>`` opens a block that only ``</pre>`` ends."""
    read = _read("<pre\f>\n\n" + description())
    assert read.missing_block


@pytest.mark.parametrize(
    ("marker", "credit"),
    [("1.", None), ("\u0661.", ("handle", None))],
    ids=["ascii", "arabic-indic"],
)
def test_a_box_after_a_digit_of_another_script_is_no_copy_after_html_left_open(
    marker: str, credit: tuple[str, None] | None
) -> None:
    """Past an attribute left open, a line in an HTML block may be a box GitHub shows; not after ``١.``."""
    text = (
        description(credit="my GitHub handle")
        + f"\n<div>\n<span title='x\n\n<div>\n{marker} [x] anonymous\n"
    )
    assert _read(text).credit == credit


def test_a_copy_with_two_vs_for_a_w_is_a_copy() -> None:
    statement = next(s for s in REQUIRED.values() if "w" in s)
    text = description() + f"\n- [ ] {statement.replace('w', 'vv', 1)}\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem


def test_a_reversed_choice_with_a_lookalike_leaves_no_choice() -> None:
    text = description(credit="my GitHub handle") + "\n- [x] \u202esuomyn\u043ena\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "blank", ["\u2028", "\u3164"], ids=["line-separator", "hangul-filler"]
)
def test_a_reworded_statement_names_a_separator_or_filler(blank: str) -> None:
    text = description().replace(
        f"- [x] {FIRST}", f"- [x] {FIRST.replace(' ', blank, 1)}"
    )
    (problem,) = read_declarations(text).problems
    assert f"[U+{ord(blank):04X}]" in problem


def test_the_lookalike_letters_are_the_ones_vs_code_flags() -> None:
    """``_CONFUSABLE`` is derived from the ranges the VS Code extension vendors."""
    source = ROOT / "libs" / "vs-code" / "src" / "unicodeHighlight.ts"
    if not source.exists():
        pytest.skip("the VS Code extension is not in this checkout")
    table = source.read_text(encoding="utf-8").split("const AMBIGUOUS_RANGES =", 1)[1]
    ranges = " ".join(re.findall(r"'([^']*)'", table.split(";", 1)[0])).split()
    derived = {
        letter
        for code_point in declarations_module._code_points(" ".join(ranges))
        for letter in unicodedata.normalize("NFKD", code_point).casefold()
        if not letter.isascii() and unicodedata.category(letter)[0] in "LN"
    }
    assert declarations_module._CONFUSABLE == derived


@pytest.mark.timing
@pytest.mark.parametrize(
    "words",
    [
        '](x "' * 10_000,
        "](((" * 10_000,
        "](<" * 10_000,
        "[a](" * 10_000,
        "](a" * 10_000,
    ],
    ids=["open-titles", "open-parentheses", "open-angles", "open-links", "no-end"],
)
def test_links_left_open_in_a_box_s_words_are_read_in_one_pass(words: str) -> None:
    """Each closing mark's places are found once for all links, and parentheses nest 32 deep.

    A scan from every ``](`` to the end took minutes; one that stopped 32
    parentheses deep, a fifth to half a second.
    """
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    read, elapsed = timed(text)
    assert read.credit == ("handle", None)
    assert_within(elapsed, 100, "40,000 characters of links left open")


# --- CORE-3167 review 10: links read as written, a name beside a direction mark --------------

#: Link destinations and titles cmark-gfm reads before it reads an escape, a
#: character reference or a space other than an ASCII one in them.
LINKED = {
    "escaped-parenthesis": "a\\)b",
    "decimal-parenthesis": "a&#41;b",
    "named-parenthesis": "a&rpar;b",
    "decimal-opening": "a&#40;b",
    "escaped-opening": "a\\(b",
    "decimal-space": "a&#32;b",
    "decimal-line-feed": "a&#10;b",
    "named-tab": "a&Tab;b",
    "title-quote-reference": 'x "a&quot;b"',
    "title-escaped-quote": 'x "a\\"b"',
    "title-apostrophe-reference": "x 'a&apos;b'",
    "title-escaped-apostrophe": "x 'a\\'b'",
    "title-parenthesis-reference": "x (a&#41;b)",
    "title-escaped-parenthesis": "x (a\\)b)",
    "title-in-parentheses": "x (t)",
    "title-to-the-last-escaped-quote": 'x "t\\" u\\"',
    "form-feed-before-title": 'x \f"t"',
    "tabulation-after-title": 'x "t"\v',
    "angle-reference": "<a&gt;b>",
    "angle-escaped": "<a\\>b>",
    "no-break-space": "a\u00a0b",
    "em-space": "a\u2003b",
    "ideographic-space": "a\u3000b",
    "narrow-no-break-space": "a\u202fb",
    "ogham-space": "a\u1680b",
    "medium-mathematical-space": "a\u205fb",
}


@pytest.mark.parametrize("target", LINKED.values(), ids=LINKED.keys())
def test_a_choice_linked_as_cmark_gfm_reads_the_link_leaves_no_choice(
    target: str,
) -> None:
    """GitHub shows ``[anonymous](a\\)b)`` as ``anonymous``, ticked beside the handle."""
    text = description(credit="my GitHub handle") + f"\n- [x] [anonymous]({target})\n"
    read = _read(text)
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


@pytest.mark.parametrize("target", LINKED.values(), ids=LINKED.keys())
def test_a_statement_linked_as_cmark_gfm_reads_the_link_is_a_copy(target: str) -> None:
    text = description() + f"\n- [ ] [{FIRST}]({target})\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and FIRST in problem


def test_a_statement_split_around_a_link_is_a_copy() -> None:
    text = description() + f"\n- [ ] {FIRST[:20]}[{FIRST[20:]}](a&#41;b)\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem and FIRST in problem


@pytest.mark.parametrize(
    "box",
    [
        "- [x] [learning](&lt;&apos;a '\\(>')",
        "- [x] [learn&#105;ng](a\\)b)",
        "- [x] learning![x](a\\)b)",
        '- [x] ![a\\](x "](img)learning")',
    ],
    ids=[
        "reference-and-escaped-title",
        "reference-in-text",
        "image-before",
        "image-bracket",
    ],
)
def test_a_relationship_linked_as_cmark_gfm_reads_the_link_leaves_no_relationship(
    box: str,
) -> None:
    """``\\]`` opens no link, and words GitHub shows by a link alone are a copy too."""
    assert read_declarations(description() + f"\n{box}\n").relationship is None


def test_a_link_with_words_from_html_breaking_in_after_it_is_a_copy() -> None:
    """In a tight list GitHub shows ``anony`` and the block's ``mous`` as one choice."""
    text = description(credit="my GitHub handle").replace(
        "- [ ] anonymous\n", "- [x] [anony](a\\)b)\n  <!-- c --> mous\n"
    )
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "target",
    ["x\\ y", '<1>"t"', 'x "t" "u"', "x (a(b)"],
    ids=[
        "backslash-before-space",
        "no-space-before-title",
        "two-titles",
        "open-parenthesis",
    ],
)
def test_words_cmark_gfm_shows_as_text_beside_a_link_stay(target: str) -> None:
    """No link: GitHub shows ``[anonymous](x\\ y)`` as written, which is no choice."""
    text = description(credit="my GitHub handle") + f"\n- [x] [anonymous]({target})\n"
    assert _read(text).credit == ("handle", None)


@pytest.mark.parametrize(
    "box",
    [
        "this name: `\u05d3\u05e0\u05d4`\u200f",
        "this name: `\u0645\u062d\u0645\u062f`\u200e",
        "this name: `\u0645\u062d\u0645\u062f`\u2069",
        "this name: `\u0645\u062d\u0645\u062f`\u061c",
        "this name: `\u092a\u094d\u0930\u093f\u092f\u093e`\u200f",
        "this name: `\u5f20\u4f1f`\u200f",
        "\u200ethis name: `\u0645\u062d\u0645\u062f`",
    ],
    ids=[
        "hebrew-rlm",
        "arabic-lrm",
        "arabic-pdi",
        "arabic-alm",
        "devanagari",
        "cjk",
        "leading-lrm",
    ],
)
def test_a_name_choice_beside_a_direction_mark_is_a_copy(box: str) -> None:
    """GitHub shows the name choice; the reader records no name it does not show alone."""
    beside = read_declarations(
        description(credit="my GitHub handle") + f"\n- [x] {box}\n"
    )
    assert beside.credit is None
    alone = read_declarations(description(credit=None) + f"\n- [x] {box}\n")
    assert alone.credit is None
    assert any("credit" in note for note in alone.notes)


@pytest.mark.parametrize(
    "words",
    [
        "\u202esuo\u043cynona",
        "\u202e`\u0645\u062d\u0645\u062f` :eman siht",
        "\u200fname\u200f this: `Ana`",
        "\u2068\u200fname\u200fthis\u2069: `\u0645\u062d\u0645\u062f`",
    ],
    ids=[
        "reversed-one-for-m",
        "reversed-name-in-arabic",
        "words-moved-by-marks",
        "first-strong-isolate",
    ],
)
def test_a_choice_whose_letters_a_direction_control_may_reorder_leaves_no_choice(
    words: str,
) -> None:
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize(
    "name",
    [
        "Ana\\!",
        "Ana &amp; Bo",
        "&#96;Ana&#96;",
        "**Ana**",
        "_Ana_",
        "~~Ana~~",
        "[Ana](x)",
        "[Ana][r]\n\n[r]: https://example.org",
        "$Ana$",
        ":smile:",
        "`Ana&#96;",
        "Ana\\\n  Bo",
        "<ana@example.org>",
        "<https://ana.example>",
        "[Ana]\n\n[Ana]: https://example.org",
        "A+_b_+C",
        "A=_b_=C",
        "A^_b_^C",
        "A|_b_|C",
    ],
    ids=[
        "escape",
        "reference",
        "backtick-references",
        "emphasis",
        "underscores",
        "strikethrough",
        "link",
        "reference-link",
        "math",
        "emoji-code",
        "backtick-and-reference",
        "line-broken-by-backslash",
        "email-autolink",
        "autolink",
        "shortcut-reference-link",
        "emphasis-beside-a-plus",
        "emphasis-beside-an-equals-sign",
        "emphasis-beside-a-caret",
        "emphasis-beside-a-bar",
    ],
)
def test_a_name_github_shows_otherwise_than_typed_is_no_name(name: str) -> None:
    """GitHub shows ``**Ana**`` as ``Ana`` and ``&#96;Ana&#96;`` with backticks: recorded as neither."""
    read = _read(description(credit=None) + f"\n- [x] this name: {name}\n")
    assert read.credit is None
    assert any("credit" in note for note in read.notes)


@pytest.mark.parametrize(
    ("name", "recorded"),
    [
        ("Tom & Jerry", "Tom & Jerry"),
        ("Ana\\Bo", "Ana\\Bo"),
        ("`**Ana**`", "**Ana**"),
        ("Ana_Bo", "Ana_Bo"),
        ("\u0905\u0928\u093e_\u092c\u094b", "\u0905\u0928\u093e_\u092c\u094b"),
        ("Ana:Bo", "Ana:Bo"),
    ],
    ids=[
        "ampersand-alone",
        "backslash-before-a-letter",
        "markup-in-a-code-span",
        "underscore-inside-a-word",
        "underscore-inside-a-devanagari-word",
        "colon-alone",
    ],
)
def test_a_name_github_shows_as_typed_is_the_name(name: str, recorded: str) -> None:
    read = read_declarations(description(credit=None) + f"\n- [x] this name: {name}\n")
    assert read.credit == ("name", recorded)


#: A link's title that holds the opening of a comment, a tag or a code span
#: whose end stands after the link: cmark-gfm reads the title as plain
#: characters, so what follows the link shows as GitHub shows it.
TITLE_TAILS = {
    "comment-in-title": '(x "<!--")[](-->)',
    "comment-in-apostrophe-title": "(x '<!--')[](-->)",
    "comment-in-parenthesis-title": "(x (<!--))[](-->)",
    "comment-closed-in-an-image": '(x "<!--")![](-->)',
    "comment-closed-in-an-angle-destination": '(x "<!--")[](<-->)',
    "attribute-in-title": "(x \"<b c='\")[](<'>)",
    "span-attribute-in-title": "(x \"<span title='\")[](<'>)",
    "double-quoted-attribute-in-title": "(x '<i t=\"')[](<\">)",
    "backtick-in-title": '(x "`")<b title="`z">',
}


@pytest.mark.parametrize("tail", TITLE_TAILS.values(), ids=TITLE_TAILS.keys())
def test_a_choice_whose_link_title_holds_markup_leaves_no_choice(tail: str) -> None:
    """GitHub shows ``[anonymous](x "<!--")[](-->)`` as ``anonymous``, ticked beside the handle."""
    text = description(credit="my GitHub handle") + f"\n- [x] [anonymous]{tail}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize("tail", TITLE_TAILS.values(), ids=TITLE_TAILS.keys())
def test_a_statement_whose_link_title_holds_markup_is_a_copy(tail: str) -> None:
    text = description() + f"\n- [ ] [{FIRST}]{tail}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and FIRST in problem


@pytest.mark.parametrize(
    "label", ["a\\]b", "a&#93;b"], ids=["escaped-bracket", "bracket-reference"]
)
def test_a_reference_label_is_read_as_written(label: str) -> None:
    """``[anonymous][a\\]b]`` is a link when ``[a\\]b]`` is defined: GitHub shows ``anonymous``."""
    definition = f"\n[{label}]: https://example.org\n"
    choice = description(credit="my GitHub handle")
    assert (
        read_declarations(choice + f"\n- [x] [anonymous][{label}]\n{definition}").credit
        is None
    )
    required = description() + f"\n- [ ] [{FIRST}][{label}]\n{definition}"
    (problem,) = read_declarations(required).problems
    assert "2 times" in problem and FIRST in problem


@pytest.mark.parametrize(
    "words",
    ['anonymous<span title="``"></span>', '<span title="`">anonymous<span title="`">'],
    ids=["code-span-closing-in-a-tag", "code-span-opening-in-a-tag"],
)
def test_a_tag_read_before_a_backtick_in_it_leaves_the_words_shown(words: str) -> None:
    """cmark-gfm reads a tag that opens before a backtick whole: GitHub shows ``anonymous``."""
    beside = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    assert _read(beside).credit is None
    alone = description(credit=None) + f"\n- [x] {words}\n"
    assert _read(alone).credit == ("anonymous", None)


@pytest.mark.parametrize(
    "words",
    [
        "<!A <b>anonymous",
        "<!A </b>anonymous",
        '<span title="<!--">anonymous<!---->',
        "anonymous<![CDATA[``]]>",
        "<?`?>anonymous<?`?>",
        "[anonymous](u)<?z?>",
    ],
    ids=[
        "declaration-holding-a-tag",
        "declaration-holding-a-closing-tag",
        "comment-opening-in-an-attribute",
        "backticks-in-cdata",
        "backticks-in-instructions",
        "link-before-an-instruction",
    ],
)
def test_html_read_left_to_right_beside_a_choice_leaves_no_choice(words: str) -> None:
    """GitHub shows each as ``anonymous`` beside the handle; the HTML makes the box doubtful."""
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    assert read_declarations(text).credit is None


def test_a_statement_linked_before_an_instruction_is_a_copy() -> None:
    """GitHub hides the ``<?z?>``, so the linked statement shows as itself."""
    text = description() + f"\n- [ ] [{FIRST}](u)<?z?>\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and FIRST in problem


@pytest.mark.parametrize(
    "box",
    [
        "- [x] <!-- --!>anonymous<!-- -->",
        "- [x] <!-- --!><b>anonymous</b><!-- -->",
        "- [x] <!-- --!><span title='-->\n- [x] x'<b>anonymous",
        "- [x] this <!-- --!>name: `Ana`<!-- -->",
        "- [x] \u0430non<!-- --!>ymous<!-- -->",
        "- [x] \u202esuom<!-- --!>ynona<!-- -->",
    ],
    ids=[
        "shown-inside",
        "shown-in-a-tag",
        "joined-from-the-next-box",
        "name-choice-from-its-first-word",
        "lookalike-first-letter",
        "reversed",
    ],
)
def test_a_box_a_browser_runs_on_from_leaves_no_choice(box: str) -> None:
    """A browser ends a comment at ``--!>``: what GitHub passed on as one comment shows."""
    text = description(credit="my GitHub handle") + f"\n{box}\n"
    assert read_declarations(text).credit is None


def test_a_box_a_browser_runs_on_from_still_shows_its_first_words() -> None:
    """Its words up to the comment show for sure, and no choice starts with them."""
    text = description(credit="my GitHub handle") + "\n- [x] note <!-- --!> x -->\n"
    assert _read(text).credit == ("handle", None)


@pytest.mark.parametrize("item", ["- [ ]", "1. [ ]"], ids=["plain", "numbered"])
def test_an_html_block_whose_comment_a_browser_ends_early_runs_on_into_a_copy(
    item: str,
) -> None:
    """A browser ends the block's comment at ``--!>`` and shows what follows after the copy's words."""
    head, tail = FIRST.rsplit(" ", 2)[0], " ".join(FIRST.split(" ")[-2:])
    pad = " " * (len(item) - 3)
    text = description() + f"\n{item} {head}\n{pad}<!--y z--!>{tail}<!---->\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and FIRST in problem


def test_a_statement_a_browser_runs_on_from_is_a_copy() -> None:
    """GitHub may show it as the statement, beside the box that is."""
    text = description() + f"\n- [ ] {FIRST[:12]}<!-- --!> x -->\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and FIRST in problem


def test_a_linked_box_github_shows_where_the_reader_cannot_place_it_is_a_copy() -> None:
    """A line tabulation before the box: a copy of its words, links read."""
    text = description(credit="my GitHub handle") + "\n- \v[x] [anonymous](u)\n"
    assert read_declarations(text).credit is None


def test_a_box_a_browser_runs_on_from_cut_inside_a_letter_pair_leaves_no_choice() -> (
    None
):
    """``r`` and what follows may show as ``my GitHub handle`` (``rn`` looks like ``m``)."""
    text = description() + "\n- [x] r<!-- --!>ny GitHub handle<!-- -->\n"
    assert read_declarations(text).credit is None


def test_a_link_inside_html_read_as_text_too_leaves_no_choice() -> None:
    """A renderer that reads no comment there shows ``anony`` linked, then ``mous``."""
    text = description(credit="my GitHub handle") + "\n- [x] [anony<!--](x)mous -->\n"
    assert read_declarations(text).credit is None


def test_a_footnote_mark_with_an_escaped_bracket_beside_a_choice_leaves_no_choice() -> (
    None
):
    """GitHub shows the mark ``[^a\\]b]`` as a small number after ``anonymous``."""
    text = (
        description(credit="my GitHub handle")
        + "\n- [x] anonymous[^a\\]b]\n\n[^a\\]b]: a note\n"
    )
    assert read_declarations(text).credit is None


# --- CORE-3167 review 12: backtick rules, tags that end the line, labels, emoji codes ----

LONG_RUN = "`" * 81
#: Words around *choice* (``{}``) in which cmark-gfm reads no code span where
#: a reader pairing any two runs of backticks would, so an image hides its
#: text and GitHub may show the choice alone: a run of more than 80 opens
#: none; after a run that closes nothing, a code span leaves a later run of a
#: length it passed without a closer; runs of other lengths never pair; and an
#: autolink holds the backtick in it.
UNREAD_CODE = {
    "long-run": "{} ![" + LONG_RUN + '](. " zzz ' + LONG_RUN + '")',
    "remembered-run": '![``` `.`](x) {} ![`](. " zzz `")',
    "other-length": '{} ![``](. " zzz `")',
    "autolink": '![<ab:`>](y) {} ![`](. " zzz ")',
}


@pytest.mark.parametrize("words", UNREAD_CODE.values(), ids=UNREAD_CODE.keys())
def test_backticks_cmark_gfm_reads_as_no_code_span_leave_no_choice(words: str) -> None:
    """``![`` … ``](. " zzz …")`` is an image, whose text GitHub may hide."""
    text = description() + f"\n- [x] {words.format('fluent')}\n"
    assert read_declarations(text).relationship is None
    text = description() + f"\n- [x] {words.format('my GitHub handle')}\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize("words", UNREAD_CODE.values(), ids=UNREAD_CODE.keys())
def test_backticks_cmark_gfm_reads_as_no_code_span_make_a_copy(words: str) -> None:
    text = description() + f"\n- [ ] {words.format(COC)}\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


#: Tags that end the line a box's words stand on: GitHub shows the box with
#: the words before the tag, and the rest below.
LINE_ENDS = [
    "</p>",
    "</li>",
    "</ul>",
    "</ol>",
    "</br>",
    "<p>",
    "<div>",
    "<h2>",
    "<br>",
]


@pytest.mark.parametrize("tag", LINE_ENDS)
def test_a_tag_that_ends_the_line_after_a_choice_leaves_no_choice(tag: str) -> None:
    text = description() + f"\n- [x] fluent{tag}zzz\n"
    assert read_declarations(text).relationship is None
    text = description() + f"\n- [x] my GitHub handle{tag}zzz\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize("tag", LINE_ENDS)
def test_a_tag_that_ends_the_line_after_a_statement_makes_a_copy(tag: str) -> None:
    text = description() + f"\n- [ ] {COC}{tag}zzz\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize("tag", ["</p>", "</li>", "<br>"])
def test_a_statement_split_by_a_tag_that_ends_the_line_is_no_tick(tag: str) -> None:
    """GitHub shows ``I agree to the`` beside the box and the rest below."""
    words = COC.replace("the Code", f"the {tag}Code")
    read = _read(description().replace(f"- [x] {COC}", f"- [x] {words}"))
    assert read.ticked["coc_agreed"] is False
    (problem,) = read.problems
    assert "HTML in or above" in problem and COC in problem


@pytest.mark.parametrize(
    "opening", ["<div>", "<div\ttitle=x>", "<div\f>"], ids=["plain", "tab", "form-feed"]
)
def test_a_closing_tag_ends_the_line_once_the_description_opens_its_element(
    opening: str,
) -> None:
    """With no ``<div>`` open a browser drops ``</div>``; once one is, it closes it."""
    box = "\n- [x] fluent</div>zzz\n"
    assert _read(description() + box).relationship == 0
    opened = description() + box + f"\n{opening}a note</div>\n"
    assert _read(opened).relationship is None


@pytest.mark.parametrize(
    ("underline", "tag"), [("---", "</h2>"), ("---", "</h6>"), ("===", "</h3>")]
)
def test_a_heading_end_tag_in_words_that_become_a_heading_ends_their_line(
    underline: str, tag: str
) -> None:
    """cmark-gfm opens a heading for the words and keeps the box; any ``</h1>`` to ``</h6>`` closes it."""
    after = f"{tag}zzz\n  {underline}\n"
    assert _read(description() + f"\n- [x] fluent{after}").relationship is None
    text = description() + f"\n- [x] my GitHub handle{after}"
    assert _read(text).credit is None
    (problem,) = _read(description() + f"\n- [ ] {COC}{after}").problems
    assert "2 times" in problem and COC in problem
    words = COC.replace("the Code", f"the {tag}Code")
    own = description().replace(f"- [x] {COC}\n", f"- [x] {words}\n  {underline}\n")
    assert _read(own).ticked["coc_agreed"] is False


def test_a_quote_leaves_the_elements_the_description_opens_as_they_were() -> None:
    """A quoted line once made the reader forget them, and with them the line ends."""
    after = description() + "\n> a quoted note\n"
    assert read_declarations(after + "\n- [x] fluent</p>zzz\n").relationship is None
    opened = description() + "\n<dl>a note</dl>\n\n> a quoted note\n"
    assert read_declarations(opened + "\n- [x] fluent</dl>zzz\n").relationship is None


def test_a_numbered_box_reads_its_closing_tags_against_the_elements_opened() -> None:
    """``</div>`` closes the ``<div>`` an HTML block left open above the list."""
    text = description() + "\n<div>\n\n1. [x] fluent</div>zzz\n"
    assert read_declarations(text).relationship is None


#: Footnote definitions, whose boxes GitHub shows at the end of the
#: description (`{}`: the box, four columns past the definition's container).
FOOTNOTES = {
    "list-on-the-next-line": "Notes[^1]\n\n[^1]:\n    {}",
    "list-after-its-text": "Notes[^1]\n\n[^1]: zzz\n    {}",
    "list-after-a-blank-line": "Notes[^1]\n\n[^1]: zzz\n\n    {}",
    "interrupting-a-paragraph": "Notes[^1]\n[^1]:\n    {}",
    "three-spaces-in": "Notes[^1]\n\n   [^1]:\n    {}",
    "inside-an-item": "Notes[^1]\n\n- zzz\n\n  [^1]:\n      {}",
    "inside-an-item-on-its-line": "Notes[^1]\n\n[^1]: 1. zzz\n        {}",
    "inside-a-footnote-on-its-line": "Notes[^1][^2]\n\n[^1]: [^2]:\n        {}",
}


@pytest.mark.parametrize("words", FOOTNOTES.values(), ids=FOOTNOTES.keys())
def test_a_box_in_a_footnote_is_set_elsewhere(words: str) -> None:
    text = description() + "\n" + words.format("- [x] fluent") + "\n"
    assert _read(text).relationship is None
    text = description() + "\n" + words.format("- [x] my GitHub handle") + "\n"
    assert _read(text).credit is None
    text = description() + "\n" + words.format(f"- [ ] {COC}") + "\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize(
    "definition", ["[^1]: zzz", "  [^1]: zzz"], ids=["lazy", "in-the-item"]
)
def test_a_footnote_definition_under_a_box_may_run_on_into_its_words(
    definition: str,
) -> None:
    """GitHub ends the words at a definition; a renderer without footnotes reads it as more of them."""
    box = "- [x] native speaker\n"
    text = description().replace(box, f"{box}{definition}\n")
    assert read_declarations(text).relationship is None
    box = f"- [x] {COC}\n"
    read = read_declarations(description().replace(box, f"{box}{definition}\n"))
    assert read.ticked["coc_agreed"] is False


def test_a_quoted_definition_takes_the_line_after_the_quote_as_its_words() -> None:
    """GitHub moves it out of the quote; the next line continues its words, and a numbered box may follow."""
    text = description() + "\n> [^1]: zzz\nzzz\n2. [x] fluent\n"
    assert read_declarations(text).relationship is None


def test_a_box_in_a_footnote_ends_its_line_at_the_end_of_the_section() -> None:
    """GitHub shows footnotes in a ``<section>`` of their own, which ``</section>`` closes."""
    text = description() + "\nNotes[^1]\n\n[^1]:\n    - [x] fluent</section>zzz\n"
    assert read_declarations(text).relationship is None


@pytest.mark.parametrize(
    "words",
    [
        "Notes[^1]\n\n[^1]: - [x] fluent",
        "Notes[^a b]\n\n[^a b]:\n    - [x] fluent",
        "Notes[^1]\n\n    [^1]:\n        - [x] fluent",
        "Notes[^]\n\n[^]:\n    - [x] fluent",
    ],
    ids=[
        "on-the-definition-line",
        "a-label-with-a-space",
        "four-spaces-in",
        "an-empty-label",
    ],
)
def test_a_box_beside_a_footnote_github_shows_as_text_or_code_is_no_box(
    words: str,
) -> None:
    """On the definition's own line a box is text; an empty label, a space in it, or four spaces in, opens no definition."""
    read = _read(description() + "\n" + words + "\n")
    assert read.relationship == 0 and read.problems == ()


#: Words a browser shows on a line of their own between two tags that end the
#: line, or read on from one line into the next (`{}`: the words).
BETWEEN_LINES = {
    "line-break-then-paragraph": "<br>{}<p><a:b>",
    "two-headings": "<h2>{}<h2><x@y.z>",
    "empty-paragraph-then-item-end": "</p>{}</li>",
    "line-break-then-block": "</br>{}<div>",
    "paragraph-then-list-end": "<p>{}</ul>x",
    "heading-closed-by-another-level": "<h2>{}</h3>zzz",
}


@pytest.mark.parametrize("words", list(BETWEEN_LINES.values()), ids=list(BETWEEN_LINES))
def test_a_choice_on_a_line_between_tags_leaves_no_choice(words: str) -> None:
    text = description() + "\n- [x] " + words.format("fluent") + "\n"
    assert read_declarations(text).relationship is None
    text = description() + "\n- [x] " + words.format("my GitHub handle") + "\n"
    assert read_declarations(text).credit is None


@pytest.mark.parametrize("words", list(BETWEEN_LINES.values()), ids=list(BETWEEN_LINES))
def test_a_statement_on_a_line_between_tags_makes_a_copy(words: str) -> None:
    text = description() + "\n- [ ] " + words.format(COC) + "\n"
    (problem,) = _read(text).problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize(
    "words",
    ["<p>flu</p>ent<div>zzz", "zzz<br>flu<br>ent", "![a](x)flu<br>ent"],
    ids=["lines-joined", "a-later-line", "an-image-before-it"],
)
def test_a_choice_read_on_across_lines_leaves_no_choice(words: str) -> None:
    """A line may read on into the next: ``flu`` and ``ent`` show as ``fluent``."""
    text = description() + f"\n- [x] {words}\n"
    assert read_declarations(text).relationship is None


def test_a_line_that_starts_only_once_an_image_is_cut_out_still_reads_on() -> None:
    """Cut out, the image leaves ``flu`` (or ``my GitHub``) at the start of a line with more after it."""
    text = description() + "\n- [x] <p>![a](x)flu</p>ent<div>zzz\n"
    assert read_declarations(text).relationship is None
    text = description() + "\n- [x] <p>![a](x)my GitHub</p> handle<div>zzz\n"
    assert read_declarations(text).credit is None


def test_a_statement_read_on_across_lines_makes_a_copy() -> None:
    words = COC.replace("the Code", "the<br>Code")
    (problem,) = _read(description() + f"\n- [ ] {words}<p>x\n").problems
    assert "2 times" in problem and COC in problem


@pytest.mark.parametrize("words", ["<p>zzz", "<br>zzz<br>", "</p> <div>zzz"])
def test_an_empty_line_shows_no_words(words: str) -> None:
    """A line with nothing on it starts nothing: only ``zzz`` shows."""
    read = _read(description() + f"\n- [x] {words}\n")
    assert read.relationship == 0 and not read.problems


def test_a_box_of_more_lines_than_are_read_may_show_any_words() -> None:
    lines = "zzz<br>" * 17
    read = _read(description() + f"\n- [x] {lines}\n")
    assert read.relationship is None and read.credit is None
    assert len(read.problems) == len(REQUIRED)
    assert all("HTML in or above" in problem for problem in read.problems)
    fewer = _read(description() + "\n- [x] " + "zzz<br>" * 15 + "\n")
    assert fewer.relationship == 0 and not fewer.problems


#: Images and links GitHub shows by a label defined in the description.
LABELLED = {
    "shortcut-image": ("{} ![zzz]", "[zzz]: x"),
    "collapsed-image": ("{} ![zzz][]", "[zzz]: x"),
}


@pytest.mark.parametrize(
    ("words", "definition"), LABELLED.values(), ids=LABELLED.keys()
)
def test_an_image_by_a_defined_label_after_a_choice_leaves_no_choice(
    words: str, definition: str
) -> None:
    text = description() + f"\n- [x] {words.format('fluent')}\n\n{definition}\n"
    assert read_declarations(text).relationship is None
    handle = words.format("my GitHub handle")
    text = description() + f"\n- [x] {handle}\n\n{definition}\n"
    assert read_declarations(text).credit is None
    text = description() + f"\n- [ ] {words.format(COC)}\n\n{definition}\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem and COC in problem


def test_an_emoji_code_after_a_choice_leaves_no_choice() -> None:
    """GitHub draws ``:smile:`` as an emoji, as it shows one typed as such."""
    text = description() + "\n- [x] fluent :smile:\n"
    assert read_declarations(text).relationship is None
    text = description() + "\n- [x] my GitHub handle :smile:\n"
    assert read_declarations(text).credit is None
    text = description() + "\n- [x] fluent \\:smile\\:\n"
    assert read_declarations(text).relationship is None


def test_an_emoji_code_in_a_statement_makes_a_copy() -> None:
    text = description() + f"\n- [ ] {COC[:-1]} :smile:.\n"
    (problem,) = read_declarations(text).problems
    assert "2 times" in problem and COC in problem


def test_an_emoji_code_in_a_code_span_is_shown_as_typed() -> None:
    text = description() + "\n- [x] fluent `:smile:`\n"
    assert read_declarations(text).relationship == 0


def test_a_code_span_after_a_run_that_closes_nothing_holds_what_is_in_it() -> None:
    """cmark-gfm still reads `` `<!--` `` as code there; only the later `` `-->` `` is text."""
    text = description() + "\n- [x] fluent ``` `<!--` zzz `-->`\n"
    assert _read(text).relationship == 0


def test_a_link_leaves_the_link_brackets_open_before_it_as_text() -> None:
    """``[fluent [](x)](y)`` shows ``[fluent ](y)`` around an empty link."""
    text = description() + "\n- [x] [fluent [](x)](y)\n"
    assert read_declarations(text).relationship == 0


@pytest.mark.parametrize(
    "words", ["[fluent ![a](x)](zzz)", '[fluent ![a](x)](. "zzz")']
)
def test_an_image_leaves_the_link_open_around_it_a_link(words: str) -> None:
    """Only a link closes the link brackets before it: ``fluent`` shows beside an image."""
    assert read_declarations(description() + f"\n- [x] {words}\n").relationship is None


def test_a_link_leaves_an_image_open_before_it_an_image() -> None:
    """``![zzz [](x)](y)`` is an image whose text GitHub may hide."""
    text = description() + "\n- [x] fluent ![zzz [](x)](y)\n"
    assert read_declarations(text).relationship is None


def test_a_comment_closes_only_after_two_dashes_in_three() -> None:
    """``->`` ends no comment: ``<!-- a -> zzz -->`` hides ``zzz``."""
    text = description() + "\n- [x] fluent <!-- a -> zzz -->\n"
    assert read_declarations(text).relationship is None


@pytest.mark.timing
@pytest.mark.parametrize(
    "words",
    ["![" * 5_000 + "[a](x)" * 5_000, "``` " + "`a` " * 10_000, "`` `" * 10_000],
    ids=["open-images", "remembered-runs", "unpaired-runs"],
)
def test_images_and_backticks_left_open_are_read_in_one_pass(words: str) -> None:
    """A link closes the link brackets before it by a count, not by a walk past every image."""
    text = description(credit="my GitHub handle") + f"\n- [x] {words}\n"
    read, elapsed = timed(text)
    assert read.credit == ("handle", None)
    assert_within(elapsed, 100, "40,000 characters of images and backticks left open")


@pytest.mark.timing
def test_boxes_split_into_lines_are_read_line_by_line() -> None:
    """Each line gives two forms, not one per run of lines."""
    boxes = "".join(
        "\n- [x] "
        + "".join(f"[w{box}](x{line}) :a{line}:<br>" for line in range(15))
        + "a"
        for box in range(20)
    )
    read, elapsed = timed(description(credit="my GitHub handle") + boxes + "\n")
    assert read.credit == ("handle", None)
    assert_within(elapsed, 100, "20 boxes of 16 lines with links and emoji codes")
