"""Moving code between two releases of a pack's words never changes its meaning (CORE-1893).

Every pack value is a draft: a word may get shorter, longer, or be replaced by
another, even by a name people already use. So these tests make their own
releases from each real pack, changing one word at a time, and move the shared
corpus between the real words and the changed ones, both ways. No word is
written into the tests: each comes from the pack's own table, or from the
corpus.

For every corpus file and every change, one of two outcomes:

* the move is clean: the file's English is byte-identical before and after,
  it compiles, and moving back gives the original file byte for byte; or
* conflicts are reported, and the file is left as it was.

Never a silent change. Where the new word is a name the corpus uses, the
files that use it must report a conflict.
"""

from __future__ import annotations

import dataclasses
import io
import keyword
import sys
import tokenize
from collections import Counter
from functools import cache

import pytest

from legesher_core import TokenTranslator
from legesher_core.migration import TextMigration, migrate_text
from legesher_core.round_trip import compiles
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePack, LanguagePackLoader
from tests.corpus import load_corpus
from tests.interpreter_gaps import unloadable_here

RUNNING_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"
LANGUAGES = tuple(sorted(code for code in get_active_language_codes() if code != "en"))
CORPUS = tuple(
    entry
    for entry in load_corpus()
    if tuple(map(int, entry.min_version.split("."))) <= sys.version_info[:2]
)

#: The changes made to one word of a pack: which section and term, and how.
CHANGES = (
    ("keywords", "in", "shorter"),
    ("keywords", "in", "longer"),
    ("keywords", "in", "corpus-name"),
    ("builtins", "len", "longer"),
    ("keywords", "match", "longer"),
)


def _names(source: str) -> list[str]:
    return [
        token.string
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.NAME
    ]


@cache
def corpus_name() -> str:
    """The name the corpus uses most that is no keyword and no builtin."""
    import builtins

    counts = Counter(
        name
        for entry in CORPUS
        for name in _names(entry.source)
        if not keyword.iskeyword(name)
        and not keyword.issoftkeyword(name)
        and not hasattr(builtins, name)
    )
    return counts.most_common(1)[0][0]


@cache
def pack(code: str) -> LanguagePack:
    return LanguagePackLoader().load(code, "python", RUNNING_VERSION)


def _every_word(p: LanguagePack) -> set[str]:
    return {
        word
        for section in ("keywords", "builtins", "exceptions", "implicit_params")
        for word in getattr(p, section).values()
    }


def changed_word(p: LanguagePack, section: str, term: str, how: str) -> str | None:
    """The new word for ``term``, or None when this pack cannot have that
    change (a one-letter word cannot get shorter)."""
    word = getattr(p, section).get(term)
    if word is None:
        return None
    taken = _every_word(p)
    if how == "corpus-name":
        candidates = [corpus_name()]
    elif how == "longer":
        candidates = [word + word]
    else:
        candidates = [word[:n] for n in range(1, len(word))]
    for candidate in candidates:
        if (
            candidate != word
            and candidate.isidentifier()
            and candidate not in taken
            and not keyword.iskeyword(candidate)
        ):
            return candidate
    return None


def _translator(p: LanguagePack) -> TokenTranslator:
    return TokenTranslator.from_pack(p, RUNNING_VERSION)


def _read(translator: TokenTranslator, text: str) -> str:
    result = translator.reverse().translate_code(text)
    assert isinstance(result, str)
    return result


def _write(translator: TokenTranslator, text: str) -> str:
    result = translator.translate_code(text)
    assert isinstance(result, str)
    return result


def _cases():
    for code in LANGUAGES:
        for section, term, how in CHANGES:
            yield pytest.param(code, section, term, how, id=f"{code}-{term}-{how}")


def _check_move(
    english: str, origin: TokenTranslator, target: TokenTranslator, where: str
) -> TextMigration | None:
    """Move ``english`` written with ``origin``'s words to ``target``'s and
    hold the result to the two outcomes. None when the file does not come
    back whole from ``origin`` to begin with (a ledgered collision of the
    real pack, CORE-2548), which a migration cannot be asked to keep."""
    stored = _write(origin, english)
    if _read(origin, stored) != english:
        return None
    moved = migrate_text(stored, origin, target)
    if moved.unreadable is not None:
        # The pure-Python tokenizer of 3.10 and 3.11 reads some words in
        # pieces; the migration refuses rather than guess, and says why.
        assert sys.version_info < (3, 12), (where, moved.unreadable)
        assert "Python 3.12 or later" in moved.unreadable
        assert moved.text == stored
        return moved
    if moved.ok:
        after = _read(target, moved.text)
        assert after == english, where
        assert compiles(after), where
        back = migrate_text(moved.text, target, origin)
        assert back.ok and back.text == stored, where
    else:
        assert moved.text == stored, where
        assert all(c.line >= 1 and c.column >= 1 for c in moved.conflicts), where
    return moved


@pytest.mark.parametrize(("code", "section", "term", "how"), list(_cases()))
def test_a_changed_word_moves_or_conflicts_never_silently(
    code: str, section: str, term: str, how: str
) -> None:
    reason = unloadable_here(code, RUNNING_VERSION)
    if reason:
        pytest.xfail(reason)
    real = pack(code)
    word = changed_word(real, section, term, how)
    if word is None:
        pytest.skip(f"{code} {term} cannot be made {how}")
    changed = dataclasses.replace(
        real, **{section: {**getattr(real, section), term: word}}
    )
    old, new = _translator(real), _translator(changed)
    moved = 0
    conflicted: list[str] = []
    for entry in CORPUS:
        for origin, target, direction in ((old, new, "forward"), (new, old, "back")):
            result = _check_move(
                entry.source, origin, target, f"{code} {entry.name} {direction}"
            )
            if result is None or result.unreadable is not None:
                continue
            moved += 1
            if result.conflicts:
                conflicted.append(f"{entry.name} {direction}")
    if how == "corpus-name":
        # Every file that uses the name as a name conflicts on the way to
        # the release that spells the keyword that way.
        users = [entry for entry in CORPUS if corpus_name() in _names(entry.source)]
        assert users
        for entry in users:
            stored = _write(old, entry.source)
            if _read(old, stored) != entry.source:
                continue
            result = migrate_text(stored, old, new)
            if result.unreadable is None:
                assert result.conflicts, f"{code} {entry.name}"
                assert {c.name for c in result.conflicts} == {corpus_name()}
    elif section == "keywords" and term == "in" and how in {"shorter", "longer"}:
        # A word made from the pack's own letters can collide with nothing
        # the corpus names, so every file moves cleanly unless it uses it.
        assert moved > 0 or sys.version_info < (3, 12)
