"""The messages review template's rendering rules (CORE-3232).

``legesher_i18n.intake.messages_template`` renders one pack's error messages
for review. These tests hold the parts that do not depend on any one pack: the
hidden first line, which wordings are listed and for which Python versions,
how a sentence is written into a table cell and read back, the key of the
names in braces, the punctuation table and the digest. The per-pack contract
(every committed MESSAGES.md against its pack) is in
``scripts/tests/test_messages_review_contract.py``.
"""

from __future__ import annotations

import dataclasses
import json
import re

import pytest

from legesher_i18n import messages as catalog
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
    message_fingerprint,
)

ENGLISH = mt.english_messages()
REVIEW_TEXT = mt.load_review_text()
REVIEWABLE = [message for message in ENGLISH if mt.reviewable(message)]

#: Sentences in scripts where a careless transform shows: combining marks,
#: joiners, no spaces. Each carries a name in braces, as a real message does.
SCRIPT_SENTENCES = {
    "Devanagari": "नाम '{name}' परिभाषित नहीं है",
    "pointed Hebrew": "הַשֵּׁם '{name}' אֵינוֹ מֻגְדָּר",
    "vocalised Arabic": "الاِسْمُ '{name}' غَيْرُ مُعَرَّفٍ",
    "Thai": "ชื่อ '{name}' ยังไม่ได้กำหนด",
    "CJK": "名称“{name}”未定义",
    "Sinhala with ZWJ": "'{name}' නම අර්ථ දක්වා නැත ක්\u200dෂ",
}
#: One of each kind of thing Markdown would act on.
MARKDOWN_ACTIVE = ["*", "<", ">", "|", "`", "~", "\\", "#", "&", "$", "@"]
MARKDOWN_SEQUENCES = ["_x_", "[a](b)", "http://x.y", "www.x.y", ":smile:", "a  b"]


def _row(**changes):
    base = mt.MessageRow(
        key="NameError.not_defined",
        english="name '{name}' is not defined",
        text="le nom '{name}' n'est pas défini",
        src=message_fingerprint("name '{name}' is not defined"),
        status="machine",
        version_added="3.10",
        version_removed=None,
        applies_to="Python 3.10+",
        placeholders=(mt.Placeholder("name", "contador", None),),
        group="Name errors",
    )
    return dataclasses.replace(base, **changes)


def _view(rows, **changes):
    base = mt.MessagesView(
        code="fr",
        bcp47="fr",
        name="French",
        native="Français",
        rtl=False,
        pack_name="legesher-i18n-python-fr",
        pack_version="0.0.6",
        python="3.15",
        rows=tuple(rows),
        lacking=(),
    )
    return dataclasses.replace(base, **changes)


def _cells(line: str) -> list[str]:
    """The cells of one table row, split on the pipes that are not escaped."""
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]


# ---------------------------------------------------------------------------
# The hidden first line
# ---------------------------------------------------------------------------


def test_metadata_line_round_trips():
    meta = _view([_row()]).metadata
    line = mt.render_metadata_line(meta)
    assert line.startswith("<!-- legesher-messages-review-template format=1 ")
    assert mt.parse_metadata_line(line + "\n# title\n") == meta
    assert meta.kit_version == (
        "messages-md/format-1/legesher-i18n-python-fr@0.0.6+py3.15#" + meta.digest
    )


def test_a_words_template_line_is_not_a_messages_line():
    words = (
        "<!-- legesher-review-template format=2 pack=p pack_version=0.0.1 "
        "python=3.15 code=fr bcp47=fr digest=0123456789ab -->"
    )
    with pytest.raises(ReviewTemplateError, match="legesher-messages-review-template"):
        mt.parse_metadata_line(words)


@pytest.mark.parametrize(
    ("damage", "named"),
    [
        (lambda line: line.replace(" digest=", " digits="), "missing digest"),
        (lambda line: line.replace("format=1", "format=7"), "format=7"),
        (lambda line: line.replace(" code=fr", " code=fr code=fr"), "repeats code"),
    ],
)
def test_a_damaged_metadata_line_is_refused_by_name(damage, named):
    line = damage(mt.render_metadata_line(_view([_row()]).metadata))
    with pytest.raises(ReviewTemplateError, match=named):
        mt.parse_metadata_line(line)


