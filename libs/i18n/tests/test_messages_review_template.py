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
        (lambda line: line.replace(" code=fr", " code=fr note=mine"), "carries note"),
        (lambda line: line.replace(" code=fr", " code=fr mine"), "not a name=value"),
        (lambda line: line.replace(" code=fr", " code=fr =x"), "not a name=value"),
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


#: The Python versions a pack has a version file for today.
KNOWN = ["3.10", "3.11", "3.12", "3.13", "3.14", "3.15"]

#: ``(added, removed)`` per wording of one key, with the label each must get.
VERSION_SHAPES = {
    "one wording": ([("3.10", None)], ["Python 3.10+"]),
    "reworded, with a removal": (
        [("3.10", "3.11"), ("3.11", None)],
        ["Python 3.10 only", "Python 3.11+"],
    ),
    "reworded, no removal": (
        [("3.10", None), ("3.13", None)],
        ["Python 3.10 to 3.12", "Python 3.13+"],
    ),
    "comes back after a temporary rewording": (
        [("3.10", None), ("3.11", "3.12")],
        ["Python 3.10, 3.12+", "Python 3.11 only"],
    ),
    "removed at 4.0": ([("3.10", "4.0")], ["Python 3.10 to 3.15"]),
    "removed, nothing after it": ([("3.10", "3.12")], ["Python 3.10 to 3.11"]),
    "reworded after the newest known version": (
        [("3.10", None), ("3.17", None)],
        ["Python 3.10 to 3.15", ""],
    ),
    "added after the oldest known version": ([("3.13", None)], ["Python 3.13+"]),
    "added before the oldest known version": ([("3.8", None)], ["Python 3.10+"]),
    "two temporary rewordings": (
        [("3.10", None), ("3.11", "3.12"), ("3.13", "3.14")],
        ["Python 3.10, 3.12, 3.14+", "Python 3.11 only", "Python 3.13 only"],
    ),
}


def _versions_a_label_names(label: str, known: list[str]) -> set[str]:
    """The known versions an ``Applies to`` label says print the wording."""
    if not label:
        return set()
    assert label.startswith("Python "), label
    body = label[len("Python ") :]
    if body.endswith(" only"):
        return {body[: -len(" only")]}
    named: set[str] = set()
    for piece in body.split(", "):
        if piece.endswith("+"):
            first = mt._version(piece[:-1])
            named |= {v for v in known if mt._version(v) >= first}
        elif " to " in piece:
            first, last = (mt._version(part) for part in piece.split(" to "))
            named |= {v for v in known if first <= mt._version(v) <= last}
        else:
            named.add(piece)
    assert named <= set(known), label
    return named


@pytest.mark.parametrize("shape", VERSION_SHAPES)
def test_the_label_and_the_wording_per_version_never_disagree(shape):
    """One walk, three readers: the label, ``_applicable`` and the installed catalog."""
    bounds, labels = VERSION_SHAPES[shape]
    messages = [
        mt.EnglishMessage("K.k", f"wording {index}", added, removed, ())
        for index, (added, removed) in enumerate(bounds)
    ]
    rows = [
        catalog._Row(
            "K.k", m.template, "^$", m.version_added, m.version_removed, None, None, ()
        )
        for m in messages
    ]
    found = [mt.applies_to(message, messages, KNOWN) for message in messages]
    assert found == labels
    for message, label in zip(messages, found, strict=True):
        installed = {
            version
            for version in KNOWN
            if (row := catalog._applicable_rows(rows, mt._version(version)).get("K.k"))
            is not None
            and row.template_en == message.template
        }
        walked = {
            version
            for version in KNOWN
            if mt._applicable(messages, "K.k", mt._version(version)) is message
        }
        assert _versions_a_label_names(label, KNOWN) == walked == installed, label
        if label.endswith("+"):
            # An open end is a promise about every later Python the catalog knows of.
            for later in ((3, 16), (3, 99), (4, 0), (9, 0)):
                assert mt._applicable(messages, "K.k", later) is message, (label, later)
        assert "-" not in label, label


