"""Which keyword's word a localized file uses as a name (CORE-3053).

A pack word is exactly as reserved as the English word it stands for, so a
hard keyword's word cannot be a name. When a localized file uses one as a
name, the English it reads as does not compile, and
:func:`keyword_words_used_as_names` says which occurrence did it.

Every case is built from each active pack's own keyword table: English
source that uses the word as a name is localized by the engine, read back,
and the finding must name that word at that place. Nothing here names a
word. A word is left out when English source cannot hold it as a plain name
(not an identifier, an English keyword, soft keyword, builtin or implicit
parameter), and when the running tokenizer cannot read it whole (CPython
3.10 and 3.11, ``tests/interpreter_gaps.py`` gap 1).
"""

from __future__ import annotations

import builtins
import functools
import io
import keyword
import sys
import tokenize
import unicodedata

import pytest

from legesher_core import create_translator_from_language_pack
from legesher_core.keyword_names import KeywordAsName, keyword_words_used_as_names
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader
from tests.interpreter_gaps import (
    PURE_PYTHON_TOKENIZER,
    fragmenting_renderings,
    translated_fragments,
    xfail_if_unloadable_here,
)

RUNNING_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"

LANGUAGES: tuple[str, ...] = tuple(
    sorted(code for code in get_active_language_codes() if code != "en")
)

GAP_1 = "tests/interpreter_gaps.py, gap 1; CORE-2192"


@functools.cache
def translators(code: str):
    forward = create_translator_from_language_pack("python", code, RUNNING_VERSION)
    return forward, forward.reverse()


@functools.cache
def pack(code: str):
    return LanguagePackLoader().load(code, target="python", version=RUNNING_VERSION)


@functools.cache
def plain_name_words(code: str) -> tuple[tuple[str, str], ...]:
    """``(english keyword, word)`` for each hard keyword whose word English
    source can hold as a plain name, in the order of ``keyword.kwlist``."""
    loaded = pack(code)
    implicit = set(loaded.implicit_params or {})
    words = []
    for english in keyword.kwlist:
        word = (loaded.keywords or {}).get(english)
        if (
            word
            and word.isidentifier()
            and word != english
            and not keyword.iskeyword(word)
            and not keyword.issoftkeyword(word)
            and not hasattr(builtins, word)
            and word not in implicit
        ):
            words.append((english, word))
    return tuple(words)


def readable_words(code: str) -> tuple[tuple[str, str], ...]:
    words = plain_name_words(code)
    unreadable = set(fragmenting_renderings(word for _, word in words))
    readable = tuple((kw, word) for kw, word in words if word not in unreadable)
    if not readable and unreadable:
        pytest.skip(
            f"{code}: every keyword's word is split by pure-Python tokenize ({GAP_1})"
        )
    assert readable, (
        f"{code}: no hard keyword's word can be a plain name in English source"
    )
    return readable


def localize_and_read_back(code: str, english: str) -> tuple[str, str] | None:
    """``(localized, English it reads as)``, or None when gap 1 makes the
    return hop unable to read the localized text."""
    forward, back = translators(code)
    localized = forward.translate_code(english)
    assert isinstance(localized, str)
    if translated_fragments(english, localized):
        return None
    returned = back.translate_code(localized)
    assert isinstance(returned, str)
    return localized, returned


def column_of(localized: str, line: int, nth_name: int) -> int:
    """1-based column of the ``nth_name``-th NAME token on ``line``."""
    names = [
        token
        for token in tokenize.generate_tokens(io.StringIO(localized).readline)
        if token.type == tokenize.NAME and token.start[0] == line
    ]
    return names[nth_name].start[1] + 1


@pytest.fixture(autouse=True)
def _loadable(request):
    callspec = getattr(request.node, "callspec", None)
    code = callspec.params.get("code") if callspec else None
    if code:
        xfail_if_unloadable_here(request, code, RUNNING_VERSION)