def test_the_messages_file_name_never_collides_with_the_words_file_name():
    name = messages_review_file_name("zh-Hans", "octocat", "0.0.8")
    assert name == "zh-Hans-messages-v0.0.8-octocat.md"
    assert name != review_file_name("zh-Hans", "octocat", "0.0.8")


# ---------------------------------------------------------------------------
# Which wordings are listed, and for which Python versions
# ---------------------------------------------------------------------------


def test_the_catalog_is_read_as_the_installed_catalog_reads_it():
    rows = catalog._seed_rows("cpython")
    assert [
        (m.key, m.template, m.version_added, m.version_removed) for m in ENGLISH
    ] == [(r.key, r.template_en, r.version_added, r.version_removed) for r in rows]
    assert [[p.name for p in m.placeholders] for m in ENGLISH] == [
        [name for name, _ in r.placeholders] for r in rows
    ]


@pytest.mark.parametrize("minor", range(8, 20))
def test_the_wording_per_version_is_the_installed_catalogs(minor):
    """One rule, two implementations: pinned to the catalog's own on every version."""
    version = (3, minor)
    rows = catalog._seed_rows("cpython")
    expected = {
        key: (row.template_en, row.version_added)
        for key, row in catalog._applicable_rows(rows, version).items()
    }
    found = {}
    for key in {message.key for message in ENGLISH}:
        message = mt._applicable(ENGLISH, key, version)
        if message is not None:
            found[key] = (message.template, message.version_added)
    assert found == expected


def test_a_message_with_no_words_of_its_own_is_not_reviewable():
    hidden = [m for m in ENGLISH if not mt.reviewable(m)]
    assert hidden, "the catalog is expected to carry messages with no words"
    for message in hidden:
        assert not re.search(r"[^\W\d_]", PLACEHOLDER.sub("", message.template)), (
            message.key
        )
    for message in REVIEWABLE:
        assert re.search(r"[^\W\d_]", PLACEHOLDER.sub("", message.template)), (
            message.key
        )


def test_a_reworded_key_states_each_wordings_versions():
    by_key: dict[str, list[mt.EnglishMessage]] = {}
    for message in ENGLISH:
        by_key.setdefault(message.key, []).append(message)
    reworded = {key: found for key, found in by_key.items() if len(found) > 1}
    assert reworded, "the catalog is expected to carry at least one reworded key"
    for key, found in reworded.items():
        cells = [mt.applies_to(message, ENGLISH) for message in found]
        assert len(set(cells)) == len(cells), (key, cells)
        newest = max(found, key=lambda m: mt._version(m.version_added))
        assert mt.applies_to(newest, ENGLISH) == f"Python {newest.version_added}+"
        for message in found:
            if message is not newest:
                assert (
                    mt.applies_to(message, ENGLISH)
                    != f"Python {message.version_added}+"
                )


def test_applies_to_reads_both_ways_a_wording_ends():
    def message(added, removed=None):
        return mt.EnglishMessage("K.k", f"wording {added}", added, removed, ())

    assert mt.applies_to(message("3.10"), [message("3.10")]) == "Python 3.10+"
    old, new = message("3.10", "3.11"), message("3.11")
    assert mt.applies_to(old, [old, new]) == "Python 3.10 only"
    # No version_removed: the later wording still ends the earlier one.
    old, new = message("3.10"), message("3.13")
    assert mt.applies_to(old, [old, new]) == "Python 3.10 to 3.12"
    assert mt.applies_to(new, [old, new]) == "Python 3.13+"


