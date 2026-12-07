"""``migrate_text``: what moves between two releases of a pack's words, and what never does (CORE-1893).

Each case makes a second release from a real pack by giving the keyword
``in`` a longer word, read from the pack's own table, and moves a small
program between the two. Pointed Hebrew carries combining marks and runs on
every supported Python.
"""

from __future__ import annotations

import dataclasses
import sys
import tokenize
import unicodedata

import pytest

from legesher_core import TokenTranslator
from legesher_core import migration
from legesher_core.migration import migrate_text, reads_in_pieces, suggest_name
from legesher_i18n import get_active_language_codes
from legesher_i18n.language_registry import get_native_digits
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
    """The whole-text check behind the per-name one: when every token lines
    up and no name reads differently, a changed English is still reported."""
    old, new, old_word, new_word = releases
    stored = localize(old, f"{new_word} = 1\n")
    real = migration._tokens
    calls = []

    def fifth_lines_up_unchanged(text):
        calls.append(real(text))
        # The fifth call reads the English after the move; hand back the
        # English before it, so the tokens line up and no name differs.
        return calls[1] if len(calls) == 5 else calls[-1]

    monkeypatch.setattr(migration, "_tokens", fifth_lines_up_unchanged)
    moved = migrate_text(stored, old, new)
    assert len(calls) == 5
    assert [(c.name, c.line) for c in moved.conflicts] == [("", 1)]
    assert moved.text == stored


def test_a_reading_whose_tokens_do_not_line_up_is_refused_whole(releases, monkeypatch):
    old, new, old_word, new_word = releases
    stored = localize(old, f"{new_word} = 1\n")
    real = migration._tokens
    calls = []

    def fifth_fails(text):
        calls.append(text)
        return None if len(calls) == 5 else real(text)

    monkeypatch.setattr(migration, "_tokens", fifth_fails)
    moved = migrate_text(stored, old, new)
    assert moved.unreadable is not None and not moved.conflicts
    assert moved.text == stored


def test_a_suggested_name_avoids_every_word_and_name():
    assert suggest_name("i", {"i_", "i_2"}) == "i_3"
    assert suggest_name("match", set()) == "match_"


#: Languages whose own digits the localizer reads in code, from the registry,
#: with a script of their own (Arabic-Indic, Devanagari, Bengali and more).
NATIVE_DIGIT_LANGUAGES = [
    code for code in get_active_language_codes() if get_native_digits(code)
]


def _release_pair(code: str) -> tuple[TokenTranslator, TokenTranslator, str, str]:
    pack = LanguagePackLoader().load(code, "python", RUNNING)
    old_word = pack.keywords["in"]
    new_word = old_word + old_word
    changed = dataclasses.replace(pack, keywords={**pack.keywords, "in": new_word})
    return (
        TokenTranslator.from_pack(pack, RUNNING),
        TokenTranslator.from_pack(changed, RUNNING),
        old_word,
        new_word,
    )


@pytest.mark.parametrize("code", NATIVE_DIGIT_LANGUAGES)
def test_native_digits_and_punctuation_stay_as_typed(code):
    """The localizer reads them as ASCII; a move never writes them as ASCII."""
    old, new, old_word, new_word = _release_pair(code)
    digits = get_native_digits(code)
    stored = localize(old, "x = [1, 2]\nprint(3 in x)\n")
    typed = stored.replace("1", digits[1]).replace("2", digits[2])
    typed = typed.replace(", ", "، ", 1)
    moved = migrate_text(typed, old, new)
    if moved.unreadable is not None:
        # Before 3.12 a word with combining marks is read in pieces; the
        # move refuses rather than guess, and says where it can run.
        assert sys.version_info < (3, 12), moved.unreadable
        assert reads_in_pieces(typed)
        return
    assert moved.ok, moved.conflicts
    assert moved.text == typed.replace(f" {old_word} ", f" {new_word} ")


def test_a_word_spelled_another_way_that_did_not_change_stays():
    """Swedish ``för`` (for) decomposes; its word did not change, so it keeps
    the spelling it was typed in."""
    old, new, old_word, new_word = _release_pair(
        "sv" if "sv" in get_active_language_codes() else LANGUAGE
    )
    stored = localize(old, "for x in [1]:\n    print(1 in [1])\n")
    spelled = unicodedata.normalize("NFD", stored)
    assert spelled != stored
    moved = migrate_text(spelled, old, new)
    if reads_in_pieces(spelled):
        # Before 3.12 a combining mark splits the word: the move refuses.
        assert sys.version_info < (3, 12) and moved.unreadable is not None
        return
    assert moved.ok
    assert moved.text == spelled.replace(
        unicodedata.normalize("NFD", f" {old_word} "), f" {new_word} "
    )


def test_tokens_that_do_not_line_up_are_never_reported_as_names(releases):
    """Lone carriage returns and a continuation: on any Python, either the
    move is clean or the file is refused whole, never a punctuation mark
    named as a conflict."""
    old, new, old_word, new_word = releases
    stored = localize(old, "x = (1 in [1]) \\\n    or 2\n").replace("\n", "\r")
    moved = migrate_text(stored, old, new)
    assert all(c.name == "" or c.name.isidentifier() for c in moved.conflicts)
    if not moved.ok:
        assert moved.unreadable is not None or moved.conflicts


def test_a_shifted_reading_never_blames_a_name(releases):
    """Lone carriage returns and a continuation shift the reading on some
    Pythons: the file is refused whole, never a name of the author's (``x``)
    or a mark reported as a conflict."""
    old, new, old_word, new_word = releases
    english = "x = [1]\nif 1 in x:\n    print(1 in x)\ny = (1 \\\n  in x)\n"
    stored = localize(old, english).replace("\n", "\r")
    moved = migrate_text(stored, old, new)
    if moved.ok:
        return
    assert moved.unreadable is not None, moved.conflicts
    assert not moved.conflicts
    assert moved.text == stored


def test_a_difference_that_is_not_a_name_read_as_a_term_refuses_whole(
    releases, monkeypatch
):
    """Only a name the new words read as that very term is a conflict; any
    other difference after the move refuses the file, on every Python."""
    old, new, old_word, new_word = releases
    stored = localize(old, "x = 1\nprint(x)\n")
    real = migration._tokens
    calls = []

    def fifth_shifted(text):
        tokens = real(text)
        calls.append(tokens)
        if len(calls) == 5 and tokens:
            first = next(i for i, t in enumerate(tokens) if t.type == tokenize.NAME)
            tokens = list(tokens)
            tokens[first] = tokens[first]._replace(string="zzz")
        return tokens

    monkeypatch.setattr(migration, "_tokens", fifth_shifted)
    moved = migrate_text(stored, old, new)
    assert moved.unreadable is not None and not moved.conflicts
    assert moved.text == stored
