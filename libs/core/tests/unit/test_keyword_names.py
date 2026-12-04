"""Which keyword's word a localized file uses as a name (CORE-3053).

A pack word is exactly as reserved as the English word it stands for, so a
hard keyword's word cannot be a name. When a localized file uses one as a
name, the English it reads as does not parse, and
:func:`keyword_words_used_as_names` says which occurrence did it.

Every case is English source written with a word from each active pack's own
table, localized by the engine and read back. Nothing here names a word. A
case that uses the word as a name must be found at exactly the places the
word stands as a name; a case with an ordinary syntax error, or an error
Python finds only once the file parses, must give nothing.

CPython 3.10 and 3.11 split a word that carries a combining mark
(``tests/interpreter_gaps.py`` gap 1, CORE-2192): the localized text then
does not tokenize like the English, and there is often no finding. That is
the one deviation allowed, case by case; a last test fails when it stops
costing anything, so a fix announces itself.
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
)

RUNNING_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"

LANGUAGES: tuple[str, ...] = tuple(
    sorted(code for code in get_active_language_codes() if code != "en")
)

#: ``{w}`` is a keyword's word used as a name; the number is the line whose
#: uses of it make up the one reading expected.
EVERY_WORD = {
    "assignment": ("{w} = 1\nprint({w})\n", 1),
    "loop variable": ("for {w} in range(3):\n    print({w})\n", 1),
}
FIRST_WORD = {
    "parameter": ("def zqf(zqx, {w}):\n    return {w}\n", 1),
    "three uses on one line": ("zqs = [{w} * {w} for {w} in range(10)]\n", 1),
    "after sixteen keywords on its logical line": (
        "zqt = (\n" + "    True, False,\n" * 9 + "    {w},\n)\n",
        11,
    ),
    "a line separator in a string above": ('zqs = "a\u2028b"\n{w} = 1\n', 2),
    "a form feed in a comment above": ("# a\x0c b\nzqs = 1\n{w} = 1\n", 3),
    "a walrus in an annotation above": (
        "def zqf(zqa: (zqb := 1)):\n    pass\n{w} = 2\n",
        3,
    ),
}

#: No keyword's word is used as a name in any of these.
ORDINARY_ERRORS = {
    "missing colon": "for zqk in range(3)\n    print(zqk)\n",
    "missing colon after a bracketed condition": "zqx = 1\nif (zqx > 0)\n    print(zqx)\n",
    "missing colon after while": "zqx = 1\nwhile (zqx < 3)\n    zqx += 1\n",
    "missing colon after elif": "zqx = 1\nif zqx:\n    pass\nelif (zqx > 2)\n    print(zqx)\n",
    "missing colon after a unary condition": "zqx = 1\nif -zqx\n    print(zqx)\n",
    "missing colon after def": "def zqf(zqx)\n    return zqx\n",
    "a line separator in a comment, then a missing colon": "# a\u2028 b\nif True\n    pass\n",
    "a form feed in a comment, then a missing colon": "# a\x0c b\nif True\n    pass\n",
    "break outside a loop": "for zqk in range(3):\n    print(zqk)\nbreak\n",
    "continue outside a loop": "def zqf():\n    continue\n",
    "return outside a function": "zqx = 1\nreturn (zqx)\n",
    "return a negative outside a function": "zqx = 1\nreturn -1\n",
    "await outside an async function": "import asyncio\nawait (asyncio.sleep(0))\n",
    "else with nothing before it": "zqx = 1\nelse: zqx = 2\n",
    "except with nothing before it": "zqx = 1\nexcept: zqx = 2\n",
    "missing colon before a nested if": "zqx = 1\nif (zqx > 0)\n    if zqx:\n        print(zqx)\n",
    "missing colon before a nested for": "zqx = 1\nwhile (zqx < 3)\n    for zqk in range(zqx):\n        print(zqk)\n",
    "missing colon before an if-expression": "zqx = 1\nif (zqx > 0)\n    zqy = 1 if zqx else 2\n",
    "a file that parses": "for zqk in range(3):\n    print(zqk)\n",
}

GAP_1 = "CORE-2192: pure-Python tokenize (CPython 3.10 and 3.11) splits the word"


@functools.cache
def translators(code: str):
    forward = create_translator_from_language_pack("python", code, RUNNING_VERSION)
    return forward, forward.reverse()


@functools.cache
def words(code: str) -> tuple[tuple[str, str], ...]:
    """``(English keyword, word)`` for each hard keyword whose word English
    source can hold as a plain name, in the order of ``keyword.kwlist``."""
    loaded = LanguagePackLoader().load(code, target="python", version=RUNNING_VERSION)
    implicit = set(loaded.implicit_params or {})
    found = []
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
            found.append((english, word))
    assert found, f"{code}: no hard keyword's word can be a name in English source"
    return tuple(found)


def first_word(code: str) -> tuple[str, str]:
    """The first word that is not a constant's (the cap case uses those)."""
    return next(p for p in words(code) if p[0] not in ("True", "False", "None"))