@pytest.mark.parametrize("minor", range(9, 15))
def test_a_removed_wording_stops_at_the_version_that_removed_it(minor):
    """A wording removed with no later wording: the catalog has none today.

    The rule is pinned to the installed catalog's own on rows made for the
    case, on both sides of each boundary.
    """
    shapes = [
        ("Gone.away", "wording that goes away", "3.10", "3.12"),
        ("Gone.reworded", "first wording", "3.10", "3.12"),
        ("Gone.reworded", "second wording", "3.13", None),
        ("Gone.late", "late wording", "3.12", None),
    ]
    rows = [
        catalog._Row(key, template, "^$", added, removed, None, None, ())
        for key, template, added, removed in shapes
    ]
    messages = [
        mt.EnglishMessage(key, template, added, removed, ())
        for key, template, added, removed in shapes
    ]
    version = (3, minor)
    expected = {
        key: row.template_en
        for key, row in catalog._applicable_rows(rows, version).items()
    }
    found = {}
    for key in {message.key for message in messages}:
        message = mt._applicable(messages, key, version)
        if message is not None:
            found[key] = message.template
    assert found == expected
    if minor == 12:
        assert "Gone.away" not in found and "Gone.reworded" not in found
    if minor == 11:
        assert found["Gone.away"] == "wording that goes away"


def _layers(*files):
    return [(stem, {"messages": {"cpython": entries}}) for stem, entries in files]


def test_a_view_lists_only_what_an_install_would_use():
    english = [
        mt.EnglishMessage("A.plain", "plain words", "3.10", None, ()),
        mt.EnglishMessage(
            "A.named",
            "name '{name}' here",
            "3.10",
            None,
            (mt.Placeholder("name", "x", None),),
        ),
        mt.EnglishMessage("A.old", "old words", "3.10", "3.11", ()),
        mt.EnglishMessage("A.old", "new words", "3.11", None, ()),
        mt.EnglishMessage("A.empty", "", "3.10", None, ()),
        mt.EnglishMessage(
            "A.bare", "'{key}'", "3.10", None, (mt.Placeholder("key", "k", None),)
        ),
        mt.EnglishMessage("A.missing", "missing words", "3.10", None, ()),
        mt.EnglishMessage("A.stale", "stale words", "3.10", None, ()),
    ]

    def entry(text, template):
        return {"text": text, "src": message_fingerprint(template)}

    layers = _layers(
        (
            "3.10",
            {
                "A.plain": entry("mots simples", "plain words"),
                # A dropped name in braces: an install skips it, so it is not listed.
                "A.named": entry("nom ici", "name '{name}' here"),
                "A.old": entry("vieux mots", "old words"),
                "A.empty": entry("", ""),
                "A.bare": entry("'{key}'", "'{key}'"),
                "A.stale": entry("mots", "an earlier wording"),
            },
        ),
        ("3.11", {"A.old": entry("nouveaux mots", "new words")}),
    )
    review_text = {
        "placeholders": {"name": "A name."},
        "groups": [],
        "other_group": "Other",
    }
    view = mt.build_messages_view(
        "fr",
        pack_name="p",
        pack_version="0.0.1",
        python="3.11",
        layers=layers,
        english=english,
        review_text=review_text,
    )
    assert [(row.key, row.text, row.applies_to) for row in view.rows] == [
        ("A.plain", "mots simples", "Python 3.10+"),
        ("A.old", "vieux mots", "Python 3.10 only"),
        ("A.old", "nouveaux mots", "Python 3.11+"),
    ]
    assert view.lacking == (
        "A.named (Python 3.10)",
        "A.missing (Python 3.10)",
        "A.stale (Python 3.10)",
    )


# ---------------------------------------------------------------------------
# Cells
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("script", SCRIPT_SENTENCES)
def test_a_plain_sentence_is_written_byte_for_byte(script):
    sentence = SCRIPT_SENTENCES[script]
    assert not mt.needs_code_span(sentence)
    assert mt.sentence_cell(sentence) == sentence
    wrapped = mt.sentence_cell(sentence, rtl=True)
    assert wrapped == f'<div dir="rtl">{sentence}</div>'
    assert mt.read_sentence_cell(wrapped) == sentence