def test_every_catalog_wording_is_labelled_by_the_walk():
    labels: dict[str, list[str]] = {}
    for message in REVIEWABLE:
        label = mt.applies_to(message, ENGLISH, KNOWN)
        walked = {
            version
            for version in KNOWN
            if mt._applicable(ENGLISH, message.key, mt._version(version)) is message
        }
        assert _versions_a_label_names(label, KNOWN) == walked, message.key
        labels.setdefault(message.key, []).append(label)
    reworded = {key: found for key, found in labels.items() if len(found) > 1}
    assert reworded, "the catalog is expected to carry at least one reworded key"
    for key, found in reworded.items():
        assert len(set(found)) == len(found), (key, found)


def test_the_order_the_versions_are_given_in_does_not_matter():
    old = mt.EnglishMessage("K.k", "old", "3.10", "3.11", ())
    new = mt.EnglishMessage("K.k", "new", "3.11", None, ())
    assert mt.applies_to(old, [old, new], list(reversed(KNOWN))) == "Python 3.10 only"
    assert mt.applies_to(new, [new, old], ["3.9", "3.10", "3.11"]) == "Python 3.11+"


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
    assert [item.split(": ", 1)[0] for item in view.lacking] == [
        "A.named (Python 3.10)",
        "A.missing (Python 3.10)",
        "A.stale (Python 3.10)",
    ]
    named, missing, stale = (item.split(": ", 1)[1] for item in view.lacking)
    assert named.startswith("3.10.yml: ") and "name" in named
    assert missing == "the pack has no entry"
    assert stale.startswith("3.10.yml: ") and "src" in stale


def _small_view(layers, english):
    return mt.build_messages_view(
        "fr",
        pack_name="p",
        pack_version="0.0.1",
        python="3.12",
        layers=layers,
        english=english,
        review_text={
            "placeholders": {"name": "A name."},
            "groups": [],
            "other_group": "Other",
        },
    )


def _entry(text, template):
    return {"text": text, "src": message_fingerprint(template)}


def test_a_pack_with_no_messages_lists_nothing_and_lacks_nothing():
    english = [mt.EnglishMessage("A.plain", "plain words", "3.10", None, ())]
    for layers in (
        [("3.10", {"keywords": {"if": "si"}}), ("3.11", {})],
        [("3.10", {"messages": {}}), ("3.11", {"messages": {"cpython": {}}})],
        [("3.10", {"messages": {"v8": {"A.plain": _entry("mots", "plain words")}}})],
    ):
        view = _small_view(layers, english)
        assert view.rows == () and view.lacking == ()
    # One entry is enough for every other reviewable wording to be owed.
    english.append(mt.EnglishMessage("A.other", "other words", "3.10", None, ()))
    view = _small_view(
        _layers(("3.10", {"A.plain": _entry("mots", "plain words")})), english
    )
    assert [row.key for row in view.rows] == ["A.plain"]
    assert view.lacking == ("A.other (Python 3.10): the pack has no entry",)


@pytest.mark.parametrize("codepoint", sorted(FORBIDDEN_BIDI))
@pytest.mark.parametrize("script", ["vocalised Arabic", "pointed Hebrew", "Devanagari"])
def test_a_sentence_with_a_hidden_direction_character_is_refused(codepoint, script):
    english = [
        mt.EnglishMessage(
            "NameError.not_defined",
            "name '{name}' is not defined",
            "3.10",
            None,
            (mt.Placeholder("name", "x", None),),
        ),
        mt.EnglishMessage("A.plain", "plain words", "3.10", None, ()),
    ]
    sentence = SCRIPT_SENTENCES[script]
    middle = sentence.index("{")
    hidden = sentence[:middle] + chr(codepoint) + sentence[middle:]
    view = _small_view(
        _layers(
            (
                "3.10",
                {
                    "NameError.not_defined": _entry(
                        hidden, "name '{name}' is not defined"
                    ),
                    "A.plain": _entry("mots simples", "plain words"),
                },
            )
        ),
        english,
    )
    assert [row.key for row in view.rows] == ["A.plain"]
    (problem,) = view.lacking
    assert problem.startswith("NameError.not_defined (Python 3.10): 3.10.yml: ")
    assert f"U+{codepoint:04X}" in problem
    assert not [ch for ch in problem if ord(ch) in FORBIDDEN_BIDI]


