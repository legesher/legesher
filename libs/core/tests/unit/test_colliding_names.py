"""The names a round trip gives back as another word, and a translator from a loaded pack.

``colliding_names`` is the one implementation of the check ``legesher
translate`` warns with and the collision exposure report counts with
(CORE-3022, CORE-3024). ``TokenTranslator.from_pack`` builds the translator
``from_language_pack`` builds, from a pack already loaded.

Words come from each active pack's own table; none is written here.
"""

from __future__ import annotations

import builtins
import keyword
import sys

import pytest

from legesher_core import TokenTranslator
from legesher_core.round_trip import CollidingName, colliding_names, compiles, term_kind
from legesher_core.utils import merge_exception_translations
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader
from tests.interpreter_gaps import translated_fragments, xfail_if_unloadable_here
from tests.soft_keyword_tiers import LAZY_TIER

PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"
LANGUAGES = tuple(sorted(code for code in get_active_language_codes() if code != "en"))


@pytest.fixture(autouse=True)
def _loadable(request):
    callspec = getattr(request.node, "callspec", None)
    code = callspec.params.get("code") if callspec else None
    if code:
        xfail_if_unloadable_here(request, code, PYTHON)


def _keyword_word(translator: TokenTranslator) -> tuple[str, str]:
    mapper = translator.mapper
    terms = (
        set(mapper.keyword_map)
        | set(mapper.builtin_map)
        | set(mapper.implicit_param_map)
        | set(keyword.kwlist)
        | set(keyword.softkwlist)
        | set(dir(builtins))
    )
    for english, word in sorted(mapper.keyword_map.items()):
        if keyword.iskeyword(english) and word not in terms and word.isidentifier():
            return word, english
    raise AssertionError("no hard keyword's word can be a name")


def _trip(translator: TokenTranslator, source: str) -> tuple[str, str]:
    sent = translator.translate_code(source)
    returned = translator.reverse().translate_code(sent)
    assert isinstance(sent, str) and isinstance(returned, str)
    return sent, returned


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_name_spelled_like_a_keywords_word_is_named_where_it_stands(code):
    translator = TokenTranslator.from_language_pack(code, PYTHON)
    word, english = _keyword_word(translator)
    source = f"total = 0\nfor k in range(3):\n    total += {word}\n"
    sent, returned = _trip(translator, source)
    found = colliding_names(source, sent, returned)
    if found is None:
        # Gap 1: the pack's word for `for` or `in` is split on this interpreter.
        assert translated_fragments(source, sent), (sent, returned)
        return  # gap 1, asserted just above
    assert found == [CollidingName(word, english, 3, 14)]


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_file_that_comes_back_whole_has_none(code):
    translator = TokenTranslator.from_language_pack(code, PYTHON)
    source = "total = 0\nfor k in range(3):\n    total += k\n"
    sent, returned = _trip(translator, source)
    found = colliding_names(source, sent, returned)
    if translated_fragments(source, sent):
        # Gap 1: the tokens do not line up, so there is no answer.
        assert found is None
        return
    assert found == []


def test_a_word_that_went_out_translated_is_not_a_collision():
    # Only a name the localizer left as written can collide: a word it
    # translated is the pack's, whatever it comes back as.
    assert colliding_names("f(len, y)\n", "f(longitud, y)\n", "f(size, and)\n") == [
        CollidingName("y", "and", 1, 8)
    ]


def test_term_kind_says_what_a_word_is():
    mapper = TokenTranslator.from_language_pack(LANGUAGES[0], PYTHON).mapper
    assert term_kind("in", mapper) == "keyword"
    assert term_kind("match", mapper) == "keyword"
    assert term_kind("len", mapper) == "builtin"
    assert term_kind("ValueError", mapper) == "builtin"
    assert term_kind("self", mapper) is None
    assert term_kind("zqx", mapper) is None
    # ``lazy`` is a soft keyword from the first tier with a word for it
    # (CORE-2931). A name can only come back as it through such a pack.
    newest = TokenTranslator.from_language_pack(LANGUAGES[0], LAZY_TIER).mapper
    assert "lazy" in newest.keyword_map
    assert term_kind("lazy", newest) == "keyword"


def test_compiles_takes_no_future_flags_of_its_own():
    assert compiles("x = 1\n")
    assert not compiles("x = (\n")
    assert not compiles("x = 1\0\n")
    # Under the annotations future import, which round_trip.py has, this does
    # not compile before Python 3.14; from 3.14 it never compiles.
    if sys.version_info < (3, 14):
        assert compiles("def f(a: (b := 1)):\n    pass\n")


def test_from_pack_uses_the_python_version_it_is_given():
    pack = LanguagePackLoader().load(LANGUAGES[0], target="python", version="3.10")
    assert TokenTranslator.from_pack(pack, "3.12").python_version == "3.12"
    assert TokenTranslator.from_pack(pack).python_version == "3.10"


def test_texts_that_do_not_tokenize_one_for_one_give_none():
    assert colliding_names("x = 1\n", "x = 1\n", "x = (1\n") is None
    assert colliding_names("x = 1\n", "x = 1 + 2\n", "x = 1\n") is None


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_translator_from_a_loaded_pack_is_the_one_the_loader_gives(code):
    pack = LanguagePackLoader().load(code, target="python", version=PYTHON)
    built = TokenTranslator.from_pack(pack)
    # Every table of the pack reaches the translator: its keywords, its
    # builtins, its exceptions (merged into the builtin map) and its
    # implicit parameters.
    assert built.mapper.keyword_map == pack.keywords
    assert built.mapper.builtin_map == merge_exception_translations(
        pack.builtins, pack.exceptions or {}
    )
    assert built.mapper.implicit_param_map == (pack.implicit_params or {})
    assert built.python_version == pack.version == PYTHON
    # And it is the translator the loader's own path builds.
    loaded = TokenTranslator.from_language_pack(code, PYTHON)
    assert built.mapper.builtin_map == loaded.mapper.builtin_map