@pytest.mark.parametrize("script", SCRIPT_SENTENCES)
@pytest.mark.parametrize("active", MARKDOWN_ACTIVE + MARKDOWN_SEQUENCES)
@pytest.mark.parametrize("rtl", [False, True])
def test_a_sentence_markdown_would_alter_survives_in_a_code_span(script, active, rtl):
    """The fallback: injected into a real table row, the sentence reads back unchanged."""
    base = SCRIPT_SENTENCES[script]
    middle = base.index("{")
    for sentence in (
        f"{base} {active}",
        f"{active} {base}",
        f"{base[:middle]} {active} {base[middle:]}",
    ):
        assert mt.needs_code_span(sentence), sentence
        row = _row(text=sentence)
        rendered = mt.render_messages_template(_view([row], rtl=rtl), REVIEW_TEXT)
        line = next(
            line
            for line in rendered.splitlines()
            if line.startswith("| `NameError.not_defined`")
        )
        cells = _cells(line)
        assert len(cells) == 7, line
        cell = cells[2]
        assert "`" in cell, cell
        assert mt.read_sentence_cell(cell) == sentence
        assert mt.read_sentence_cell(cells[1]) == row.english


@pytest.mark.parametrize(
    "sentence", [" leading", "trailing ", "tab\there", "`", "``a`", "a|b|c"]
)
def test_odd_spacing_and_backticks_round_trip(sentence):
    assert mt.needs_code_span(sentence)
    for rtl in (False, True):
        assert mt.read_sentence_cell(mt.sentence_cell(sentence, rtl=rtl)) == sentence


def test_the_empty_right_to_left_answer_cell_reads_as_empty():
    assert mt.read_sentence_cell(mt.RTL_EMPTY) == ""
    assert mt.read_sentence_cell("") == ""


def test_real_names_in_braces_do_not_trigger_the_fallback():
    """Underscores inside a name (``{obj_type}``) are not emphasis."""
    for message in REVIEWABLE:
        if not mt.needs_code_span(message.template):
            continue
        # A catalog message that needs the fallback must really carry something active.
        assert mt._MARKDOWN_ACTIVE & set(
            message.template
        ) or mt._MARKDOWN_SEQUENCE.search(message.template), message.key
    assert not mt.needs_code_span("'{obj_type}' object has no attribute '{attr}'")


# ---------------------------------------------------------------------------
# Right to left
# ---------------------------------------------------------------------------


def test_a_right_to_left_view_wraps_sentences_and_prefills_answers():
    rows = [_row(text=SCRIPT_SENTENCES["vocalised Arabic"])]
    rendered = mt.render_messages_template(
        _view(rows, code="ar", bcp47="ar", name="Arabic", rtl=True), REVIEW_TEXT
    )
    assert "## Right to left" in rendered
    line = next(
        line for line in rendered.splitlines() if line.startswith("| `NameError")
    )
    cells = _cells(line)
    assert cells[1] == rows[0].english
    assert cells[2] == f'<div dir="rtl">{rows[0].text}</div>'
    assert cells[4] == UNANSWERED
    assert cells[5] == '<div dir="rtl"> </div>'
    assert "| --- | --- | ---: | --- | :---: | ---: | --- |" in rendered


def test_a_left_to_right_view_carries_no_direction_markup():
    rendered = mt.render_messages_template(_view([_row()]), REVIEW_TEXT)
    assert "dir=" not in rendered
    assert "## Right to left" not in rendered
    line = next(
        line for line in rendered.splitlines() if line.startswith("| `NameError")
    )
    assert _cells(line)[5] == ""


def test_a_template_never_carries_a_hidden_direction_character():
    for rtl in (False, True):
        rendered = mt.render_messages_template(_view([_row()], rtl=rtl), REVIEW_TEXT)
        assert not [ch for ch in rendered if ord(ch) in FORBIDDEN_BIDI]


# ---------------------------------------------------------------------------
# The names in braces, and the groups
# ---------------------------------------------------------------------------


def _used_descriptions() -> tuple[set[str], set[tuple[str, str]]]:
    general: set[str] = set()
    special: set[tuple[str, str]] = set()
    overrides = REVIEW_TEXT["placeholders_by_message"]
    for message in REVIEWABLE:
        for placeholder in message.placeholders:
            if placeholder.name in overrides.get(message.key, {}):
                special.add((message.key, placeholder.name))
            else:
                general.add(placeholder.name)
    return general, special