@pytest.mark.parametrize(
    "sentence",
    [
        SCRIPT_SENTENCES["Sinhala with ZWJ"],
        "نام '{name}' تعریف نمی\u200cشود",
        "'{name}' ಹೆಸರು ವ್ಯಾಖ್ಯಾನಿಸಲಾಗಿಲ್ಲ ರ\u200d್ಯ",
    ],
)
def test_joiners_are_not_direction_characters(sentence):
    """ZWJ and ZWNJ spell words in Sinhala, Kannada, Telugu and Persian."""
    assert "\u200d" in sentence or "\u200c" in sentence
    english = [
        mt.EnglishMessage(
            "NameError.not_defined",
            "name '{name}' is not defined",
            "3.10",
            None,
            (mt.Placeholder("name", "x", None),),
        )
    ]
    view = _small_view(
        _layers(
            ("3.10", {"NameError.not_defined": _entry(sentence, english[0].template)})
        ),
        english,
    )
    assert view.lacking == ()
    assert [row.text for row in view.rows] == [sentence]


def test_a_wording_no_version_file_serves_is_named_and_not_owed():
    english = [
        mt.EnglishMessage("A.plain", "plain words", "3.10", None, ()),
        mt.EnglishMessage("A.future", "future words", "3.17", None, ()),
        mt.EnglishMessage("A.reworded", "words now", "3.10", None, ()),
        mt.EnglishMessage("A.reworded", "words later", "3.13", None, ()),
        mt.EnglishMessage("A.past", "past words", "3.8", "3.10", ()),
        mt.EnglishMessage("A.silent", "", "3.17", None, ()),
    ]
    files = [
        (
            "3.10",
            {
                "A.plain": _entry("mots simples", "plain words"),
                "A.reworded": _entry("mots", "words now"),
            },
        ),
        ("3.12", {}),
    ]
    view = _small_view(_layers(*files), english)
    assert [row.key for row in view.rows] == ["A.plain", "A.reworded"]
    assert view.lacking == ()
    assert view.unserved == (
        "A.future (Python 3.17)",
        "A.reworded (Python 3.13)",
        "A.past (Python 3.8)",
    )
    # Once a version file serves the Python that prints it, the sentence is owed.
    view = _small_view(_layers(*files, ("3.17", {})), english)
    assert view.unserved == ("A.past (Python 3.8)",)
    assert [item.split(": ", 1)[0] for item in view.lacking] == [
        "A.future (Python 3.17)",
        "A.reworded (Python 3.13)",
    ]
    # A pack with no messages owes nothing and is told nothing.
    assert _small_view([("3.10", {}), ("3.12", {})], english).unserved == ()


#: Version files that break "one sentence per wording", and what must be named.
BROKEN_VERSION_FILES = {
    "a later file carries another sentence": (
        [
            ("3.10", {"A.plain": _entry("mots simples", "plain words")}),
            ("3.11", {}),
            ("3.12", {"A.plain": _entry("mots tout simples", "plain words")}),
        ],
        ["3.12.yml", "3.10.yml", "Python 3.12", "Python 3.10"],
    ),
    "a later file carries the same sentence with another status": (
        [
            ("3.10", {"A.plain": _entry("mots simples", "plain words")}),
            (
                "3.11",
                {
                    "A.plain": {
                        **_entry("mots simples", "plain words"),
                        "status": "reviewed",
                    }
                },
            ),
        ],
        ["3.11.yml", "3.10.yml"],
    ),
    "the sentence first appears in a later file": (
        [
            ("3.10", {"A.other": _entry("autres mots", "other words")}),
            ("3.11", {}),
            ("3.12", {"A.plain": _entry("mots simples", "plain words")}),
        ],
        ["first appears in 3.12.yml", "starts at 3.10.yml"],
    ),
    "a later file carries an entry for another wording": (
        [
            ("3.10", {"A.plain": _entry("mots simples", "plain words")}),
            ("3.11", {"A.plain": _entry("mots", "an earlier wording")}),
        ],
        ["3.11.yml", "3.10.yml"],
    ),
}