def _tokens(text: str) -> list[tokenize.TokenInfo]:
    return list(tokenize.generate_tokens(io.StringIO(text).readline))


def run_case(code: str, template: str, word: str, english: str, line: int):
    """``(found, expected, gap)`` for one positive case."""
    forward, back = translators(code)
    source = template.format(w=word)
    localized = forward.translate_code(source)
    returned = back.translate_code(localized)
    assert isinstance(localized, str) and isinstance(returned, str)
    gap = PURE_PYTHON_TOKENIZER and bool(
        fragmenting_renderings([word]) or translated_fragments(source, localized)
    )
    found = keyword_words_used_as_names(localized, returned)
    if gap:
        return found, None, True
    expected = [
        tuple(
            KeywordAsName(word, english, b.start[0], b.start[1] + 1)
            for a, b in zip(_tokens(source), _tokens(localized))
            if a.type == tokenize.NAME and a.string == word and a.start[0] == line
        )
    ]
    return found, expected, False


def positive_cases(code: str):
    for name, (template, line) in EVERY_WORD.items():
        for english, word in words(code):
            yield name, template, word, english, line
    english, word = first_word(code)
    for name, (template, line) in FIRST_WORD.items():
        yield name, template, word, english, line


def check_positive_cases(code: str) -> tuple[list[str], int]:
    """Every mismatch, and how many cases gap 1 left unfound.

    A case is right when its finding is exactly the expected one. Under gap
    1 (CPython 3.10 and 3.11, a split word) a case may instead find nothing,
    the known limit of CORE-2192, or find the right word on the right line
    (its columns are not checked, since the split moves them). Anything else
    is wrong.
    """
    wrong, missed = [], 0
    for name, template, word, english, line in positive_cases(code):
        found, expected, gap = run_case(code, template, word, english, line)
        if not gap:
            if found != expected:
                wrong.append(f"{name} ({word!r}): found {found}, expected {expected}")
            continue
        if not found:
            missed += 1
        elif not (
            len(found) == 1
            and all(
                (item.word, item.keyword, item.line) == (word, english, line)
                for item in found[0]
            )
        ):
            wrong.append(f"{name} ({word!r}, {GAP_1}): found {found}")
    return wrong, missed


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_keywords_word_used_as_a_name_is_named_where_it_stands(code):
    wrong, _ = check_positive_cases(code)
    assert not wrong, f"{code}:\n" + "\n".join(wrong)


@pytest.mark.parametrize("code", LANGUAGES)
def test_two_keywords_words_on_one_line_are_named_together(code):
    (first_kw, first), (second_kw, second) = words(code)[0], words(code)[1]
    source = f"{first} = {second} = 1\n"
    forward, back = translators(code)
    localized = forward.translate_code(source)
    returned = back.translate_code(localized)
    found = keyword_words_used_as_names(localized, returned)
    if PURE_PYTHON_TOKENIZER and fragmenting_renderings([first, second]):
        assert found == [], GAP_1
        return
    columns = [t.start[1] + 1 for t in _tokens(localized) if t.type == tokenize.NAME]
    assert found == [
        (
            KeywordAsName(first, first_kw, 1, columns[0]),
            KeywordAsName(second, second_kw, 1, columns[1]),
        )
    ], f"{code}: {localized!r} read as {returned!r}"


