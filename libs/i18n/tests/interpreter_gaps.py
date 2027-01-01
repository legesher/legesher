"""Identifier rules before Unicode 15.1, pinned once for the i18n suite.

The full record of the interpreter gaps lives in ``libs/core/tests/
interpreter_gaps.py`` (gap 2 there). Package test suites cannot import each
other's ``tests`` package, so this module carries the one fact the i18n suite
needs:

Unicode 15.1 added ZWJ, ZWNJ and the katakana middle dot to
``Other_ID_Continue``, and CPython 3.13 is the first release with those
tables. The schema validator and the exporter's publishable-identifier check
use the RUNNING interpreter's ``str.isidentifier()``, so on 3.10 through 3.12
they reject the ``si`` 3.13+ conjuncts (ZWJ, CORE-1521) and the ``ja`` 3.13+
``divmod`` (U+30FB, CORE-1905), and everything built on them: the 3.13 tier
files, and the tooling that exports every tier. That tooling runs on 3.13+ by
design (CORE-1972). Not a defect, but a fact every test that loads or exports
a 3.13+ form on an older interpreter has to know (CORE-2334).
"""

from __future__ import annotations

import functools
import sys
import unicodedata
from pathlib import Path

import pytest
import yaml

from legesher_i18n.schema_validator import (
    LanguagePackSchema,
    interpreter_needed_for_identifier,
)

#: The running interpreter's Unicode tables, as a comparable tuple.
UNICODE_VERSION: tuple[int, ...] = tuple(
    int(part) for part in unicodedata.unidata_version.split(".")
)

#: True where ZWJ, ZWNJ and U+30FB are identifier characters (CPython 3.13+).
IDENTIFIER_RULES_ARE_UNICODE_15_1: bool = UNICODE_VERSION >= (15, 1)

#: Strict, so a test that starts passing on an older interpreter (a 3.13+
#: form dropped from the packs, say) reports XPASS instead of hiding.
NEEDS_UNICODE_15_1 = pytest.mark.xfail(
    not IDENTIFIER_RULES_ARE_UNICODE_15_1,
    strict=True,
    reason=(
        "needs Unicode 15.1 identifier rules (CPython 3.13+): this interpreter's "
        f"tables ({unicodedata.unidata_version}) reject the si ZWJ conjuncts and "
        "the ja katakana middle dot (tests/interpreter_gaps.py; core's gap 2)"
    ),
)


#: One identifier character from each per-release table, for tests that need
#: "a value that needs release V". Each is a single character that can follow
#: a letter in a name on the release that added it. ``test_min_interpreter_
#: identifier.py`` checks that every table has a sample here and that each
#: sample is in its own table and no older one.
NEWER_IDENTIFIER_SAMPLES: dict[tuple[int, int], str] = {
    (3, 13): "\u200d",  # ZERO WIDTH JOINER (Unicode 15.1)
    (3, 14): "\u0897",  # ARABIC PEPET (Unicode 16.0)
    (3, 15): "\u088f",  # an Arabic letter Unicode 17.0 added
}


#: The pack sections whose values are identifiers, which the schema checks with
#: the running interpreter's rules, read from the schema's own validators.
#: ``messages`` is not one: an error message is display text, so a zero-width
#: non-joiner in a Persian, Kannada or Telugu message loads on every interpreter.
IDENTIFIER_SECTIONS: tuple[str, ...] = tuple(
    field
    for name in ("validate_mappings", "validate_variable_conventions")
    for field in LanguagePackSchema.__pydantic_decorators__.field_validators[
        name
    ].info.fields
)


@functools.cache
def _identifier_values(path: Path) -> tuple[str, ...]:
    """One pack file's :data:`IDENTIFIER_SECTIONS` values, parsed once per run.

    The callers read shipped pack files at collection, and those do not change
    during a run; a test that edits a pack file must not ask this about it.
    """
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return tuple(
        str(value)
        for section in IDENTIFIER_SECTIONS
        for value in (data.get(section) or {}).values()
    )


def release_identifiers_need(*paths: Path) -> tuple[int, int] | None:
    """The newest CPython release an identifier value in the pack files needs.

    Reads only :data:`IDENTIFIER_SECTIONS` of each file in ``paths``, never a
    comment or a message, so the answer is whether an interpreter's identifier
    rules can load those files. ``None`` when no value needs a release after
    the 3.10 floor. Each file is parsed once, since collection asks about the
    same files for every tier that extends them.
    """
    return interpreter_needed_for_identifier(
        " ".join(value for path in paths for value in _identifier_values(path))
    )


def needs_identifier_rules_of(release: tuple[int, int]):
    """The strict-xfail mark for a test that loads a value needing ``release``.

    For 3.13 this is :data:`NEEDS_UNICODE_15_1`, the ledger every such test
    already carries. A value that needs a newer release gets the same shape
    of mark, decided from the running interpreter, so the day a pack tier
    carries one the tests that load it are ledgered on the older CI legs
    without anyone listing languages.
    """
    if release == (3, 13):
        return NEEDS_UNICODE_15_1
    return pytest.mark.xfail(
        sys.version_info[:2] < release,
        strict=True,
        reason=(
            f"needs the identifier rules of CPython {release[0]}.{release[1]}+: this "
            f"interpreter's tables ({unicodedata.unidata_version}) reject a "
            "character that release added (tests/interpreter_gaps.py)"
        ),
    )
