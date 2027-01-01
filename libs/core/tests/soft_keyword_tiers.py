"""The pack tiers on either side of a soft keyword, read from the term inventory.

A pack file has a word for a soft keyword from the Python release that added
it. Tests that need "the first tier with a word for ``lazy``" and "the tier
before it" read both from ``legesher_i18n.term_definitions.VERSION_ADDITIONS``
here, so no test names a release of its own.
"""

from __future__ import annotations

from legesher_i18n.term_definitions import VERSION_ADDITIONS


def first_tier_with(keyword: str) -> str:
    """The release that added ``keyword``: the first tier with a word for it."""
    return next(
        release
        for release, added in VERSION_ADDITIONS.items()
        if keyword in added.get("keyword", ())
    )


def tier_before(release: str) -> str:
    """The registered release before ``release`` (the table is oldest first)."""
    releases = list(VERSION_ADDITIONS)
    position = releases.index(release)
    assert position > 0, f"{release} is the oldest registered release"
    return releases[position - 1]


#: The first tier whose packs have a word for ``lazy`` (PEP 810), and the one
#: before it.
LAZY_TIER: str = first_tier_with("lazy")
TIER_BEFORE_LAZY: str = tier_before(LAZY_TIER)
