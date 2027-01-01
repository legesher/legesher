"""The engine's soft-keyword set follows the term inventory (CORE-2931).

``name_positions.SOFT_KEYWORDS`` is spelled out on purpose:
``keyword.softkwlist`` follows the running interpreter, and what the engine
reads must not. A spelled-out set that nothing is compared with falls behind
the day Python adds a soft keyword. ``lazy`` (3.15) was in the inventory and
in every pack while the set still held four words, so ``lazy import input``
was not read as an import and its module name was translated as the builtin.

The set is compared with the inventory (``legesher_i18n.term_definitions``),
which gives the same answer on every interpreter, never with the
interpreter's own list. ``libs/i18n/tests/test_baseline_against_stdlib.py``
compares the inventory with the interpreter.
"""

from __future__ import annotations

from legesher_core import migration, name_positions
from legesher_i18n.term_definitions import (
    NEWEST_REGISTERED_VERSION,
    get_soft_keywords_for_version,
)

SET = "legesher_core.name_positions.SOFT_KEYWORDS"

#: In the set and not in the inventory, with the reason.
NOT_A_PACK_TERM = {
    "_": "the match wildcard: a soft keyword of the grammar no pack gives a word",
}


def registered() -> list[str]:
    found = get_soft_keywords_for_version(NEWEST_REGISTERED_VERSION)
    assert found, "the inventory registers no soft keyword: nothing is compared"
    return found


def test_every_soft_keyword_the_inventory_registers_is_in_the_set():
    missing = [
        term for term in registered() if term not in name_positions.SOFT_KEYWORDS
    ]
    assert not missing, (
        f"soft keyword(s) {missing} are in the term inventory and missing from "
        f"{SET}. Add each one, and teach name_positions the statement it opens."
    )


def test_the_set_holds_nothing_the_inventory_does_not_register():
    extra = sorted(
        name_positions.SOFT_KEYWORDS - set(registered()) - set(NOT_A_PACK_TERM)
    )
    assert not extra, (
        f"{SET} holds {extra}, which the term inventory does not register as "
        "soft keywords"
    )


def test_the_exceptions_are_still_exceptions():
    stale = sorted(
        term
        for term in NOT_A_PACK_TERM
        if term in registered() or term not in name_positions.SOFT_KEYWORDS
    )
    assert not stale, f"remove from NOT_A_PACK_TERM: {stale}"


def test_migration_reads_the_engines_set():
    # One set in the engine: a second one read from the interpreter gives a
    # different answer on 3.10, 3.13 and 3.15.
    assert migration.SOFT_KEYWORDS is name_positions.SOFT_KEYWORDS