@pytest.mark.parametrize("case", BROKEN_VERSION_FILES)
def test_version_files_that_disagree_about_a_sentence_are_named(case):
    files, named = BROKEN_VERSION_FILES[case]
    english = [
        mt.EnglishMessage("A.plain", "plain words", "3.10", None, ()),
        mt.EnglishMessage("A.other", "other words", "3.10", None, ()),
    ]
    view = _small_view(_layers(*files), english)
    assert "A.plain" not in [row.key for row in view.rows]
    problem = next(item for item in view.lacking if item.startswith("A.plain "))
    for part in named:
        assert part in problem, (part, problem)


def test_version_files_that_agree_list_the_sentence_once():
    english = [
        mt.EnglishMessage("A.plain", "plain words", "3.10", None, ()),
        mt.EnglishMessage("A.back", "first words", "3.10", None, ()),
        mt.EnglishMessage("A.back", "passing words", "3.11", "3.12", ()),
    ]
    first, passing = (
        _entry("premiers mots", "first words"),
        _entry("mots de passage", "passing words"),
    )
    files = [
        ("3.10", {"A.plain": _entry("mots simples", "plain words"), "A.back": first}),
        ("3.11", {"A.back": passing}),
        # A later file may repeat an entry, and must when the wording comes back.
        (
            "3.12",
            {"A.plain": _entry("mots simples", "plain words"), "A.back": dict(first)},
        ),
    ]
    # The order the files are given in is not the order they are read in.
    for layers in (_layers(*files), _layers(*reversed(files))):
        view = _small_view(layers, english)
        assert view.lacking == ()
        assert [(row.key, row.text, row.applies_to) for row in view.rows] == [
            ("A.plain", "mots simples", "Python 3.10+"),
            ("A.back", "premiers mots", "Python 3.10, 3.12+"),
            ("A.back", "mots de passage", "Python 3.11 only"),
        ]
    # Without the repeat, Python 3.12 would read the passing wording's entry.
    files[2] = ("3.12", {})
    view = _small_view(_layers(*files), english)
    (problem,) = view.lacking
    assert problem.startswith("A.back (Python 3.10): ")
    assert "3.11.yml" in problem and "3.10.yml" in problem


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


#: Texts whose cells are easy to confuse: spaces and backticks at the edges.
ODD_SENTENCES = [
    " leading",
    "trailing ",
    " both ",
    "  two each  ",
    "tab\there",
    "`",
    "``a`",
    "`a`",
    " `a` ",
    "  `a`  ",
    "` a `",
    " `a`",
    "`a` ",
    "a|b|c",
    "a\\|b",
    "|",
    " ",
    "  ",
    "\\",
]


@pytest.mark.parametrize("sentence", ODD_SENTENCES)
def test_odd_spacing_and_backticks_round_trip(sentence):
    assert mt.needs_code_span(sentence)
    for rtl in (False, True):
        cell = mt.sentence_cell(sentence, rtl=rtl)
        assert mt.read_sentence_cell(cell) == sentence
        # Through a real table row too: the cell is found between unescaped pipes.
        assert mt.read_sentence_cell(_cells(f"| k | {cell} | x |")[1]) == sentence


def test_no_two_sentences_share_a_cell():
    for rtl in (False, True):
        cells = [mt.sentence_cell(sentence, rtl=rtl) for sentence in ODD_SENTENCES]
        assert len(set(cells)) == len(ODD_SENTENCES), sorted(cells)


def test_a_line_break_is_refused_by_name():
    for sentence in ("two\nlines", "two\rlines"):
        with pytest.raises(ValueError, match="line break"):
            mt.sentence_cell(sentence)


def test_the_empty_right_to_left_answer_cell_reads_as_empty():
    assert mt.read_sentence_cell(mt.RTL_EMPTY) == ""
    assert mt.read_sentence_cell("") == ""


