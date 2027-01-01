"""Review file format 2: a Response column about the current word (CORE-3137).

Every row of a format 2 template ships with ``⬜`` in its Response column, and
the reviewer replaces it with one of five tags. These tests hold the reader,
the gate and the importer to the format: each tag in every spelling it takes,
every refusal named by row, Suggested read on every row whatever the
response, the flag and pass paths, the top checklist never read as consent,
and format 1 files (the reviews copied before the bump) unchanged.

The templates are the real generated ``REFERENCE.md`` files
(``review_fixtures.reference_text``); the combining-mark tests use Malayalam,
vocalised Arabic and Devanagari words.
"""

from __future__ import annotations

import json
import random
import shutil
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher_i18n.cli import cli
from legesher_i18n.db.schema_v2 import option_uid
from legesher_i18n.intake import review_gate, review_parser
from legesher_i18n.intake.pipeline import BundleImporter
from legesher_i18n.intake.review_gate import gate_review_file
from legesher_i18n.intake.review_parser import (
    DESCRIPTORS,
    NO_WORD,
    RESPONSES,
    REVIEW_LANE,
    UNANSWERED,
    PullRequest,
    ReviewFileRefused,
    _BLANK_RANGES,
    _FILLERS,
    _HASHTAG_RE,
    _checkboxes,
    _LINK_RE,
    _RETIRED_HASHTAGS,
    FLAG_HASHTAGS,
    _follows,
    _hashtags,
    _hashtags_in_links,
    _headings,
    _link_text,
    _runs_on,
    _without_comments,
    check_submitter,
    parse_review_file,
    read_review,
    read_review_file,
)
from legesher_i18n.intake.review_template import (
    _FIELDS,
    MAX_LINE,
    known_pack_versions,
    known_python_versions,
    parse_metadata_line,
    review_file_name,
)
from legesher_i18n.surface_validation import allowed_scripts_for
from tests.review_fixtures import (
    CODES,
    FORMAT_1_CODES,
    PACKS_DIR,
    PR_AUTHOR,
    PR_URL,
    REGISTRY,
    ROOT,
    answer,
    bcp47,
    concept_slug,
    current_word,
    description,
    fill,
    format_1_snapshot,
    outside_code_spans,
    reference_text,
    review_db,
    review_path_for,
    row_cells,
    template_text,
)
from tests.timing import assert_within

SALT = "review-format-2-test-salt"
TAGS = list(RESPONSES)
ML = reference_text("ml")

#: A word per combining-mark script, each carrying the marks the assertions
#: need: Malayalam virama, Arabic harakat (kasra, sukun), Devanagari vowel signs.
MARKED_WORDS = {
    "Malayalam": "അച്ചടിക്കുക",
    "Arabic": "اِطْبَعْ",
    "Devanagari": "छापिए",
}
MARK_CODES = sorted(
    code for code in CODES if (allowed_scripts_for(code) or set()) & set(MARKED_WORDS)
)


def tag(name: str) -> str:
    """The documented answer: the sign alone."""
    return RESPONSES[name]


def marked_word(code: str) -> str:
    (script,) = (allowed_scripts_for(code) or set()) & set(MARKED_WORDS)
    return MARKED_WORDS[script]


def marks(word: str) -> int:
    return sum(unicodedata.category(char) in {"Mn", "Mc"} for char in word)


def pr(
    author: str = PR_AUTHOR, url: str = PR_URL, body: str | None = None
) -> PullRequest:
    """The pull request, its description ticked throughout and last saved by its author."""
    return PullRequest(
        url=url,
        number=int(url.rsplit("/", 1)[1]),
        author=author,
        created_at="2026-12-14T09:00:00Z",
        description=description() if body is None else body,
        description_editor=author,
    )


def problems(text: str, template: str = ML) -> str:
    with pytest.raises(ReviewFileRefused) as caught:
        read_review_file(text, template)
    return "\n".join(caught.value.problems)


def row(text: str, key: str, template: str = ML):
    return {r.key: r for r in read_review_file(text, template).rows}[key]


def parse(text: str, code: str, conn: sqlite3.Connection, template: str | None = None):
    return parse_review_file(
        text,
        template_text=template or reference_text(code),
        path=review_path_for(template or reference_text(code), code),
        pull_request=pr(),
        conn=conn,
    )


def response_for(bundle: dict, key: str) -> dict:
    (found,) = [r for r in bundle["responses"] if r["concept"] == concept_slug(key)]
    return found


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return review_db(tmp_path / "review.db", CODES)


@pytest.fixture()
def conn(db: Path):
    connection = sqlite3.connect(db)
    yield connection
    connection.close()


def importer(db: Path) -> BundleImporter:
    return BundleImporter(db, salt=SALT, **REVIEW_LANE)


def add_option(conn: sqlite3.Connection, code: str, key: str) -> None:
    """Record the current word of *key* as an option, as the pack migration does."""
    word = unicodedata.normalize("NFC", current_word(reference_text(code), key))
    slug = concept_slug(key)
    (concept_id,) = conn.execute(
        "SELECT id FROM concepts WHERE slug = ?", (slug,)
    ).fetchone()
    conn.execute(
        "INSERT INTO options(uid, concept_id, locale, programming_language, surface_form)"
        " VALUES (?, ?, ?, NULL, ?)",
        (option_uid(slug, bcp47(code), word, None), concept_id, bcp47(code), word),
    )
    conn.commit()


def gate(text: str, code: str = "ml", template: str | None = None):
    return gate_review_file(
        text,
        template_text=template or reference_text(code),
        path=review_path_for(template or reference_text(code), code),
        author=PR_AUTHOR,
        known_versions=known_pack_versions(PACKS_DIR / code, use_git=False),
        python_versions=known_python_versions(PACKS_DIR / code),
        registry_entry=REGISTRY[code],
        description=description(),
        description_editor=PR_AUTHOR,
    )


# --- every template ------------------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_every_template_ships_every_row_unanswered_and_is_refused_until_answered(
    code: str,
) -> None:
    template = reference_text(code)
    keys = list(row_cells(template))
    review, found = read_review(answer(template, rest=None), template)
    assert review is not None and {r.verdict for r in review.rows} == {"unanswered"}
    (unanswered,) = [p for p in found if "have no answer yet" in p]
    assert unanswered.startswith(f"{len(keys)} row(s) have no answer yet")
    lines = template.split("\n")
    for key in keys:
        number = (
            next(i for i, line in enumerate(lines) if line.startswith(f"| `{key}` |"))
            + 1
        )
        assert f"`{key}` (line {number})" in unanswered


@pytest.mark.parametrize("code", CODES)
def test_every_template_answered_throughout_reads_and_passes_the_gate(
    code: str,
) -> None:
    template = reference_text(code)
    review = read_review_file(answer(template), template)
    assert {r.verdict for r in review.rows} <= {"endorse", "unsure"}
    report = gate(answer(template), code)
    assert report.passed, report.to_markdown()
    endorsed = sum(r.verdict == "endorse" for r in review.rows)
    assert f"Read: {endorsed} endorsements" in report.to_markdown()


# --- the Response cell: every tag, every spelling --------------------------------------

SPELLINGS = [
    ("sign alone", lambda name: RESPONSES[name]),
    ("sign and its own name", lambda name: f"{RESPONSES[name]} {name}"),
    (
        "sign and its name in upper case",
        lambda name: f"{RESPONSES[name]} {name.upper()}",
    ),
    ("U+FE0F after the sign", lambda name: f"{RESPONSES[name]}\ufe0f {name}"),
    ("U+FE0F and no space", lambda name: f"{RESPONSES[name]}\ufe0f{name}"),
    ("extra spaces", lambda name: f"  {RESPONSES[name]}   {'  '.join(name.split())}  "),
    (
        "no-break spaces",
        lambda name: f"{RESPONSES[name]}\u00a0{name.replace(' ', chr(0xA0))}",
    ),
    ("a code span", lambda name: f"`{RESPONSES[name]} {name}`"),
    ("U+FE0E after the sign", lambda name: f"{RESPONSES[name]}\ufe0e {name}"),
    ("a left-to-right mark first", lambda name: f"\u200e{RESPONSES[name]} {name}"),
    ("a right-to-left mark last", lambda name: f"{RESPONSES[name]}\u200f"),
    ("a zero-width space inside", lambda name: f"{RESPONSES[name]} {name}\u200b"),
]
COMPLETE = {
    "endorse": ("", ""),
    "endorse + note": ("", "the formal register only"),
    "prefer another": ("`അച്ചടിക്കുക`", "shorter"),
    "flag": ("", "reads as an insult in speech"),
    "unsure": ("", "two words compete in textbooks"),
}
VERDICTS = {
    "endorse": "endorse",
    "endorse + note": "keep",
    "prefer another": "prefer",
    "flag": "flag",
    "unsure": "unsure",
}


@pytest.mark.parametrize(
    "spelling", [s for _, s in SPELLINGS], ids=[n for n, _ in SPELLINGS]
)
@pytest.mark.parametrize("name", TAGS)
def test_every_tag_reads_in_every_spelling(name: str, spelling) -> None:
    suggested, comments = COMPLETE[name]
    text = answer(ML, {"keywords.if": (spelling(name), suggested, comments)})
    found = row(text, "keywords.if")
    assert (found.response, found.verdict) == (name, VERDICTS[name])


@pytest.mark.parametrize("name", TAGS)
def test_a_name_without_its_sign_is_refused_with_the_sign_to_write(name: str) -> None:
    suggested, comments = COMPLETE[name]
    for cell in (
        name,
        name.upper(),
        f"  {name}  ",
        f"\u200b{name}",
        f"\u200e{name}\u200f",
        f"`{name}`",
    ):
        found = problems(answer(ML, {"keywords.if": (cell, suggested, comments)}))
        assert "`keywords.if` (line" in found
        assert (
            f"write the emoji, not the name. Use {RESPONSES[name]} for {name}" in found
        )


def test_endorse_plus_note_closes_up_around_the_plus() -> None:
    for cell in (
        "\U0001f7e1 endorse+note",
        "\U0001f7e1 Endorse  +  Note",
        "\U0001f7e1endorse +note",
        "\U0001f7e1 endorse \uff0b note",
    ):
        text = answer(ML, {"keywords.if": (cell, "", "formal only")})
        assert row(text, "keywords.if").response == "endorse + note", cell


@pytest.mark.parametrize("word", TAGS)
@pytest.mark.parametrize("sign", TAGS)
def test_a_sign_that_contradicts_its_word_is_refused_as_ambiguous(
    sign: str, word: str
) -> None:
    suggested, comments = COMPLETE[word]
    text = answer(
        ML, {"keywords.if": (f"{RESPONSES[sign]} {word}", suggested, comments)}
    )
    if sign == word:
        assert row(text, "keywords.if").response == word
        return
    found = problems(text)
    assert "`keywords.if` (line" in found
    assert f"the emoji {RESPONSES[sign]} means {sign} but the words say {word}" in found


def test_the_unanswered_sign_with_a_word_is_refused_as_ambiguous() -> None:
    text = answer(ML, {"keywords.if": (f"{UNANSWERED} endorse", "", "")})
    found = problems(text)
    assert f"the emoji {UNANSWERED} means not answered yet" in found
    assert "`keywords.if` (line" in found


@pytest.mark.parametrize(
    "cell",
    [
        "✓",
        "Keep",
        "yes",
        "endorse, it reads well",
        "\ufe0f",
        "🟠 endorse",
        "prefer",
        "endorse note",
        "\u26aa",
        "\u26aa unsure",
        "\U0001f7e2\u3164",
    ],
)
def test_anything_but_one_tag_is_refused_by_key(cell: str) -> None:
    text = answer(ML, {"keywords.if": (cell, "", "a comment")})
    found = problems(text)
    assert "`keywords.if` (line" in found and "not a Response tag" in found


@pytest.mark.parametrize(
    "cell",
    [UNANSWERED, f"{UNANSWERED}\ufe0f", f"{UNANSWERED} not answered", "", "   "],
)
def test_an_unanswered_row_fails_and_is_named_by_key_and_line(cell: str) -> None:
    text = answer(ML, {"keywords.while": (cell, "", "")})
    number = (
        text.split("\n").index(
            next(
                line
                for line in text.split("\n")
                if line.startswith("| `keywords.while` |")
            )
        )
        + 1
    )
    found = problems(text)
    assert "1 row(s) have no answer yet" in found
    assert f"`keywords.while` (line {number})" in found
    assert gate(text).passed is False


def test_a_deleted_row_is_refused_like_an_unanswered_one() -> None:
    text = answer(ML)
    deleted = next(
        line for line in text.split("\n") if line.startswith("| `keywords.or` |")
    )
    number = text.split("\n").index(deleted) + 1
    found = problems(text.replace(deleted + "\n", "", 1))
    assert "1 row(s) are missing from the file" in found
    assert f"`keywords.or` (line {number} of the template)" in found


def test_a_refused_cell_is_cut_short_and_its_hidden_characters_named() -> None:
    long = "x" * 4_000
    found = problems(answer(ML, {"keywords.if": (long, "", "a comment")}))
    assert len(found) < 1_000 and "x" * 60 + "..." in found
    found = problems(answer(ML, {"keywords.if": ("endorse\ufe0e!", "", "")}))
    assert "U+FE0E VARIATION SELECTOR-15" in found
    found = problems(answer(ML, {"keywords.if": ("\U0001f7e2\u3164", "", "")}))
    assert "U+3164 HANGUL FILLER" in found


@pytest.mark.parametrize(
    "comments", ["\u200b", "<!-- -->", "&nbsp;", " \u200e ", "\u3164", "\u2800"]
)
@pytest.mark.parametrize("name", ["endorse + note", "flag", "unsure"])
def test_comments_that_show_nothing_do_not_count(name: str, comments: str) -> None:
    text = answer(ML, {"keywords.if": (tag(name), "", comments)})
    assert "needs the" in problems(text)


def test_an_endorsement_comment_that_shows_nothing_is_no_comment() -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", "<!-- -->")})
    assert row(text, "keywords.if").comment is None


@pytest.mark.parametrize(
    "suggested",
    [
        "`{word} `",
        "` {word} `",
        "`{upper}`",
    ],
)
@pytest.mark.parametrize("name", ["prefer another", "flag"])
def test_the_current_word_in_another_spacing_or_case_is_still_the_current_word(
    name: str, suggested: str
) -> None:
    template = reference_text("es")
    word = current_word(template, "keywords.if")
    cell = suggested.format(word=word, upper=word.upper())
    text = answer(template, {"keywords.if": (tag(name), cell, "a reason")})
    assert "Suggested repeats the word already in the pack" in problems(text, template)


def test_spaces_inside_the_suggested_code_span_are_not_part_of_the_word(
    conn: sqlite3.Connection,
) -> None:
    word = MARKED_WORDS["Malayalam"]
    text = answer(
        ML, {"keywords.if": (tag("prefer another"), f"`  {word} `", "shorter")}
    )
    assert row(text, "keywords.if").suggested == word
    response = response_for(parse(text, "ml", conn).bundle, "keywords.if")
    assert [e["surface_form"] for e in response["endorsements"]] == [word]
    assert not [f for f in gate(text).findings if f.check == "identifier"]


def test_a_case_variant_on_an_endorsement_is_no_second_word() -> None:
    template = reference_text("es")
    word = current_word(template, "keywords.if")
    text = answer(template, {"keywords.if": (tag("endorse"), f"`{word.upper()}`", "")})
    assert row(text, "keywords.if", template).suggested == ""


@pytest.mark.parametrize(
    ("name", "cells", "needs"),
    [
        (
            "prefer another",
            ("", "shorter"),
            "needs the word you would teach in Suggested",
        ),
        ("endorse + note", ("", ""), "needs the limit in Comments"),
        ("flag", ("", ""), "needs the reason in Comments"),
        ("unsure", ("", ""), "needs the reason in Comments"),
        ("flag", ("`അച്ചടിക്കുക`", ""), "needs the reason in Comments"),
    ],
)
def test_a_tag_without_what_it_asks_for_is_refused_by_key(
    name: str, cells: tuple[str, str], needs: str
) -> None:
    text = answer(ML, {"keywords.if": (tag(name), *cells)})
    found = problems(text)
    assert "`keywords.if` (line" in found and needs in found


def test_endorse_alone_needs_nothing_else() -> None:
    found = row(answer(ML, {"keywords.if": (tag("endorse"), "", "")}), "keywords.if")
    assert (found.verdict, found.comment, found.suggested) == ("endorse", None, "")


@pytest.mark.parametrize("name", ["prefer another", "flag"])
def test_suggesting_the_current_word_contradicts_prefer_and_flag(name: str) -> None:
    word = current_word(ML, "keywords.if")
    text = answer(ML, {"keywords.if": (tag(name), f"`{word}`", "a reason")})
    assert "Suggested repeats the word already in the pack" in problems(text)


@pytest.mark.parametrize("name", ["endorse", "endorse + note", "unsure"])
def test_suggesting_the_current_word_elsewhere_is_dropped_with_a_note(
    name: str,
) -> None:
    word = current_word(ML, "keywords.if")
    text = answer(ML, {"keywords.if": (tag(name), f"`{word}`", "a reason")})
    review = read_review_file(text, ML)
    found = {r.key: r for r in review.rows}["keywords.if"]
    assert found.suggested == ""
    assert any(
        "`keywords.if`: Suggested repeats the current word" in n for n in review.notes
    )


def test_every_problem_in_a_file_is_reported_at_once() -> None:
    text = answer(
        ML,
        {
            "keywords.if": ("✓", "", ""),
            "keywords.or": (tag("flag"), "", ""),
            "keywords.while": (UNANSWERED, "", ""),
        },
    )
    found = problems(text)
    assert (
        "`keywords.if`" in found
        and "`keywords.or`" in found
        and "`keywords.while`" in found
    )


# --- what each row becomes in the bundle --------------------------------------------------