def check_each(code: str, build) -> None:
    """Run ``build(english, word) -> (english source, expected readings)``
    for each word, and fail with every mismatch at once."""
    wrong, inert, words = [], 0, readable_words(code)
    for english, word in words:
        source, expected = build(english, word)
        pair = localize_and_read_back(code, source)
        if pair is None:
            inert += 1
            continue
        localized, returned = pair
        found = keyword_words_used_as_names(localized, returned)
        if found != expected(localized):
            wrong.append(f"{localized!r} (read as {returned!r}): {found}")
    if inert == len(words):
        pytest.skip(f"{code}: the return hop cannot read the localized text ({GAP_1})")
    assert not wrong, f"{code}:\n" + "\n".join(wrong)


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_assigned_to_is_named(code):
    def build(english, word):
        return f"{word} = 1\nprint({word})\n", lambda localized: [
            (KeywordAsName(word, english, 1, 1),)
        ]

    check_each(code, build)


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_as_a_loop_variable_is_named(code):
    # The loop's own keywords are localized too, and may share the word: in
    # Swedish ``för i i omfattning(3):`` the first ``i`` is the name.
    def build(english, word):
        return f"for {word} in range(3):\n    print({word})\n", lambda localized: [
            (KeywordAsName(word, english, 1, column_of(localized, 1, 1)),)
        ]

    check_each(code, build)


@pytest.mark.parametrize("code", LANGUAGES)
def test_two_keywords_words_on_one_line_are_named_together(code):
    words = readable_words(code)
    if len(words) < 2:
        pytest.skip(f"{code}: fewer than two keywords' words can be names")
    (first_kw, first), (second_kw, second) = words[0], words[1]
    pair = localize_and_read_back(code, f"{first} = {second} = 1\n")
    if pair is None:
        pytest.skip(f"{code}: the return hop cannot read the localized text ({GAP_1})")
    localized, returned = pair
    assert keyword_words_used_as_names(localized, returned) == [
        (
            KeywordAsName(first, first_kw, 1, 1),
            KeywordAsName(second, second_kw, 1, column_of(localized, 1, 1)),
        )
    ], f"{code}: {localized!r} read as {returned!r}"


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_ordinary_syntax_error_names_nothing(code):
    # A missing colon: no keyword's word is used as a name, so no reading of
    # one as a name makes the line compile.
    pair = localize_and_read_back(code, "for k in range(3)\n    print(k)\n")
    if pair is None:
        pytest.skip(f"{code}: the return hop cannot read the localized text ({GAP_1})")
    localized, returned = pair
    assert keyword_words_used_as_names(localized, returned) == []


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_file_that_compiles_names_nothing(code):
    pair = localize_and_read_back(code, "for k in range(3):\n    print(k)\n")
    if pair is None:
        pytest.skip(f"{code}: the return hop cannot read the localized text ({GAP_1})")
    localized, returned = pair
    assert keyword_words_used_as_names(localized, returned) == []


def test_several_readings_are_all_returned():
    # Built from the Spanish pack's own words: ``devolver y - 1`` compiles
    # with either word read as a name, so both readings come back.
    words = dict(plain_name_words("es"))
    return_word, and_word = words["return"], words["and"]
    english = f"def f(x):\n    return {and_word} - 1\n"
    pair = localize_and_read_back("es", english)
    assert pair is not None
    localized, returned = pair
    assert keyword_words_used_as_names(localized, returned) == [
        (KeywordAsName(return_word, "return", 2, 5),),
        (KeywordAsName(and_word, "and", 2, column_of(localized, 2, 1)),),
    ]


def test_texts_whose_tokens_do_not_pair_name_nothing():
    assert keyword_words_used_as_names("x = (1,\n", "in = 1\n") == []
    assert keyword_words_used_as_names("a b c\n", "in = 1\n") == []


def test_a_byte_order_mark_is_not_a_column():
    words = dict(plain_name_words("es"))
    pair = localize_and_read_back("es", f"{words['and']} = 1\n")
    assert pair is not None
    localized, returned = pair
    assert keyword_words_used_as_names("﻿" + localized, "﻿" + returned) == [
        (KeywordAsName(words["and"], "and", 1, 1),)
    ]


def test_the_sweep_reaches_words_that_carry_combining_marks():
    """Latin proves nothing: the words swept must include some that carry a
    combining mark, or the filters above have quietly dropped them."""
    if PURE_PYTHON_TOKENIZER:
        pytest.skip(
            f"words with combining marks are split by pure-Python tokenize ({GAP_1})"
        )
    marked = [
        f"{code}:{word}"
        for code in LANGUAGES
        for _, word in plain_name_words(code)
        if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word)
    ]
    assert marked, "no keyword's word with a combining mark is swept"