def test_real_names_in_braces_do_not_trigger_the_fallback():
    """Underscores inside a name (``{obj_type}``) are not emphasis."""
    underscored = [
        message
        for message in REVIEWABLE
        if any("_" in placeholder.name for placeholder in message.placeholders)
    ]
    assert underscored, "the catalog is expected to carry a name with an underscore"
    for message in REVIEWABLE:
        # A name in braces never decides: the answer is the same with a plain
        # word in its place.
        plain = PLACEHOLDER.sub("x", message.template)
        assert mt.needs_code_span(message.template) == mt.needs_code_span(plain), (
            message.key
        )
    assert not mt.needs_code_span("'{obj_type}' object has no attribute '{attr}'")
    assert not mt.needs_code_span("snake_case stays plain")
    assert mt.needs_code_span("_emphasis_ does not")
    assert mt.needs_code_span("trailing_ does not")


#: Two letters of a script, by the Unicode version that added it. Python 3.10
#: carries Unicode 13 and Python 3.13 carries 15.1, so a rule that asks the
#: interpreter what a letter is answers differently for the newer ones.
LETTERS_BY_UNICODE_AGE = {
    "Devanagari (1.1)": "\u0928\u092e",
    "Sinhala (3.0)": "\u0db1\u0db8",
    "Thai (1.1)": "\u0e0a\u0e37",
    "CJK (1.1)": "\u540d\u79f0",
    "Hebrew with a point (1.1)": "\u05e9\u05c1",
    "Arabic with a vowel (1.1)": "\u0633\u0652",
    "Adlam (9.0)": "\U0001e900\U0001e922",
    "Toto (14.0)": "\U0001e290\U0001e291",
    "Kawi (15.0)": "\U00011f04\U00011f05",
    "Garay (16.0)": "\U00010d50\U00010d51",
}


@pytest.mark.parametrize("script", LETTERS_BY_UNICODE_AGE)
def test_the_code_span_decision_does_not_depend_on_the_interpreter(script):
    """An underscore beside a letter of any script is decided the same way everywhere."""
    first, second = LETTERS_BY_UNICODE_AGE[script]
    joined = f"{first}{second}_{second}{first} '{{name}}'"
    assert mt.needs_code_span(joined), script
    assert mt.read_sentence_cell(mt.sentence_cell(joined)) == joined
    # Without the underscore the same letters are plain text, byte for byte.
    plain = f"{first}{second} {second}{first} '{{name}}'"
    assert not mt.needs_code_span(plain), script
    assert mt.sentence_cell(plain) == plain


def test_the_code_span_rule_reads_no_unicode_table():
    """Every character and sequence the rule tests is ASCII."""
    assert all(ord(ch) < 128 for ch in mt._MARKDOWN_ACTIVE)
    pattern = mt._MARKDOWN_SEQUENCE.pattern
    assert pattern.isascii()
    for table_lookup in ("\\w", "\\W", "\\d", "\\s", "\\b"):
        assert table_lookup not in pattern, table_lookup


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
    row = f"ar {cells[0]}"
    assert cells[1] == rows[0].english, f"{row}: the English is not as stored"
    assert cells[2] == f'<div dir="rtl">{rows[0].text}</div>', (
        f"{row}: the Arabic sentence is not wrapped: {cells[2]!r}"
    )
    assert cells[4] == UNANSWERED, f"{row}: Response starts as {cells[4]!r}"
    assert cells[5] == '<div dir="rtl"> </div>', (
        f"{row}: the answer cell does not start as an empty pair: {cells[5]!r}"
    )
    assert "| --- | --- | ---: | --- | :---: | ---: | --- |" in rendered, (
        "ar: the Arabic and answer columns are not right-aligned"
    )