def test_every_name_in_braces_has_a_description():
    general, _ = _used_descriptions()
    missing = sorted(general - set(REVIEW_TEXT["placeholders"]))
    assert not missing, (
        f"names in braces with no description in messages_review.json: {missing}"
    )


def test_every_description_is_used():
    general, special = _used_descriptions()
    unused = sorted(set(REVIEW_TEXT["placeholders"]) - general)
    assert not unused, f"descriptions in messages_review.json no message uses: {unused}"
    declared = {
        (key, name)
        for key, names in REVIEW_TEXT["placeholders_by_message"].items()
        for name in names
    }
    assert declared == special, (
        f"overrides no message uses: {sorted(declared - special)}"
    )


def test_a_name_without_a_description_stops_the_render_by_name():
    row = _row(
        english="value '{mystery}' here",
        text="valeur '{mystery}' ici",
        placeholders=(mt.Placeholder("mystery", "x", None),),
    )
    with pytest.raises(KeyError, match=r"\{mystery\}.*NameError\.not_defined"):
        mt.render_messages_template(_view([row]), REVIEW_TEXT)


def test_a_name_with_two_meanings_gets_two_adjacent_rows():
    rows = [
        _row(
            key="traceback.frame",
            english='File "{file}", line {line}, in {name}',
            text='Fichier "{file}", ligne {line}, dans {name}',
            placeholders=(
                mt.Placeholder("file", "example.py", None),
                mt.Placeholder("line", "7", "line"),
                mt.Placeholder("name", "<module>", None),
            ),
        ),
        _row(),
        _row(
            key="NameError.other", placeholders=(mt.Placeholder("name", "valor", None),)
        ),
    ]
    slots = mt.placeholder_slots(rows, REVIEW_TEXT)
    assert [(slot.name, slot.only_in, slot.messages) for slot in slots] == [
        ("file", None, 1),
        ("line", None, 1),
        ("name", "traceback.frame", 1),
        ("name", None, 2),
    ]
    assert slots[2].meaning.startswith("In `traceback.frame`: ")
    assert slots[3].meaning.startswith("Everywhere else: ")
    assert slots[3].examples == ("contador", "valor")
    assert not slots[0].meaning.startswith(("In `", "Everywhere else"))


def test_every_group_is_used_and_no_prefix_is_listed_twice():
    prefixes = [
        prefix for group in REVIEW_TEXT["groups"] for prefix in group["prefixes"]
    ]
    assert len(prefixes) == len(set(prefixes))
    used = {message.key.split(".", 1)[0] for message in ENGLISH}
    unused = sorted(set(prefixes) - used)
    assert not unused, (
        f"group prefixes in messages_review.json no message has: {unused}"
    )
    titles = [group["title"] for group in REVIEW_TEXT["groups"]]
    assert len(titles) == len(set(titles)) and REVIEW_TEXT["other_group"] not in titles


def test_every_message_is_listed_in_the_table_its_key_names():
    """Placement is the part of the key before the first dot, and nothing else."""
    title_of = {
        prefix: (position, group["title"])
        for position, group in enumerate(REVIEW_TEXT["groups"])
        for prefix in group["prefixes"]
    }
    last = (len(REVIEW_TEXT["groups"]), REVIEW_TEXT["other_group"])
    for message in ENGLISH:
        prefix = message.key.split(".", 1)[0]
        assert mt.group_of(message.key, REVIEW_TEXT) == title_of.get(prefix, last), (
            message.key
        )
    assert len({mt.group_of(m.key, REVIEW_TEXT) for m in REVIEWABLE}) > 2


def test_a_key_no_group_names_lands_in_the_last_table():
    position, title = mt.group_of("BrandNewError.something", REVIEW_TEXT)
    assert (position, title) == (len(REVIEW_TEXT["groups"]), REVIEW_TEXT["other_group"])
    assert mt.group_of("traceback.frame", REVIEW_TEXT)[0] == 0


# ---------------------------------------------------------------------------
# Punctuation
# ---------------------------------------------------------------------------