@pytest.mark.parametrize("code", LANGUAGES)
def test_an_ordinary_syntax_error_names_nothing(code):
    forward, back = translators(code)
    wrong = []
    for name, source in ORDINARY_ERRORS.items():
        localized = forward.translate_code(source)
        returned = back.translate_code(localized)
        found = keyword_words_used_as_names(localized, returned)
        if found:
            wrong.append(f"{name}: {localized!r} gave {found}")
    assert not wrong, f"{code}:\n" + "\n".join(wrong)


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_first_of_two_problems_is_named(code):
    """Python stops at the first error; the note names the word there, even
    when the next error is another word used as a name, or something else."""
    (first_kw, first), (second_kw, second) = words(code)[0], words(code)[1]
    forward, back = translators(code)
    for source in (
        f"{first} = 0\n{second} = 1\nprint({first}, {second})\n",
        f"for {first} in range(3):\n    print({first})\nzqx = 1 +\n",
    ):
        localized = forward.translate_code(source)
        returned = back.translate_code(localized)
        found = keyword_words_used_as_names(localized, returned)
        if PURE_PYTHON_TOKENIZER and (
            fragmenting_renderings([first, second])
            or translated_fragments(source, localized)
        ):
            # Gap 1: nothing, or the right word on line 1.
            assert all(
                (item.word, item.keyword, item.line) == (first, first_kw, 1)
                for reading in found
                for item in reading
            ), (GAP_1, found)
            continue
        names = [
            b
            for a, b in zip(_tokens(source), _tokens(localized))
            if a.type == tokenize.NAME and a.string == first and a.start[0] == 1
        ]
        assert found == [(KeywordAsName(first, first_kw, 1, names[0].start[1] + 1),)], (
            f"{code}: {localized!r} read as {returned!r}"
        )


def test_several_readings_are_all_returned_in_the_order_they_stand():
    # From the Spanish pack's own words: ``devolver y - 1`` parses with either
    # word read as a name, so both readings come back.
    table = dict(words("es"))
    return_word, and_word = table["return"], table["and"]
    forward, back = translators("es")
    localized = forward.translate_code(f"def zqf(zqx):\n    return {and_word} - 1\n")
    returned = back.translate_code(localized)
    names = [
        t for t in _tokens(localized) if t.type == tokenize.NAME and t.start[0] == 2
    ]
    assert keyword_words_used_as_names(localized, returned) == [
        (KeywordAsName(return_word, "return", 2, names[0].start[1] + 1),),
        (KeywordAsName(and_word, "and", 2, names[1].start[1] + 1),),
    ]


def test_texts_whose_tokens_do_not_pair_name_nothing():
    assert keyword_words_used_as_names("x = (1,\n", "in = 1\n") == []
    assert keyword_words_used_as_names("a b c\n", "in = 1\n") == []


def test_gap_1_costs_cases_on_3_10_and_3_11_and_none_from_3_12():
    """Latin proves nothing, and the gap-1 allowance must stay earned.

    From Python 3.12 the cases include words with a combining mark and none
    falls under gap 1. On 3.10 and 3.11 gap 1 leaves some cases unfound;
    when none is, CORE-2192 is fixed and the allowance should go.
    """
    marked, missed = [], 0
    for code in LANGUAGES:
        missed += check_positive_cases(code)[1]
        marked += [
            f"{code}:{word}"
            for _, _, word, _, _ in positive_cases(code)
            if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word)
        ]
    assert marked, "no word with a combining mark is swept"
    if PURE_PYTHON_TOKENIZER:
        assert missed, f"{GAP_1}: no case is left unfound any more; drop the allowance"
    else:
        assert missed == 0