@pytest.mark.parametrize("code", MARK_CODES)
def test_endorse_with_a_suggestion_records_both_words_byte_for_byte(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    template = reference_text(code)
    word = marked_word(code)
    assert marks(word) >= 2, word
    key = next(
        key
        for key in row_cells(template)
        if key.startswith("builtins.") and current_word(template, key) != word
    )
    comment = f"{word} also reads well"
    text = answer(template, {key: (tag("endorse"), f"`{word}`", comment)})
    parsed = parse(text, code, conn)
    current = current_word(template, key)
    assert response_for(parsed.bundle, key)["endorsements"] == [
        {"surface_form": current, "annotations": [], "comment": comment},
        {"surface_form": word, "annotations": [], "comment": None},
    ]
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    stored = {
        surface
        for (surface,) in conn.execute(
            "SELECT o.surface_form FROM endorsements e JOIN options o ON o.uid = e.option_uid"
            " JOIN concepts c ON c.id = o.concept_id WHERE c.slug = ?",
            (concept_slug(key),),
        )
    }
    assert stored == {unicodedata.normalize("NFC", current), word}
    assert word.encode("utf-8") in {s.encode("utf-8") for s in stored}
    (body,) = conn.execute(
        "SELECT e.comment FROM endorsements e JOIN options o ON o.uid = e.option_uid"
        " WHERE o.surface_form = ?",
        (unicodedata.normalize("NFC", current),),
    ).fetchone()
    assert body == comment and marks(body) == marks(comment)


@pytest.mark.parametrize("code", MARK_CODES)
def test_prefer_another_endorses_only_the_suggested_word(
    code: str, conn: sqlite3.Connection
) -> None:
    word = marked_word(code)
    text = answer(
        reference_text(code),
        {"keywords.if": (tag("prefer another"), f"`{word}`", "shorter")},
    )
    response = response_for(parse(text, code, conn).bundle, "keywords.if")
    assert response["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": "shorter"}
    ]
    assert response["flags"] == [] and response["commentary"] == []


def test_endorse_plus_note_records_the_limit_on_the_current_word(
    conn: sqlite3.Connection,
) -> None:
    text = answer(
        ML, {"keywords.if": (tag("endorse + note"), "", "formal writing only")}
    )
    response = response_for(parse(text, "ml", conn).bundle, "keywords.if")
    assert response["endorsements"] == [
        {
            "surface_form": current_word(ML, "keywords.if"),
            "annotations": [],
            "comment": "formal writing only",
            "limited": True,
        }
    ]


def test_a_flag_on_a_known_option_reaches_option_flags(
    db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.if")
    word = MARKED_WORDS["Malayalam"]
    text = answer(
        ML, {"keywords.if": (tag("flag"), f"`{word}`", "reads as an insult in speech")}
    )
    parsed = parse(text, "ml", conn)
    response = response_for(parsed.bundle, "keywords.if")
    assert response["flags"] == [
        {
            "surface_form": current_word(ML, "keywords.if"),
            "reason": "wrong_meaning",
            "comment": "reads as an insult in speech",
        }
    ]
    assert response["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": None}
    ]
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    flagged = conn.execute(
        "SELECT o.surface_form, f.reason, f.note FROM option_flags f"
        " JOIN options o ON o.uid = f.option_uid"
    ).fetchall()
    assert flagged == [
        (
            unicodedata.normalize("NFC", current_word(ML, "keywords.if")),
            "wrong_meaning",
            "reads as an insult in speech",
        )
    ]


def test_a_flag_on_a_word_the_database_has_not_met_is_commentary_with_a_note(
    db: Path, conn: sqlite3.Connection
) -> None:
    text = answer(
        ML, {"keywords.if": (tag("flag"), "", "reads as an insult in speech")}
    )
    parsed = parse(text, "ml", conn)
    response = response_for(parsed.bundle, "keywords.if")
    assert response["flags"] == []
    assert response["commentary"] == [
        {"topic": "general", "body": "flag: reads as an insult in speech"}
    ]
    assert any("`keywords.if`: flagged" in note for note in parsed.notes)
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"


@pytest.mark.parametrize("code", MARK_CODES)
def test_unsure_is_a_pass_with_its_reason_as_commentary(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    reason = f"{marked_word(code)} and the current word both appear in textbooks"
    text = answer(reference_text(code), {"keywords.if": (tag("unsure"), "", reason)})
    parsed = parse(text, code, conn)
    response = response_for(parsed.bundle, "keywords.if")
    assert response["endorsements"] == [] and response["flags"] == []
    assert response["commentary"] == [{"topic": "general", "body": f"unsure: {reason}"}]
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"
    (body,) = conn.execute(
        "SELECT body FROM concept_commentary WHERE body = ?", (f"unsure: {reason}",)
    ).fetchone()
    assert body == f"unsure: {reason}" and marks(body) == marks(reason)


def test_unsure_with_a_suggestion_endorses_only_the_suggestion(
    conn: sqlite3.Connection,
) -> None:
    word = MARKED_WORDS["Malayalam"]
    text = answer(ML, {"keywords.if": (tag("unsure"), f"`{word}`", "maybe this one")})
    response = response_for(parse(text, "ml", conn).bundle, "keywords.if")
    assert response["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": None}
    ]
    assert response["commentary"] == [
        {"topic": "general", "body": "unsure: maybe this one"}
    ]


def test_a_format_2_bundle_names_its_format_in_the_kit_version(
    conn: sqlite3.Connection,
) -> None:
    bundle = parse(answer(ML), "ml", conn).bundle
    assert bundle["kit_version"].startswith(
        "reference-md/format-2/legesher-i18n-python-ml@"
    )


def test_a_no_word_row_takes_prefer_another_or_unsure_only(
    conn: sqlite3.Connection,
) -> None:
    """The rule for ``(no word in this pack)`` on a real template, the row blanked."""
    key = "keywords.while"
    cells = row_cells(ML)[key]
    original = f"| `{key}` | {cells[1]} | {cells[2]} |"
    template = ML.replace(original, f"| `{key}` | {cells[1]} | {NO_WORD} |", 1)
    assert template != ML
    for name in ("endorse", "endorse + note", "flag"):
        found = problems(answer(template, {key: (tag(name), "", "x")}), template)
        assert f"`{key}`" in found and "no word for this term yet" in found
    first = MARKED_WORDS["Malayalam"]
    text = answer(
        template, {key: (tag("prefer another"), f"`{first}`", "the usual word")}
    )
    response = response_for(parse(text, "ml", conn, template).bundle, key)
    assert response["endorsements"] == [
        {"surface_form": first, "annotations": [], "comment": "the usual word"}
    ]
    text = answer(template, {key: (tag("unsure"), "", "no word fits yet")})
    assert row(text, key, template).verdict == "unsure"


# --- the newest registered release: rows the packs have no word for yet ---------------

#: "Lazy" in each combining-mark script, none of them a word of its pack.
FIRST_WORDS = {
    "Malayalam": "\u0d05\u0d32\u0d38\u0d2e\u0d3e\u0d2f",  # അലസമായ
    "Arabic": "\u0643\u064e\u0633\u064f\u0648\u0644",  # كَسُول
    "Devanagari": "\u0906\u0932\u0938\u0940",  # आलसी
}


def newest_rows(template: str) -> list[str]:
    """Keys of the rows for the terms the newest registered Python release added."""
    from legesher_i18n.term_definitions import (
        NEWEST_REGISTERED_VERSION,
        TERM_TYPE_YAML_SECTIONS,
        VERSION_ADDITIONS,
    )

    keys = {
        f"{TERM_TYPE_YAML_SECTIONS[category]}.{term}"
        for category, terms in VERSION_ADDITIONS[NEWEST_REGISTERED_VERSION].items()
        for term in terms
    }
    return [key for key in row_cells(template) if key in keys]


def blank_rows(template: str, keys: list[str]) -> str:
    """*template* as a pack with no word for *keys* renders it: ``(no word in this pack)``.

    The shape a template takes for a release the term inventory registers
    before the packs ship its file, and for any term a pack lacks.
    """
    for key in keys:
        cells = row_cells(template)[key]
        template = template.replace(
            f"| `{key}` | {cells[1]} | {cells[2]} |",
            f"| `{key}` | {cells[1]} | {NO_WORD} |",
            1,
        )
    assert all(row_cells(template)[key][2] == NO_WORD for key in keys)
    return template


def first_word(code: str) -> str:
    (script,) = (allowed_scripts_for(code) or set()) & set(FIRST_WORDS)
    return FIRST_WORDS[script]


@pytest.mark.parametrize("code", MARK_CODES)
def test_answers_on_the_newest_release_rows_pass_the_check_and_import(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    template = reference_text(code)
    rows = newest_rows(template)
    assert rows, "the template lists no row for the newest registered release"
    target = rows[0]
    word = first_word(code)
    assert marks(word) >= 1 and word not in {
        cells[2].strip("`") for cells in row_cells(template).values()
    }
    answers = {key: (tag("endorse"), "", "") for key in rows}
    answers[target] = (tag("prefer another"), f"`{word}`", "the usual word")
    text = answer(template, answers)
    report = gate(text, code)
    assert report.passed, report.to_markdown()
    parsed = parse(text, code, conn)
    assert response_for(parsed.bundle, target)["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": "the usual word"}
    ]
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    endorsed = {
        slug: surface
        for slug, surface in conn.execute(
            "SELECT c.slug, o.surface_form FROM endorsements e"
            " JOIN options o ON o.uid = e.option_uid JOIN concepts c ON c.id = o.concept_id"
        )
    }
    assert endorsed[concept_slug(target)] == word
    for key in rows[1:]:
        assert endorsed[concept_slug(key)] == unicodedata.normalize(
            "NFC", current_word(template, key)
        )


@pytest.mark.parametrize("code", MARK_CODES)
def test_answers_on_rows_a_pack_has_no_word_for_yet_pass_the_check_and_import(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    """The newest release's rows as a pack without its file renders them."""
    template = blank_rows(reference_text(code), newest_rows(reference_text(code)))
    rows = newest_rows(template)
    target = rows[0]
    word = first_word(code)
    answers = {key: (tag("unsure"), "", "not used in teaching yet") for key in rows}
    answers[target] = (tag("prefer another"), f"`{word}`", "the usual word")
    text = answer(template, answers)
    report = gate(text, code, template)
    assert report.passed, report.to_markdown()
    parsed = parse(text, code, conn, template)
    assert response_for(parsed.bundle, target)["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": "the usual word"}
    ]
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    (stored,) = conn.execute(
        "SELECT o.surface_form FROM endorsements e JOIN options o ON o.uid = e.option_uid"
        " JOIN concepts c ON c.id = o.concept_id WHERE c.slug = ?",
        (concept_slug(target),),
    ).fetchone()
    assert stored == word and stored.encode("utf-8") == word.encode("utf-8")


def test_a_database_without_the_newest_terms_refuses_the_import_and_says_why(
    tmp_path: Path,
) -> None:
    # A database older than the template: no concepts for the newest release.
    rows = newest_rows(ML)
    assert rows
    older = review_db(
        tmp_path / "older.db",
        CODES,
        keys=[key for key in row_cells(template_text("en")) if key not in rows],
    )
    connection = sqlite3.connect(older)
    try:
        text = answer(ML)
        with pytest.raises(ReviewFileRefused) as caught:
            parse(text, "ml", connection)
    finally:
        connection.close()
    found = "\n".join(caught.value.problems)
    lines = text.split("\n")
    for key in rows:
        number = next(
            i for i, line in enumerate(lines) if line.startswith(f"| `{key}` |")
        )
        since = row_cells(ML)[key][3].rstrip("+")
        assert (
            f"`{key}` (line {number + 1}): resolves to no concept(s) in this database"
            in found
        )
        assert f"The term applies from Python {since}: add its concept" in found


def test_a_sign_with_words_before_it_says_type_the_sign_only() -> None:
    for cell in (
        "endorse \U0001f7e2",
        "flag \U0001f534",
        "ok \U0001f7e3",
        "\U0001f7e2\U0001f7e2",
    ):
        found = problems(answer(ML, {"keywords.if": (cell, "", "a reason")}))
        assert "type the emoji only, first in the cell" in found, cell