def _marks(pairs):
    rows = [
        _row(key=f"K.k{n}", english=en, text=text) for n, (en, text) in enumerate(pairs)
    ]
    return {role: local for role, _, local in mt.sentence_marks(rows)}


def test_marks_follow_the_packs_own_sentences():
    marks = _marks(
        [
            ('File "{file}", line {line}', 'الملف "{file}"، السطر {line}'),
            ("not allowed; use another", "غير مسموح؛ استخدم غيره"),
            ("Did you mean: '{suggestion}'?", "هل تقصد: '{suggestion}'؟"),
            ("not defined. Try again", "غير معرف. حاول مجددا"),
        ]
    )
    assert marks == {
        "Comma": ("\u060c",),
        "Semicolon": ("\u061b",),
        "Question mark": ("\u061f",),
        "Full stop": (".",),
        "Colon": (":",),
    }


def test_a_mark_borrowed_for_questions_is_not_counted_as_itself():
    """Greek ends a question with ``;`` and writes its semicolon as a raised point."""
    marks = _marks(
        [
            ("Did you mean: '{suggestion}'?", "Μήπως εννοούσατε: '{suggestion}';"),
            ("not allowed; use another", "δεν επιτρέπεται· χρησιμοποιήστε άλλο"),
        ]
    )
    assert marks["Question mark"] == (";",)
    assert marks["Semicolon"] == ("\u00b7",)


def test_marks_that_are_code_are_not_sentence_marks():
    marks = _marks(
        [
            ("expected ':'", "ต้องมี ':'"),
            ("Did you mean print(...)?", "คุณหมายถึง print(...) หรือเปล่า?"),
            ("Did you mean: 'self.{name}'?", "คุณหมายถึง 'self.{name}' หรือเปล่า?"),
            ("not defined. Try again", "ยังไม่ได้กำหนด ลองอีกครั้ง"),
        ]
    )
    assert marks["Full stop"] == ()
    assert marks["Colon"] == ()
    assert marks["Question mark"] == ("?",)


def test_a_role_the_english_never_uses_has_no_row():
    assert _marks([("plain words", "mots simples, vraiment")]) == {}


# ---------------------------------------------------------------------------
# The legend and the digest
# ---------------------------------------------------------------------------


def test_the_legend_shows_the_words_reviews_signs():
    rendered = mt.render_messages_template(_view([_row()]), REVIEW_TEXT)
    legend = rendered.split("## How to answer")[1].split("##")[0]
    for tag, sign in RESPONSES.items():
        assert f"| {sign} | {tag} |" in legend
    assert f"| {UNANSWERED} | not answered |" in legend


def test_the_legend_refuses_to_drift_from_the_parsers_tags(monkeypatch):
    monkeypatch.setattr(mt, "_LEGEND", {"endorse": ("x", "y")})
    with pytest.raises(ValueError, match="differ from the parser's"):
        mt.render_messages_template(_view([_row()]), REVIEW_TEXT)


@pytest.mark.parametrize(
    "change",
    [
        {"text": "le nom '{name}' est inconnu"},
        {"src": "0" * 12},
        {"english": "name '{name}' is unknown"},
        {"status": "reviewed"},
        {"version_removed": "3.12"},
        {"placeholders": (mt.Placeholder("name", "total", None),)},
        {"placeholders": (mt.Placeholder("name", "contador", "count"),)},
    ],
    ids=lambda change: next(iter(change)),
)
def test_the_digest_moves_with_everything_a_row_shows(change):
    before = _view([_row()]).digest
    assert re.fullmatch(r"[0-9a-f]{12}", before)
    assert _view([_row(**change)]).digest != before


def test_the_digest_ignores_what_no_row_shows():
    assert (
        _view([_row()]).digest == _view([_row(group="Elsewhere")], name="Other").digest
    )


def test_the_review_text_file_is_plain_json_with_the_expected_parts():
    data = json.loads(mt.REVIEW_TEXT_PATH.read_text(encoding="utf-8"))
    assert {"placeholders", "placeholders_by_message", "groups", "other_group"} <= set(
        data
    )
    for text in data["placeholders"].values():
        assert text.endswith(".") and "\u2014" not in text