def test_a_left_to_right_view_carries_no_direction_markup():
    rendered = mt.render_messages_template(_view([_row()]), REVIEW_TEXT)
    marked = [
        (number, line[:60])
        for number, line in enumerate(rendered.splitlines(), 1)
        if "dir=" in line
    ]
    assert not marked, f"fr: direction markup on line {marked[0][0]}: {marked[0][1]}"
    assert "## Right to left" not in rendered, "fr: a Right to left section"
    line = next(
        line for line in rendered.splitlines() if line.startswith("| `NameError")
    )
    cells = _cells(line)
    assert cells[5] == "", f"fr {cells[0]}: the answer cell starts as {cells[5]!r}"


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


@pytest.mark.parametrize("example", ["|", "a|b", "`|`", "x | y", " | "])
def test_an_example_with_a_pipe_stays_in_its_cell(example):
    rows = [
        _row(placeholders=(mt.Placeholder("name", example, None),)),
        _row(
            key="NameError.other", placeholders=(mt.Placeholder("name", "valor", None),)
        ),
    ]
    rendered = mt.render_messages_template(_view(rows), REVIEW_TEXT)
    section = rendered.split("## The names in braces", 1)[1].split("\n## ", 1)[0]
    table = [line for line in section.splitlines() if line.startswith("|")]
    assert len(table) == 3
    assert all(len(_cells(line)) == 4 for line in table), table
    shown = _cells(table[2])[2]
    first, second = shown.rsplit(", ", 1)
    assert mt.read_sentence_cell(first) == example
    assert mt.read_sentence_cell(second) == "valor"


def test_every_table_of_a_template_keeps_its_cell_count():
    rows = [_row(), _row(key="traceback.frame", text="a | b", english="c | d")]
    for rtl in (False, True):
        rendered = mt.render_messages_template(_view(rows, rtl=rtl), REVIEW_TEXT)
        width = 0
        for line in rendered.splitlines():
            if not line.startswith("|"):
                width = 0
                continue
            width = width or len(_cells(line))
            assert len(_cells(line)) == width, line
        assert width == 7, (
            f"rtl={rtl}: the file should end on a message table of 7 cells, "
            f"and its last table has {width}"
        )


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
        {"key": "NameError.other"},
        {"version_added": "3.11"},
        {"version_removed": "3.12"},
        {"placeholders": (mt.Placeholder("name", "total", None),)},
        {"placeholders": (mt.Placeholder("name", "contador", "count"),)},
    ],
    ids=lambda change: next(iter(change)),
)
def test_the_digest_moves_with_everything_a_row_shows(change):
    before = _view([_row()]).digest
    assert re.fullmatch(r"[0-9a-f]{12}", before)
    changed = next(iter(change))
    assert _view([_row(**change)]).digest != before, (
        f"the digest stayed {before} when {changed} of a row changed"
    )


def test_the_digest_ignores_what_no_row_shows():
    assert (
        _view([_row()]).digest == _view([_row(group="Elsewhere")], name="Other").digest
    )


def test_the_public_names_are_exported():
    exported = set(mt.__all__)
    assert len(exported) == len(mt.__all__)
    for name in exported:
        assert hasattr(mt, name), name
    defined_here = {
        name
        for name, value in vars(mt).items()
        if not name.startswith("_")
        and getattr(value, "__module__", None) == mt.__name__
    }
    assert defined_here <= exported, sorted(defined_here - exported)
    assert {"PlaceholderSlot", "RTL_EMPTY"} <= exported


def test_the_review_text_file_is_plain_json_with_the_expected_parts():
    data = json.loads(mt.REVIEW_TEXT_PATH.read_text(encoding="utf-8"))
    assert {"placeholders", "placeholders_by_message", "groups", "other_group"} <= set(
        data
    )
    overrides = [
        text
        for names in data["placeholders_by_message"].values()
        for text in names.values()
    ]
    assert overrides, "the file is expected to carry at least one override"
    for text in [*data["placeholders"].values(), *overrides]:
        assert isinstance(text, str) and text.strip() == text
        assert text[:1].isupper() and text.endswith("."), text
        assert "\u2014" not in text and "|" not in text and "\n" not in text, text
        assert not [ch for ch in text if ord(ch) in FORBIDDEN_BIDI], text
    for key, names in data["placeholders_by_message"].items():
        assert any(message.key == key for message in ENGLISH), key
        assert names, key