@pytest.mark.parametrize("code", ["si", "ml"])
def test_the_commands_accept_a_pin_at_the_newest_registered_release(
    code: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--packs-root`` knows the release the template pins past the pack's files.

    The pack tree is a copy without the file for the pinned release: the state
    of every pack between a release being registered and its files shipping.
    """
    template = reference_text(code)
    pinned = template.split("python=", 1)[1].split()[0]
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / code, packs_root / code)
    for path in (packs_root / code).glob(f"legesher_i18n_python_*/packs/{pinned}.yml"):
        path.unlink()
    assert pinned not in {
        path.stem
        for path in (packs_root / code).glob("legesher_i18n_python_*/packs/3.*.yml")
    }
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", "review-format-2-cli-salt")
    root = tmp_path / "in-your-language"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / "reference" / f"{bcp47(code)}.md").write_text(template, encoding="utf-8")
    git(root, "add", "reference")
    git(root, "commit", "-q", "-m", "templates")
    base = git(root, "rev-parse", "HEAD")
    review = root / review_path_for(template, code)
    review.parent.mkdir(parents=True)
    review.write_text(answer(template), encoding="utf-8")
    git(root, "add", review_path_for(template, code))
    git(root, "commit", "-q", "-m", "merge")
    merged = git(root, "rev-parse", "HEAD")
    runner = CliRunner()
    packs = ["--packs-root", str(packs_root)]
    body = tmp_path / "description.md"
    body.write_text(description(), encoding="utf-8")
    checked = runner.invoke(
        cli,
        [
            "check-review-files",
            str(review),
            "--author",
            PR_AUTHOR,
            "--base-ref",
            base,
            *packs,
            "--description-file",
            str(body),
            "--description-editor",
            PR_AUTHOR,
        ],
    )
    assert checked.exit_code == 0, checked.output
    payload = tmp_path / "pr.json"
    payload.write_text(
        json.dumps(
            {
                "number": 400,
                "url": PR_URL,
                "author": {"login": PR_AUTHOR},
                "createdAt": "2026-12-14T09:00:00Z",
                "state": "MERGED",
                "mergedAt": "2026-12-14T10:00:00Z",
                "mergeCommit": {"oid": merged},
                "baseRefOid": base,
                "headRefOid": merged,
                "files": [{"path": review_path_for(template, code)}],
                "body": description(),
                "editor": None,
                "lastEditedAt": None,
            }
        ),
        encoding="utf-8",
    )
    database = review_db(tmp_path / "review.db", CODES)
    imported = runner.invoke(
        cli,
        [
            "import-review-file",
            str(review),
            "--pull-request",
            str(payload),
            *packs,
            "--db",
            str(database),
        ],
    )
    assert imported.exit_code == 0, imported.output
    assert "accepted" in imported.output.lower(), imported.output


# --- descriptor hashtags become option_annotations ------------------------------------


def endorsements(text: str, key: str, conn: sqlite3.Connection, code: str = "ml"):
    return {
        e["surface_form"]: e
        for e in response_for(parse(text, code, conn).bundle, key)["endorsements"]
    }


@pytest.mark.parametrize(("hashtag", "kind"), list(DESCRIPTORS.items()))
def test_each_hashtag_describes_the_suggested_word_when_there_is_one(
    hashtag: str, kind: str, conn: sqlite3.Connection
) -> None:
    word = FIRST_WORDS["Malayalam"]
    comment = f"used in schools #{hashtag}"
    text = answer(ML, {"keywords.if": (tag("endorse"), f"`{word}`", comment)})
    found = endorsements(text, "keywords.if", conn)
    assert found[word]["annotations"] == [kind]
    assert found[current_word(ML, "keywords.if")]["annotations"] == []
    assert found[current_word(ML, "keywords.if")]["comment"] == comment


@pytest.mark.parametrize(
    ("response", "comments", "kinds"),
    [
        ("endorse", "#loanword #region", ["cognate_loanword", "regional"]),
        ("endorse + note", "#formal only in letters", ["register_formal"]),
        ("endorse", "#LoanWord, #loanword again", ["cognate_loanword"]),
    ],
)
def test_without_a_suggestion_hashtags_describe_the_current_word(
    response: str, comments: str, kinds: list[str], conn: sqlite3.Connection
) -> None:
    text = answer(ML, {"keywords.if": (tag(response), "", comments)})
    (only,) = endorsements(text, "keywords.if", conn).values()
    assert only["surface_form"] == current_word(ML, "keywords.if")
    assert only["annotations"] == kinds and only["comment"] == comments


def test_prefer_another_describes_the_word_it_prefers(conn: sqlite3.Connection) -> None:
    word = FIRST_WORDS["Malayalam"]
    text = answer(
        ML, {"keywords.if": (tag("prefer another"), f"`{word}`", "#coinage #informal")}
    )
    (only,) = endorsements(text, "keywords.if", conn).values()
    assert (only["surface_form"], only["annotations"]) == (
        word,
        ["coined_neologism", "register_informal"],
    )


@pytest.mark.parametrize("response", ["unsure"])
def test_hashtags_on_a_word_the_row_does_not_endorse_stay_in_the_comment(
    response: str, conn: sqlite3.Connection
) -> None:
    text = answer(ML, {"keywords.if": (tag(response), "", "an old #loanword")})
    parsed = parse(text, "ml", conn)
    response_ = response_for(parsed.bundle, "keywords.if")
    assert response_["endorsements"] == []
    assert any(
        "`keywords.if`: the hashtags describe the word" in n for n in parsed.notes
    )
    word = FIRST_WORDS["Malayalam"]
    text = answer(ML, {"keywords.if": (tag(response), f"`{word}`", "#transliteration")})
    (only,) = endorsements(text, "keywords.if", conn).values()
    assert (only["surface_form"], only["annotations"]) == (word, ["transliteration"])


@pytest.mark.parametrize(
    "comments",
    [
        "#regional",
        "#slang",
        "<!-- #loanword -->",
        "#loanwords",
        "#loanword-ish",
        # A Latin letter or a combining mark after the name makes another word.
        "#formal\u00e9",
        "#formal\u0301",
        "#formal2",
    ],
)
def test_an_unknown_hashtag_is_only_text(
    comments: str, conn: sqlite3.Connection
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", comments)})
    parsed = parse(text, "ml", conn)
    (only,) = response_for(parsed.bundle, "keywords.if")["endorsements"]
    assert only["annotations"] == []
    # An HTML comment shows nothing, so the comment itself is empty.
    assert only["comment"] == (None if comments.startswith("<!--") else comments)
    assert not any("`keywords.if`" in n for n in parsed.notes)


def test_a_full_width_hash_sign_reads_as_a_hashtag(conn: sqlite3.Connection) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", "\uff03loanword")})
    (only,) = endorsements(text, "keywords.if", conn).values()
    assert only["annotations"] == ["cognate_loanword"]


def test_formal_and_informal_together_are_both_recorded_with_a_note(
    conn: sqlite3.Connection,
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", "#formal #informal")})
    parsed = parse(text, "ml", conn)
    (only,) = response_for(parsed.bundle, "keywords.if")["endorsements"]
    assert only["annotations"] == ["register_formal", "register_informal"]
    assert any("both #formal and #informal" in n for n in parsed.notes)


def test_hashtags_on_a_row_with_no_word_anywhere_say_so(
    conn: sqlite3.Connection,
) -> None:
    key = newest_rows(ML)[0]
    template = blank_rows(ML, [key])
    text = answer(template, {key: (tag("unsure"), "", "#coinage needed")})
    parsed = parse(text, "ml", conn, template)
    assert any(f"`{key}`: the hashtags describe no word" in n for n in parsed.notes)


def test_a_hashtag_in_suggested_is_refused_and_pointed_to_comments() -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "`#loanword`", "")})
    found = problems(text)
    assert "`keywords.if` (line" in found and "hashtags go in `Comments`" in found


def test_the_retired_register_hashtag_gets_a_note_and_no_descriptor(
    conn: sqlite3.Connection,
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", "#register is formal")})
    parsed = parse(text, "ml", conn)
    (only,) = response_for(parsed.bundle, "keywords.if")["endorsements"]
    assert only["annotations"] == [] and only["comment"] == "#register is formal"
    assert any(
        "#register is no longer read; use #formal or #informal" in n
        for n in parsed.notes
    )


@pytest.mark.parametrize("code", MARK_CODES)
def test_descriptors_reach_option_annotations_once_per_option_contributor_and_kind(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    template = reference_text(code)
    word = first_word(code)
    rows = {
        "keywords.if": (tag("prefer another"), f"`{word}`", "#coinage #formal"),
        "keywords.or": (tag("endorse"), "", "#established"),
    }
    first = parse(answer(template, rows), code, conn)
    assert importer(db).import_bundle(first.bundle).status == "accepted"
    expected = {
        (word, "coined_neologism"),
        (word, "register_formal"),
        (
            unicodedata.normalize("NFC", current_word(template, "keywords.or")),
            "established_term",
        ),
    }

    def annotations() -> list[tuple[str, str]]:
        return conn.execute(
            "SELECT o.surface_form, a.kind FROM option_annotations a"
            " JOIN options o ON o.uid = a.option_uid"
        ).fetchall()

    assert set(annotations()) == expected and len(annotations()) == 3
    # The same descriptors from the same reviewer in another pull request add none.
    other = parse_review_file(
        answer(template, rows, notes="second pass"),
        template_text=template,
        path=review_path_for(template, code),
        pull_request=pr(url="https://github.com/legesher/in-your-language/pull/401"),
        conn=conn,
    )
    assert importer(db).import_bundle(other.bundle).status == "accepted"
    assert len(annotations()) == 3


def test_a_format_1_file_is_not_read_for_hashtags(conn: sqlite3.Connection) -> None:
    template = format_1_snapshot("si")
    text = fill(
        template,
        {
            "keywords.if": ("", "\u2713 #loanword"),
            "keywords.or": ("`\u0dc4\u0ddc\u0dad\u0dca`", "#coinage"),
        },
    )
    bundle = parse(text, "si", conn, template).bundle
    for key in ("keywords.if", "keywords.or"):
        (only,) = response_for(bundle, key)["endorsements"]
        assert only["annotations"] == []


def test_every_descriptor_has_one_meaning_and_no_meaning_is_spare() -> None:
    """The template's hashtag table is rendered from these two mappings."""
    from legesher_i18n.intake.review_parser import DESCRIPTOR_MEANINGS

    assert list(DESCRIPTOR_MEANINGS) == list(DESCRIPTORS)
    assert all(meaning.strip() for meaning in DESCRIPTOR_MEANINGS.values())


def test_descriptors_stay_out_of_the_published_corpus() -> None:
    from scripts.export_corpus import NEVER_EXPORT

    assert "option_annotations" in NEVER_EXPORT


# --- hashtags glued to a word, and URLs (CORE-3137 review: F1, F8) ------------------------

#: A word written straight before a hashtag, with no space: ``(pack, word)``. The
#: reading must not depend on the script, or on whether the word ends in a letter,
#: a vowel sign or a vowel mark.
GLUED = {
    "thai": ("th", "\u0e04\u0e33\u0e2b\u0e22\u0e32\u0e1a"),
    "chinese": ("zh", "\u8fd9\u4e2a\u8bcd\u5f88\u5192\u72af"),
    "japanese": ("ja", "\u5931\u793c\u306a\u8a00\u8449"),
    "arabic": ("ar", "\u0643\u0644\u0645\u0629 \u0645\u0633\u064a\u0626\u0629"),
    "arabic with harakat": (
        "ar",
        "\u0643\u064e\u0644\u0650\u0645\u064e\u0629\u064c \u0645\u064f\u0633\u0650\u064a\u0626\u064e\u0629\u064c",
    ),
    "hebrew with points": (
        "he",
        "\u05de\u05b4\u05dc\u05b8\u05bc\u05d4 \u05e4\u05bc\u05d5\u05b9\u05d2\u05b7\u05e2\u05b7\u05ea",
    ),
    "devanagari ending in a consonant": (
        "hi",
        "\u0905\u092a\u092e\u093e\u0928\u091c\u0928\u0915 \u0936\u092c\u094d\u0926",
    ),
    "devanagari ending in a vowel sign": (
        "hi",
        "\u092c\u0941\u0930\u0940 \u092d\u093e\u0937\u093e",
    ),
    "malayalam": (
        "ml",
        "\u0d2e\u0d4b\u0d36\u0d2e\u0d3e\u0d2f \u0d35\u0d3e\u0d15\u0d4d\u0d15\u0d41\u0d15\u0d7e",
    ),
    "latin": ("es", "insulto"),
}
#: Links whose ``#fragment`` is a hashtag name: never read as a hashtag.
URLS = {
    "a path ending in a slash": "https://example.org/page/#{name}",
    "a path with brackets": "https://en.wikipedia.org/wiki/Register_(sociolinguistics)#{name}",
    "a Markdown link target with brackets": (
        "[Register](https://en.wikipedia.org/wiki/Register_(sociolinguistics)#{name})"
    ),
    "a Markdown link with a title in double quotes": (
        '[style](https://example.org/style "a #{name} word")'
    ),
    "a Markdown link with a title in single quotes": (
        "[style](https://example.org/style 'a #{name} word')"
    ),
    "a Markdown link with a title in brackets": (
        "[style](https://example.org/style (a #{name} word))"
    ),
}
#: A link's own anchor, ASCII from its scheme or ``www.`` to the ``#``: the link
#: swallowed no words, so a hashtag name in it is not read and gets no note.
ANCHORS = {
    "after a word": "see https://example.org/style#formal",
    "an autolink in angle brackets": "<https://example.org/#formal>",
    "a www. address": "www.example.org/#region",
    "an HTML link": '<a href="https://example.org/#formal">the style guide</a>',
    "a page section": (
        "https://en.wikipedia.org/wiki/Romanization_of_Hindi#Transliteration"
    ),
}
#: A link written straight before more words, with no space, as Chinese and Thai
#: are written: the link runs to the next space, so a hashtag at its end is part
#: of it (GitHub links it the same way). ``(pack, Comments)``.
LINKED = {
    "chinese": (
        "zh",
        "\u6765\u6e90https://example.org\uff0c\u8fd9\u4e2a\u8bcd\u5f88\u5192\u72af#{name}",
    ),
    "thai": (
        "th",
        "\u0e14\u0e39\u0e17\u0e35\u0e48www.example.org"
        "\u0e04\u0e33\u0e19\u0e35\u0e49\u0e2b\u0e22\u0e32\u0e1a\u0e04\u0e32\u0e22#{name}",
    ),
    # Only a full-width comma between the link and the hashtag: NFKC reads it
    # as ASCII, so the swallow is seen in the text as typed.
    "a full-width comma": ("ja", "https://example.org\uff0c#{name}"),
}


def read_row(text: str, template: str, key: str = "keywords.if"):
    review, problems = read_review(text, template)
    return {r.key: r for r in review.rows}[key], problems


@pytest.mark.parametrize("label", sorted(GLUED))
def test_a_descriptor_glued_to_a_word_is_recorded(
    label: str, conn: sqlite3.Connection
) -> None:
    code, word = GLUED[label]
    template = reference_text(code)
    text = answer(
        template, {"keywords.if": (tag("endorse"), "", f"{word}#established")}
    )
    (only,) = response_for(parse(text, code, conn).bundle, "keywords.if")[
        "endorsements"
    ]
    assert only["annotations"] == ["established_term"]


@pytest.mark.parametrize("label", sorted(GLUED))
@pytest.mark.parametrize(
    ("hashtag", "reason"),
    [("harmful", "offensive"), ("formal", "register_mismatch")],
)
def test_a_reason_glued_to_a_word_gives_the_flag_its_reason(
    label: str, hashtag: str, reason: str
) -> None:
    code, word = GLUED[label]
    template = reference_text(code)
    text = answer(template, {"keywords.if": (tag("flag"), "", f"{word}#{hashtag}")})
    row, problems = read_row(text, template)
    assert problems == [] and row.flag_reason == reason


@pytest.mark.parametrize("label", sorted(GLUED))
@pytest.mark.parametrize("response", ["endorse", "unsure"])
def test_harmful_glued_to_a_word_on_another_tag_is_refused(
    label: str, response: str
) -> None:
    code, word = GLUED[label]
    template = reference_text(code)
    text = answer(template, {"keywords.if": (tag(response), "", f"{word}#harmful")})
    assert any(
        "`keywords.if` (line" in p and "#harmful" in p
        for p in read_review(text, template)[1]
    )


@pytest.mark.parametrize(
    "after", ["\u8fd9\u4e2a\u8bcd", "\u0643\u0644\u0645\u0629", ".", ")"]
)
def test_a_hashtag_followed_by_another_script_or_punctuation_is_read(
    after: str, conn: sqlite3.Connection
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", f"#established{after}")})
    (only,) = response_for(parse(text, "ml", conn).bundle, "keywords.if")[
        "endorsements"
    ]
    assert only["annotations"] == ["established_term"]


@pytest.mark.parametrize("shape", sorted(URLS))
def test_a_url_fragment_is_never_a_hashtag(
    shape: str, conn: sqlite3.Connection
) -> None:
    url = URLS[shape]
    # A descriptor in a link records nothing.
    text = answer(
        ML,
        {"keywords.if": (tag("endorse"), "", f"see {url.format(name='established')}")},
    )
    (only,) = response_for(parse(text, "ml", conn).bundle, "keywords.if")[
        "endorsements"
    ]
    assert only["annotations"] == []
    # A reason in a link gives a flag no reason.
    for name in ("harmful", "formal"):
        text = answer(
            ML, {"keywords.if": (tag("flag"), "", f"see {url.format(name=name)}")}
        )
        row, problems = read_row(text, ML)
        assert problems == [] and row.flag_reason == "wrong_meaning", name
    # #harmful in a link on another tag is not a harmful report.
    text = answer(ML, {"keywords.if": (tag("endorse"), "", url.format(name="harmful"))})
    assert read_review(text, ML)[1] == []
    # The same hashtag after the link, spaced, is read.
    text = answer(
        ML, {"keywords.if": (tag("flag"), "", f"{url.format(name='formal')} #harmful")}
    )
    assert read_row(text, ML)[0].flag_reason == "offensive"


@pytest.mark.parametrize("label", sorted(LINKED))
@pytest.mark.parametrize("name", ["harmful", "formal"])
def test_a_hashtag_swallowed_by_a_link_is_not_read_and_a_note_says_so(
    label: str, name: str
) -> None:
    code, comments = LINKED[label]
    template = reference_text(code)
    text = answer(
        template, {"keywords.if": (tag("endorse"), "", comments.format(name=name))}
    )
    review, problems = read_review(text, template)
    assert problems == []
    assert {r.key: r for r in review.rows}["keywords.if"].descriptors == ()
    (note,) = [n for n in review.notes if "stands inside a link" in n]
    assert note.startswith(f"`keywords.if`: #{name} stands inside a link")
    assert "put a space before it" in note


@pytest.mark.parametrize("label", sorted(LINKED))
def test_a_hashtag_spaced_after_a_link_is_read_with_no_link_note(label: str) -> None:
    code, comments = LINKED[label]
    template = reference_text(code)
    spaced = comments.format(name="").rstrip("#") + " #harmful"
    text = answer(template, {"keywords.if": (tag("flag"), "", spaced)})
    review, problems = read_review(text, template)
    assert problems == []
    assert {r.key: r for r in review.rows}["keywords.if"].flag_reason == "offensive"
    assert not any("stands inside a link" in n for n in review.notes)


def test_a_markdown_link_target_gives_no_link_note() -> None:
    """The fragment of a Markdown link target is the link's own: nothing to say."""
    url = URLS["a Markdown link target with brackets"].format(name="formal")
    text = answer(ML, {"keywords.if": (tag("endorse"), "", f"see {url}")})
    review, problems = read_review(text, ML)
    assert problems == []
    assert not any("stands inside a link" in n for n in review.notes)


@pytest.mark.parametrize("shape", sorted(ANCHORS))
def test_a_links_own_anchor_is_not_read_and_gets_no_note(shape: str) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), "", ANCHORS[shape])})
    review, problems = read_review(text, ML)
    assert problems == []
    assert {r.key: r for r in review.rows}["keywords.if"].descriptors == ()
    assert not any("stands inside a link" in n for n in review.notes)


# --- whether a hashtag name runs on, whatever Python reads it (CORE-3137 review: N6) ------


def test_the_latin_letter_table_matches_this_pythons_letter_names() -> None:
    """For every letter this interpreter knows, the table says what its name says.

    The table is derived from Unicode 17.0. On a Python with a newer Unicode, a
    failure here names the letters to add: the ``LATIN`` letters, plus the
    code points still unassigned in the blocks named Latin.
    """
    from legesher_i18n.intake.review_parser import _latin_letter

    disagree = [
        f"U+{point:04X}"
        for point in range(0x110000)
        if unicodedata.category(chr(point)).startswith("L")
        and _latin_letter(chr(point))
        != unicodedata.name(chr(point), "").startswith("LATIN")
    ]
    assert disagree == [], (
        f"_LATIN_LETTERS disagrees with Unicode {unicodedata.unidata_version}"
    )


