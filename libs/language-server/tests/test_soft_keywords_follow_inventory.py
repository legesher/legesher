"""The proxy's soft-keyword set follows the term inventory (CORE-2931).

``name_positions.py`` ships in this package and in legesher-core, byte for
byte (``scripts/tests/test_name_positions_copies.py``). Its ``SOFT_KEYWORDS``
is spelled out so that what the proxy reads does not follow the running
interpreter, and a spelled-out set that nothing is compared with falls
behind the day Python adds a soft keyword, as it did with ``lazy`` (3.15).

This package does not depend on legesher-core, so it compares its own copy
with the inventory (``legesher_i18n.term_definitions``), which it does
depend on, never with the interpreter's own list. It also checks, on its own
copy, that a lazy import is read as an import; ``test_proxy_engine_parity.py``
checks the same against the engine where legesher-core is installed.
"""

import io
import tokenize
import unicodedata

import pytest
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader
from legesher_i18n.term_definitions import (
    NEWEST_REGISTERED_VERSION,
    VERSION_ADDITIONS,
    get_soft_keywords_for_version,
)

from legesher_language_server import name_positions

SET = "legesher_language_server.name_positions.SOFT_KEYWORDS"

#: In the set and not in the inventory, with the reason.
NOT_A_PACK_TERM = {
    "_": "the match wildcard: a soft keyword of the grammar no pack gives a word",
}


def registered() -> list[str]:
    found = get_soft_keywords_for_version(NEWEST_REGISTERED_VERSION)
    assert found, "the inventory registers no soft keyword: nothing is compared"
    return found


def test_every_soft_keyword_the_inventory_registers_is_in_the_set():
    missing = [term for term in registered() if term not in name_positions.SOFT_KEYWORDS]
    assert not missing, (
        f"soft keyword(s) {missing} are in the term inventory and missing from "
        f"{SET}. Change the copy in legesher-core and copy it over this one."
    )


def test_the_set_holds_nothing_the_inventory_does_not_register():
    extra = sorted(name_positions.SOFT_KEYWORDS - set(registered()) - set(NOT_A_PACK_TERM))
    assert not extra, (
        f"{SET} holds {extra}, which the term inventory does not register as soft keywords"
    )


def test_the_exceptions_are_still_exceptions():
    stale = sorted(
        term
        for term in NOT_A_PACK_TERM
        if term in registered() or term not in name_positions.SOFT_KEYWORDS
    )
    assert not stale, f"remove from NOT_A_PACK_TERM: {stale}"


# The first tier whose packs have a word for ``lazy`` (PEP 810): the release
# the term inventory registers it under.
LAZY_TIER = next(
    release for release, added in VERSION_ADDITIONS.items() if "lazy" in added.get("keyword", ())
)

# A fixed sample: packs whose words for ``lazy`` and ``import`` carry
# combining marks (Devanagari, Bengali, Telugu, Thai), and two that are read
# right to left. The sweep over every pack is in legesher-core's suite, which
# reads the same file and has the ledger of pack files an older interpreter
# cannot load; ``test_the_sample_still_carries_combining_marks`` keeps this
# sample meaning what it says.
MARKED = ["hi", "bn", "te", "th"]
RIGHT_TO_LEFT = ["ar", "he"]
SAMPLE = MARKED + RIGHT_TO_LEFT


def test_the_sample_still_carries_combining_marks():
    assert set(SAMPLE) <= set(get_active_language_codes()), SAMPLE
    for language in MARKED:
        keyword = LanguagePackLoader().load(language, target="python", version=LAZY_TIER).keywords
        for term in ("lazy", "import"):
            marks = [ch for ch in keyword[term] if unicodedata.category(ch) in ("Mn", "Mc")]
            assert marks, f"{language}: the word for {term} carries no combining mark"


def kept_and_bound(source: str, keyword_of) -> tuple[list[str], list[str], list[str]]:
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    roles = name_positions.name_roles(tokens, keyword_of)

    def word(index: int) -> str:
        return roles.words.get(index, tokens[index].string)

    kept = [f"{word(index)}:{roles.kept[index]}" for index in sorted(roles.kept)]
    bound = sorted({word(index) for index in roles.bindings})
    heads = [word(index) for index in sorted(roles.soft_keyword_statements)]
    return kept, bound, heads


@pytest.mark.parametrize("language", SAMPLE)
def test_a_lazy_import_keeps_what_an_import_keeps(language):
    pack = LanguagePackLoader().load(language, target="python", version=LAZY_TIER)
    keyword, builtin = pack.keywords, pack.builtins
    lazy, module, name = keyword["lazy"], builtin["input"], builtin["range"]
    assert lazy != "lazy", f"{language}: no word for lazy at {LAZY_TIER}"
    native = {rendering: english for english, rendering in keyword.items()}
    source = (
        f"{{lazy}}{keyword['import']} {module}\n"
        f"x = {module}.read()\n"
        f"{{lazy}}{keyword['from']} {module} {keyword['import']} {name}\n"
    )
    plain = kept_and_bound(source.format(lazy=""), native.get)
    found = kept_and_bound(source.format(lazy=f"{lazy} "), native.get)
    expected_kept = [f"{module}:module", f"{module}:module", "read:attribute", f"{module}:module"]
    assert plain == (expected_kept, sorted([name, "x"]), []), "the import itself"
    assert found == (expected_kept, sorted([name, "x"]), [lazy, lazy])


def test_english_lazy_is_read_the_same_way_and_is_a_name_elsewhere():
    kept, bound, heads = kept_and_bound("lazy import input\nlazy = input.read()\n", lambda _: None)
    assert kept == ["input:module", "input:module", "read:attribute"]
    assert bound == ["lazy"]
    assert heads == ["lazy"]
