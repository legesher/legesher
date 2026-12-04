"""A pack word is exactly as reserved as the English word it stands for (CORE-2151).

``libs/core/docs/names-and-pack-words.md`` states that rule and says where
the engine does not yet follow it. This sweep holds the page to the engine
for every hard keyword's word of every active pack, read from the pack's own
table, on both backends, English to native and back:

* Used as a name (an assignment target, a keyword-argument name), the word
  reads as the keyword. That is the rule: Swedish ``i`` is ``in``, so a
  variable ``i`` comes back as ``in``. If the engine starts reading these
  words by position (CORE-2548), this sweep fails by design; change the page
  in the same pull request.
* After a dot and as an imported module name the word is kept as written,
  which is more than English Python allows (it refuses ``x.in``). Two words
  can stand in those places as keywords, so they read as the keyword there:
  the word for ``import`` after a dot (``from . import x``) and the word for
  ``as`` after a module name (``import m as n``).

A word is left out when English source cannot hold it as a plain name: it
is not an identifier, it is the English keyword itself or another English
keyword or soft keyword, or the forward hop would translate it (an English
builtin or implicit parameter). Words the running tokenizer cannot read
whole (CPython 3.10 and 3.11, ``tests/interpreter_gaps.py`` gap 1) are left
out too: the return hop never sees them, so they would pass without testing
anything.
"""

from __future__ import annotations

import builtins
import functools
import keyword
import sys
import unicodedata

import pytest

from legesher_core import create_translator_from_language_pack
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

#: Where the word for this keyword can itself stand as the keyword, so it
#: reads as the keyword there: ``from . import x`` and ``import m as n``.
KEYWORD_AFTER_A_DOT = "import"
KEYWORD_AFTER_A_MODULE_NAME = "as"

GAP_1 = "tests/interpreter_gaps.py, gap 1; CORE-2192"


@functools.cache
def translators(code: str, tree_sitter: bool):
    forward = create_translator_from_language_pack(
        "python", code, RUNNING_VERSION, use_tree_sitter=tree_sitter
    )
    return forward, forward.reverse()


@functools.cache
def pack(code: str):
    return LanguagePackLoader().load(code, target="python", version=RUNNING_VERSION)


def plain_name_words(code: str) -> dict[str, str]:
    """``{english keyword: word}`` for every hard keyword whose word English
    source can hold as a plain name, as the pack spells it today."""
    loaded = pack(code)
    implicit = set(loaded.implicit_params or {})
    words: dict[str, str] = {}
    for english in keyword.kwlist:
        word = (loaded.keywords or {}).get(english)
        if (
            not word
            or not word.isidentifier()
            or word == english
            or keyword.iskeyword(word)
            or keyword.issoftkeyword(word)
            or hasattr(builtins, word)
            or word in implicit
        ):
            continue
        words[english] = word
    return words


def readable_words(code: str) -> dict[str, str]:
    """:func:`plain_name_words` less the words gap 1 splits; skips the test
    when that leaves none."""
    words = plain_name_words(code)
    unreadable = set(fragmenting_renderings(words.values()))
    readable = {kw: word for kw, word in words.items() if word not in unreadable}
    if not readable and unreadable:
        pytest.skip(
            f"{code}: every keyword's word is split by pure-Python tokenize ({GAP_1})"
        )
    assert readable, (
        f"{code}: no hard keyword's word can be a plain name in English source"
    )
    return readable


def mismatches(code: str, tree_sitter: bool, cases: list[tuple[str, str]]) -> list[str]:
    """Each ``(source, expected)`` the round trip does not return as expected.

    A case whose translation holds another pack word the running tokenizer
    splits (gap 1: the word for ``import`` in Hindi on CPython 3.10) is
    inert, since the return hop cannot read that word; the test is skipped
    when every case is.
    """
    forward, back = translators(code, tree_sitter)
    wrong: list[str] = []
    inert = 0
    for source, expected in cases:
        native = forward.translate_code(source)
        assert isinstance(native, str)
        if translated_fragments(source, native):
            inert += 1
            continue
        returned = back.translate_code(native)
        if returned != expected:
            wrong.append(f"{source!r} came back as {returned!r}, not {expected!r}")
    if inert == len(cases):
        pytest.skip(f"{code}: the return hop cannot read the translation ({GAP_1})")
    return wrong


@pytest.fixture(autouse=True)
def _loadable(request):
    callspec = getattr(request.node, "callspec", None)
    code = callspec.params.get("code") if callspec else None
    if code:
        xfail_if_unloadable_here(request, code, RUNNING_VERSION)


BACKENDS = pytest.mark.parametrize(
    "tree_sitter", [False, True], ids=["token", "tree-sitter"]
)


@BACKENDS
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_used_as_a_name_reads_as_the_keyword(code, tree_sitter):
    """The rule: a hard keyword's word is reserved, as the keyword is in English."""
    cases = []
    for english, word in readable_words(code).items():
        cases.append((f"{word} = 1\n", f"{english} = 1\n"))
        cases.append((f"f({word}=1)\n", f"f({english}=1)\n"))
    wrong = mismatches(code, tree_sitter, cases)
    assert not wrong, (
        f"{code}: a keyword's word used as a name no longer reads as the keyword. "
        "If that is intended (CORE-2548), update libs/core/docs/names-and-pack-words.md:\n"
        + "\n".join(wrong)
    )


@BACKENDS
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_after_a_dot_is_kept(code, tree_sitter):
    cases = []
    for english, word in readable_words(code).items():
        source = f"x.{word} = 1\n"
        expected = f"x.{english} = 1\n" if english == KEYWORD_AFTER_A_DOT else source
        cases.append((source, expected))
    wrong = mismatches(code, tree_sitter, cases)
    assert not wrong, f"{code}: after a dot:\n" + "\n".join(wrong)


@BACKENDS
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_as_an_imported_module_name_is_kept(code, tree_sitter):
    cases = []
    for english, word in readable_words(code).items():
        source = f"import {word}\n"
        expected = (
            f"import {english}\n" if english == KEYWORD_AFTER_A_MODULE_NAME else source
        )
        cases.append((source, expected))
    wrong = mismatches(code, tree_sitter, cases)
    assert not wrong, f"{code}: as an imported module name:\n" + "\n".join(wrong)


def test_the_sweep_reaches_words_that_carry_combining_marks():
    """Latin proves nothing: the words swept must include some that carry a
    combining mark, or the filters above have quietly dropped them."""
    if PURE_PYTHON_TOKENIZER:
        pytest.skip(
            f"words with combining marks are split by pure-Python tokenize ({GAP_1})"
        )
    marked = sorted(
        f"{code}:{word}"
        for code in LANGUAGES
        for word in plain_name_words(code).values()
        if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word)
    )
    assert marked, "no keyword's word with a combining mark is swept"