@pytest.mark.parametrize(
    ("point", "runs_on"),
    [
        (0xA7C0, True),  # LATIN CAPITAL LETTER OLD POLISH O, Unicode 14.0
        (0xA7CB, True),  # LATIN CAPITAL LETTER RAMS HORN, Unicode 16.0
        (0x10780, False),  # MODIFIER LETTER SMALL CAPITAL AA, Unicode 14.0
    ],
    ids=["U+A7C0", "U+A7CB", "U+10780"],
)
def test_whether_a_name_runs_on_does_not_depend_on_this_pythons_unicode(
    point: int, runs_on: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The check and the import may run on Pythons with different Unicode versions."""
    from legesher_i18n.intake import review_parser

    char = chr(point)
    text = f"#formal{char}"
    read = () if runs_on else ("register_formal",)
    assert review_parser._runs_on(text, len("#formal")) is runs_on
    assert review_parser._hashtags(f"see {text}")[0] == read

    class NotYetAssigned:
        """This interpreter's Unicode with *char* not in it yet, as on an older Python."""

        def __getattr__(self, name: str):
            return getattr(unicodedata, name)

        @staticmethod
        def category(c: str) -> str:
            return "Cn" if c == char else unicodedata.category(c)

        @staticmethod
        def name(c: str, *default: str) -> str:
            if c != char:
                return unicodedata.name(c, *default)
            if default:
                return default[0]
            raise ValueError("no such name")

    monkeypatch.setattr(review_parser, "unicodedata", NotYetAssigned())
    assert review_parser._runs_on(text, len("#formal")) is runs_on
    assert review_parser._hashtags(f"see {text}")[0] == read


# --- a flag's reason comes from its hashtags --------------------------------------------


@pytest.mark.parametrize(
    ("comments", "reason", "noted"),
    [
        ("too casual for class #informal", "register_mismatch", False),
        ("#formal: only in legal texts", "register_mismatch", False),
        ("#formal #informal both wrong", "register_mismatch", False),
        ("a #transliteration of the English word", "transliteration", False),
        ("the wrong meaning in speech", "wrong_meaning", False),
        ("an old #loanword, wrong here", "wrong_meaning", False),
        ("#transliteration and #informal", "transliteration", True),
        ("#informal and a #transliteration", "register_mismatch", True),
    ],
)
def test_a_flag_takes_its_reason_from_the_hashtags(
    comments: str, reason: str, noted: bool, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.if")
    text = answer(ML, {"keywords.if": (tag("flag"), "", comments)})
    parsed = parse(text, "ml", conn)
    (flag,) = response_for(parsed.bundle, "keywords.if")["flags"]
    assert (flag["reason"], flag["comment"]) == (reason, comments)
    assert noted == any(
        "the flag names more than one reason" in n for n in parsed.notes
    )


@pytest.mark.parametrize("code", MARK_CODES)
def test_a_flag_reason_from_a_hashtag_reaches_option_flags(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, code, "keywords.if")
    word = first_word(code)
    text = answer(
        reference_text(code),
        {"keywords.if": (tag("flag"), f"`{word}`", "a #transliteration, not a word")},
    )
    parsed = parse(text, code, conn)
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    flagged = conn.execute(
        "SELECT o.surface_form, f.reason FROM option_flags f"
        " JOIN options o ON o.uid = f.option_uid"
    ).fetchall()
    current = unicodedata.normalize(
        "NFC", current_word(reference_text(code), "keywords.if")
    )
    assert flagged == [(current, "transliteration")]
    # On a flag row the hashtag describes the flagged word, never the suggestion.
    assert conn.execute(
        "SELECT o.surface_form, a.kind FROM option_annotations a"
        " JOIN options o ON o.uid = a.option_uid"
    ).fetchall() == [(current, "transliteration")]


# --- #harmful: a flag reason only, on a flag row only -------------------------------------


def test_harmful_gives_a_reason_the_schema_and_the_bundle_accept() -> None:
    """``#harmful`` is a flag reason, never a descriptor, with a meaning for the template."""
    from legesher_i18n.intake.review_parser import (
        FLAG_HASHTAG_MEANINGS,
        FLAG_HASHTAGS,
    )

    assert FLAG_HASHTAGS["harmful"] == "offensive"
    assert set(FLAG_HASHTAGS).isdisjoint(DESCRIPTORS)
    assert list(FLAG_HASHTAG_MEANINGS) == list(FLAG_HASHTAGS)
    assert all(meaning.strip() for meaning in FLAG_HASHTAG_MEANINGS.values())
    schema = json.loads(
        (ROOT / "libs/i18n/legesher_i18n/intake/bundle_schema.json").read_text(
            encoding="utf-8"
        )
    )
    reasons = json.dumps(schema)
    sql = (ROOT / "libs/i18n/legesher_i18n/db/schema_v2.sql").read_text(
        encoding="utf-8"
    )
    for reason in FLAG_HASHTAGS.values():
        assert f'"{reason}"' in reasons and f"'{reason}'" in sql


@pytest.mark.parametrize("code", MARK_CODES)
def test_harmful_alone_flags_the_word_as_offensive_and_describes_nothing(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, code, "keywords.if")
    template = reference_text(code)
    current = unicodedata.normalize("NFC", current_word(template, "keywords.if"))
    comments = f"#harmful: {current} is a slur in one region"
    parsed = parse(
        answer(template, {"keywords.if": (tag("flag"), "", comments)}), code, conn
    )
    (flag,) = response_for(parsed.bundle, "keywords.if")["flags"]
    assert (flag["reason"], flag["comment"]) == ("offensive", comments)
    assert flag.get("annotations", []) == []
    assert not any("#harmful" in note for note in parsed.notes)
    result = importer(db).import_bundle(parsed.bundle, parse_notes=parsed.notes)
    assert result.status == "accepted", result.report
    assert conn.execute(
        "SELECT o.surface_form, f.reason FROM option_flags f"
        " JOIN options o ON o.uid = f.option_uid"
    ).fetchall() == [(current, "offensive")]
    assert conn.execute("SELECT COUNT(*) FROM option_annotations").fetchone() == (0,)


@pytest.mark.parametrize(
    ("other", "dropped", "kind"),
    [
        ("#formal", "register_mismatch", "register_formal"),
        ("#informal", "register_mismatch", "register_informal"),
        ("#transliteration", "transliteration", "transliteration"),
    ],
)
@pytest.mark.parametrize(
    "harmful_first", [True, False], ids=["harmful-first", "harmful-last"]
)
def test_harmful_wins_over_another_reason_whatever_the_order(
    other: str, dropped: str, kind: str, harmful_first: bool, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.if")
    comments = f"#harmful and {other}" if harmful_first else f"{other} and #harmful"
    parsed = parse(answer(ML, {"keywords.if": (tag("flag"), "", comments)}), "ml", conn)
    (flag,) = response_for(parsed.bundle, "keywords.if")["flags"]
    assert flag["reason"] == "offensive"
    # The other hashtag still describes the flagged word.
    assert flag["annotations"] == [kind]
    (note,) = [n for n in parsed.notes if n.startswith("`keywords.if`: #harmful")]
    assert "offensive" in note and dropped in note
    assert not any("the flag names more than one reason" in n for n in parsed.notes)


def test_harmful_names_every_reason_it_outranks(conn: sqlite3.Connection) -> None:
    add_option(conn, "ml", "keywords.if")
    comments = "#transliteration, #informal, and #harmful"
    parsed = parse(answer(ML, {"keywords.if": (tag("flag"), "", comments)}), "ml", conn)
    (flag,) = response_for(parsed.bundle, "keywords.if")["flags"]
    assert flag["reason"] == "offensive"
    (note,) = [n for n in parsed.notes if n.startswith("`keywords.if`: #harmful")]
    assert "transliteration" in note and "register_mismatch" in note


@pytest.mark.parametrize("code", MARK_CODES)
def test_harmful_with_a_suggested_word_flags_the_current_word_only(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, code, "keywords.if")
    template = reference_text(code)
    word = first_word(code)
    parsed = parse(
        answer(
            template, {"keywords.if": (tag("flag"), f"`{word}`", "#harmful #loanword")}
        ),
        code,
        conn,
    )
    response = response_for(parsed.bundle, "keywords.if")
    (flag,) = response["flags"]
    assert (flag["reason"], flag["annotations"]) == ("offensive", ["cognate_loanword"])
    (endorsed,) = response["endorsements"]
    assert (endorsed["surface_form"], endorsed["annotations"]) == (word, [])
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"
    current = unicodedata.normalize("NFC", current_word(template, "keywords.if"))
    assert conn.execute(
        "SELECT o.surface_form, f.reason FROM option_flags f"
        " JOIN options o ON o.uid = f.option_uid"
    ).fetchall() == [(current, "offensive")]
    assert conn.execute(
        "SELECT o.surface_form, a.kind FROM option_annotations a"
        " JOIN options o ON o.uid = a.option_uid"
    ).fetchall() == [(current, "cognate_loanword")]


HARMFUL_ELSEWHERE = {
    "endorse": ("", "fine #harmful"),
    "endorse + note": ("", "#harmful in one region"),
    "prefer another": (f"`{FIRST_WORDS['Malayalam']}`", "the pack word is #harmful"),
    "unsure": ("", "#harmful? I am not sure"),
}


@pytest.mark.parametrize("response", sorted(HARMFUL_ELSEWHERE))
def test_harmful_on_any_other_row_fails_the_check_and_the_import(
    response: str, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.if")
    suggested, comments = HARMFUL_ELSEWHERE[response]
    text = answer(ML, {"keywords.if": (tag(response), suggested, comments)})
    said = problems(text)
    assert "`keywords.if` (line" in said
    assert "#harmful" in said and f"answer {RESPONSES['flag']}" in said
    report = gate(text)
    assert not report.passed
    assert any(
        finding.key == "keywords.if" or "`keywords.if`" in finding.detail
        for finding in report.findings
    )
    with pytest.raises(ReviewFileRefused) as refused:
        parse(text, "ml", conn)
    assert any("#harmful" in p for p in refused.value.problems)


def test_harmful_in_a_format_1_file_is_only_text(conn: sqlite3.Connection) -> None:
    add_option(conn, "ml", "keywords.if")
    template = template_text("ml")
    text = fill(template, {"keywords.if": ("", "#harmful word")})
    parsed = parse(text, "ml", conn, template=template)
    response = response_for(parsed.bundle, "keywords.if")
    assert response.get("flags", []) == []
    assert response["commentary"] == [{"topic": "general", "body": "#harmful word"}]


def test_flags_stay_out_of_the_published_corpus() -> None:
    from scripts.export_corpus import NEVER_EXPORT

    assert "option_flags" in NEVER_EXPORT


# --- on a flag row, hashtags describe the flagged word only -------------------------------


@pytest.mark.parametrize("suggested", [True, False])
def test_hashtags_on_a_flag_describe_the_flagged_word_only(
    suggested: bool, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.if")
    word = FIRST_WORDS["Malayalam"]
    cell = f"`{word}`" if suggested else ""
    text = answer(
        ML, {"keywords.if": (tag("flag"), cell, "too casual #informal #loanword")}
    )
    parsed = parse(text, "ml", conn)
    response = response_for(parsed.bundle, "keywords.if")
    (flag,) = response["flags"]
    assert flag["reason"] == "register_mismatch"
    assert flag["annotations"] == ["register_informal", "cognate_loanword"]
    if suggested:
        (only,) = response["endorsements"]
        assert (only["surface_form"], only["annotations"]) == (word, [])
    else:
        assert response["endorsements"] == []
    assert not any("`keywords.if`: the hashtags" in n for n in parsed.notes)


@pytest.mark.parametrize("code", MARK_CODES)
def test_a_flags_descriptors_reach_option_annotations_on_the_flagged_word(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, code, "keywords.if")
    template = reference_text(code)
    word = first_word(code)
    text = answer(template, {"keywords.if": (tag("flag"), f"`{word}`", "#region only")})
    assert (
        importer(db).import_bundle(parse(text, code, conn).bundle).status == "accepted"
    )
    current = unicodedata.normalize("NFC", current_word(template, "keywords.if"))
    assert conn.execute(
        "SELECT o.surface_form, a.kind FROM option_annotations a"
        " JOIN options o ON o.uid = a.option_uid"
    ).fetchall() == [(current, "regional")]
    endorsed = conn.execute(
        "SELECT o.surface_form FROM endorsements e JOIN options o ON o.uid = e.option_uid"
        " JOIN concepts c ON c.id = o.concept_id WHERE c.slug = 'keywords-if'"
    ).fetchall()
    assert endorsed == [(word,)]


# --- endorse + note is stored apart from a plain endorsement -----------------------------


@pytest.mark.parametrize("code", MARK_CODES)
def test_endorse_plus_note_is_stored_apart_from_a_plain_endorsement(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    template = reference_text(code)
    limit = f"{first_word(code)} reads better in class"
    rows = {
        "keywords.if": (tag("endorse + note"), "", limit),
        "keywords.or": (tag("endorse"), "", "fine"),
    }
    parsed = parse(answer(template, rows), code, conn)
    assert parsed.bundle["bundle_version"] == "1.2"
    (kept,) = response_for(parsed.bundle, "keywords.if")["endorsements"]
    (plain,) = response_for(parsed.bundle, "keywords.or")["endorsements"]
    assert kept["limited"] is True and "limited" not in plain
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"
    limited = conn.execute(
        "SELECT o.surface_form, e.comment FROM endorsement_limits l"
        " JOIN endorsements e ON e.uid = l.endorsement_uid"
        " JOIN options o ON o.uid = e.option_uid"
    ).fetchall()
    current = unicodedata.normalize("NFC", current_word(template, "keywords.if"))
    assert limited == [(current, limit)]
    (count,) = conn.execute("SELECT COUNT(*) FROM endorsements").fetchone()
    # Every row with a word is endorsed; a row with no word is answered unsure.
    assert count == sum(cells[2] != NO_WORD for cells in row_cells(template).values())


def test_a_format_1_keep_bundle_is_unchanged(conn: sqlite3.Connection) -> None:
    """Format 1 bundles mint their session uid from bytes that must not move."""
    template = format_1_snapshot("si")
    text = fill(template, {"keywords.and": ("", "Keep: formal only")})
    bundle = parse(text, "si", conn, template).bundle
    assert bundle["bundle_version"] == "1.1"
    (kept,) = response_for(bundle, "keywords.and")["endorsements"]
    assert "limited" not in kept and kept["comment"] == "formal only"


@pytest.mark.parametrize("field", ["limited", "flag annotations"])
def test_a_1_1_bundle_cannot_carry_the_1_2_fields(
    field: str, db: Path, conn: sqlite3.Connection
) -> None:
    add_option(conn, "ml", "keywords.or")
    rows = {
        "keywords.if": (tag("endorse + note"), "", "formal only"),
        "keywords.or": (tag("flag"), "", "#informal"),
    }
    bundle = parse(answer(ML, rows), "ml", conn).bundle
    bundle["bundle_version"] = "1.1"
    if field == "limited":
        response_for(bundle, "keywords.or")["flags"][0].pop("annotations")
    else:
        response_for(bundle, "keywords.if")["endorsements"][0].pop("limited")
    result = importer(db).import_bundle(bundle)
    assert result.status == "returned", result.report


def test_the_endorsements_export_keeps_its_columns(
    db: Path, conn: sqlite3.Connection
) -> None:
    from scripts.export_corpus import CONFIG_SQL, NEVER_EXPORT

    rows = {"keywords.if": (tag("endorse + note"), "", "formal only")}
    assert importer(db).import_bundle(
        parse(answer(ML, rows), "ml", conn).bundle
    ).status == ("accepted")
    cursor = conn.execute(CONFIG_SQL["endorsements"])
    assert [column[0] for column in cursor.description] == [
        "uid",
        "option_uid",
        "contributor_id",
        "method",
        "rung_at_endorsement",
        "created_at",
        "retracted_at",
    ]
    assert "endorsement_limits" in NEVER_EXPORT


def test_an_existing_database_gains_the_limits_table(tmp_path: Path) -> None:
    from legesher_i18n.db.schema_v2 import ensure_intake_screening

    path = review_db(tmp_path / "older.db", CODES)
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE endorsement_limits")
    connection.commit()
    ensure_intake_screening(connection)
    ensure_intake_screening(connection)  # idempotent
    names = {
        name
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_master WHERE tbl_name = 'endorsement_limits'"
        )
    }
    connection.close()
    assert "endorsement_limits" in names
    assert any(name.startswith("trg_endorsement_limits") for name in names)
    rows = {"keywords.if": (tag("endorse + note"), "", "formal only")}
    reopened = sqlite3.connect(path)
    try:
        bundle = parse(answer(ML, rows), "ml", reopened).bundle
    finally:
        reopened.close()
    assert importer(path).import_bundle(bundle).status == "accepted"


#: ``endorsement_limits`` as the first CORE-3137 commits made it, before
#: ``limit_text``: a shape only a database those commits touched can hold.
OLD_LIMITS_SHAPE = """
CREATE TABLE endorsement_limits (
    session_uid     TEXT NOT NULL,
    endorsement_uid TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (session_uid, endorsement_uid),
    FOREIGN KEY (session_uid, endorsement_uid)
        REFERENCES session_endorsements(session_uid, endorsement_uid) ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TRIGGER trg_endorsement_limits_frozen
BEFORE UPDATE ON endorsement_limits
BEGIN SELECT RAISE(ABORT, 'endorsement_limits is append-only'); END;
CREATE TRIGGER trg_endorsement_limits_no_delete
BEFORE DELETE ON endorsement_limits
BEGIN SELECT RAISE(ABORT, 'endorsement_limits is append-only'); END;
"""


def old_limits_db(tmp_path: Path, rows: list[tuple[str, str]]) -> Path:
    path = review_db(tmp_path / "branch.db", CODES)
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE endorsement_limits")
    connection.executescript(OLD_LIMITS_SHAPE)
    connection.executemany(
        "INSERT INTO endorsement_limits(session_uid, endorsement_uid) VALUES (?, ?)",
        rows,
    )
    connection.commit()
    connection.close()
    return path


def limit_bundle(path: Path) -> dict:
    reading = sqlite3.connect(path)
    try:
        rows = {"keywords.if": (tag("endorse + note"), "", "formal only")}
        return parse(answer(ML, rows), "ml", reading).bundle
    finally:
        reading.close()


def test_an_empty_limits_table_of_an_older_shape_is_made_again(tmp_path: Path) -> None:
    path = old_limits_db(tmp_path, [])
    result = importer(path).import_bundle(limit_bundle(path))
    assert result.status == "accepted", result.report
    check = sqlite3.connect(path)
    try:
        assert check.execute(
            "SELECT limit_text FROM endorsement_limits"
        ).fetchall() == [("formal only",)]
        triggers = {
            name
            for (name,) in check.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger'"
                " AND tbl_name = 'endorsement_limits'"
            )
        }
    finally:
        check.close()
    assert triggers == {
        "trg_endorsement_limits_frozen",
        "trg_endorsement_limits_no_delete",
    }


def test_a_limits_table_of_an_older_shape_with_rows_is_refused_plainly(
    tmp_path: Path,
) -> None:
    from legesher_i18n.db.schema_v2 import LaterTableShapeError

    path = old_limits_db(tmp_path, [("ses_branch", "end_branch")])
    # The importer raises a ValueError, which every import command reports as a message.
    with pytest.raises(LaterTableShapeError, match="limit_text"):
        importer(path).import_bundle(limit_bundle(path))
    # A command that upgrades the database before reading it says so too, with no traceback.
    result = CliRunner().invoke(cli, ["quarantine-queue", "--db", str(path)])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), result.exception
    assert "endorsement_limits has columns this code does not write" in result.output
    # Its rows are left as they were.
    check = sqlite3.connect(path)
    try:
        assert check.execute("SELECT * FROM endorsement_limits").fetchall()[0][:2] == (
            "ses_branch",
            "end_branch",
        )
    finally:
        check.close()


def limits_db_with(tmp_path: Path, columns: str) -> Path:
    """A review database whose ``endorsement_limits`` has *columns* and no rows."""
    path = review_db(tmp_path / "shaped.db", CODES)
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE endorsement_limits")
    connection.execute(f"CREATE TABLE endorsement_limits ({columns})")
    connection.commit()
    connection.close()
    return path


def limit_columns(path: Path) -> list[str]:
    check = sqlite3.connect(path)
    try:
        return [
            row[1] for row in check.execute("PRAGMA table_info(endorsement_limits)")
        ]
    finally:
        check.close()


def test_a_limits_table_with_a_column_this_code_does_not_know_is_kept_and_refused(
    tmp_path: Path,
) -> None:
    """Empty or not, a shape the code does not recognise is never dropped."""
    from legesher_i18n.db.schema_v2 import LaterTableShapeError

    path = limits_db_with(
        tmp_path,
        "session_uid TEXT NOT NULL, endorsement_uid TEXT NOT NULL,"
        " limit_text TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')),"
        " reviewer_note TEXT, PRIMARY KEY (session_uid, endorsement_uid)",
    )
    with pytest.raises(LaterTableShapeError, match="reviewer_note"):
        importer(path).import_bundle(limit_bundle(path))
    assert "reviewer_note" in limit_columns(path)


def test_a_refusal_drops_no_other_table(tmp_path: Path) -> None:
    """Every later table is checked before any is dropped: an empty
    ``endorsement_limits`` of the older shape stays when ``session_declarations``
    has a shape this code does not know."""
    from legesher_i18n.db.schema_v2 import LaterTableShapeError

    path = old_limits_db(tmp_path, [])
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE session_declarations")
    connection.execute(
        "CREATE TABLE session_declarations (session_uid TEXT, reviewer_note TEXT)"
    )
    connection.commit()
    connection.close()
    with pytest.raises(LaterTableShapeError, match="session_declarations"):
        importer(path).import_bundle(limit_bundle(path))
    assert limit_columns(path) == ["session_uid", "endorsement_uid", "created_at"]


def test_the_current_limits_columns_in_another_order_are_kept(tmp_path: Path) -> None:
    order = ["limit_text", "created_at", "endorsement_uid", "session_uid"]
    path = limits_db_with(
        tmp_path,
        "limit_text TEXT NOT NULL CHECK (length(trim(limit_text)) > 0),"
        " created_at TEXT NOT NULL DEFAULT (datetime('now')),"
        " endorsement_uid TEXT NOT NULL, session_uid TEXT NOT NULL,"
        " PRIMARY KEY (session_uid, endorsement_uid)",
    )
    result = importer(path).import_bundle(limit_bundle(path))
    assert result.status == "accepted", result.report
    assert limit_columns(path) == order
    check = sqlite3.connect(path)
    try:
        assert check.execute(
            "SELECT limit_text FROM endorsement_limits"
        ).fetchall() == [("formal only",)]
    finally:
        check.close()


def test_the_import_reply_promises_no_time(db: Path, conn: sqlite3.Connection) -> None:
    word = FIRST_WORDS["Malayalam"]
    text = answer(ML, {"keywords.if": (tag("prefer another"), f"`{word}`", "shorter")})
    reply = importer(db).import_bundle(parse(text, "ml", conn).bundle).reply_text()
    assert "A maintainer screens your options" in " ".join(reply.split())
    assert not re.search(
        r"\b(day|days|daily|week|weeks|weekly|hour|hours|month|months|monthly)\b",
        reply,
        re.IGNORECASE,
    ), reply


# --- the format 2 file name: <tag>-v<pack-version>-<username>.md ---------------------

#: A username with hyphens and digits, as GitHub allows.
HYPHENATED_USER = "rev-2-ana9"


def _meta(code: str):
    return parse_metadata_line(reference_text(code))


@pytest.mark.parametrize("code", CODES)
def test_a_format_2_review_is_named_with_its_pinned_version_first(code: str) -> None:
    meta = _meta(code)
    tag = bcp47(code)
    name = f"{tag}-v{meta.pack_version}-{HYPHENATED_USER}.md"
    assert review_file_name(tag, HYPHENATED_USER, meta.pack_version, format=2) == name
    assert (
        check_submitter(
            meta, None, path=f"reviews/{tag}/{name}", author=HYPHENATED_USER
        )
        == []
    )


def _named(code: str, name: str) -> list[str]:
    tag = bcp47(code)
    return check_submitter(
        _meta(code), None, path=f"reviews/{tag}/{name}", author=HYPHENATED_USER
    )


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize(
    "shape",
    ["version missing", "version after the username", "no v before the version"],
)
def test_a_format_2_review_in_another_shape_is_refused_with_the_full_path(
    code: str, shape: str
) -> None:
    tag, version = bcp47(code), _meta(code).pack_version
    name = {
        "version missing": f"{tag}-{HYPHENATED_USER}.md",
        "version after the username": f"{tag}-{HYPHENATED_USER}-{version}.md",
        "no v before the version": f"{tag}-{version}-{HYPHENATED_USER}.md",
    }[shape]
    (problem,) = _named(code, name)
    assert f"reviews/{tag}/{tag}-v{version}-{HYPHENATED_USER}.md" in problem


@pytest.mark.parametrize("code", CODES)
def test_a_format_2_review_named_for_another_version_is_refused(code: str) -> None:
    tag, version = bcp47(code), _meta(code).pack_version
    (problem,) = _named(code, f"{tag}-v9.9.9-{HYPHENATED_USER}.md")
    assert "9.9.9" in problem and version in problem
    assert f"reviews/{tag}/{tag}-v{version}-{HYPHENATED_USER}.md" in problem


@pytest.mark.parametrize("code", CODES)
def test_a_format_2_review_named_for_someone_else_is_refused(code: str) -> None:
    tag, version = bcp47(code), _meta(code).pack_version
    (problem,) = _named(code, f"{tag}-v{version}-someone-else.md")
    assert "`someone-else`" in problem and HYPHENATED_USER in problem


@pytest.mark.parametrize("code", CODES)
@pytest.mark.parametrize("bumped", [False, True])
def test_a_format_1_review_keeps_both_of_its_names(code: str, bumped: bool) -> None:
    meta = parse_metadata_line(template_text(code))
    assert meta.format == 1
    tag = bcp47(code)
    name = (
        f"{tag}-{HYPHENATED_USER}-{meta.pack_version}.md"
        if bumped
        else f"{tag}-{HYPHENATED_USER}.md"
    )
    assert (
        review_file_name(
            tag, HYPHENATED_USER, meta.pack_version if bumped else None, format=1
        )
        == name
    )
    assert (
        check_submitter(
            meta, None, path=f"reviews/{tag}/{name}", author=HYPHENATED_USER
        )
        == []
    )


# --- the checklist at the top is never consent ----------------------------------------


def checklist_ticked(text: str) -> str:
    head, marker, tail = text.partition("\n## ")
    assert head.count("- [ ] ") >= 6, "the template lost its top checklist"
    return head.replace("- [ ] ", "- [x] ") + marker + tail


def test_ticking_the_whole_checklist_and_no_required_box_fails_consent(
    conn: sqlite3.Connection,
) -> None:
    text = checklist_ticked(answer(ML))
    unticked = description(required=())
    report = gate_review_file(
        text,
        template_text=ML,
        path=review_path_for(ML, "ml"),
        author=PR_AUTHOR,
        known_versions=known_pack_versions(PACKS_DIR / "ml", use_git=False),
        python_versions=known_python_versions(PACKS_DIR / "ml"),
        registry_entry=REGISTRY["ml"],
        description=unticked,
        description_editor=PR_AUTHOR,
    )
    found = "\n".join(f.detail for f in report.findings if f.severity == "fail")
    for name in (
        "own work",
        "Developer Certificate of Origin",
        "Apache-2.0",
        "Code of Conduct",
        "CONTRIBUTOR_PRIVACY.md",
    ):
        assert "Required: the box '" in found and name in found
    assert report.passed is False
    with pytest.raises(ReviewFileRefused):
        parse_review_file(
            text,
            template_text=ML,
            path=review_path_for(ML, "ml"),
            pull_request=pr(body=unticked),
            conn=conn,
        )


def test_the_required_boxes_alone_pass_with_the_checklist_unticked(
    conn: sqlite3.Connection,
) -> None:
    text = answer(ML)
    assert "- [x]" not in text.partition("\n## ")[0]
    assert gate(text).passed
    parsed = parse(text, "ml", conn)
    assert parsed.bundle["attestations"]["dco"] is True
    assert parsed.declarations is not None and all(parsed.declarations.ticked.values())


# --- the gate report --------------------------------------------------------------------


def test_the_gate_counts_each_answer_kind_in_format_2() -> None:
    word = "ആണെങ്കിൽമാത്രം"  # "only if": no word of the pack, so nothing collides
    assert word not in {cells[2].strip("`") for cells in row_cells(ML).values()}
    text = answer(
        ML,
        {
            "keywords.if": (tag("prefer another"), f"`{word}`", "shorter"),
            "keywords.or": (tag("flag"), "", "rude"),
            "keywords.and": (tag("unsure"), "", "not sure"),
        },
    )
    report = gate(text)
    assert report.passed, report.to_markdown()
    cells = row_cells(ML)
    total = len(cells)
    no_word = sum(row[2] == NO_WORD for row in cells.values())  # answered unsure
    assert report.counts == {
        "row": total,
        "endorsement": total - 3 - no_word,
        "suggestion": 1,
        "preference": 1,
        "flag": 1,
        "unsure": 1 + no_word,
        "unanswered": 0,
    }
    unsure = f"{1 + no_word} unsure answer" + ("s" if no_word else "")
    assert (
        f"Read: {total - 3 - no_word} endorsements, 1 preference for another word, "
        f"1 flag, {unsure}, 1 suggestion, 0 unanswered rows over {total} rows."
    ) in report.to_markdown()


def test_a_suggestion_on_any_response_gets_the_mechanical_checks() -> None:
    taken = current_word(ML, "keywords.or")
    report = gate(answer(ML, {"keywords.if": (tag("endorse"), f"`{taken}`", "")}))
    assert not report.passed
    assert any(
        f.key == "keywords.if" and f.check == "collision" for f in report.findings
    )


# --- format 1 is read as it always was ---------------------------------------------------


@pytest.mark.parametrize("code", FORMAT_1_CODES)
def test_a_review_of_a_real_format_1_template_imports_as_before(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    template = format_1_snapshot(code)
    keys = list(row_cells(template))
    word = MARKED_WORDS["Malayalam"] if code == "ml" else "අනන්\u200dයවේ"
    text = fill(
        template,
        {
            keys[0]: ("", "✓"),
            keys[1]: ("", "Keep: formal only"),
            keys[2]: (f"`{word}`", "shorter"),
            keys[3]: ("", "a comment, no vote"),
        },
    )
    parsed = parse(text, code, conn, template)
    assert parsed.bundle["kit_version"].startswith("reference-md/legesher-i18n-python-")
    by_key = {key: response_for(parsed.bundle, key) for key in keys[:4]}
    assert by_key[keys[0]]["endorsements"][0]["surface_form"] == current_word(
        template, keys[0]
    )
    assert by_key[keys[1]]["endorsements"][0]["comment"] == "formal only"
    assert by_key[keys[2]]["endorsements"] == [
        {"surface_form": word, "annotations": [], "comment": "shorter"}
    ]
    assert by_key[keys[3]]["commentary"] == [
        {"topic": "general", "body": "a comment, no vote"}
    ]
    assert len(parsed.bundle["responses"]) == 4  # untouched rows mint nothing
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"
    report = gate_review_file(
        text,
        template_text=template,
        path=review_path_for(template, code),
        author=PR_AUTHOR,
        known_versions={template.split("pack_version=", 1)[1].split()[0]},
        python_versions={template.split("python=", 1)[1].split()[0]},
        registry_entry=REGISTRY[code],
    )
    assert report.counts == {
        "row": len(keys),
        "endorsement": 2,
        "suggestion": 1,
        "comment": 1,
    }
    assert "Read: 2 endorsements, 1 suggestion, 1 comment over" in report.to_markdown()


@pytest.mark.parametrize("code", FORMAT_1_CODES)
def test_a_format_1_file_with_a_deleted_row_is_still_no_opinion(
    code: str, conn: sqlite3.Connection
) -> None:
    template = format_1_snapshot(code)
    text = fill(template)
    deleted = next(
        line for line in text.split("\n") if line.startswith("| `keywords.or` |")
    )
    parsed = parse(text.replace(deleted + "\n", "", 1), code, conn, template)
    assert "1 template row(s) deleted from the file: read as no opinion" in parsed.notes


def test_a_format_1_tick_on_a_no_word_row_is_still_refused(
    conn: sqlite3.Connection,
) -> None:
    template = format_1_snapshot("si")
    key = "keywords.while"
    cells = row_cells(template)[key]
    template = template.replace(
        f"| `{key}` | {cells[1]} | {cells[2]} |",
        f"| `{key}` | {cells[1]} | {NO_WORD} |",
        1,
    )
    assert "nothing to endorse" in problems(fill(template, {key: ("", "✓")}), template)
    text = fill(template, {key: ("`අතරතුර`", "the usual word")})
    assert row(text, key, template).verdict == "suggest"


def test_a_format_2_line_on_a_format_1_review_names_the_format() -> None:
    template = format_1_snapshot("si")
    text = fill(template).replace(" format=1 ", " format=2 ", 1)
    assert "format=2 where the template has format=1" in problems(text, template)


def test_a_file_in_the_other_formats_shape_is_one_problem_not_one_per_row() -> None:
    old = format_1_snapshot("ml")
    # A format 2 review whose first line was changed to the format 1 pin.
    text = answer(ML).replace(" format=2 ", " format=1 ", 1)
    found = problems(text, old)
    assert "the shape of review file format 2" in found
    assert "columns where the template has" not in found
    # A format 1 review given a Response column after the docs moved on.
    text = answer(ML).replace(ML.split("\n", 1)[0], old.split("\n", 1)[0], 1)
    assert "the shape of review file format 2" in problems(text, old)


def test_a_format_1_comment_that_opens_with_a_format_2_tag_gets_a_note() -> None:
    template = format_1_snapshot("si")
    text = fill(template, {"keywords.if": ("", "\U0001f534 flag: rude in speech")})
    review = read_review_file(text, template)
    found = {r.key: r for r in review.rows}["keywords.if"]
    assert found.verdict == "comment"
    assert any(
        "`keywords.if`: Comments start with a format 2 tag" in n for n in review.notes
    )


def test_a_format_1_gate_report_reads_exactly_as_before() -> None:
    """The whole report for one format 1 file, pinned (checked against the parent commit)."""
    template = format_1_snapshot("si")
    meta = template.split("\n", 1)[0]
    text = fill(
        template,
        {
            "keywords.and": ("", "\u2713"),
            "keywords.if": ("`\u0dc4\u0ddc\u0dad\u0dca`", "names"),
        },
    )
    report = gate_review_file(
        text,
        template_text=template,
        path=review_path_for(template, "si"),
        author=PR_AUTHOR,
        known_versions={meta.split("pack_version=", 1)[1].split()[0]},
        python_versions={meta.split("python=", 1)[1].split()[0]},
        registry_entry=REGISTRY["si"],
    )
    rows = len(row_cells(template))
    assert report.to_markdown() == (
        "### Review file check: `reviews/si/si-native-reviewer.md`\n"
        "\n"
        "Pin: `reference-md/legesher-i18n-python-si@0.0.3+py3.14#f871cc1dd42b`\n"
        "\n"
        f"Read: 1 endorsement, 1 suggestion, 0 comments over {rows} rows.\n"
        "\n"
        "**Passes.** No failing rows.\n"
    )


# --- the command, across the format bump -------------------------------------------------


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def test_check_review_files_reads_each_file_against_the_format_it_was_copied_from(
    tmp_path: Path,
) -> None:
    """A format 1 review in flight still checks after ``reference/`` moves to format 2."""
    root = tmp_path / "in-your-language"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    old, new = format_1_snapshot("ml"), ML
    (root / "reference" / "ml.md").write_text(old, encoding="utf-8")
    git(root, "add", "reference/ml.md")
    git(root, "commit", "-q", "-m", "format 1")
    (root / "reference" / "ml.md").write_text(new, encoding="utf-8")
    git(root, "commit", "-q", "-am", "format 2")
    reviews = root / "reviews" / "ml"
    reviews.mkdir(parents=True)
    in_flight = reviews / f"ml-{PR_AUTHOR}.md"
    in_flight.write_text(fill(old, {"keywords.and": ("", "✓")}), encoding="utf-8")
    version = new.split("pack_version=", 1)[1].split()[0]
    current = reviews / f"ml-v{version}-{PR_AUTHOR}.md"

    body = tmp_path / "description.md"
    body.write_text(description(), encoding="utf-8")

    def check(*paths: Path, described: bool = True) -> tuple[int, dict[str, dict]]:
        out = tmp_path / "gate.json"
        given = ["--description-file", str(body), "--description-editor", PR_AUTHOR]
        result = CliRunner().invoke(
            cli,
            [
                "check-review-files",
                *map(str, paths),
                "--author",
                PR_AUTHOR,
                "--base-ref",
                "main",
                "--json-report",
                str(out),
                *(given if described else []),
            ],
        )
        reports = json.loads(out.read_text(encoding="utf-8"))
        return result.exit_code, {Path(r["path"]).name: r for r in reports}

    # A format 1 file carries its declarations: no description is needed.
    assert check(in_flight, described=False)[0] == 0

    current.write_text(answer(new), encoding="utf-8")
    code, reports = check(in_flight, current)
    assert code == 0, reports
    assert reports[in_flight.name]["counts"]["endorsement"] == 1
    assert reports[current.name]["counts"]["unanswered"] == 0

    current.write_text(
        answer(new, {"keywords.while": (UNANSWERED, "", "")}), encoding="utf-8"
    )
    code, reports = check(in_flight, current)
    assert code == 1
    assert reports[in_flight.name]["passed"] is True
    details = "\n".join(f["detail"] for f in reports[current.name]["findings"])
    assert "`keywords.while` (line" in details and "no answer yet" in details


# --- a limit given when a reviewer updates their own file (CORE-3137 review: F3) -----------

SECOND_PR = "https://github.com/legesher/in-your-language/pull/401"


def parse_from(text: str, conn: sqlite3.Connection, url: str):
    """A review of the Malayalam template carried by the pull request at *url*."""
    return parse_review_file(
        text,
        template_text=ML,
        path=review_path_for(ML, "ml"),
        pull_request=pr(url=url),
        conn=conn,
    )


def limits(conn: sqlite3.Connection) -> list[tuple]:
    return conn.execute(
        "SELECT l.session_uid, l.limit_text, e.comment FROM endorsement_limits l"
        " JOIN endorsements e ON e.uid = l.endorsement_uid ORDER BY l.session_uid"
    ).fetchall()


def test_a_limit_given_on_an_update_is_kept_on_its_limit_row(
    db: Path, conn: sqlite3.Connection
) -> None:
    """A reviewer's second file for the same pack version: 🟢 first, then 🟡 with a limit."""
    limit = "\u0d15\u0d4d\u0d32\u0d3e\u0d38\u0d4d\u0d38\u0d3f\u0d7d \u0d2e\u0d3e\u0d24\u0d4d\u0d30\u0d02"
    first = parse_from(
        answer(ML, {"keywords.if": (tag("endorse"), "", "")}), conn, PR_URL
    )
    assert importer(db).import_bundle(first.bundle).status == "accepted"
    second = parse_from(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", limit)}), conn, SECOND_PR
    )
    result = importer(db).import_bundle(second.bundle)
    assert result.status == "accepted", result.report
    # The live endorsement is reused and keeps its first comment; the limit is
    # on the limit row of the session that gave it.
    ((session, text, comment),) = limits(conn)
    assert (session, text, comment) == (result.session_uid, limit, None)
    report = json.dumps(result.report, ensure_ascii=False)
    assert "keeps its earlier comment" in report and "keywords-if" in report


def test_a_changed_limit_is_kept_per_session(
    db: Path, conn: sqlite3.Connection
) -> None:
    old, new = (
        "\u0d14\u0d2a\u0d1a\u0d3e\u0d30\u0d3f\u0d15\u0d02 \u0d2e\u0d3e\u0d24\u0d4d\u0d30\u0d02",
        "\u0d15\u0d4d\u0d32\u0d3e\u0d38\u0d4d\u0d38\u0d3f\u0d7d \u0d2e\u0d3e\u0d24\u0d4d\u0d30\u0d02",
    )
    first = parse_from(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", old)}), conn, PR_URL
    )
    one = importer(db).import_bundle(first.bundle)
    second = parse_from(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", new)}), conn, SECOND_PR
    )
    two = importer(db).import_bundle(second.bundle)
    assert (one.status, two.status) == ("accepted", "accepted")
    assert sorted(limits(conn)) == sorted(
        [(one.session_uid, old, old), (two.session_uid, new, old)]
    )


def test_an_update_with_the_same_comment_gives_no_note(
    db: Path, conn: sqlite3.Connection
) -> None:
    rows = {"keywords.if": (tag("endorse"), "", "fine")}
    assert (
        importer(db)
        .import_bundle(parse_from(answer(ML, rows), conn, PR_URL).bundle)
        .status
        == "accepted"
    )
    again = importer(db).import_bundle(
        parse_from(answer(ML, rows), conn, SECOND_PR).bundle
    )
    assert again.status == "accepted"
    assert "keeps its earlier comment" not in json.dumps(again.report)


def test_a_limited_endorsement_without_its_limit_is_returned(
    db: Path, conn: sqlite3.Connection
) -> None:
    bundle = parse(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", "formal only")}),
        "ml",
        conn,
    ).bundle
    (kept,) = response_for(bundle, "keywords.if")["endorsements"]
    kept["comment"] = None
    assert importer(db).import_bundle(bundle).status == "returned"


@pytest.mark.parametrize("limit", [None, "   "], ids=["missing", "blank"])
def test_a_limit_without_its_text_fails_at_the_write_and_nothing_is_imported(
    limit: str | None,
    db: Path,
    conn: sqlite3.Connection,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The table's NOT NULL and CHECK hold at the importer's own write.

    The schema stage refuses this bundle first (the test above); with that
    stage skipped, as a lane that forgot it would, the write still refuses it
    instead of dropping the limit and accepting the review.
    """
    bundle = parse(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", "formal only")}),
        "ml",
        conn,
    ).bundle
    (kept,) = response_for(bundle, "keywords.if")["endorsements"]
    kept["comment"] = limit
    monkeypatch.setattr(
        BundleImporter, "_stage_schema", lambda self, connection, obj: ([], True)
    )
    with pytest.raises(sqlite3.IntegrityError, match="limit_text"):
        importer(db).import_bundle(bundle)
    counts = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # nosec B608
        for table in ("endorsement_limits", "endorsements", "session_endorsements")
    }
    assert counts == dict.fromkeys(counts, 0)
    assert conn.execute(
        "SELECT COUNT(*) FROM review_sessions WHERE status = 'accepted'"
    ).fetchone() == (0,)


def test_an_elicitation_the_schema_refuses_fails_the_import(
    db: Path, conn: sqlite3.Connection
) -> None:
    """``session_options`` is the one record of how a word was elicited: never dropped."""
    bundle = parse(
        answer(ML, {"keywords.if": (tag("endorse"), "", "")}), "ml", conn
    ).bundle
    lane = {**REVIEW_LANE, "elicited_default": "sideways"}
    with pytest.raises(sqlite3.IntegrityError, match="elicited"):
        BundleImporter(db, salt=SALT, **lane).import_bundle(bundle)
    assert conn.execute("SELECT COUNT(*) FROM session_options").fetchone() == (0,)


def test_an_update_that_gives_no_comment_keeps_no_comment(
    db: Path, conn: sqlite3.Connection
) -> None:
    """🟡 then 🟢 with Comments empty: the second review had no comment to keep."""
    first = parse_from(
        answer(ML, {"keywords.if": (tag("endorse + note"), "", "formal only")}),
        conn,
        PR_URL,
    )
    assert importer(db).import_bundle(first.bundle).status == "accepted"
    second = importer(db).import_bundle(
        parse_from(
            answer(ML, {"keywords.if": (tag("endorse"), "", "")}), conn, SECOND_PR
        ).bundle
    )
    assert second.status == "accepted"
    assert "keeps its earlier comment" not in json.dumps(second.report)


def test_a_suggested_word_endorsed_again_without_a_comment_gives_no_note(
    db: Path, conn: sqlite3.Connection
) -> None:
    """🔵 with a reason, then 🟢 with the same word in Suggested, which carries no comment."""
    word = MARKED_WORDS["Malayalam"]
    first = parse_from(
        answer(
            ML, {"keywords.if": (tag("prefer another"), f"`{word}`", "the usual word")}
        ),
        conn,
        PR_URL,
    )
    assert importer(db).import_bundle(first.bundle).status == "accepted"
    second = importer(db).import_bundle(
        parse_from(
            answer(ML, {"keywords.if": (tag("endorse"), f"`{word}`", "")}),
            conn,
            SECOND_PR,
        ).bundle
    )
    assert second.status == "accepted", second.report
    assert "keeps its earlier comment" not in json.dumps(second.report)


def test_the_limit_text_is_never_exported() -> None:
    from scripts.export_corpus import FORBIDDEN_COLUMNS, NEVER_EXPORT

    assert "endorsement_limits" in NEVER_EXPORT and "limit_text" in FORBIDDEN_COLUMNS


# --- emoji spellings the check accepts, and how it lists them (CORE-3137 review: F7) ---------

#: GitHub's shortcodes for the six emoji (``gh api emojis``, 15 Dec 2026).
SHORTCODES = {
    "endorse": ":green_circle:",
    "endorse + note": ":yellow_circle:",
    "prefer another": ":large_blue_circle:",
    "flag": ":red_circle:",
    "unsure": ":purple_circle:",
}
UNANSWERED_SHORTCODE = ":white_large_square:"


def response_cell(cell: str, reason: str = "a reason") -> tuple[object, list[str]]:
    """The row read from *cell* (``None`` when the cell is refused) and every problem."""
    text = answer(ML, {"keywords.if": (cell, "`x`", reason)})
    review, problems = read_review(text, ML)
    return {r.key: r for r in review.rows}.get("keywords.if"), problems


@pytest.mark.parametrize("name", list(RESPONSES))
def test_an_emoji_with_its_name_in_brackets_reads(name: str) -> None:
    row, problems = response_cell(f"{RESPONSES[name]} ({name})")
    assert row.response == name
    assert not any("`keywords.if` (line" in p and "Response" in p for p in problems)


@pytest.mark.parametrize("name", list(RESPONSES))
@pytest.mark.parametrize(
    "spelling", ["{sign} ( {name} )", "{sign}(  {name})", "{sign} ({name}\u3000)"]
)
def test_spaces_inside_the_brackets_are_not_part_of_the_name(
    name: str, spelling: str
) -> None:
    row, problems = response_cell(spelling.format(sign=RESPONSES[name], name=name))
    assert row.response == name
    assert not any("`keywords.if` (line" in p and "Response" in p for p in problems)


@pytest.mark.parametrize("name", list(RESPONSES))
def test_a_name_in_brackets_without_its_emoji_is_not_a_response_tag(name: str) -> None:
    """Brackets are read around a name only after its emoji."""
    row, problems = response_cell(f"({name})")
    assert row is None
    assert any(
        "`keywords.if` (line" in p and "not a Response tag" in p for p in problems
    )
    assert not any("write the emoji, not the name" in p for p in problems)


@pytest.mark.parametrize("name", list(RESPONSES))
@pytest.mark.parametrize("spelling", ["{code}", "{code} {name}", "{code} ({name})"])
def test_a_github_shortcode_reads_as_its_emoji(name: str, spelling: str) -> None:
    row, problems = response_cell(spelling.format(code=SHORTCODES[name], name=name))
    assert row.response == name
    assert not any("`keywords.if` (line" in p and "Response" in p for p in problems)


def test_the_unanswered_shortcode_is_not_answered() -> None:
    row, problems = response_cell(UNANSWERED_SHORTCODE)
    assert row.response is None
    assert any(
        "have no answer yet" in p and "`keywords.if` (line" in p for p in problems
    )


def test_an_unknown_shortcode_is_refused() -> None:
    row, problems = response_cell(":smile:")
    assert row is None
    assert any(
        "`keywords.if` (line" in p and "not a Response tag" in p for p in problems
    )


def test_a_refusal_lists_each_emoji_alone() -> None:
    _, problems = response_cell("yes")
    (said,) = [p for p in problems if "`keywords.if` (line" in p]
    assert ", ".join(RESPONSES.values()) in said
    assert not any(f"({name})" in said for name in RESPONSES)
    unanswered = answer(ML, {"keywords.if": (UNANSWERED, "", "")})
    (said,) = [p for p in read_review(unanswered, ML)[1] if "have no answer yet" in p]
    assert ", ".join(RESPONSES.values()) in said
    assert not any(f"({name})" in said for name in RESPONSES)


# --- a hostile file: what a line may cost (CORE-3137) ------------------------------------
#
# A review file is read in a pull-request check before anyone has looked at it.


def long_lines() -> dict[str, str]:
    """An answered review with one line over the bound, by where the line is."""
    good = answer(ML)
    first, rest = good.split("\n", 1)
    extra = "x" * (MAX_LINE + 1)
    heading = "\n## Notes for Future Updates\n"
    assert heading in good
    return {
        "the-first-line": first.replace(" -->", " " * MAX_LINE + " -->") + "\n" + rest,
        "a-heading": good.replace(heading, f"{heading[:-1]} {extra}\n", 1),
        "a-comments-cell": answer(
            ML, {"keywords.if": (tag("endorse + note"), "", extra)}
        ),
        "a-suggested-cell": answer(
            ML, {"keywords.if": (tag("prefer another"), f"`{extra}`", "a reason")}
        ),
        "a-note": answer(ML, notes=extra),
        "the-last-line": good.rstrip("\n") + "\n" + extra,
    }


LONG_LINES = long_lines()


def long_line_numbers(text: str) -> list[int]:
    return [
        n for n, line in enumerate(text.split("\n"), start=1) if len(line) > MAX_LINE
    ]


@pytest.mark.parametrize("text", LONG_LINES.values(), ids=LONG_LINES)
def test_a_line_longer_than_the_bound_is_refused_and_nothing_is_read(text: str) -> None:
    (number,) = long_line_numbers(text)
    review, found = read_review(text, ML)
    assert review is None
    assert found == [
        f"line {number} is longer than {MAX_LINE} characters, so the file was not "
        "read. Shorten what is written there; a long note can be broken into "
        "shorter lines"
    ]
    report = gate(text)
    assert not report.passed and report.pin is None and report.counts == {}
    assert [(f.key, f.check, f.severity, f.detail) for f in report.findings] == [
        (None, "structure", "fail", found[0])
    ]
    with pytest.raises(ReviewFileRefused):
        read_review_file(text, ML)


def test_a_line_at_the_bound_is_read() -> None:
    text = answer(ML, {"keywords.if": (tag("endorse + note"), "", "x")})
    (line,) = [
        each for each in text.split("\n") if each.startswith("| `keywords.if` |")
    ]
    longest = line[:-2] + "x" * (MAX_LINE - len(line)) + " |"
    assert len(longest) == MAX_LINE
    read = row(text.replace(line, longest), "keywords.if")
    assert read.comment == "x" * (MAX_LINE - len(line) + 1)


@pytest.mark.parametrize(
    "count, said",
    [
        (2, "lines {0} and {1} are longer"),
        (5, "lines {0}, {1}, {2} and 2 more are longer"),
    ],
)
def test_several_long_lines_are_one_problem_naming_the_first_three(
    count: int, said: str
) -> None:
    text = answer(ML, notes="\n".join(["x" * (MAX_LINE + 1)] * count))
    (problem,) = read_review(text, ML)[1]
    assert problem.startswith(
        said.format(*long_line_numbers(text)) + f" than {MAX_LINE} characters"
    )


#: One Comments cell each, under :data:`MAX_LINE`, so nothing but how the cell is
#: read bounds the time.
HOSTILE_CELLS = {
    "comment-openers": "<!--" * 1175,
    "spaced-comment-openers": "<!-- " * 940 + "x",
    "letters": "a" * 4700,
    "a-long-name-before-an-at": "a" * 4690 + "@b",
    "dots": "a." * 2350,
    "scheme-characters": "a1+" * 1560,
    "a-link-title": '](a "' + "a" * 4690,
    "spaces-after-a-link-opener": "](" + " " * 4690 + "x",
    "tabs-after-a-link-opener": "](" + "\t" * 4690 + "x",
    "spaces-after-a-link-address": "](a" + " " * 4690 + "x",
    "link-openers-with-a-space": "]( " * 1560,
    "hashtags-that-run-on-in-a-link": "http://é" + "＃ｆｏｒｍａｌ１" * 580,
}


@pytest.mark.parametrize("cell", HOSTILE_CELLS.values(), ids=HOSTILE_CELLS)
@pytest.mark.timing
def test_a_file_of_hostile_cells_is_read_in_one_pass(cell: str) -> None:
    """Every row at the longest length: the time grows with the file's size and no faster."""
    assert len(cell) < MAX_LINE - 200
    text = answer(ML, rest=(tag("endorse + note"), "", cell))
    assert not long_line_numbers(text)
    start = time.perf_counter()
    report = gate(text)
    elapsed = (time.perf_counter() - start) * 1000
    assert report.counts["row"] == len(row_cells(ML))
    assert not [f for f in report.findings if f.severity == "fail"]
    assert_within(elapsed, 1500, "a review with a hostile cell on every row")


@pytest.mark.timing
def test_headings_of_spaces_are_read_in_one_pass() -> None:
    """A heading's title ends at its last character that shows, found in one pass."""
    text = answer(ML, notes="\n".join(["## a" + " " * 4900 + "b"] * 200))
    start = time.perf_counter()
    review, found = read_review(text, ML)
    elapsed = (time.perf_counter() - start) * 1000
    assert review is not None and found == []
    assert_within(elapsed, 500, "200 headings of 4,900 spaces")


@pytest.mark.parametrize("tail", ["", " ", "   \t ", "\u00a0", "\u3000 "])
def test_a_section_heading_reads_whatever_space_trails_it(tail: str) -> None:
    heading = "## Notes for Future Updates\n"
    text = answer(ML, notes="a note").replace(heading, f"{heading[:-1]}{tail}\n", 1)
    review, found = read_review(text, ML)
    assert found == [] and review.locale_notes == "a note"


@pytest.mark.parametrize("line", ["## ", "##  ", "## \t ", "## \u00a0", "##"])
def test_two_hashes_with_no_title_are_no_heading(line: str) -> None:
    assert _headings([line, "## a title ", "##b"]) == ["a title"]
    heading = "## Notes for Future Updates\n"
    text = answer(ML, notes="a note").replace(heading, f"{line}\n\n{heading}", 1)
    review, found = read_review(text, ML)
    assert found == [] and review.locale_notes == "a note"
    assert not [note for note in review.notes if "heading" in note]


def test_a_heading_with_a_word_after_its_title_is_another_heading() -> None:
    heading = "## Notes for Future Updates\n"
    text = answer(ML).replace(heading, f"{heading[:-1]}  x\n", 1)
    assert "the section '## Notes for Future Updates' is missing" in problems(text)


#: The pattern the reader took HTML comments out with before.
#: :func:`_without_comments` goes over the cell once and must leave the same.
ONE_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
COMMENT_TEXTS = [
    "a<!-- x -->b",
    "<!---->",
    "<!-->",
    "<!--->",
    "a<!--b<!--c-->d-->e",
    "<!-- a -->b<!--c",
    "<!--a--><!--b-->",
    "a-->b<!--c-->",
    "<!-- #formal -->#loanword",
    "<!--\n-->",
    "<!<!---->-->",
    "അ<!-- ക -->ച്ച",
    "<!--",
    "-->",
    "no comment",
    "",
]


@pytest.mark.parametrize("text", COMMENT_TEXTS)
def test_html_comments_are_taken_out_as_the_one_pattern_took_them(text: str) -> None:
    assert _without_comments(text) == ONE_COMMENT_PATTERN.sub("", text)


def test_generated_text_loses_the_comments_the_one_pattern_took() -> None:
    parts = ["<!--", "-->", "a", "-", ">", "<", "!", " ", "#formal", "<!-", "--", "\n"]
    parts += ["ക", "-->-->", "<!--<!--"]
    rng = random.Random(3137)
    changed = 0
    for _ in range(6000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 14)))
        expected = ONE_COMMENT_PATTERN.sub("", text)
        assert _without_comments(text) == expected, text
        changed += expected != text
    assert changed > 1500


#: The link pattern the reader used before. The pattern in use tries a URL only
#: where a run of scheme characters starts, and must find the same links at the
#: same places.
ONE_LINK_PATTERN = re.compile(
    r"[A-Za-z][A-Za-z0-9+.-]*://\S+|www\.\S+"
    r"|\]\(\s*(?:[^()\s]|\([^()\s]*\))*"
    r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)"""
)
LINK_TEXTS = [
    "see https://example.org/a#formal",
    "2http://example.org/a",
    "1.2a+b://x",
    "a1b://x",
    "-http://a",
    "ahttp://b",
    "x1.www.example.org/#formal",
    "xwww.example.org",
    "http://",
    "a://",
    "://a",
    "a:/b",
    "www.",
    "wwww.a",
    "[x](a#formal)",
    "[x](a (b) c)",
    '[x](a "t#formal")',
    "ക http://ക#formal",
    "http://a http://b",
    "a+b.c-d://e f://g",
    "1-2.3://a",
    "](a)http://b",
    # A Markdown target: spaces before the address, a title alone, nothing.
    "[x]( a)",
    "[x]( a )",
    '[x]( "t#formal")',
    '[x]("t#formal")',
    "[x]()",
    "[x]( )",
    "[x](  \t )y",
    "[x](a  'b#formal' )",
    "[x]( (t) )",
    "[x]((t))",
    "[x](a (b c) )",
    "[x]( a b )",
    "[x](a 'b' c)",
    '[x](\u00a0"a")',
    "[x](a\u3000(b))",
    "[x](a(b)c 'd')",
    "](  ",
    '](a "b',
    # A title holds spaces. Alone, it is a target only after a space.
    '[x]( "a b")',
    "[x](  'a b' )",
    "[x]( (a b) )",
    '[x]("a b")',
    "[x]('a b')",
    "[x]((a b))",
    '[x](\t"a #formal b"\t)',
]


def links(text: str) -> list[tuple[int, int, str]]:
    return [
        (match.end() - len(_link_text(match)), match.end(), _link_text(match))
        for match in _LINK_RE.finditer(text)
    ]


def one_pattern_links(text: str) -> list[tuple[int, int, str]]:
    return [(m.start(), m.end(), m.group()) for m in ONE_LINK_PATTERN.finditer(text)]


@pytest.mark.parametrize("text", LINK_TEXTS)
def test_the_links_found_are_the_ones_the_one_pattern_finds(text: str) -> None:
    assert links(text) == one_pattern_links(text)


def test_generated_text_gives_the_links_the_one_pattern_finds() -> None:
    parts = ["a", "b", "1", ".", "+", "-", ":", "/", " ", "w", "]", "(", ")", '"', "'"]
    parts += ["#", "é", "http://", "www.", "](", "://", "1a", "ക", "\t", "x://y"]
    rng = random.Random(3137)
    with_a_link = 0
    for _ in range(8000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 14)))
        expected = one_pattern_links(text)
        assert links(text) == expected, text
        with_a_link += bool(expected)
    assert with_a_link > 2000


def test_generated_link_targets_are_the_ones_the_one_pattern_finds() -> None:
    """Targets and titles only: every way a space, a quote and a bracket can meet."""
    parts = ["](", " ", '"', "'", "(", ")", "a", "#", "\t", " b"]
    rng = random.Random(3167)
    with_a_link = 0
    for _ in range(12000):
        text = "](" + "".join(rng.choice(parts) for _ in range(rng.randint(0, 9)))
        expected = one_pattern_links(text)
        assert links(text) == expected, text
        with_a_link += bool(expected)
    assert with_a_link > 3000


def one_pattern_hashtags(comments: str) -> tuple[tuple[str, ...], list[str], list[str]]:
    """What :func:`_hashtags` gave when a link left behind what stood before its scheme."""
    kinds: list[str] = []
    retired: list[str] = []
    flag_only: list[str] = []
    text = unicodedata.normalize("NFKC", _without_comments(comments))
    text = ONE_LINK_PATTERN.sub(" ", text)
    for match in _HASHTAG_RE.finditer(text):
        if _runs_on(text, match.end()):
            continue
        name = match.group(1).casefold()
        if name in DESCRIPTORS and DESCRIPTORS[name] not in kinds:
            kinds.append(DESCRIPTORS[name])
        elif name in _RETIRED_HASHTAGS and name not in retired:
            retired.append(name)
        elif name in FLAG_HASHTAGS and name not in flag_only:
            flag_only.append(name)
    return tuple(kinds), retired, flag_only


def test_generated_text_gives_the_hashtags_it_gave_with_the_one_pattern() -> None:
    """A link is taken out with the digits before its scheme; no hashtag is gained or lost."""
    parts = ["#formal", "#loanword", "#harmful", "#register", "\uff03ｆｏｒｍａｌ", "#"]
    parts += [
        "2",
        "1.",
        "+",
        "-",
        ".",
        "http://",
        "www.",
        "a",
        "A",
        " ",
        "ക",
        "é",
        "://",
    ]
    parts += ["](", "( ", ")", '"', "_", "x", "\u0301", "<!--", "-->"]
    rng = random.Random(3137)
    read = 0
    for _ in range(12000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 12)))
        expected = one_pattern_hashtags(text)
        assert _hashtags(text) == expected, text
        read += bool(expected[0] or expected[1] or expected[2])
    assert read > 2500


@pytest.mark.parametrize(
    "comments, names",
    [
        # The link is what follows the digit; the digit is not part of it.
        ("2http://example.org/ക#formal", ["formal"]),
        ("1.2-www.example.org/ക\uff03ｆｏｒｍａｌ", ["formal"]),
        ("2http://example.org/a#formal", []),
        ("see 2http://example.org/ക#formal2", []),
    ],
)
def test_a_hashtag_a_link_swallowed_is_found_in_the_link_not_in_what_stands_before_it(
    comments: str, names: list[str]
) -> None:
    assert _hashtags_in_links(comments) == names


@pytest.mark.parametrize(
    "comments",
    [
        '[style]( "#formal") #loanword',
        "[style](   https://example.org/a#formal ) #loanword",
        "[style](https://example.org/a   '#formal'   ) #loanword",
        "[style]( (#formal) ) #loanword",
        "[style](a(#formal)b (c #formal)) #loanword",
        "[style]() #loanword",
    ],
)
def test_a_hashtag_in_a_markdown_link_target_or_title_is_never_read(
    comments: str,
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse + note"), "", comments)})
    assert row(text, "keywords.if").descriptors == ("cognate_loanword",)


@pytest.mark.parametrize(
    "comments, kinds",
    [
        # What stands before a scheme in the same run is not part of the link.
        ("see 2http://example.org/style#formal ok #loanword", ("cognate_loanword",)),
        ("x1.www.example.org/#formal #coinage", ("coined_neologism",)),
        ("1.2#formal", ("register_formal",)),
    ],
)
def test_a_link_that_starts_inside_a_run_still_hides_its_anchor(
    comments: str, kinds: tuple[str, ...]
) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse + note"), "", comments)})
    assert row(text, "keywords.if").descriptors == kinds


def test_what_follows_a_hashtag_starts_as_the_whole_rest_of_the_link_does() -> None:
    # Marks that compose and reorder, Hangul and Bengali letters that join to
    # the letter before, full-width forms, compatibility letters.
    parts = ["a", "1", "_", "-", "é", "e", "\u0301", "\u0323", "\uff11", "\uff46"]
    parts += ["\uff03", "#", " ", "ക", "\u0d4d", "\u200d", "\u1100", "\u1161", "\u11a8"]
    parts += ["\u09c7", "\u09be", "\ufb01", "語", "\u0e33", ".", "\u0f71", "\u0f72"]
    rng = random.Random(3137)
    for _ in range(6000):
        text = "".join(rng.choice(parts) for _ in range(rng.randint(0, 10)))
        for start in range(len(text) + 1):
            rest = unicodedata.normalize("NFKC", text[start:])
            assert _follows(text, start)[:1] == rest[:1], (text, start)


def test_no_character_joins_to_the_one_before_it_where_the_reading_stops() -> None:
    """``_follows`` stops before an ASCII character or a full-width form of one.

    That is right while NFKC never joins such a character to what stands
    before it: none is the second half of a composition or is reordered, and a
    full-width form is its ASCII character alone. Read from the running
    interpreter's tables, so a Unicode release that changes it fails here.
    """
    stops = {chr(point) for point in range(0x80)}
    for point in range(0xFF01, 0xFF5F):
        assert unicodedata.normalize("NFKC", chr(point)) == chr(point - 0xFEE0)
    assert all(unicodedata.combining(char) == 0 for char in stops)
    for point in range(sys.maxunicode + 1):
        decomposition = unicodedata.decomposition(chr(point))
        if decomposition and not decomposition.startswith("<"):
            halves = decomposition.split()
            assert len(halves) < 2 or chr(int(halves[1], 16)) not in stops, hex(point)


# --- a table without its header row (CORE-3137) -------------------------------------------
#
# The cells of a row are read by position. A table whose header was removed or
# reworded is read one way and shown another.


def table_of(text: str, key: str) -> tuple[list[str], int]:
    """The lines of *text*, and the index of the header row of the table that holds *key*."""
    lines = text.split("\n")
    index = next(i for i, line in enumerate(lines) if line.startswith(f"| `{key}` |"))
    while lines[index - 1].startswith("|"):
        index -= 1
    assert lines[index].startswith("| Key |") and lines[index + 1].startswith("| -")
    return lines, index


def reworded(header: str) -> str:
    return header.replace("| Key |", "| Clave |", 1)


#: How a table loses its header: ``(lines, header index) -> (lines, index of
#: the first line of the table that is left without one)``.
HEADERLESS = {
    "the-header-removed": lambda lines, at: (lines[:at] + lines[at + 1 :], at),
    "the-header-and-its-separator-removed": lambda lines, at: (
        lines[:at] + lines[at + 2 :],
        at,
    ),
    "the-header-reworded": lambda lines, at: (
        lines[:at] + [reworded(lines[at])] + lines[at + 1 :],
        at,
    ),
    "a-blank-line-under-the-separator": lambda lines, at: (
        lines[: at + 2] + [""] + lines[at + 2 :],
        at + 3,
    ),
    # Enough headers are still in the file; the rows are under a reworded one.
    "a-reworded-header-under-a-copy-of-the-right-one": lambda lines, at: (
        lines[: at + 2] + ["", reworded(lines[at])] + lines[at + 1 :],
        at + 3,
    ),
}


def without_header(text: str, how: str, key: str = "keywords.if") -> tuple[str, int]:
    lines, at = table_of(text, key)
    changed, start = HEADERLESS[how](lines, at)
    return "\n".join(changed), start + 1


def headless(number: int) -> str:
    return (
        f"line {number}: the table that starts here has no header row, so its cells "
        "cannot be told apart: the header was removed or reworded. Copy the header "
        "row (it starts `| Key |`) back from the template"
    )


@pytest.mark.parametrize("how", HEADERLESS)
def test_a_table_without_its_header_row_is_refused(how: str) -> None:
    text, number = without_header(answer(ML), how)
    review, found = read_review(text, ML)
    assert found == [headless(number)]
    assert review is not None and len(review.rows) == len(row_cells(ML))
    report = gate(text)
    assert [f.detail for f in report.findings if f.severity == "fail"] == found


@pytest.mark.parametrize("how", HEADERLESS)
@pytest.mark.parametrize("code", FORMAT_1_CODES)
def test_a_format_1_table_without_its_header_row_is_refused(
    code: str, how: str
) -> None:
    template = format_1_snapshot(code)
    text, number = without_header(
        fill(template, {"keywords.and": ("", "✓")}), how, "keywords.and"
    )
    assert read_review(text, template)[1] == [headless(number)]


#: How a table keeps the template's header as its first line and still is not
#: drawn as it is read: ``(lines, header index) -> lines``. The line under the
#: header is then not the separator GitHub needs there.
UNSEPARATED = {
    # GitHub draws the line above the separator as the header: the reworded one.
    "a-reworded-header-under-a-copy-of-the-right-one-with-no-line-between": (
        lambda lines, at: lines[: at + 1] + [reworded(lines[at])] + lines[at + 1 :]
    ),
    "the-header-twice": lambda lines, at: lines[: at + 1] + lines[at:],
    # With no separator GitHub draws no table at all.
    "the-separator-removed": lambda lines, at: lines[: at + 1] + lines[at + 2 :],
    "a-separator-one-cell-short": lambda lines, at: (
        lines[: at + 1] + ["| " + lines[at + 1].split(" | ", 1)[1]] + lines[at + 2 :]
    ),
    "a-separator-one-cell-long": lambda lines, at: (
        lines[: at + 1] + [lines[at + 1] + " --- |"] + lines[at + 2 :]
    ),
    "a-separator-cell-that-is-not-dashes": lambda lines, at: (
        lines[: at + 1]
        + [lines[at + 1].replace("| --- |", "| -x- |", 1)]
        + lines[at + 2 :]
    ),
    "a-separator-cell-left-empty": lambda lines, at: (
        lines[: at + 1] + [lines[at + 1].replace("| --- |", "| |", 1)] + lines[at + 2 :]
    ),
    "a-row-where-the-separator-was": lambda lines, at: (
        lines[: at + 1] + [lines[at + 2], lines[at + 1]] + lines[at + 3 :]
    ),
    # A space GitHub reads as a cell's text, so it finds no separator.
    "a-no-break-space-in-a-separator-cell": lambda lines, at: (
        lines[: at + 1]
        + [lines[at + 1].replace("| --- |", "|\u00a0---\u00a0|", 1)]
        + lines[at + 2 :]
    ),
    "an-ideographic-space-before-the-separator": lambda lines, at: (
        lines[: at + 1] + ["\u3000" + lines[at + 1]] + lines[at + 2 :]
    ),
    "a-line-separator-after-the-separator": lambda lines, at: (
        lines[: at + 1] + [lines[at + 1] + "\u2028"] + lines[at + 2 :]
    ),
    "an-escaped-pipe-in-the-separator": lambda lines, at: (
        lines[: at + 1] + [lines[at + 1].replace(" | ", " \\| ", 1)] + lines[at + 2 :]
    ),
}


def unseparated(number: int) -> str:
    return (
        f"line {number}: the line under a table's header row must be its separator "
        "row (`| --- | --- |`, one `---` per column), and this one is not, so the "
        "page shows the table another way than it is read. Copy the header row and "
        "the line under it back from the template"
    )


@pytest.mark.parametrize("how", UNSEPARATED)
def test_a_table_whose_header_is_not_above_its_separator_is_refused(how: str) -> None:
    lines, at = table_of(answer(ML), "keywords.if")
    changed = "\n".join(UNSEPARATED[how](lines, at))
    review, found = read_review(changed, ML)
    assert found == [unseparated(at + 2)]
    report = gate(changed)
    assert [f.detail for f in report.findings if f.severity == "fail"] == found
    with pytest.raises(ReviewFileRefused):
        read_review_file(changed, ML)


@pytest.mark.parametrize("how", UNSEPARATED)
@pytest.mark.parametrize("code", FORMAT_1_CODES)
def test_a_format_1_table_whose_header_is_not_above_its_separator_is_refused(
    code: str, how: str
) -> None:
    template = format_1_snapshot(code)
    lines, at = table_of(fill(template, {"keywords.and": ("", "✓")}), "keywords.and")
    changed = "\n".join(UNSEPARATED[how](lines, at))
    assert read_review(changed, template)[1] == [unseparated(at + 2)]


#: Separator rows GitHub reads as the template's: the dashes and the colons of
#: a cell say how it is aligned, never which column it is.
SEPARATORS = {
    "short": lambda cells: "|" + "|".join("-" for _ in cells) + "|",
    "long": lambda cells: "| " + " | ".join("-" * 40 for _ in cells) + " |",
    "aligned": lambda cells: (
        "| "
        + " | ".join([":--", ":-:", "--:"][i % 3] for i in range(len(cells)))
        + " |"
    ),
    "no-closing-pipe": lambda cells: "| " + " | ".join("---" for _ in cells),
    "indented": lambda cells: "  | " + " | ".join("---" for _ in cells) + " |",
    "tabs": lambda cells: "|\t" + "\t|\t".join("---" for _ in cells) + "\t|\t",
}


@pytest.mark.parametrize("separator", SEPARATORS.values(), ids=SEPARATORS)
def test_a_separator_row_may_be_written_any_way_github_reads_it(separator) -> None:
    lines, at = table_of(answer(ML), "keywords.if")
    cells = lines[at + 1].strip().strip("|").split("|")
    lines[at + 1] = separator(cells)
    review, found = read_review("\n".join(lines), ML)
    assert found == [] and len(review.rows) == len(row_cells(ML))


@pytest.mark.parametrize(
    "drop", [1, 2], ids=["the-header-s-pipe", "the-separator-s-pipe-too"]
)
def test_a_header_written_without_its_first_pipe_leaves_the_table_without_one(
    drop: int,
) -> None:
    """GitHub reads a row without its first pipe; the reader takes a table from its first ``|`` line."""
    lines, at = table_of(answer(ML), "keywords.if")
    for index in range(at, at + drop):
        lines[index] = lines[index][2:]
    found = read_review("\n".join(lines), ML)[1]
    assert found == [headless(at + drop + 1)]


def test_each_table_not_above_its_separator_is_named_once() -> None:
    text = answer(ML)
    lines, first = table_of(text, "keywords.if")
    _, second = table_of(text, "builtins.print")
    assert first < second
    del lines[second + 1]
    del lines[first + 1]
    found = read_review("\n".join(lines), ML)[1]
    assert found == [unseparated(first + 2), unseparated(second + 1)]


def test_a_table_that_holds_no_term_row_needs_no_separator() -> None:
    # The template's own tables of tags and hashtags, and a table in a note.
    text = answer(ML, notes="| a | b |\n| c | d |")
    assert read_review(text, ML)[1] == []


def test_each_table_without_a_header_is_named_once() -> None:
    text = answer(ML)
    lines, first = table_of(text, "keywords.if")
    _, second = table_of(text, "builtins.print")
    assert first != second
    lines[first], lines[second] = reworded(lines[first]), reworded(lines[second])
    found = read_review("\n".join(lines), ML)[1]
    assert found == [headless(first + 1), headless(second + 1)]


def test_a_format_1_table_removed_whole_is_still_no_opinion() -> None:
    # Format 1 reads a deleted row as no opinion, and a table deleted with its
    # header and its rows is every row of it deleted.
    template = format_1_snapshot("ml")
    lines, at = table_of(fill(template, {"keywords.and": ("", "✓")}), "builtins.print")
    end = next(i for i in range(at, len(lines)) if not lines[i].startswith("|"))
    review, found = read_review("\n".join(lines[:at] + lines[end:]), template)
    assert found == []
    assert f"{end - at - 2} template row(s) deleted from the file" in "\n".join(
        review.notes
    )


# --- a Suggested cell that shows nothing (CORE-3137) ----------------------------------------

#: ``cell -> what the note names``: characters that draw nothing, alone, in a
#: code span and together, and text GitHub renders as nothing.
NOTHING_SHOWN = {
    "a-zero-width-space": ("\u200b", ["U+200B ZERO WIDTH SPACE"]),
    "a-right-to-left-mark": ("\u200f", ["U+200F RIGHT-TO-LEFT MARK"]),
    "a-zero-width-joiner": ("\u200d", ["U+200D ZERO WIDTH JOINER"]),
    "a-variation-selector": ("\ufe0f", ["U+FE0F VARIATION SELECTOR-16"]),
    # Every filler the reader lists, and the first and last of every range of
    # marks it lists, each named in the note by the interpreter's own name.
    **{
        f"U+{ord(char):04X}": (
            char,
            [f"U+{ord(char):04X} {unicodedata.name(char, 'an unnamed character')}"],
        )
        for char in sorted(
            _FILLERS | {chr(point) for ends in _BLANK_RANGES for point in ends}
        )
    },
    "a-grapheme-joiner-as-an-entity": ("&#x34F;", ["`&#x34F;`"]),
    "a-filler-and-a-mark": (
        "\u1160\u034f",
        ["U+034F COMBINING GRAPHEME JOINER", "U+1160 HANGUL JUNGSEONG FILLER"],
    ),
    "a-code-span-of-a-space": ("` `", ["`` ` ` ``"]),
    "a-code-span-of-spaces-github-does-not-trim": (
        "`\u00a0\u3000`",
        ["`` `\u00a0\u3000` ``"],
    ),
    "in-a-code-span": ("`\u200b`", ["U+200B ZERO WIDTH SPACE"]),
    "several": (
        "\u200b \u200f\u3164",
        [
            "U+200B ZERO WIDTH SPACE",
            "U+200F RIGHT-TO-LEFT MARK",
            "U+3164 HANGUL FILLER",
        ],
    ),
    "an-html-comment": ("<!-- x -->", ["`<!-- x -->`"]),
    "an-entity": ("&nbsp;", ["`&nbsp;`"]),
}
_ROW_CHECKS = {"identifier", "nfkc", "script", "format-chars", "collision"}


@pytest.mark.parametrize("cell, named", NOTHING_SHOWN.values(), ids=NOTHING_SHOWN)
def test_a_suggested_cell_that_shows_nothing_is_not_the_word_a_row_needs(
    cell: str, named: list[str]
) -> None:
    text = answer(ML, {"keywords.if": (tag("prefer another"), cell, "a reason")})
    review, found = read_review(text, ML)
    (problem,) = found
    assert problem.startswith("`keywords.if` (line ") and problem.endswith(
        f"{tag('prefer another')} (prefer another) needs the word you would teach in "
        "Suggested"
    )
    (note,) = [n for n in review.notes if n.startswith("`keywords.if`: `Suggested`")]
    assert all(name in note for name in named)
    # No word was read, so nothing is checked as one.
    report = gate(text)
    assert not {f.check for f in report.findings} & _ROW_CHECKS
    assert report.counts["suggestion"] == 0 and report.counts["preference"] == 0


@pytest.mark.parametrize("cell, named", NOTHING_SHOWN.values(), ids=NOTHING_SHOWN)
@pytest.mark.parametrize("name", ["endorse", "unsure", "flag"])
def test_a_suggested_cell_that_shows_nothing_is_read_as_empty_with_a_note(
    name: str, cell: str, named: list[str]
) -> None:
    text = answer(ML, {"keywords.if": (tag(name), cell, "a reason")})
    review, found = read_review(text, ML)
    assert found == []
    read = {r.key: r for r in review.rows}["keywords.if"]
    assert read.suggested == "" and read.response == name
    (note,) = [n for n in review.notes if n.startswith("`keywords.if`: `Suggested`")]
    assert note.endswith("; read as empty") and all(name in note for name in named)
    report = gate(text)
    assert report.passed and report.counts["suggestion"] == 0


@pytest.mark.parametrize("cell", ["", " ", "\u00a0", " \u3000 "])
def test_a_suggested_cell_of_spaces_is_empty_and_needs_no_note(cell: str) -> None:
    text = answer(ML, {"keywords.if": (tag("endorse"), cell, "")})
    review, found = read_review(text, ML)
    assert found == [] and not [n for n in review.notes if "`Suggested`" in n]


def test_the_ranges_of_marks_that_draw_nothing_hold_what_unicode_ignores_by_default() -> (
    None
):
    """Each range is a mark or a reserved code point, in order, and none is a letter of a word."""
    assert list(_BLANK_RANGES) == sorted(_BLANK_RANGES)
    assert all(first <= last for first, last in _BLANK_RANGES)
    held = [chr(p) for first, last in _BLANK_RANGES for p in range(first, last + 1)]
    assert {unicodedata.category(char) for char in held} <= {"Mn", "Cf", "Cn", "So"}
    # The null notehead is the one symbol; every other is a mark, a format
    # character or unassigned.
    assert [char for char in held if unicodedata.category(char) == "So"] == [
        "\U0001d159"
    ]


#: What Unicode lists as ignorable by default, as ``(first, last)`` ranges: the
#: Default_Ignorable_Code_Point property in DerivedCoreProperties.txt, written
#: out here because the interpreter does not carry the property. It is the
#: list the reader's own ranges are held to, so it is not built from them.
IGNORABLE_BY_DEFAULT = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160),
    (0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E),
    (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A),
    (0xE0000, 0xE0FFF),
)  # fmt: skip
#: Blanks the property does not list and the reader counts all the same.
OTHER_BLANKS = ("\u2800", "\U00016fe4", "\U0001d159")


def test_every_character_unicode_ignores_by_default_draws_nothing_for_the_reader() -> (
    None
):
    """Held to the standard's list, so a range dropped or cut short here fails."""
    seen = [
        f"U+{point:04X}"
        for first, last in IGNORABLE_BY_DEFAULT
        for point in range(first, last + 1)
        if review_parser._visible(chr(point))
    ]
    assert seen == []
    assert [char for char in OTHER_BLANKS if review_parser._visible(char)] == []
    # A letter beside any of them is still a word.
    assert review_parser._visible("a\u034f") and review_parser._visible("\U000e0041a")


@pytest.mark.parametrize(
    "word",
    [
        "ශ්\u200dරී",
        "അവന്\u200d",
        "می\u200cخواهم",
        "क्\u200cष",
        "שָׁלוֹם",
        "พิมพ์",
        "打印",
    ],
    ids=[
        "sinhala-joiner",
        "malayalam-joiner",
        "persian-non-joiner",
        "devanagari-non-joiner",
        "pointed-hebrew",
        "thai",
        "cjk",
    ],
)
def test_a_word_with_a_joiner_or_marks_inside_is_still_the_suggested_word(
    word: str,
) -> None:
    text = answer(ML, {"keywords.if": (tag("prefer another"), f"`{word}`", "why")})
    review, found = read_review(text, ML)
    assert found == []
    read = {r.key: r for r in review.rows}["keywords.if"]
    assert read.suggested == word and read.verdict == "prefer"
    assert not [n for n in review.notes if "`Suggested`" in n]


# --- what a report prints (CORE-3137) -------------------------------------------------------

#: Values a first line can carry (no space in them) that GitHub would render
#: if a report printed them outside a code span: an image, a team mention, a
#: link and HTML.
PLANTED = [
    "![x](https://example.org/x.png)",
    "@legesher/maintainers",
    "[x](https://example.org)",
    "<img/src=x>",
]
#: Every field of the first line but the format, which is a number or refused.
PLANTED_FIELDS = tuple(field for field in _FIELDS if field != "format")


def planted_review(form: int, field: str, value: str) -> tuple[str, str]:
    """A review whose own first line carries *value* in *field*, and its template."""
    template = ML if form == 2 else format_1_snapshot("ml")
    text = (
        answer(template) if form == 2 else fill(template, {"keywords.and": ("", "✓")})
    )
    first, rest = text.split("\n", 1)
    current = getattr(parse_metadata_line(template), field)
    changed = first.replace(f" {field}={current} ", f" {field}={value} ", 1)
    assert changed != first
    return changed + "\n" + rest, template


@pytest.mark.parametrize("value", PLANTED)
@pytest.mark.parametrize("field", PLANTED_FIELDS)
@pytest.mark.parametrize("form", [1, 2])
def test_no_value_from_a_files_own_first_line_is_printed_as_markdown(
    form: int, field: str, value: str
) -> None:
    text, template = planted_review(form, field, value)
    report = gate(text, template=template)
    markdown = report.to_markdown()
    assert not report.passed
    assert value not in outside_code_spans(markdown)
    # The wrong path too: where the file should be is built from the same line.
    elsewhere = gate_review_file(
        text,
        template_text=template,
        path="reviews/ml/notes.md",
        author=PR_AUTHOR,
        known_versions=known_pack_versions(PACKS_DIR / "ml", use_git=False),
        python_versions=known_python_versions(PACKS_DIR / "ml"),
        registry_entry=REGISTRY["ml"],
        description=description(),
        description_editor=PR_AUTHOR,
    ).to_markdown()
    assert "is not where a review of this pin lives: expected `reviews/" in elsewhere
    assert value not in outside_code_spans(elsewhere)


@pytest.mark.parametrize("field", ["pack_version", "bcp47"])
@pytest.mark.parametrize("form", [1, 2])
def test_the_name_a_review_should_have_is_printed_inside_a_code_span(
    form: int, field: str
) -> None:
    value = PLANTED[0]
    text, template = planted_review(form, field, value)
    markdown = gate(text, template=template).to_markdown()
    assert value in markdown and value not in outside_code_spans(markdown)
    meta = parse_metadata_line(text)
    folder = meta.bcp47
    if form == 2:
        name = f"{folder}-v{meta.pack_version}-{PR_AUTHOR}.md"
        expected = [f"expected `reviews/{folder}/{name}`"]
    elif field == "bcp47":
        expected = [
            f"expected `reviews/{folder}/{folder}-{PR_AUTHOR}.md` (or "
            f"`reviews/{folder}/{folder}-{PR_AUTHOR}-{meta.pack_version}.md` after a "
            "pack version bump)"
        ]
    else:
        # A format 1 name carries no version, so the right file is where it is.
        expected = []
    assert all(said in markdown for said in expected)


@pytest.mark.parametrize("value", PLANTED)
def test_the_locale_an_inherited_row_is_recorded_for_is_inside_a_code_span(
    value: str,
) -> None:
    # No pack has an inherited row today, so one row of the template is marked.
    (line,) = [each for each in ML.split("\n") if each.startswith("| `keywords.if` |")]
    cells = line.split(" | ")
    cells[3] += " · inherited from es"
    template = ML.replace(line, " | ".join(cells))
    first, rest = answer(template).split("\n", 1)
    text = first.replace(" bcp47=ml ", f" bcp47={value} ", 1) + "\n" + rest
    review, _ = read_review(text, template)
    (note,) = [n for n in review.notes if "inherited from" in n]
    assert note.endswith(f"recorded for `{value}`, never for es")


@pytest.mark.parametrize(
    "char",
    ["\x1b", "\x9b", "\x07", "\u202e", "\u2067", "\u200f"],
    ids=lambda char: f"U+{ord(char):04X}",
)
def test_a_refused_cell_is_printed_without_its_control_or_direction_characters(
    char: str,
) -> None:
    name = f"U+{ord(char):04X}"
    text = answer(ML, {"keywords.if": (f"yes{char}[31m", "", "")})
    found = problems(text)
    assert char not in found and f"`yes{name}[31m`" in found
    report = gate(text)
    assert char not in report.to_markdown() and char not in report.to_json()
    assert f"`yes{name}[31m`" in report.to_markdown()


# --- what ends a line (CORE-3137) -----------------------------------------------------------
#
# GitHub ends a line at a line feed, a carriage return, or the pair. The reader
# does too, so a file is the same review however its lines end.

LINE_ENDS = {"carriage-return-line-feed": "\r\n", "carriage-return": "\r"}
LINE_END_ROWS = {
    "keywords.if": (tag("prefer another"), "`ആണെങ്കിൽ`", "a reason #formal"),
    "keywords.and": (tag("flag"), "", "reads as an insult #harmful"),
}


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_a_review_reads_the_same_whatever_ends_its_lines(end: str) -> None:
    text = answer(ML, LINE_END_ROWS, notes="a note\nof two lines")
    expected, none = read_review(text, ML)
    assert none == []
    review, found = read_review(text.replace("\n", end), ML)
    assert found == [] and review == expected
    # The template's line endings do not matter either.
    assert read_review(text, ML.replace("\n", end)) == (expected, [])
    report = gate(text.replace("\n", end))
    assert report.passed and report.to_dict() == gate(text).to_dict()


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
@pytest.mark.parametrize("code", FORMAT_1_CODES)
def test_a_format_1_review_reads_the_same_whatever_ends_its_lines(
    code: str, end: str
) -> None:
    template = format_1_snapshot(code)
    text = fill(template, {"keywords.and": ("", "✓")})
    expected, none = read_review(text, template)
    assert none == []
    assert read_review(text.replace("\n", end), template) == (expected, [])


def test_a_lone_carriage_return_ends_a_row_as_it_does_on_the_page() -> None:
    """What follows it is another line: here a fence, which takes the next row out."""
    text = answer(ML)
    lines = text.split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("| `keywords.if` |"))
    lines[at - 1] += "\r```"
    lines[at] += "\r```"
    cut, missing = read_review("\n".join(lines), ML)[1]
    # The fence ends the table too: the rows under it have no header.
    assert cut == headless(at + 4)
    assert missing.startswith("1 row(s) are missing from the file")
    assert "`keywords.if`" in missing


def test_a_line_is_measured_between_carriage_returns_too() -> None:
    text = answer(ML, notes="x" * MAX_LINE + "\r" + "y" * MAX_LINE)
    assert read_review(text, ML)[1] == []
    longer = answer(ML, notes="x" * MAX_LINE + "\r" + "y" * (MAX_LINE + 1))
    (problem,) = read_review(longer, ML)[1]
    assert f"is longer than {MAX_LINE} characters" in problem


# --- work that grows with the file and no faster (CORE-3137) --------------------------------


def test_a_box_s_label_is_its_lines_joined_by_one_space() -> None:
    lines = [
        "- [x] one",
        "      two  ",
        "  three",
        "",
        "- [ ] four",
        "not indented",
        "  five",
    ]
    assert _checkboxes(lines) == [(True, "one two three"), (False, "four five")]


@pytest.mark.timing
def test_a_box_of_many_lines_is_read_in_one_pass() -> None:
    lines = ["- [x] a box", *["  one more line of its label"] * 200_000]
    start = time.perf_counter()
    ((ticked, label),) = _checkboxes(lines)
    elapsed = (time.perf_counter() - start) * 1000
    assert ticked and label.count("one more line") == 200_000
    assert_within(elapsed, 250, "a box whose label runs over 200,000 lines")


def test_each_suggested_word_is_folded_once_however_many_rows_suggest_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every word is compared with every other; none is folded again for each comparison."""
    calls: list[str] = []

    class Counting:
        def __getattr__(self, name: str):
            return getattr(unicodedata, name)

        def normalize(self, form: str, text: str) -> str:
            calls.append(form)
            return unicodedata.normalize(form, text)

    keys = [key for key, cells in row_cells(ML).items() if cells[2] != NO_WORD]
    word = "\uff41" * 40
    few = {
        key: (tag("prefer another"), f"`{word}{n}`", "why")
        for n, key in enumerate(keys[:20])
    }
    many = {
        key: (tag("prefer another"), f"`{word}{n}`", "why")
        for n, key in enumerate(keys)
    }
    assert len(many) >= 4 * len(few)
    monkeypatch.setattr(review_gate, "unicodedata", Counting())
    counts = []
    for rows in (few, many):
        calls.clear()
        report = gate(answer(ML, rows))
        assert report.counts["suggestion"] == len(rows)
        counts.append(calls.count("NFKC"))
    per_row = counts[0] / len(few)
    assert counts[1] <= per_row * len(many) + len(row_cells(ML))
