"""``migrate_text``: what moves between two releases of a pack's words, and what never does (CORE-1893).

Each case makes a second release from a real pack by giving the keyword
``in`` a longer word, read from the pack's own table, and moves a small
program between the two. Pointed Hebrew carries combining marks and runs on
every supported Python.
"""

from __future__ import annotations

import dataclasses
import sys

import pytest

from legesher_core import TokenTranslator
from legesher_core import migration
from legesher_core.migration import migrate_text, suggest_name
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader

RUNNING = f"{sys.version_info.major}.{sys.version_info.minor}"
LANGUAGE = "he" if "he" in get_active_language_codes() else "sv"


@pytest.fixture(scope="module")
def releases() -> tuple[TokenTranslator, TokenTranslator, str, str]:
    pack = LanguagePackLoader().load(LANGUAGE, "python", RUNNING)
    old_word = pack.keywords["in"]
    new_word = old_word + old_word
    changed = dataclasses.replace(pack, keywords={**pack.keywords, "in": new_word})
    return (
        TokenTranslator.from_pack(pack, RUNNING),
        TokenTranslator.from_pack(changed, RUNNING),
        old_word,
        new_word,
    )


def localize(translator: TokenTranslator, english: str) -> str:
    text = translator.translate_code(english)
    assert isinstance(text, str)
    return text


def test_only_the_changed_word_moves(releases):
    old, new, old_word, new_word = releases
    english = (
        '"""Count in a list: for, in, not stay as prose."""\n'
        "def count(items):  # in a comment\n"
        '    label = "in"\n'
        "    return sum(1 for item in items)\n"
    )
    stored = localize(old, english)
    moved = migrate_text(stored, old, new)
    assert moved.ok and moved.words_changed == 1
    assert moved.text == stored.replace(f" {old_word} items", f" {new_word} items")
    assert '"""Count in a list: for, in, not stay as prose."""' in moved.text
    assert "# in a comment" in moved.text and 'label = "in"' in moved.text


def test_line_endings_tabs_and_continuations_survive(releases):
    old, new, old_word, new_word = releases
    stored = localize(old, "if 1 in [1]:\n\tx = (1 +\n\t     2)\n").replace(
        "\n", "\r\n"
    )
    stored = stored.replace("(1 +", "(1 + \\\r\n     0 +")
    moved = migrate_text(stored, old, new)
    assert moved.ok, moved.conflicts or moved.unreadable
    assert moved.text == stored.replace(f" {old_word} ", f" {new_word} ")


def test_an_english_word_in_the_file_is_left_as_written(releases):
    """A stray English keyword is the filter's to normalize, never this."""
    old, new, _old_word, _new_word = releases
    stored = localize(old, "x = 1 in [1]\n") + "y = 2 if x else 3\n"
    moved = migrate_text(stored, old, new)
    assert moved.ok
    assert moved.text.endswith("y = 2 if x else 3\n")


def test_a_name_spelled_like_the_new_word_is_a_conflict(releases):
    old, new, old_word, new_word = releases
    stored = localize(old, f"{new_word} = [1]\nprint(1 in {new_word})\n")
    moved = migrate_text(stored, old, new)
    assert not moved.ok
    assert moved.text == stored
    assert [(c.name, c.reads_as, c.line) for c in moved.conflicts] == [
        (new_word, "in", 1),
        (new_word, "in", 2),
    ]
    assert moved.conflicts[0].suggestion == f"{new_word}_"


def test_a_file_that_does_not_read_with_the_old_words_is_unreadable(releases):
    old, new, _old_word, new_word = releases
    stored = localize(new, "x = 1 in [1]\n")
    moved = migrate_text(stored, old, new)
    assert moved.unreadable is not None and moved.text == stored


def test_a_reading_that_changes_where_no_name_lines_up_is_still_a_conflict(
    releases, monkeypatch
):
    """The whole-text check behind the per-name one: tokens that do not line
    up after the move still cannot hide a changed reading."""
    old, new, old_word, new_word = releases
    stored = localize(old, f"{new_word} = 1\n")
    real = migration._tokens
    calls = []

    def fourth_fails(text):
        calls.append(text)
        return None if len(calls) == 4 else real(text)

    monkeypatch.setattr(migration, "_tokens", fourth_fails)
    moved = migrate_text(stored, old, new)
    assert len(calls) == 4
    assert [(c.name, c.line) for c in moved.conflicts] == [("", 1)]
    assert moved.text == stored


def test_a_suggested_name_avoids_every_word_and_name():
    assert suggest_name("i", {"i_", "i_2"}) == "i_3"
    assert suggest_name("match", set()) == "match_"
