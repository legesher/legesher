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
import sqlite3
import subprocess
import unicodedata
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher_i18n.cli import cli
from legesher_i18n.db.schema_v2 import option_uid
from legesher_i18n.intake.pipeline import BundleImporter
from legesher_i18n.intake.review_gate import gate_review_file
from legesher_i18n.intake.review_parser import (
    NO_WORD,
    RESPONSES,
    REVIEW_LANE,
    UNANSWERED,
    PullRequest,
    ReviewFileRefused,
    parse_review_file,
    read_review,
    read_review_file,
)
from legesher_i18n.intake.review_template import known_pack_versions
from legesher_i18n.surface_validation import allowed_scripts_for
from tests.review_fixtures import (
    CODES,
    PACKS_DIR,
    PR_AUTHOR,
    PR_URL,
    REGISTRY,
    answer,
    bcp47,
    concept_slug,
    current_word,
    fill,
    format_1_snapshot,
    reference_text,
    review_db,
    review_path,
    row_cells,
)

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
    return f"{RESPONSES[name]} {name}"


def marked_word(code: str) -> str:
    (script,) = (allowed_scripts_for(code) or set()) & set(MARKED_WORDS)
    return MARKED_WORDS[script]


def marks(word: str) -> int:
    return sum(unicodedata.category(char) in {"Mn", "Mc"} for char in word)


def pr(author: str = PR_AUTHOR, url: str = PR_URL) -> PullRequest:
    return PullRequest(
        url=url,
        number=int(url.rsplit("/", 1)[1]),
        author=author,
        created_at="2026-12-14T09:00:00Z",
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
        path=review_path(code),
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
        path=review_path(code),
        author=PR_AUTHOR,
        known_versions=known_pack_versions(PACKS_DIR / code, use_git=False),
        python_versions={
            path.stem
            for path in next(
                (PACKS_DIR / code).glob("legesher_i18n_python_*/packs")
            ).glob("3.*.yml")
        },
        registry_entry=REGISTRY[code],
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
    assert f"Read: {len(review.rows)} endorsements" in report.to_markdown()


# --- the Response cell: every tag, every spelling --------------------------------------

SPELLINGS = [
    ("sign and word", lambda name: f"{RESPONSES[name]} {name}"),
    ("word alone", lambda name: name),
    ("sign alone", lambda name: RESPONSES[name]),
    ("upper case", lambda name: name.upper()),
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
    ("a right-to-left mark last", lambda name: f"{name}\u200f"),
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


def test_endorse_plus_note_closes_up_around_the_plus() -> None:
    for cell in (
        "endorse+note",
        "Endorse  +  Note",
        "\U0001f7e1endorse +note",
        "endorse ＋ note",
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
    assert f"the sign {RESPONSES[sign]} means {sign} but the words say {word}" in found


def test_the_unanswered_sign_with_a_word_is_refused_as_ambiguous() -> None:
    text = answer(ML, {"keywords.if": (f"{UNANSWERED} endorse", "", "")})
    found = problems(text)
    assert f"the sign {UNANSWERED} means not answered yet" in found
    assert "`keywords.if` (line" in found


@pytest.mark.parametrize(
    "cell",
    [
        "✓",
        "Keep",
        "yes",
        "endorse, it reads well",
        "endorse 🟢",
        "🟢🟢",
        "\ufe0f",
        "🟠 endorse",
        "prefer",
        "endorse note",
    ],
)
def test_anything_but_one_tag_is_refused_by_key(cell: str) -> None:
    text = answer(ML, {"keywords.if": (cell, "", "a comment")})
    found = problems(text)
    assert "`keywords.if` (line" in found and "not a Response tag" in found


@pytest.mark.parametrize("cell", [UNANSWERED, f"{UNANSWERED}\ufe0f", "", "   "])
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
    long = "x" * 70_000
    found = problems(answer(ML, {"keywords.if": (long, "", "a comment")}))
    assert len(found) < 1_000 and "x" * 60 + "..." in found
    found = problems(answer(ML, {"keywords.if": ("endorse\ufe0e!", "", "")}))
    assert "U+FE0E VARIATION SELECTOR-15" in found


@pytest.mark.parametrize("comments", ["\u200b", "<!-- -->", "&nbsp;", " \u200e "])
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
        "SELECT body FROM concept_commentary WHERE body LIKE 'unsure: %'"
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


# --- the checklist at the top is never consent ----------------------------------------


def checklist_ticked(text: str) -> str:
    head, marker, tail = text.partition("\n## ")
    assert head.count("- [ ] ") >= 9, "the template lost its top checklist"
    return head.replace("- [ ] ", "- [x] ") + marker + tail


def test_ticking_the_whole_checklist_and_no_required_box_fails_consent() -> None:
    text = checklist_ticked(answer(ML, ticked=()))
    found = problems(text)
    for name in (
        "own work",
        "Developer Certificate of Origin",
        "Apache-2.0",
        "Code of Conduct",
        "CONTRIBUTOR_PRIVACY.md",
    ):
        assert "the required box '" in found and name in found
    assert gate(text).passed is False


def test_the_required_boxes_alone_pass_with_the_checklist_unticked(
    conn: sqlite3.Connection,
) -> None:
    text = answer(ML)
    assert "- [x]" not in text.partition("\n## ")[0]
    review = read_review_file(text, ML)
    assert all(review.ticked.values())
    assert gate(text).passed
    assert parse(text, "ml", conn).bundle["attestations"]["dco"] is True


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
    total = len(row_cells(ML))
    assert report.counts == {
        "row": total,
        "endorsement": total - 3,
        "suggestion": 1,
        "preference": 1,
        "flag": 1,
        "unsure": 1,
        "unanswered": 0,
    }
    assert (
        f"Read: {total - 3} endorsements, 1 preference for another word, 1 flag, "
        f"1 unsure answer, 1 suggestion, 0 unanswered rows over {total} rows."
    ) in report.to_markdown()


def test_a_suggestion_on_any_response_gets_the_mechanical_checks() -> None:
    taken = current_word(ML, "keywords.or")
    report = gate(answer(ML, {"keywords.if": (tag("endorse"), f"`{taken}`", "")}))
    assert not report.passed
    assert any(
        f.key == "keywords.if" and f.check == "collision" for f in report.findings
    )


# --- format 1 is read as it always was ---------------------------------------------------


@pytest.mark.parametrize("code", ["ml", "si"])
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
        path=review_path(code),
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


@pytest.mark.parametrize("code", ["ml", "si"])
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
        path=review_path("si"),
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
    current = reviews / f"ml-{PR_AUTHOR}-{version}.md"

    def check(*paths: Path) -> tuple[int, dict[str, dict]]:
        out = tmp_path / "gate.json"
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
            ],
        )
        reports = json.loads(out.read_text(encoding="utf-8"))
        return result.exit_code, {Path(r["path"]).name: r for r in reports}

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
