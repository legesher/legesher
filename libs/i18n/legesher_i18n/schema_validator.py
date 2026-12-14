"""Schema validation for language packs and version indexes.

This module provides Pydantic models and validation utilities for ensuring
language packs and version indexes conform to the expected schema.

In addition to the original (Pydantic-backed) validation, it provides a
Unicode/script **safety** layer (``check_normalization``,
``check_script_consistency``, ``check_format_chars``,
``check_keyword_collisions``, ``check_min_interpreter_identifier``) plus a
``validate_pack_strict`` aggregator that runs every safety check together with
the previously-dead ``check_duplicates`` / ``check_identifier_validity``
passes. These were added to harden the 51 -> 103 language expansion against the
classes of corruption found in shipped machine-translated packs (NFKC
instability, fullwidth keyword spoofs, foreign-script bleed-through, illegal
bidi/format controls, and live-keyword collisions). See
:mod:`legesher_i18n.script_policy` for the per-language allowlists.
"""

import keyword
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .exceptions import PackValidationError, VersionIndexError
from .pack_messages import messages_structure_errors
from .script_policy import (
    ALWAYS_ALLOWED_SCRIPTS,
    FORBIDDEN_FORMAT_CHARS,
    forbidden_letters_in,
    has_policy,
    is_default_ignorable,
    nfkc_delta_class,
    policy_for,
    scripts_of,
)
from .vocabulary_definitions import slugs_for_section

# Data-contract URL policy (CORE-1453): the only URL schemes a pack's
# metadata strings may carry. Everything else — javascript:, file:, data:,
# vbscript: — fails closed at both the pydantic layer (this module) and the
# file-level gate (legesher_i18n.data_contract).
ALLOWED_URL_SCHEMES = frozenset({"http", "https"})

# A URI is `scheme:` followed by non-whitespace — the `//` is authority
# syntax that exactly the dangerous schemes (javascript:, data:, vbscript:)
# never use, so requiring `://` would wave the canonical payloads through
# (post-merge review finding, 2026-08-09). Prose colons ("Contact: the
# team") are followed by whitespace and never match; URI-shaped prose
# ("v3:10") fails closed by design.
_URL_SCHEME_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9+.-]*):(?=\S)")


def find_disallowed_url_schemes(text: str) -> list[str]:
    """Return every URL scheme in *text* outside :data:`ALLOWED_URL_SCHEMES`."""
    return [
        scheme
        for scheme in _URL_SCHEME_RE.findall(text)
        if scheme.lower() not in ALLOWED_URL_SCHEMES
    ]


# Soft keywords that contain special characters but are valid Python syntax
# These are special cases that bypass the normal identifier validation
# Reference: https://docs.python.org/3/reference/lexical_analysis.html#soft-keywords
SOFT_KEYWORDS = {"except*"}

# Pack sections whose values are translation identifiers (the targets the
# safety checks inspect). ``cultural_notes`` and ``metadata`` are excluded
# because they are free prose / structured metadata, not identifiers.
_TRANSLATION_SECTIONS = (
    "keywords",
    "builtins",
    "exceptions",
    "implicit_params",
    "members",
    "operators",
    "standard_library",
)

#: Public name for the pack-section inventory — the single list the
#: data-contract and term-screening layers import instead of re-stating it
#: (post-merge review finding, 2026-08-09).
TRANSLATION_SECTIONS = _TRANSLATION_SECTIONS

# The vocabulary partition (CORE-1396) is deliberately NOT part of
# _TRANSLATION_SECTIONS, and the reason is worth stating because the
# omission looks like one:
#
# * ``symbols`` values are prose names, so every identifier-shaped check
#   would be a category error on them.
# * ``variable_conventions`` values ARE identifiers, but they are advice,
#   not a translation map. Three of the generic checks would fight correct
#   data if applied to them:
#     - script consistency would flag a language that keeps ``i`` for the
#       loop counter. Many will, and rightly: ``i`` descends from
#       mathematical notation, not from English.
#     - the round-trip bijection (data_contract) would demand that no two
#       roles share a value, when nothing reverse-translates advice.
#     - keyword collision uses ``keyword.softkwlist``, which contains
#       ``_`` — the canonical throwaway name, and legal exactly where it
#       is a soft keyword.
#   So the section gets ``check_variable_conventions`` instead, which
#   applies the parts that DO transfer (identifier validity, hard-keyword
#   collision, collision with the pack's own translated surfaces) and
#   nothing that does not.
_VOCABULARY_SECTIONS = ("symbols", "variable_conventions")

#: Public name for the vocabulary partition's sections.
VOCABULARY_SECTIONS = _VOCABULARY_SECTIONS

# The one intentional cross-section duplicate: ``type`` is both a Python
# keyword (3.12+ ``type`` statement) and a builtin. Packs translate both to the
# same value on purpose, so the strict duplicate check allow-lists exactly this
# (section, key) pair-up: ``keywords.type`` == ``builtins.type``.
_ALLOWED_DUPLICATE_KEYS = frozenset({"type"})

# A pack value is a TERM, not a definition. Machine translation sometimes emits a
# sentence-length gloss in place of a short native word (the CORE-1318 "th max"
# = 45-char definition, "hi isinstance" = 90-char sentence). Such values are
# valid identifiers, so they pass the safety checks, but they are a quality
# defect. The threshold is code points: the shipped legitimate compounds top out
# around the high 30s (German/Finnish/Thai error compounds), while the
# descriptions run 45-110. 40 catches the sentences while sparing real compounds.
# Emitted as a WARNING (advisory), so it surfaces for native review without
# blocking the safety gate.
MAX_TERM_LENGTH = 40


# Codepoint ranges that are XID_Continue on CPython 3.13 but NOT on CPython
# 3.10 — the interpreter-version trap the min-interpreter check exists to
# catch. 3.10/3.11/3.12 ship Unicode 13.0/14.0/15.0 and raise SyntaxError on
# every codepoint below; 3.13 ships 15.1 and accepts them all.
#
# PINNED, not derived at runtime. ``unicodedata`` exposes only the RUNNING
# interpreter's Unicode version, so a gate executing on 3.13 has no way to ask
# what 3.10 believed. This table is the measured difference between
# ``("a" + chr(cp)).isidentifier()`` on CPython 3.10.20 and on CPython 3.13.13
# across the whole codepoint space: 77 ranges, 5,674 codepoints, none removed.
# ``tests/test_min_interpreter_identifier.py`` re-derives the 3.13 half on any
# interpreter at 3.13 or newer, so a stale table is caught rather than trusted.
#
# It replaces a two-member denylist (ZWJ, ZWNJ) — the two characters someone
# had already been bitten by. That list missed U+30FB KATAKANA MIDDLE DOT,
# which ordinary Japanese orthography uses to separate the parts of a compound
# and which shipped in a pack declaring a 3.10 floor, where it is a hard
# SyntaxError. A denylist of past bites is a record, not a check.
#
# This table answers "3.10 vs 3.13" and nothing else. A future interpreter that
# widens XID again needs its own table, not a new row here.
_XID_RANGES_ADDED_BY_CPYTHON_313: tuple[tuple[int, int], ...] = (
    (0x0870, 0x0887),  # ARABIC LETTER ALEF WITH ATTACHED FATHA +23
    (0x0889, 0x088E),  # ARABIC LETTER NOON WITH INVERTED SMALL V +5
    (0x0898, 0x089F),  # ARABIC SMALL HIGH WORD AL-JUZ +7
    (0x08B5, 0x08B5),  # ARABIC LETTER QAF WITH DOT BELOW AND NO DOTS ABOVE
    (0x08C8, 0x08D2),  # ARABIC LETTER GRAF +10
    (0x0C3C, 0x0C3C),  # TELUGU SIGN NUKTA
    (0x0C5D, 0x0C5D),  # TELUGU LETTER NAKAARA POLLU
    (0x0CDD, 0x0CDD),  # KANNADA LETTER NAKAARA POLLU
    (0x0CF3, 0x0CF3),  # KANNADA SIGN COMBINING ANUSVARA ABOVE RIGHT
    (0x0ECE, 0x0ECE),  # LAO YAMAKKAN
    (0x170D, 0x170D),  # TAGALOG LETTER RA
    (0x1715, 0x1715),  # TAGALOG SIGN PAMUDPOD
    (0x171F, 0x171F),  # TAGALOG LETTER ARCHAIC RA
    (0x180F, 0x180F),  # MONGOLIAN FREE VARIATION SELECTOR FOUR
    (0x1AC1, 0x1ACE),  # COMBINING LEFT PARENTHESIS ABOVE LEFT +13
    (0x1B4C, 0x1B4C),  # BALINESE LETTER ARCHAIC JNYA
    (0x1DFA, 0x1DFA),  # COMBINING DOT BELOW LEFT
    (0x200C, 0x200D),  # ZERO WIDTH NON-JOINER +1
    (0x2C2F, 0x2C2F),  # GLAGOLITIC CAPITAL LETTER CAUDATE CHRIVI
    (0x2C5F, 0x2C5F),  # GLAGOLITIC SMALL LETTER CAUDATE CHRIVI
    (0x30FB, 0x30FB),  # KATAKANA MIDDLE DOT
    (0x9FFD, 0x9FFF),  # CJK UNIFIED IDEOGRAPH-9FFD +2
    (0xA7C0, 0xA7C1),  # LATIN CAPITAL LETTER OLD POLISH O +1
    (0xA7D0, 0xA7D1),  # LATIN CAPITAL LETTER CLOSED INSULAR G +1
    (0xA7D3, 0xA7D3),  # LATIN SMALL LETTER DOUBLE THORN
    (0xA7D5, 0xA7D9),  # LATIN SMALL LETTER DOUBLE WYNN +4
    (0xA7F2, 0xA7F4),  # MODIFIER LETTER CAPITAL C +2
    (0xFF65, 0xFF65),  # HALFWIDTH KATAKANA MIDDLE DOT
    (0x10570, 0x1057A),  # VITHKUQI CAPITAL LETTER A +10
    (0x1057C, 0x1058A),  # VITHKUQI CAPITAL LETTER HA +14
    (0x1058C, 0x10592),  # VITHKUQI CAPITAL LETTER SE +6
    (0x10594, 0x10595),  # VITHKUQI CAPITAL LETTER Y +1
    (0x10597, 0x105A1),  # VITHKUQI SMALL LETTER A +10
    (0x105A3, 0x105B1),  # VITHKUQI SMALL LETTER HA +14
    (0x105B3, 0x105B9),  # VITHKUQI SMALL LETTER SE +6
    (0x105BB, 0x105BC),  # VITHKUQI SMALL LETTER Y +1
    (0x10780, 0x10785),  # MODIFIER LETTER SMALL CAPITAL AA +5
    (0x10787, 0x107B0),  # MODIFIER LETTER SMALL DZ DIGRAPH +41
    (0x107B2, 0x107BA),  # MODIFIER LETTER SMALL CAPITAL Y +8
    (0x10EFD, 0x10EFF),  # ARABIC SMALL LOW WORD SAKTA +2
    (0x10F70, 0x10F85),  # OLD UYGHUR LETTER ALEPH +21
    (0x11070, 0x11075),  # BRAHMI SIGN OLD TAMIL VIRAMA +5
    (0x110C2, 0x110C2),  # KAITHI VOWEL SIGN VOCALIC R
    (0x1123F, 0x11241),  # KHOJKI LETTER QA +2
    (0x11740, 0x11746),  # AHOM LETTER CA +6
    (0x11AB0, 0x11ABF),  # CANADIAN SYLLABICS NATTILIK HI +15
    (0x11F00, 0x11F10),  # KAWI SIGN CANDRABINDU +16
    (0x11F12, 0x11F3A),  # KAWI LETTER KA +40
    (0x11F3E, 0x11F42),  # KAWI VOWEL SIGN E +4
    (0x11F50, 0x11F59),  # KAWI DIGIT ZERO +9
    (0x12F90, 0x12FF0),  # CYPRO-MINOAN SIGN CM001 +96
    (0x1342F, 0x1342F),  # EGYPTIAN HIEROGLYPH V011D
    (0x13440, 0x13455),  # EGYPTIAN HIEROGLYPH MIRROR HORIZONTALLY +21
    (0x16A70, 0x16ABE),  # TANGSA LETTER OZ +78
    (0x16AC0, 0x16AC9),  # TANGSA DIGIT ZERO +9
    (0x1AFF0, 0x1AFF3),  # KATAKANA LETTER MINNAN TONE-2 +3
    (0x1AFF5, 0x1AFFB),  # KATAKANA LETTER MINNAN TONE-7 +6
    (0x1AFFD, 0x1AFFE),  # KATAKANA LETTER MINNAN NASALIZED TONE-7 +1
    (0x1B11F, 0x1B122),  # HIRAGANA LETTER ARCHAIC WU +3
    (0x1B132, 0x1B132),  # HIRAGANA LETTER SMALL KO
    (0x1B155, 0x1B155),  # KATAKANA LETTER SMALL KO
    (0x1CF00, 0x1CF2D),  # ZNAMENNY COMBINING MARK GORAZDO NIZKO S KRYZHEM ON LEFT +45
    (0x1CF30, 0x1CF46),  # ZNAMENNY COMBINING TONAL RANGE MARK MRACHNO +22
    (0x1DF00, 0x1DF1E),  # LATIN SMALL LETTER FENG DIGRAPH WITH TRILL +30
    (0x1DF25, 0x1DF2A),  # LATIN SMALL LETTER D WITH MID-HEIGHT LEFT HOOK +5
    (0x1E030, 0x1E06D),  # MODIFIER LETTER CYRILLIC SMALL A +61
    (0x1E08F, 0x1E08F),  # COMBINING CYRILLIC SMALL LETTER BYELORUSSIAN-UKRAINIAN I
    (0x1E290, 0x1E2AE),  # TOTO LETTER PA +30
    (0x1E4D0, 0x1E4F9),  # NAG MUNDARI LETTER O +41
    (0x1E7E0, 0x1E7E6),  # ETHIOPIC SYLLABLE HHYA +6
    (0x1E7E8, 0x1E7EB),  # ETHIOPIC SYLLABLE GURAGE HHWA +3
    (0x1E7ED, 0x1E7EE),  # ETHIOPIC SYLLABLE GURAGE MWI +1
    (0x1E7F0, 0x1E7FE),  # ETHIOPIC SYLLABLE GURAGE QWI +14
    (0x2A6DE, 0x2A6DF),  # CJK UNIFIED IDEOGRAPH-2A6DE +1
    (0x2B735, 0x2B739),  # CJK UNIFIED IDEOGRAPH-2B735 +4
    (0x2EBF0, 0x2EE5D),  # CJK UNIFIED IDEOGRAPH-2EBF0 +621
    (0x31350, 0x323AF),  # CJK UNIFIED IDEOGRAPH-31350 +4191
)

#: The same table expanded for O(1) membership: 5,674 one-character strings.
_XID_CHARS_ADDED_BY_CPYTHON_313: frozenset[str] = frozenset(
    chr(codepoint)
    for first, last in _XID_RANGES_ADDED_BY_CPYTHON_313
    for codepoint in range(first, last + 1)
)

# The same measurement, one release at a time after 3.13: the codepoints
# ``("a" + chr(cp)).isidentifier()`` accepts on CPython 3.14.7 (Unicode 16.0)
# and not on 3.13.13 (15.1), then on 3.15.2 (17.0) and not on 3.14.7. Neither
# step removed a codepoint. Each new CPython release that moves to a newer
# Unicode gets its own table here, measured the same way, and a row in
# ``_XID_ADDED_BY_CPYTHON``.
#
# 3.13.13 -> 3.14.7: 31 ranges, 4,433 codepoints.
_XID_RANGES_ADDED_BY_CPYTHON_314: tuple[tuple[int, int], ...] = (
    (0x0897, 0x0897),  # ARABIC PEPET
    (0x1C89, 0x1C8A),  # CYRILLIC CAPITAL LETTER TJE +1
    (0xA7CB, 0xA7CD),  # LATIN CAPITAL LETTER RAMS HORN +2
    (0xA7DA, 0xA7DC),  # LATIN CAPITAL LETTER LAMBDA +2
    (0x105C0, 0x105F3),  # TODHRI LETTER A +51
    (0x10D40, 0x10D65),  # GARAY DIGIT ZERO +37
    (0x10D69, 0x10D6D),  # GARAY VOWEL SIGN E +4
    (0x10D6F, 0x10D85),  # GARAY REDUPLICATION MARK +22
    (0x10EC2, 0x10EC4),  # ARABIC LETTER DAL WITH TWO DOTS VERTICALLY BELOW +2
    (0x10EFC, 0x10EFC),  # ARABIC COMBINING ALEF OVERLAY
    (0x11380, 0x11389),  # TULU-TIGALARI LETTER A +9
    (0x1138B, 0x1138B),  # TULU-TIGALARI LETTER EE
    (0x1138E, 0x1138E),  # TULU-TIGALARI LETTER AI
    (0x11390, 0x113B5),  # TULU-TIGALARI LETTER OO +37
    (0x113B7, 0x113C0),  # TULU-TIGALARI SIGN AVAGRAHA +9
    (0x113C2, 0x113C2),  # TULU-TIGALARI VOWEL SIGN EE
    (0x113C5, 0x113C5),  # TULU-TIGALARI VOWEL SIGN AI
    (0x113C7, 0x113CA),  # TULU-TIGALARI VOWEL SIGN OO +3
    (0x113CC, 0x113D3),  # TULU-TIGALARI SIGN ANUSVARA +7
    (0x113E1, 0x113E2),  # TULU-TIGALARI VEDIC TONE SVARITA +1
    (0x116D0, 0x116E3),  # MYANMAR PAO DIGIT ZERO +19
    (0x11BC0, 0x11BE0),  # SUNUWAR LETTER DEVI +32
    (0x11BF0, 0x11BF9),  # SUNUWAR DIGIT ZERO +9
    (0x11F5A, 0x11F5A),  # KAWI SIGN NUKTA
    (0x13460, 0x143FA),  # EGYPTIAN HIEROGLYPH-13460 +3994
    (0x16100, 0x16139),  # GURUNG KHEMA LETTER A +57
    (0x16D40, 0x16D6C),  # KIRAT RAI SIGN ANUSVARA +44
    (0x16D70, 0x16D79),  # KIRAT RAI DIGIT ZERO +9
    (0x18CFF, 0x18CFF),  # KHITAN SMALL SCRIPT CHARACTER-18CFF
    (0x1CCF0, 0x1CCF9),  # OUTLINED DIGIT ZERO +9
    (0x1E5D0, 0x1E5FA),  # OL ONAL LETTER O +42
)

# 3.14.7 -> 3.15.2: 27 ranges, 4,699 codepoints. Arabic letters and marks,
# the Telugu and Kannada archaic shrii, combining diacritics, Latin Extended-D
# letters, Sharada vowel signs, four new scripts (Sidetic, Tolong Siki, Beria
# Erfe, Tai Yo), Tangut ideographs and components, and CJK Extension J.
_XID_RANGES_ADDED_BY_CPYTHON_315: tuple[tuple[int, int], ...] = (
    (0x088F, 0x088F),  # ARABIC LETTER NOON WITH RING ABOVE
    (0x0C5C, 0x0C5C),  # TELUGU ARCHAIC SHRII
    (0x0CDC, 0x0CDC),  # KANNADA ARCHAIC SHRII
    (0x1ACF, 0x1ADD),  # COMBINING DOUBLE CARON +14
    (0x1AE0, 0x1AEB),  # COMBINING LEFT TACK ABOVE +11
    (0xA7CE, 0xA7CF),  # LATIN CAPITAL LETTER PHARYNGEAL VOICED FRICATIVE +1
    (0xA7D2, 0xA7D2),  # LATIN CAPITAL LETTER DOUBLE THORN
    (0xA7D4, 0xA7D4),  # LATIN CAPITAL LETTER DOUBLE WYNN
    (0xA7F1, 0xA7F1),  # MODIFIER LETTER CAPITAL S
    (0x10940, 0x10959),  # SIDETIC LETTER N01 +25
    (0x10EC5, 0x10EC7),  # ARABIC SMALL YEH BARREE WITH TWO DOTS BELOW +2
    (0x10EFA, 0x10EFB),  # ARABIC DOUBLE VERTICAL BAR BELOW +1
    (0x11B60, 0x11B67),  # SHARADA VOWEL SIGN OE +7
    (0x11DB0, 0x11DDB),  # TOLONG SIKI LETTER I +43
    (0x11DE0, 0x11DE9),  # TOLONG SIKI DIGIT ZERO +9
    (0x16EA0, 0x16EB8),  # BERIA ERFE CAPITAL LETTER ARKAB +24
    (0x16EBB, 0x16ED3),  # BERIA ERFE SMALL LETTER ARKAB +24
    (0x16FF2, 0x16FF6),  # CHINESE SMALL SIMPLIFIED ER +4
    (0x187F8, 0x187FF),  # TANGUT IDEOGRAPH-187F8 +7
    (0x18D09, 0x18D1E),  # TANGUT IDEOGRAPH-18D09 +21
    (0x18D80, 0x18DF2),  # TANGUT COMPONENT-769 +114
    (0x1E6C0, 0x1E6DE),  # TAI YO LETTER LOW KO +30
    (0x1E6E0, 0x1E6F5),  # TAI YO LETTER AA +21
    (0x1E6FE, 0x1E6FF),  # TAI YO SYMBOL MUEANG +1
    (0x2B73A, 0x2B73F),  # CJK UNIFIED IDEOGRAPH-2B73A +5
    (0x2CEA2, 0x2CEAD),  # CJK UNIFIED IDEOGRAPH-2CEA2 +11
    (0x323B0, 0x33479),  # CJK UNIFIED IDEOGRAPH-323B0 +4297
)


def _expand(ranges: tuple[tuple[int, int], ...]) -> frozenset[str]:
    return frozenset(
        chr(codepoint) for first, last in ranges for codepoint in range(first, last + 1)
    )


#: Every identifier character added after Python 3.10, the supported floor, by
#: the first CPython release that accepts it. One measured delta per release.
#: The 3.13 row is the whole 3.10 -> 3.13 measurement, so a character 3.11 or
#: 3.12 added is reported as needing 3.13: conservative, never permissive.
_XID_ADDED_BY_CPYTHON: dict[tuple[int, int], frozenset[str]] = {
    (3, 13): _XID_CHARS_ADDED_BY_CPYTHON_313,
    (3, 14): _expand(_XID_RANGES_ADDED_BY_CPYTHON_314),
    (3, 15): _expand(_XID_RANGES_ADDED_BY_CPYTHON_315),
}

#: The Unicode version each row's CPython release reads identifiers with.
_UNICODE_OF_CPYTHON: dict[tuple[int, int], str] = {
    (3, 13): "15.1",
    (3, 14): "16.0",
    (3, 15): "17.0",
}

#: The one release boundary a pack keeps two spellings across. The pack
#: exporter writes the files below it without the 3.13 characters that carry
#: no sound (ZWJ, ZWNJ, the katakana middle dots) and restores the full
#: spelling in the 3.13 file. A character a later release added has no such
#: second spelling, so the exporter refuses it and the review check says so.
TIERED_IDENTIFIER_RELEASE: tuple[int, int] = (3, 13)


def interpreter_needed_for_identifier(value: str) -> tuple[int, int] | None:
    """The CPython release a value's newest identifier character needs, from the pinned tables.

    ``None`` when ``value`` has no character added after Python 3.10, the
    supported floor; that says nothing else about whether ``value`` is an
    identifier. A character 3.11 or 3.12 added reads as needing 3.13, because
    the 3.13 table is the whole 3.10 -> 3.13 measurement. Static: it reads the
    tables, never the running interpreter, so every interpreter gets the same
    answer.
    """
    needed: tuple[int, int] | None = None
    for version, added in _XID_ADDED_BY_CPYTHON.items():
        if needed is not None and version <= needed:
            continue
        if any(ch in added for ch in value):
            needed = version
    return needed


def identifier_characters_newer_than(
    value: str, floor: tuple[int, int] = (3, 10)
) -> dict[tuple[int, int], list[str]]:
    """The characters of ``value`` a CPython release after ``floor`` added, by release.

    Keyed by the first release that accepts each character, oldest release
    first, each list sorted and without repeats. Empty when ``value`` needs
    nothing newer than ``floor``. Static, like
    :func:`interpreter_needed_for_identifier`: it reads the pinned tables,
    never the running interpreter. A ``floor`` of 3.11 or 3.12 still reports
    a 3.13-table character, because that table is the whole 3.10 -> 3.13
    measurement.
    """
    found: dict[tuple[int, int], list[str]] = {}
    for release in sorted(_XID_ADDED_BY_CPYTHON):
        if release <= floor:
            continue
        added = _XID_ADDED_BY_CPYTHON[release]
        characters = sorted({ch for ch in value if ch in added})
        if characters:
            found[release] = characters
    return found


def describe_newer_identifier_characters(
    value: str, floor: tuple[int, int] = (3, 10)
) -> str:
    """Name each character ``value`` uses that a release after ``floor`` added.

    One function for every surface that reports such a character, so each
    gives the code point and the release it needs in the same form:
    ``U+0897 ARABIC PEPET (CPython 3.14+), U+200D ZERO WIDTH JOINER (CPython
    3.13+)``. Newest release first; an empty string when there is nothing to
    name. The code point and the release come from the pinned tables. The
    character name comes from the running interpreter, so one whose Unicode
    data predates the character leaves the name out: ``U+0897 (CPython
    3.14+)``.
    """
    parts: list[str] = []
    by_release = identifier_characters_newer_than(value, floor)
    for release in sorted(by_release, reverse=True):
        for ch in by_release[release]:
            name = unicodedata.name(ch, "")
            point = f"U+{ord(ch):04X} {name}" if name else f"U+{ord(ch):04X}"
            parts.append(f"{point} (CPython {release[0]}.{release[1]}+)")
    return ", ".join(parts)


@dataclass(frozen=True)
class Finding:
    """A single validation finding from the script-safety layer.

    Attributes:
        severity: ``"error"`` or ``"warning"``. Errors are pack-corrupting;
            warnings are advisory (none are emitted today but the field keeps
            the report shape stable).
        code: Stable machine-readable code (e.g. ``"nfkc-instability"``,
            ``"foreign-script"``) for grouping and CI filtering.
        location: Human-readable pointer to the offending value, usually
            ``"{section}.{key}"`` (e.g. ``"builtins.bool"``). For a cross-section
            finding (the same value colliding across sections) this is a
            comma-separated list of such pointers (e.g.
            ``"keywords.type, builtins.type"``).
        message: Human-readable explanation of the problem.
    """

    severity: str
    code: str
    location: str
    message: str


class LanguagePackMetadata(BaseModel):
    """Metadata section of a language pack.

    Optional descriptive fields that accompany the translations in a pack
    YAML file. None of these fields affect translation behavior; they exist
    for provenance, compatibility tracking, and community review workflows.

    Attributes:
        python_version_min: Minimum Python version the pack targets.
        python_version_max: Maximum Python version the pack targets.
        compatibility_tested: Python versions this pack has been validated against.
        last_updated: ISO 8601 date of the last edit to this pack.
        community_reviewed: True once the pack has passed community validation.
        author: Pack contributor name or handle.
        license: SPDX license identifier for the translations.
        review_status: Review-ladder stage (CORE-1453 trust tiers). Every
            pack starts ``experimental``; native review promotes it to
            ``reviewed``; ratification promotes it to ``official``. Only
            ``official`` packs load without a warning in strict mode.
        pack_version: The pack's release number (``0.0.5``), not the Python
            grammar it targets (that is the pack's ``version``). Filled by
            ``LanguagePackLoader.load`` from ``__version__`` in the pack's
            own ``__init__.py``, in the directory its tables came from
            (CORE-1893). A pack file never states it: one that does is
            refused, so the release number has one source.
    """

    model_config = ConfigDict(extra="forbid")

    python_version_min: str | None = None
    python_version_max: str | None = None
    compatibility_tested: list[str] = Field(default_factory=list)
    last_updated: str | None = None
    community_reviewed: bool = False
    author: str | None = None
    license: str | None = None
    review_status: Literal["experimental", "reviewed", "official"] = "experimental"
    pack_version: str | None = None

    @field_validator("pack_version", mode="before")
    @classmethod
    def _pack_version_is_not_stated(cls, value: object) -> object:
        """Refuse a release number written into pack data (CORE-1893).

        The loader sets the field on a loaded pack without validating it
        again (``model_copy``), so this refuses only what pack data says.
        Any value, ``null`` included, counts as stating it.
        """
        raise ValueError(
            "metadata.pack_version must not be stated in a pack file: the "
            "loader fills it from __version__ in the pack's __init__.py "
            "(CORE-1893)"
        )

    # CORE-1453: part of the "packs are data, not code" contract.
    @model_validator(mode="after")
    def validate_url_schemes(self) -> "LanguagePackMetadata":
        """Only http(s) URLs may appear in metadata strings."""
        for field_name in type(self).model_fields:
            value = getattr(self, field_name)
            items = value if isinstance(value, list) else [value]
            for item in items:
                if not isinstance(item, str):
                    continue
                for scheme in find_disallowed_url_schemes(item):
                    raise ValueError(
                        f"URL scheme '{scheme}' in metadata.{field_name} is "
                        "not allowed: only http(s) schemes are permitted in "
                        "pack metadata (CORE-1453)"
                    )
        return self


class CulturalNote(BaseModel):
    """Cultural context note for a translation."""

    keyword: str = Field(..., min_length=1)
    note: str = Field(..., min_length=1)
    language: str = Field(..., min_length=2, max_length=10)


class LanguagePackSchema(BaseModel):
    """Schema for language pack YAML files.

    Conforms to MLCP v1.0 specification for multilingual code protocol.
    Reference: libs/i18n/docs/VALIDATION.md

    Attributes:
        language: Target natural language code (ISO 639-1 or 639-2).
        target: Target programming language (e.g., ``"python"``).
        version: Python version string (e.g., ``"3.13"``).
        extends: Optional relative path to a parent pack for inheritance.
        keywords: Python keyword translations (e.g., ``{"def": "definir"}``).
        builtins: Built-in function and type translations.
        exceptions: Exception class name translations.
        implicit_params: Translations for Python conventions like ``self`` and
            ``cls`` that aren't actual Python keywords but are treated
            deterministically by Legesher (CORE-710).
        operators: Operator translations (MLCP extended field).
        standard_library: Stdlib symbol translations (MLCP extended field).
        members: Member/property-name translations (e.g. ``.length``,
            ``.log``) — labels bounded by their receiver, so one native word
            may serve several receivers. Used by member-bearing targets such
            as JavaScript; in-partition uniqueness applies, cross-partition
            homonyms are legal (MLCP extended field, CORE-1582).
        symbols: What each Python symbol is CALLED in this language, keyed
            by the stable slug from
            :mod:`legesher_i18n.vocabulary_definitions` (``colon`` ->
            "dos puntos"). Prose, for teaching text and error messages —
            never an identifier, never executed (CORE-1396).
        variable_conventions: The idiomatic short name this language's
            programmers reach for, keyed by the ROLE it fills
            (``loop_index`` -> ``i``). Real identifiers: this is advice a
            developer types into their own code (CORE-1396).
        messages: Localized error-message templates, nested by
            implementation (``cpython``) and keyed by the catalog key
            (``NameError.not_defined``). Each entry carries ``text`` and
            ``src``, a fingerprint of the English template it translates.
            Only the shape is validated here; see
            :mod:`legesher_i18n.pack_messages` (CORE-2630).
        cultural_notes: Per-term cultural context notes.
        metadata: Optional pack metadata block.
    """

    # Packs are data, not code (CORE-1453): keys outside the schema fail
    # closed rather than being silently ignored.
    model_config = ConfigDict(extra="forbid")

    # MLCP v1.0 Core Required Fields
    language: str = Field(..., min_length=2, max_length=3)
    target: str = Field(..., min_length=2)
    version: str = Field(..., pattern=r"^\d+\.\d+$")

    # MLCP v1.0 Optional Fields
    extends: str | None = None
    keywords: dict[str, str] = Field(default_factory=dict)
    builtins: dict[str, str] = Field(default_factory=dict)
    exceptions: dict[str, str] = Field(default_factory=dict)
    implicit_params: dict[str, str] = Field(default_factory=dict)

    # MLCP v1.0 Extended Optional Fields
    members: dict[str, str] = Field(default_factory=dict)
    operators: dict[str, str] = Field(default_factory=dict)
    standard_library: dict[str, str] = Field(default_factory=dict)
    cultural_notes: list[CulturalNote] = Field(default_factory=list)

    # Vocabulary partition (CORE-1396). Both default empty, so every pack
    # shipped before this partition existed validates unchanged.
    symbols: dict[str, str] = Field(default_factory=dict)
    variable_conventions: dict[str, str] = Field(default_factory=dict)

    # Localized error messages (CORE-2630). Defaults empty, so a pack
    # without the section validates unchanged. An entry is an open mapping
    # on purpose, field names included (YAML reads ``on:`` or ``1:`` as a
    # non-string key): only ``text`` and ``src`` are checked at load, and a
    # field a later release adds must not make the pack unloadable on this
    # one.
    messages: dict[str, dict[str, dict[Any, Any]]] = Field(default_factory=dict)

    # Metadata
    metadata: LanguagePackMetadata | None = None

    @field_validator("language")
    @classmethod
    def validate_language_code(cls, v: str) -> str:
        """Validate language code format (ISO 639-1/639-2).

        ISO 639-1: 2-letter codes (primary standard)
        ISO 639-2: 3-letter codes (extended support)
        """
        if not v.isalpha():
            raise ValueError(f"Language code must be alphabetic: {v}")

        # Enforce ISO 639 standards: 2 or 3 letters only
        if len(v) not in (2, 3):
            raise ValueError(
                f"Language code must be 2 or 3 letters (ISO 639-1/639-2): '{v}' "
                f"has {len(v)} letters"
            )

        return v.lower()

    @field_validator("target")
    @classmethod
    def validate_target(cls, v: str) -> str:
        """Validate target language (programming language)."""
        # Target allowlist is CORE-1503's per-target profile data — no gate here yet.
        return v.lower()

    @field_validator("extends")
    @classmethod
    def validate_extends_path(cls, v: str | None) -> str | None:
        """Validate extends path for security (prevent path traversal).

        Allows one level up for version inheritance (e.g., ../3.10/es.yml)
        but prevents deeper traversal or absolute paths.
        """
        if v is None:
            return v

        # Reject absolute paths
        if v.startswith("/"):
            raise ValueError(f"Absolute paths not allowed in extends: {v}")

        # Allow one level up for version inheritance (../X.Y/file.yml)
        if ".." in v:
            # Count occurrences of ../
            if v.count("../") > 1:
                raise ValueError(
                    f"Multiple parent directory traversal not allowed: {v}"
                )

            # Must start with exactly one ../
            if not v.startswith("../"):
                raise ValueError(f"Invalid path traversal pattern: {v}")

        # Extends should be a relative path to YAML
        if not (v.endswith(".yml") or v.endswith(".yaml")):
            raise ValueError(f"Extends must point to a YAML file: {v}")

        return v

    @field_validator("symbols")
    @classmethod
    def validate_symbols(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate the ``symbols`` mapping — prose names, not identifiers.

        Deliberately NOT routed through :meth:`validate_mappings`: a symbol
        name is what a person says out loud ("opening parenthesis", "guion
        bajo"). It has spaces, it is never tokenized, and the identifier
        gate would reject every correct value.

        The gate that does apply is
        :func:`legesher_i18n.selection.vocabulary_value_error`, so the pack
        layer and the database write boundary can never disagree about what
        is publishable.
        """
        from .selection import vocabulary_value_error

        for key, value in v.items():
            if not key or not isinstance(key, str):
                raise ValueError("Empty keys not allowed in symbols")
            if not isinstance(value, str):
                raise ValueError(f"symbols values must be strings: {key}={value!r}")
            error = vocabulary_value_error("symbols", key, value)
            if error is not None:
                raise ValueError(error)
        return v

    @field_validator("variable_conventions")
    @classmethod
    def validate_variable_conventions(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate ``variable_conventions`` — real identifiers, one authority.

        Deliberately NOT routed through :meth:`validate_mappings`: that gate
        enforces what a term *translation* needs and nothing more. A
        recommended variable name takes the vocabulary gate,
        :func:`legesher_i18n.selection.vocabulary_value_error`, which carries
        the identifier check PLUS the rules a translation does not (no
        trailing ``*``, no identifier character newer than the 3.10 floor,
        normalization-stability with the SARA-AM allowance) — and it is the
        SAME function the database write boundary calls, so pack-load and
        the DB gate cannot return different verdicts for one value. They
        used to: the DB gate accepted the literal ``'except*'`` (via the
        ``SOFT_KEYWORDS`` short-circuit) and the fullwidth ``ｉ`` (which
        CPython NFKC-folds to ``i`` at parse time) while this layer rejected
        the first and, worse, also accepted the second.
        """
        from .selection import vocabulary_value_error

        for key, value in v.items():
            if not key or not isinstance(key, str):
                raise ValueError("Empty keys not allowed in variable_conventions")
            if not isinstance(value, str):
                raise ValueError(
                    f"variable_conventions values must be strings: {key}={value!r}"
                )
            error = vocabulary_value_error("variable_conventions", key, value)
            if error is not None:
                raise ValueError(error)
        return v

    @field_validator("messages", mode="before")
    @classmethod
    def validate_messages(cls, v: Any) -> Any:
        """Validate the shape of the ``messages`` section.

        Runs before type coercion so every problem is reported with the path
        of the offending value, in one error. The rules are
        :func:`legesher_i18n.pack_messages.messages_structure_errors`:
        structure only. Whether an entry is usable (its fingerprint, its
        placeholders, its key) is decided when the catalog is joined, where
        a failing entry is skipped and the pack still loads.
        """
        if v is None:
            return {}
        errors = messages_structure_errors(v)
        if errors:
            raise ValueError("; ".join(errors))
        return v

    @field_validator(
        "keywords",
        "builtins",
        "exceptions",
        "implicit_params",
        "members",
        "operators",
        "standard_library",
    )
    @classmethod
    def validate_mappings(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate keyword/builtin/exception/implicit_param/operator/stdlib mappings.

        Translations must be valid Python identifiers to work with the
        TokenTranslator, which uses Python's tokenize module.
        """
        for key, value in v.items():
            if not key or not value:
                raise ValueError("Empty keys or values not allowed in mappings")
            if not isinstance(value, str):
                raise ValueError(f"Mapping values must be strings: {key}={value}")

            # Check for leading/trailing whitespace
            if value != value.strip():
                raise ValueError(
                    f"Translation has leading/trailing whitespace: '{key}' -> '{value}'. "
                    f"Use '{value.strip()}' instead."
                )

            # Check for valid Python identifier (required for TokenTranslator)
            # Note: We use a relaxed check that allows Unicode letters per PEP 3131
            # Special case: soft keywords like 'except*' can have translations ending with '*'
            if not cls._is_valid_identifier(value, source_key=key):
                # Name the constraint that actually failed. The generic
                # message blames spaces and punctuation, which is misleading
                # for a mirror violation — 'abgesehenvon' has neither
                # (CORE-1839).
                if key.endswith("*") and not value.endswith("*"):
                    raise ValueError(
                        f"Translation must carry the trailing '*' its term has: "
                        f"'{key}' -> '{value}'."
                    )
                if value.endswith("*") and not key.endswith("*"):
                    raise ValueError(
                        f"Translation carries a trailing '*' its term does not have: "
                        f"'{key}' -> '{value}'."
                    )
                raise ValueError(
                    f"Translation is not a valid Python identifier: '{key}' -> '{value}'. "
                    "Translations must not contain spaces, punctuation, or escape sequences."
                )
        return v

    @classmethod
    def _is_valid_identifier(cls, value: str, source_key: str | None = None) -> bool:
        """Check if a value is a valid Python identifier or soft keyword.

        Per PEP 3131, Python identifiers can contain Unicode letters and digits,
        but must start with a letter or underscore, and cannot contain spaces
        or most punctuation.

        Special case: Soft keywords like 'except*' (Python 3.11+) are allowed
        even though they contain special characters. Translations of soft keywords
        (e.g., 'excepto*' for Spanish 'except*') are also allowed.

        Args:
            value: The translation value to check
            source_key: The original English keyword (used to detect soft keyword translations)

        Returns:
            True if valid Python identifier or soft keyword, False otherwise
        """
        if not value:
            return False

        # The trailing '*' must MIRROR the source term's, in both directions
        # (CORE-1839). The translator handles these as compounds: it strips a
        # trailing '*' from the translation and re-emits the source's own '*'
        # token (legesher_core/transformer.py). A translation missing the
        # mirror is invisible to that path in reverse, so the plain 'except'
        # entry matches instead and the '*' lands on an already complete
        # 'except*' — 'except**', which does not parse. Nine shipped packs
        # were in that state and every gate passed them, because this check
        # previously only ALLOWED the mirror instead of demanding it.
        #
        # Keyed on the source term's own trailing '*', not on SOFT_KEYWORDS
        # membership: a soft keyword without one (a future 'match'/'case'
        # entry) must not be forced to grow an asterisk.
        #
        # This runs BEFORE the SOFT_KEYWORDS short-circuit below. That
        # short-circuit accepts the literal 'except*' as a VALUE, and with a
        # known term that is wrong in both directions — it would let
        # `print: except*` through.
        if source_key is not None:
            if source_key.endswith("*"):
                if not value.endswith("*"):
                    return False
                base_value = value[:-1]
                # Exactly one marker. Without this the recursive call below
                # drops source_key, the base 'except*' hits the SOFT_KEYWORDS
                # short-circuit, and 'except*: except**' validates — the very
                # corrupt form this rule exists to reject.
                if not base_value or base_value.endswith("*"):
                    return False
                return cls._is_valid_identifier(base_value)
            if value.endswith("*"):
                return False

        # No term context: a bare soft keyword is a legal value on its own
        # (e.g. the English pack's 'except*'). Only reachable when the caller
        # supplied no source_key, since the mirror rule above decides it
        # whenever the term is known.
        if value in SOFT_KEYWORDS:
            return True

        # Quick check: if it contains spaces, it's invalid
        if " " in value:
            return False

        # Check for common invalid characters (escape sequences, punctuation)
        invalid_chars = [
            "\\",
            "«",
            "»",
            "¢",
            "£",
            "~",
            "@",
            "#",
            "$",
            "%",
            "^",
            "&",
            "*",
        ]
        for char in invalid_chars:
            if char in value:
                return False

        # Use Python's isidentifier() for the actual check
        # This handles Unicode letters properly per PEP 3131
        return value.isidentifier()


class SchemaValidator:
    """Validate language packs and check completeness against the canonical pack.

    Wraps Pydantic validation with domain-specific checks: path-traversal
    prevention for ``extends`` references, completeness scoring against the
    English reference pack, and human-readable error messages suitable for
    CLI output. All methods are static — the class is a namespace for
    related validation routines.

    Example:
        >>> import yaml
        >>> from pathlib import Path
        >>> pack_path = Path("libs/i18n/language-packs/python/es/legesher_i18n_python_es/packs/3.10.yml")
        >>> pack_data = yaml.safe_load(pack_path.read_text())
        >>> schema = SchemaValidator.validate_pack(pack_data, pack_path)
        >>> schema.language
        'es'
    """

    @staticmethod
    def validate_pack(pack_data: dict[str, Any], pack_path: Path) -> LanguagePackSchema:
        """Validate a language pack against the schema.

        Args:
            pack_data: Raw pack data from YAML
            pack_path: Path to pack file (for error messages)

        Returns:
            Validated LanguagePackSchema instance

        Raises:
            PackValidationError: If validation fails
        """
        try:
            return LanguagePackSchema(**pack_data)
        except Exception as e:
            errors = [str(e)]
            raise PackValidationError(str(pack_path), errors)

    @staticmethod
    def check_required_fields(pack_data: dict[str, Any], pack_path: Path) -> list[str]:
        """Check if all required fields are present.

        Args:
            pack_data: Raw pack data from YAML
            pack_path: Path to pack file (for error messages)

        Returns:
            List of missing field names (empty if all present)
        """
        required = ["language", "target", "version"]
        missing = []

        for field in required:
            if field not in pack_data:
                missing.append(field)

        return missing

    @staticmethod
    def check_completeness(
        pack_schema: LanguagePackSchema,
        expected_keywords: set[str] | None = None,
    ) -> list[str]:
        """Check if a language pack is complete.

        Optionally compare against a set of expected keywords to find missing
        translations.

        Args:
            pack_schema: Validated language pack
            expected_keywords: Set of keywords that should be present

        Returns:
            List of warning messages about missing translations
        """
        warnings = []

        # Check if pack has any keywords
        if not pack_schema.keywords:
            warnings.append("No keywords defined in pack")

        # Check against expected keywords if provided
        if expected_keywords:
            defined = set(pack_schema.keywords.keys())
            missing = expected_keywords - defined

            if missing:
                warnings.append(
                    f"Missing translations for {len(missing)} keywords: "
                    f"{', '.join(sorted(list(missing)[:10]))}"
                    + ("..." if len(missing) > 10 else "")
                )

        # Check metadata completeness
        if not pack_schema.metadata:
            warnings.append("No metadata section defined")
        elif pack_schema.metadata:
            if not pack_schema.metadata.last_updated:
                warnings.append("Metadata missing last_updated field")
            if not pack_schema.metadata.python_version_min:
                warnings.append("Metadata missing python_version_min field")

        return warnings

    @staticmethod
    def validate_inheritance_path(
        extends_path: str,
        current_pack_path: Path,
        sandbox_root: Path,
    ) -> Path:
        """Validate and resolve an inheritance path.

        The sandbox check is unconditional: the resolved path must stay
        within ``sandbox_root``. Callers pick the sandbox root appropriate
        for the pack layout in use — currently always the ``packs/``
        directory that contains the current pack file.

        Args:
            extends_path: Path from extends field (relative)
            current_pack_path: Path to current pack file
            sandbox_root: Directory that the resolved path must stay within

        Returns:
            Resolved absolute path to parent pack

        Raises:
            PackValidationError: If path is invalid or insecure
        """
        try:
            # Resolve path relative to current pack
            pack_dir = current_pack_path.parent
            resolved = (pack_dir / extends_path).resolve()

            # Ensure resolved path is within the sandbox, regardless of layout
            sandbox_resolved = sandbox_root.resolve()
            try:
                resolved.relative_to(sandbox_resolved)
            except ValueError:
                raise PackValidationError(
                    str(current_pack_path),
                    [
                        f"Path traversal detected: {extends_path} escapes sandbox "
                        f"root {sandbox_resolved}"
                    ],
                )

            # Check if file exists
            if not resolved.exists():
                raise PackValidationError(
                    str(current_pack_path), [f"Parent pack not found: {extends_path}"]
                )

            return resolved

        except Exception as e:
            if isinstance(e, PackValidationError):
                raise
            raise PackValidationError(
                str(current_pack_path), [f"Invalid extends path: {extends_path} - {e}"]
            )

    @staticmethod
    def check_completeness_enhanced(
        pack_schema: LanguagePackSchema,
        version_index_path: Path | None = None,
    ) -> dict[str, Any]:
        """Enhanced completeness checking with version-index integration.

        Provides detailed analysis of pack completeness including:
        - Percentage of expected keywords translated
        - Missing critical keywords
        - Metadata completeness score
        - Recommendations for improvement

        Args:
            pack_schema: Validated language pack
            version_index_path: Optional path to version-index.yml

        Returns:
            Dictionary with enhanced completeness results:
            - completeness_percentage: float - 0.0 to 1.0
            - missing_keywords: list - Keywords that should be translated
            - missing_builtins: list - Critical builtins not translated
            - metadata_score: float - Metadata completeness (0.0 to 1.0)
            - recommendations: list - Actionable improvement suggestions
            - passed: bool - True if meets minimum threshold (90%)
        """
        results: dict[str, Any] = {
            "completeness_percentage": 0.0,
            "missing_keywords": [],
            "missing_builtins": [],
            "metadata_score": 0.0,
            "recommendations": [],
            "passed": False,
        }

        # Get expected keywords from version index if available
        expected_keywords: set[str] = set()
        if version_index_path and version_index_path.exists():
            try:
                from .version_index import VersionIndex

                index = VersionIndex.load(version_index_path)
                expected_keywords = index.get_all_keywords(pack_schema.version)
            except (VersionIndexError, Exception):
                # Fall back to basic check if version index unavailable
                pass

        # Calculate keyword completeness
        if expected_keywords:
            defined_keywords = set(pack_schema.keywords.keys())
            missing = expected_keywords - defined_keywords
            results["missing_keywords"] = sorted(list(missing))
            results["completeness_percentage"] = (
                len(defined_keywords) / len(expected_keywords)
                if expected_keywords
                else 0.0
            )
        elif pack_schema.keywords:
            # No version index, but pack has keywords - give benefit of doubt
            results["completeness_percentage"] = 0.75
        else:
            results["completeness_percentage"] = 0.0
            results["recommendations"].append(
                "No keywords defined - add translations for Python keywords"
            )

        # Check for critical builtins (commonly used)
        critical_builtins = {"print", "len", "range", "str", "int", "list", "dict"}
        defined_builtins = set(pack_schema.builtins.keys())
        missing_builtins = critical_builtins - defined_builtins
        results["missing_builtins"] = sorted(list(missing_builtins))

        if missing_builtins:
            results["recommendations"].append(
                f"Add translations for critical builtins: {', '.join(sorted(list(missing_builtins)[:5]))}"
            )

        # Calculate metadata completeness score
        metadata_score = 0.0
        if pack_schema.metadata:
            # Each field worth ~14% (7 fields total)
            if pack_schema.metadata.last_updated:
                metadata_score += 0.14
            if pack_schema.metadata.python_version_min:
                metadata_score += 0.14
            if pack_schema.metadata.python_version_max:
                metadata_score += 0.14
            if pack_schema.metadata.compatibility_tested:
                metadata_score += 0.14
            if pack_schema.metadata.author:
                metadata_score += 0.14
            if pack_schema.metadata.license:
                metadata_score += 0.14
            if pack_schema.metadata.community_reviewed:
                metadata_score += 0.14

            results["metadata_score"] = min(metadata_score, 1.0)
        else:
            results["recommendations"].append(
                "Add metadata section with author, last_updated, and version info"
            )

        # Generate recommendations based on completeness
        if results["completeness_percentage"] < 0.5:
            results["recommendations"].append(
                f"Pack is only {results['completeness_percentage']:.0%} complete - add more keyword translations"
            )
        elif results["completeness_percentage"] < 0.9:
            results["recommendations"].append(
                f"Pack is {results['completeness_percentage']:.0%} complete - {len(results['missing_keywords'])} keywords remaining"
            )

        # Check if pack passes minimum threshold (90% keywords + 50% metadata)
        results["passed"] = (
            results["completeness_percentage"] >= 0.9
            and results["metadata_score"] >= 0.5
        )

        return results

    @staticmethod
    def check_duplicates(pack_schema: LanguagePackSchema) -> dict[str, Any]:
        """Check for duplicate translations (reversibility issues).

        Detects when multiple source terms map to the same target translation,
        which can cause ambiguity when translating back to the source language.

        Two classes of collision are detected:

        1. **Intra-section duplicates** — two source terms in the SAME
           section (e.g., two keywords) mapping to the same translation.
           Each section produces its own ``{section}_duplicates`` list.
        2. **Cross-section collisions** (CORE-710) — the SAME translation
           value appears in TWO OR MORE different sections (e.g., a
           ``implicit_params.self`` value matching a ``keywords.in`` value).
           This is exactly the AYA-213 Cycle-4 Urdu failure mode the
           implicit_params category was introduced to prevent: at runtime
           the dispatch order resolves keyword first, so the
           reserved-word value silently round-trips to the wrong source
           token. ``cross_section_collisions`` lists these.

        Args:
            pack_schema: Validated language pack

        Returns:
            Dictionary with duplicate detection results:
            - passed: bool - True if no duplicates found
            - keyword_duplicates: list of conflicts in keywords
            - builtin_duplicates: list of conflicts in builtins
            - exception_duplicates: list of conflicts in exceptions
            - implicit_param_duplicates: list of conflicts in reserved words
            - operator_duplicates: list of conflicts in operators
            - stdlib_duplicates: list of conflicts in standard_library
            - cross_section_collisions: list of values appearing in
              multiple sections (CORE-710 reversibility guard)
        """

        def find_duplicate_values(mappings: dict[str, str]) -> list[dict[str, Any]]:
            """Find values that appear multiple times within ONE section."""
            reverse_map: dict[str, list[str]] = {}
            for key, value in mappings.items():
                if value in reverse_map:
                    reverse_map[value].append(key)
                else:
                    reverse_map[value] = [key]

            duplicates = []
            for translation, source_terms in reverse_map.items():
                if len(source_terms) > 1:
                    duplicates.append(
                        {
                            "translation": translation,
                            "source_terms": sorted(source_terms),
                            "count": len(source_terms),
                        }
                    )

            return duplicates

        def find_cross_section_collisions(
            sections: list[tuple[str, dict[str, str]]],
        ) -> list[dict[str, Any]]:
            """Find translation values appearing in two or more sections.

            Each entry's ``locations`` lists every (section, source_key)
            pair where the translation appears. Only collisions spanning
            at least two distinct sections are reported — pure intra-section
            duplicates are caught by ``find_duplicate_values`` above and
            would double-count if included here.
            """
            by_value: dict[str, list[tuple[str, str]]] = {}
            for section_name, mapping in sections:
                for source_key, target_value in mapping.items():
                    by_value.setdefault(target_value, []).append(
                        (section_name, source_key)
                    )

            collisions = []
            for translation, locations in by_value.items():
                sections_seen = {section for section, _ in locations}
                if len(sections_seen) > 1:
                    collisions.append(
                        {
                            "translation": translation,
                            "locations": [
                                {"section": s, "source_key": k}
                                for s, k in sorted(locations)
                            ],
                            "count": len(locations),
                        }
                    )
            return collisions

        keyword_duplicates = find_duplicate_values(pack_schema.keywords)
        builtin_duplicates = find_duplicate_values(pack_schema.builtins)
        exception_duplicates = find_duplicate_values(pack_schema.exceptions)
        implicit_param_duplicates = find_duplicate_values(pack_schema.implicit_params)
        member_duplicates = find_duplicate_values(pack_schema.members)
        operator_duplicates = find_duplicate_values(pack_schema.operators)
        stdlib_duplicates = find_duplicate_values(pack_schema.standard_library)

        # NOTE: ``members`` is deliberately ABSENT from the cross-section list
        # (CORE-1582): members are labels bounded by their receiver, so a
        # member value matching a keyword/builtin value is a legal homonym on
        # member-bearing targets, not a reversibility break. In-partition
        # uniqueness (``member_duplicates`` above) still applies.
        cross_section_collisions = find_cross_section_collisions(
            [
                ("keyword", pack_schema.keywords),
                ("builtin", pack_schema.builtins),
                ("exception", pack_schema.exceptions),
                ("implicit_param", pack_schema.implicit_params),
                ("operator", pack_schema.operators),
                ("standard_library", pack_schema.standard_library),
            ]
        )

        total_duplicates = (
            len(keyword_duplicates)
            + len(builtin_duplicates)
            + len(exception_duplicates)
            + len(implicit_param_duplicates)
            + len(member_duplicates)
            + len(operator_duplicates)
            + len(stdlib_duplicates)
            + len(cross_section_collisions)
        )

        return {
            "passed": total_duplicates == 0,
            "keyword_duplicates": keyword_duplicates,
            "builtin_duplicates": builtin_duplicates,
            "exception_duplicates": exception_duplicates,
            "implicit_param_duplicates": implicit_param_duplicates,
            "member_duplicates": member_duplicates,
            "operator_duplicates": operator_duplicates,
            "stdlib_duplicates": stdlib_duplicates,
            "cross_section_collisions": cross_section_collisions,
            "total_conflicts": total_duplicates,
        }

    @staticmethod
    def check_mlcp_conformance(pack_schema: LanguagePackSchema) -> dict[str, Any]:
        """Check MLCP v1.0 specification conformance.

        Validates that the language pack conforms to the Multilingual Code Protocol
        v1.0 specification as documented in libs/i18n/docs/VALIDATION.md

        Args:
            pack_schema: Validated language pack

        Returns:
            Dictionary with MLCP conformance results:
            - conformance_level: str - "core" | "extended" | "full"
            - passed: bool - True if meets at least "core" level
            - checks: dict - Individual check results
            - spec_version: str - MLCP version checked against
            - issues: list - Any conformance issues found
        """
        checks = {}
        issues = []

        # MLCP v1.0 Core Required Fields
        checks["has_language_field"] = bool(pack_schema.language)
        checks["has_target_field"] = bool(pack_schema.target)
        checks["has_version_field"] = bool(pack_schema.version)

        if not all(
            [
                checks["has_language_field"],
                checks["has_target_field"],
                checks["has_version_field"],
            ]
        ):
            issues.append(
                "Missing MLCP v1.0 core required fields (language, target, version)"
            )

        # ISO 639-1 Language Code Validation
        checks["valid_iso639_code"] = (
            len(pack_schema.language) == 2 and pack_schema.language.isalpha()
        )
        if not checks["valid_iso639_code"]:
            issues.append(
                f"Language code '{pack_schema.language}' is not a valid ISO 639-1 code (must be 2 letters)"
            )

        # Version Format Validation (X.Y)
        checks["valid_version_format"] = bool(
            pack_schema.version and "." in pack_schema.version
        )
        if not checks["valid_version_format"]:
            issues.append(
                f"Version '{pack_schema.version}' does not match MLCP format (expected X.Y)"
            )

        # MLCP v1.0 Extended: Keywords OR Builtins (at least one)
        checks["has_translations"] = bool(pack_schema.keywords or pack_schema.builtins)
        if not checks["has_translations"]:
            issues.append(
                "MLCP Extended requires either keywords or builtins translations"
            )

        # MLCP v1.0 Extended: Metadata section
        checks["has_metadata"] = pack_schema.metadata is not None
        if not checks["has_metadata"]:
            issues.append("MLCP Extended recommends metadata section")

        # Metadata Required Fields (if metadata exists)
        if pack_schema.metadata:
            checks["has_mlcp_version"] = True  # Not in our schema yet, but should be
            checks["has_authors"] = bool(pack_schema.metadata.author)
            checks["has_last_updated"] = bool(pack_schema.metadata.last_updated)

            if not checks["has_authors"]:
                issues.append(
                    "Metadata missing 'author' field (MLCP v1.0 recommendation)"
                )
            if not checks["has_last_updated"]:
                issues.append(
                    "Metadata missing 'last_updated' field (MLCP v1.0 requirement)"
                )
        else:
            checks["has_mlcp_version"] = False
            checks["has_authors"] = False
            checks["has_last_updated"] = False

        # Security: Path Traversal Prevention (already enforced by Pydantic)
        checks["security_path_traversal"] = True  # Validated by field_validator

        # MLCP v1.0 Full: Optional Extended Fields
        checks["has_members"] = bool(pack_schema.members)
        checks["has_operators"] = bool(pack_schema.operators)
        checks["has_stdlib"] = bool(pack_schema.standard_library)
        checks["has_cultural_notes"] = bool(pack_schema.cultural_notes)

        # Determine conformance level
        core_passed = all(
            [
                checks["has_language_field"],
                checks["has_target_field"],
                checks["has_version_field"],
                checks["valid_iso639_code"],
                checks["valid_version_format"],
                checks["security_path_traversal"],
            ]
        )

        extended_passed = core_passed and all(
            [
                checks["has_translations"],
                checks["has_metadata"],
                checks["has_last_updated"],
            ]
        )

        full_passed = extended_passed and any(
            [
                checks["has_members"],
                checks["has_operators"],
                checks["has_stdlib"],
                checks["has_cultural_notes"],
            ]
        )

        if full_passed:
            conformance_level = "full"
        elif extended_passed:
            conformance_level = "extended"
        elif core_passed:
            conformance_level = "core"
        else:
            conformance_level = "non-conformant"

        return {
            "conformance_level": conformance_level,
            "passed": core_passed,
            "checks": checks,
            "spec_version": "1.0",
            "issues": issues,
            "core_conformant": core_passed,
            "extended_conformant": extended_passed,
            "full_conformant": full_passed,
        }

    @staticmethod
    def get_validation_report(
        pack_schema: LanguagePackSchema,
        expected_keywords: set[str] | None = None,
    ) -> dict[str, Any]:
        """Generate a comprehensive validation report for a pack.

        Args:
            pack_schema: Validated language pack
            expected_keywords: Set of keywords that should be present

        Returns:
            Dictionary with validation results and statistics
        """
        warnings = SchemaValidator.check_completeness(pack_schema, expected_keywords)

        return {
            "valid": True,
            "language": pack_schema.language,
            "target": pack_schema.target,
            "version": pack_schema.version,
            "has_inheritance": pack_schema.extends is not None,
            "keywords_count": len(pack_schema.keywords),
            "builtins_count": len(pack_schema.builtins),
            "exceptions_count": len(pack_schema.exceptions),
            "implicit_params_count": len(pack_schema.implicit_params),
            "warnings": warnings,
            "has_metadata": pack_schema.metadata is not None,
            "completeness_score": (
                1.0 - (len(warnings) / 10.0) if warnings else 1.0
            ),  # Simple scoring
        }

    @staticmethod
    def check_identifier_validity(pack_schema: LanguagePackSchema) -> dict[str, Any]:
        """Check if all translations are valid Python identifiers.

        Validates that translations can work with the TokenTranslator, which uses
        Python's tokenize module and requires translations to be valid identifiers.

        Args:
            pack_schema: Validated language pack

        Returns:
            Dictionary with validation results:
            - passed: bool - True if all translations are valid identifiers
            - invalid_keywords: list - Keywords with invalid translations
            - invalid_builtins: list - Builtins with invalid translations
            - invalid_exceptions: list - Exceptions with invalid translations
            - invalid_implicit_params: list - Reserved words with invalid translations
            - total_issues: int - Total number of invalid translations
            - issues: list - Human-readable issue descriptions
        """
        invalid_keywords = []
        invalid_builtins = []
        invalid_exceptions = []
        invalid_implicit_params = []
        issues = []

        def check_mapping(
            mappings: dict[str, str], category: str
        ) -> list[dict[str, str]]:
            """Check a mapping dict for invalid identifiers."""
            invalid = []
            for key, value in mappings.items():
                # Check for whitespace
                if value != value.strip():
                    invalid.append(
                        {
                            "key": key,
                            "value": value,
                            "reason": "has leading/trailing whitespace",
                        }
                    )
                    issues.append(
                        f"{category}: '{key}' -> '{value}' has leading/trailing whitespace"
                    )
                # Check for spaces within
                elif " " in value:
                    invalid.append(
                        {
                            "key": key,
                            "value": value,
                            "reason": "contains spaces",
                        }
                    )
                    issues.append(f"{category}: '{key}' -> '{value}' contains spaces")
                # Check for invalid characters (pass source_key for soft keyword support)
                elif not LanguagePackSchema._is_valid_identifier(value, source_key=key):
                    invalid.append(
                        {
                            "key": key,
                            "value": value,
                            "reason": "not a valid Python identifier",
                        }
                    )
                    issues.append(
                        f"{category}: '{key}' -> '{value}' is not a valid Python identifier"
                    )
            return invalid

        invalid_keywords = check_mapping(pack_schema.keywords, "keyword")
        invalid_builtins = check_mapping(pack_schema.builtins, "builtin")
        invalid_exceptions = check_mapping(pack_schema.exceptions, "exception")
        invalid_implicit_params = check_mapping(
            pack_schema.implicit_params, "implicit_param"
        )

        total_issues = (
            len(invalid_keywords)
            + len(invalid_builtins)
            + len(invalid_exceptions)
            + len(invalid_implicit_params)
        )

        return {
            "passed": total_issues == 0,
            "invalid_keywords": invalid_keywords,
            "invalid_builtins": invalid_builtins,
            "invalid_exceptions": invalid_exceptions,
            "invalid_implicit_params": invalid_implicit_params,
            "total_issues": total_issues,
            "issues": issues,
        }

    # ------------------------------------------------------------------
    # Unicode / script safety layer (51 -> 103 expansion hardening).
    #
    # Each ``check_*`` below returns a list[Finding]; ``validate_pack_strict``
    # aggregates them with the legacy duplicate / identifier checks. They are
    # deliberately granular so callers (the audit script, tests) can run one in
    # isolation. None of them load YAML or touch the filesystem — they operate
    # purely on a validated, inheritance-merged ``LanguagePackSchema``.
    # ------------------------------------------------------------------

    @staticmethod
    def _iter_translation_items(
        pack_schema: "LanguagePackSchema",
    ) -> list[tuple[str, str, str]]:
        """Yield ``(section, key, value)`` for every translation in the pack.

        Covers all seven identifier-bearing sections (keywords, builtins,
        exceptions, implicit_params, members, operators, standard_library).
        Prose and metadata are excluded.
        """
        items: list[tuple[str, str, str]] = []
        for section in _TRANSLATION_SECTIONS:
            mapping: dict[str, str] = getattr(pack_schema, section, {}) or {}
            for key, value in mapping.items():
                items.append((section, key, value))
        return items

    @staticmethod
    def check_normalization(pack_schema: "LanguagePackSchema") -> list["Finding"]:
        """Flag values that are not stable under NFC/NFKC normalization.

        Rule: ``value == NFC(value) == NFKC(value)``. A value that changes under
        either form is unstable: Python applies NFKC to identifiers at parse
        time, so an unnormalized source value will not round-trip and may even
        compile to a *different* identifier than the bytes on disk. Real example:
        Thai SARA AM (U+0E33) and Lao U+0EB3 decompose under NFC/NFKC.

        Returns a list of error :class:`Finding`. The ``*`` suffix of a
        soft-keyword translation is stripped before checking so ``excepto*``
        normalizes as ``excepto``.
        """
        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            core = SchemaValidator._strip_soft_keyword_marker(value)
            nfc = unicodedata.normalize("NFC", core)
            nfkc = unicodedata.normalize("NFKC", core)
            if core == nfc == nfkc:
                continue
            # CORE-1514 policy, shared with the v2 canon gate: legitimate Thai
            # orthography whose ONLY NFKC delta is SARA AM (U+0E33) is not a
            # defect -- CPython folds it in identifiers (PEP 3131), so both
            # spellings are one identifier. It must still be NFC-stable (SARA AM
            # is; a value that is *also* NFC-unstable is a different problem).
            if core == nfc and nfkc_delta_class(core, nfkc=nfkc) == "sara-am-only":
                continue
            findings.append(
                Finding(
                    severity="error",
                    code="nfkc-instability",
                    location=f"{section}.{key}",
                    message=(
                        f"Value '{value}' is not stable under Unicode "
                        f"normalization (NFC='{nfc}', NFKC='{nfkc}'). "
                        "Python NFKC-folds identifiers at parse time, so "
                        "the source value will not round-trip."
                    ),
                )
            )
        return findings

    @staticmethod
    def check_script_consistency(
        pack_schema: "LanguagePackSchema",
        language: str | None = None,
    ) -> list["Finding"]:
        """Flag values containing scripts outside the language's allowlist.

        Uses :func:`legesher_i18n.script_policy.scripts_of` (pure unicodedata)
        and the per-language allowlist in
        :data:`legesher_i18n.script_policy.SCRIPT_POLICIES`. ``Common`` and
        ``Inherited`` are always allowed. Catches foreign-script bleed-through
        such as Chinese ``布尔`` inside a Polish ``bool`` or a stray Cyrillic
        letter in a Thai value.

        Args:
            pack_schema: Validated, merged pack.
            language: Language code to police against. Defaults to
                ``pack_schema.language``. Default-deny: an unknown code yields a
                single ``no-policy`` finding rather than silently passing.
        """
        lang = (language or pack_schema.language).lower()
        if not has_policy(lang):
            return [
                Finding(
                    severity="error",
                    code="no-policy",
                    location=f"<pack:{lang}>",
                    message=(
                        f"No script policy registered for '{lang}'. Add an "
                        "entry to legesher_i18n.script_policy.SCRIPT_POLICIES "
                        "before shipping this language."
                    ),
                )
            ]

        policy = policy_for(lang)
        allowed = policy.scripts | ALWAYS_ALLOWED_SCRIPTS
        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            # Format chars (ZWJ/ZWNJ/bidi/BOM) are policed separately; strip the
            # language's explicitly-allowed ones so they don't muddy the script
            # set, and drop a trailing soft-keyword ``*``.
            core = SchemaValidator._strip_soft_keyword_marker(value)
            cleaned = "".join(
                ch for ch in core if ch not in policy.allowed_format_chars
            )
            present = scripts_of(cleaned)
            offending = present - allowed
            if offending:
                findings.append(
                    Finding(
                        severity="error",
                        code="foreign-script",
                        location=f"{section}.{key}",
                        message=(
                            f"Value '{value}' contains script(s) "
                            f"{sorted(offending)} not allowed for '{lang}' "
                            f"(allowed: {sorted(policy.scripts)})."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_forbidden_letters(
        pack_schema: "LanguagePackSchema",
        language: str | None = None,
    ) -> list["Finding"]:
        """Flag values carrying letters the language's orthography never uses.

        :meth:`check_script_consistency` cannot see this class: a Russian
        ``ы`` inside a Ukrainian value is Cyrillic, which Ukrainian allows.
        The per-language denylist is
        :attr:`legesher_i18n.script_policy.ScriptPolicy.forbidden_letters`,
        the same set the selection gate (``set_selected``) refuses, so a
        value this check flags could never have been selected through the
        DB. Unpolicied languages yield nothing here; the ``no-policy``
        finding belongs to the script check.

        Args:
            pack_schema: Validated, merged pack.
            language: Language code. Defaults to ``pack_schema.language``.
        """
        lang = (language or pack_schema.language).lower()
        findings: list[Finding] = []
        items = SchemaValidator._iter_translation_items(pack_schema)
        # The vocabulary sections are outside _TRANSLATION_SECTIONS (they are
        # not token maps), but a recommended name is still text in the language.
        for section in _VOCABULARY_SECTIONS:
            mapping: dict[str, str] = getattr(pack_schema, section, {}) or {}
            items += [(section, key, value) for key, value in mapping.items()]
        for section, key, value in items:
            leaked = forbidden_letters_in(value, lang)
            if leaked:
                findings.append(
                    Finding(
                        severity="error",
                        code="forbidden-letter",
                        location=f"{section}.{key}",
                        message=(
                            f"Value '{value}' contains {leaked}, letters the "
                            f"'{lang}' orthography never uses (a same-script "
                            "neighbour's spelling)."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_format_chars(
        pack_schema: "LanguagePackSchema",
        language: str | None = None,
    ) -> list["Finding"]:
        """Flag illegal Unicode format / bidi-control characters in values.

        Rejects every character in
        :data:`legesher_i18n.script_policy.FORBIDDEN_FORMAT_CHARS` (bidi
        controls U+202A-202E / U+2066-2069 / U+200E / U+200F / U+061C, the
        tatweel U+0640, and the BOM U+FEFF) plus any other Unicode ``Cf``
        (format) character, *unless* the language's policy explicitly
        allow-lists it. Today only Sinhala (ZWJ U+200D) and Persian/Urdu (ZWNJ
        U+200C) allow a format char.

        CORE-1591 adds a second, wider net alongside the ``Cf`` one: the full
        Default_Ignorable_Code_Point set
        (:func:`legesher_i18n.script_policy.is_default_ignorable`). Its
        non-``Cf`` members — U+034F COMBINING GRAPHEME JOINER (Mn), the Hangul
        fillers U+115F/U+1160/U+3164 (Lo), the variation selectors, the
        Mongolian FVS — render as nothing, are ``.isidentifier()``-True, and
        pass both the ``Cf`` net and the script-consistency gate (Mn reads as
        ``Inherited``; the fillers sit inside Hangul blocks). They are reported
        under their own ``default-ignorable-char`` code; the existing ``Cf``
        path and its ``illegal-format-char`` code are unchanged, and the
        per-language allowlist is honored by both nets.

        Args:
            pack_schema: Validated, merged pack.
            language: Language code. Defaults to ``pack_schema.language``.
                Unknown codes fall back to an empty allowlist (deny all format
                chars).
        """
        lang = (language or pack_schema.language).lower()
        allowed_fmt: frozenset[str] = (
            policy_for(lang).allowed_format_chars if has_policy(lang) else frozenset()
        )

        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            for ch in value:
                if ch in allowed_fmt:
                    continue
                is_forbidden = ch in FORBIDDEN_FORMAT_CHARS
                is_format_cat = unicodedata.category(ch) == "Cf"
                if is_forbidden or is_format_cat:
                    findings.append(
                        Finding(
                            severity="error",
                            code="illegal-format-char",
                            location=f"{section}.{key}",
                            message=(
                                f"Value '{value}' contains illegal format "
                                f"character U+{ord(ch):04X} "
                                f"({unicodedata.name(ch, 'UNNAMED')}). "
                                "Bidi controls, tatweel, BOM, and unlisted "
                                "zero-width joiners are not permitted."
                            ),
                        )
                    )
                elif is_default_ignorable(ch):
                    findings.append(
                        Finding(
                            severity="error",
                            code="default-ignorable-char",
                            location=f"{section}.{key}",
                            message=(
                                f"Value '{value}' contains default-ignorable "
                                f"character U+{ord(ch):04X} "
                                f"({unicodedata.name(ch, 'UNNAMED')}). "
                                "It renders as nothing yet is a valid "
                                "identifier character, so two visually "
                                "identical values can be different "
                                "identifiers."
                            ),
                        )
                    )
        return findings

    @staticmethod
    def check_keyword_collisions(
        pack_schema: "LanguagePackSchema",
    ) -> list["Finding"]:
        """Flag values that collide with a *live* Python keyword or builtin.

        A translation must not equal — nor NFKC-fold to — a real Python
        keyword, soft keyword, or builtin name **unless** it is that key's own
        English translation target (e.g. ``in`` legitimately translating the
        ``in`` keyword). This catches two failure modes:

        * **Active-keyword collision**: a translation for one term happens to be
          another live keyword/builtin (e.g. a ``globals`` value rendered as
          ``global``, an ``except*`` value rendered as ``except``, a ``print``
          value rendered as ``in``) — at runtime the dispatch silently
          mis-resolves.
        * **Fullwidth spoof**: ``'ｉｆ'`` is ``str.isidentifier()``-True and
          NFKC-folds to ``if``; the NFKC comparison catches it.

        ``except*``-awareness: the self-exemption is **star-exact** — only
        ``except*`` -> ``except*`` is exempt. ``except*`` -> ``except`` (star
        dropped) is flagged, because the bare ``except`` collides with the live
        keyword. Collision detection itself compares the star-stripped, NFKC-
        folded core against the live-name set.
        """
        import builtins as _builtins

        # ``__builtins__`` is a module in normal execution but a dict under
        # exec/REPL; ``dir(_builtins)`` on the canonical module is reliable.
        live_names = set(keyword.kwlist) | set(keyword.softkwlist) | set(dir(_builtins))

        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            # Self-exemption is exact (star-aware): the value must equal the key
            # verbatim. This keeps `except*` -> `except*` exempt while flagging
            # `except*` -> `except`.
            if value == key:
                continue

            core = SchemaValidator._strip_soft_keyword_marker(value)
            folded = unicodedata.normalize("NFKC", core)

            for candidate in {core, folded}:
                if candidate not in live_names:
                    continue
                findings.append(
                    Finding(
                        severity="error",
                        code="keyword-collision",
                        location=f"{section}.{key}",
                        message=(
                            f"Value '{value}' collides with the live Python "
                            f"name '{candidate}' (NFKC-folded), but this entry "
                            f"translates '{key}'. A translation must not equal "
                            "another keyword/builtin."
                        ),
                    )
                )
                break
        return findings

    # Characters that only became valid in identifiers on newer interpreters.
    # The behavior boundary is CPython version, not a single Unicode version:
    # 3.10/3.11/3.12 ship Unicode 13.0/14.0/15.0 and raise SyntaxError on these,
    # while 3.13+ (Unicode 15.1) accepts them as XID. The test is *static*
    # membership rather than a call to ``compile()``, so the check is
    # deterministic regardless of which interpreter runs the gate.
    #
    # This is the FULL 3.10 -> 3.13 delta, from the pinned table at module
    # level — not the two format characters the check was originally written
    # around. ZWJ (U+200D) is the Sinhala conjunct case and ZWNJ (U+200C) the
    # Persian/Urdu one; U+30FB KATAKANA MIDDLE DOT belongs here for exactly the
    # same reason and a set naming only the first two waved it through.
    #
    # The gate below no longer reads this name: it reads every release's table
    # through ``interpreter_needed_for_identifier``, and so does every other
    # caller in the package and its scripts. The name stays because tests of
    # the 3.13 boundary still read it.
    _XID_ONLY_FROM_CPYTHON_313: frozenset[str] = _XID_CHARS_ADDED_BY_CPYTHON_313

    @staticmethod
    def check_min_interpreter_identifier(
        pack_schema: "LanguagePackSchema",
        language: str | None = None,
        min_version: str | None = None,
    ) -> list["Finding"]:
        """Flag values that aren't valid identifiers on the pack's *minimum* CPython.

        Two shipped instances, one mechanism. The Sinhala ZWJ trap: ``virama +
        ZWJ + consonant`` is a valid identifier on CPython 3.13+ but a
        ``SyntaxError`` on 3.10-3.12. The Japanese one: ``U+30FB KATAKANA MIDDLE
        DOT``, which separates the parts of a compound reading, crossed into
        XID_Continue in the same Unicode release. A value using either is safe
        only if the pack declares a minimum interpreter of 3.13 or newer.

        Every CPython release that moves to a newer Unicode adds identifier
        characters, so the rule is one rule per release: a value that needs
        release V (:func:`interpreter_needed_for_identifier`, from the measured
        per-release tables in :data:`_XID_ADDED_BY_CPYTHON`) is flagged when the
        pack's declared minimum is below V. 3.14 (Unicode 16.0) and 3.15
        (Unicode 17.0) each have their own table; a 3.15-only character in a
        3.14 tier is caught exactly as a 3.13-only character in a 3.10 tier is.

        This is a **static** XID check (never calls ``compile()``), so the
        verdict is the same on every interpreter that runs the gate.
        Conservative by design: the 3.13 table is the whole 3.10 -> 3.13
        measurement, so a character 3.11 or 3.12 added reads as needing 3.13.

        Args:
            pack_schema: Validated, merged pack.
            language: Unused today (kept for signature symmetry with the other
                language-scoped checks and future per-language XID rules).
            min_version: Minimum CPython version string (e.g. ``"3.10"``).
                Defaults to ``pack_schema.metadata.python_version_min`` when
                present, else the pack ``version``.
        """
        del language  # reserved for future per-language XID nuance
        declared = min_version
        if declared is None and pack_schema.metadata is not None:
            declared = pack_schema.metadata.python_version_min
        if declared is None:
            declared = pack_schema.version

        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            needed = interpreter_needed_for_identifier(value)
            if needed is None or SchemaValidator._version_at_least(declared, *needed):
                continue
            # Every character the declared floor does not accept, from every
            # release above it, so one finding names all of them.
            offending = sorted(
                {
                    ch
                    for release, added in _XID_ADDED_BY_CPYTHON.items()
                    if not SchemaValidator._version_at_least(declared, *release)
                    for ch in value
                    if ch in added
                }
            )
            pretty = ", ".join(
                f"U+{ord(ch):04X} {unicodedata.name(ch)}"
                if unicodedata.name(ch, "")
                else f"U+{ord(ch):04X}"
                for ch in offending
            )
            release = f"{needed[0]}.{needed[1]}"
            findings.append(
                Finding(
                    severity="error",
                    code="min-interpreter-xid",
                    location=f"{section}.{key}",
                    message=(
                        f"Value '{value}' uses {pretty}; the newest of these only "
                        f"became a valid identifier character in CPython {release} "
                        f"(Unicode {_UNICODE_OF_CPYTHON[needed]} XID). The pack "
                        f"declares minimum interpreter '{declared}'; this raises "
                        f"SyntaxError on any Python before {release}. Raise "
                        f"python_version_min to '{release}', or give the tiers "
                        f"below {release} a spelling that avoids the character."
                    ),
                )
            )
        return findings

    @staticmethod
    def _version_at_least(version: str | None, major: int, minor: int) -> bool:
        """Return True if dotted *version* string is >= (major, minor).

        Parses leading ``X.Y`` and ignores any suffix. Unparseable or None
        versions return False (conservative: treat as too old).
        """
        if not version:
            return False
        parts = version.split(".")
        try:
            v_major = int(parts[0])
            v_minor = int(parts[1]) if len(parts) > 1 else 0
        except (ValueError, IndexError):
            return False
        return (v_major, v_minor) >= (major, minor)

    @staticmethod
    def _strict_duplicate_findings(
        pack_schema: "LanguagePackSchema",
        *,
        include_cross_section: bool = True,
    ) -> list["Finding"]:
        """Wrap ``check_duplicates`` output as Findings, allow-listing type==type.

        Intra-section duplicates and cross-section collisions both become
        ``duplicate-target`` findings. The intentional ``keywords.type ==
        builtins.type`` overlap is suppressed: it is the one duplicate the
        language packs ship on purpose.

        Intra-section duplicates always run: in-partition reversibility (Rule 2)
        applies to *every* target, including JavaScript ``members``. The
        ``include_cross_section`` toggle governs only the cross-partition
        collision pass, which is Python-specific: CPython's ``tokenize``
        dispatches tokens flat, so a value shared across partitions round-trips
        to the wrong token (CORE-710). JavaScript's acorn AST is category-aware,
        so cross-partition homonyms (e.g. a member and a builtin) are legal;
        callers auditing a non-Python target pass ``include_cross_section=False``
        (CORE-1372). The toggle is target-neutral by design — the target→toggle
        decision lives in the caller, never as an ``if target ==`` branch here.
        """
        dup = SchemaValidator.check_duplicates(pack_schema)
        findings: list[Finding] = []

        section_map = {
            "keyword_duplicates": "keywords",
            "builtin_duplicates": "builtins",
            "exception_duplicates": "exceptions",
            "implicit_param_duplicates": "implicit_params",
            "member_duplicates": "members",
            "operator_duplicates": "operators",
            "stdlib_duplicates": "standard_library",
        }
        for dup_key, section in section_map.items():
            for entry in dup.get(dup_key, []):
                terms = entry["source_terms"]
                if set(terms) <= _ALLOWED_DUPLICATE_KEYS:
                    continue
                findings.append(
                    Finding(
                        severity="error",
                        code="duplicate-target",
                        location=f"{section}.{'/'.join(terms)}",
                        message=(
                            f"Translation '{entry['translation']}' is reused "
                            f"for {len(terms)} terms in {section}: "
                            f"{', '.join(terms)}."
                        ),
                    )
                )

        for collision in (
            dup.get("cross_section_collisions", []) if include_cross_section else []
        ):
            keys = {loc["source_key"] for loc in collision.get("locations", [])}
            if keys <= _ALLOWED_DUPLICATE_KEYS:
                continue
            locations = ", ".join(
                f"{loc['section']}.{loc['source_key']}"
                for loc in collision.get("locations", [])
            )
            findings.append(
                Finding(
                    severity="error",
                    code="duplicate-target",
                    location=locations,
                    message=(
                        f"Translation '{collision['translation']}' appears in "
                        f"multiple sections ({locations}); each target must be "
                        "unique across the resolved pack."
                    ),
                )
            )
        return findings

    @staticmethod
    def _strict_identifier_findings(
        pack_schema: "LanguagePackSchema",
    ) -> list["Finding"]:
        """Wrap the legacy ``check_identifier_validity`` output as Findings."""
        result = SchemaValidator.check_identifier_validity(pack_schema)
        findings: list[Finding] = []
        for section, dict_key in (
            ("keywords", "invalid_keywords"),
            ("builtins", "invalid_builtins"),
            ("exceptions", "invalid_exceptions"),
            ("implicit_params", "invalid_implicit_params"),
        ):
            for entry in result.get(dict_key, []):
                findings.append(
                    Finding(
                        severity="error",
                        code="invalid-identifier",
                        location=f"{section}.{entry['key']}",
                        message=(
                            f"Value '{entry['value']}' {entry['reason']}; not a "
                            "valid Python identifier."
                        ),
                    )
                )
        return findings

    @staticmethod
    def _strip_soft_keyword_marker(value: str) -> str:
        """Drop the trailing ``*`` that mirrors a ``*``-suffixed term.

        The marker belongs to terms whose ENGLISH name ends in ``*`` —
        ``except*`` is the only one today — whose translations must mirror it
        (CORE-1839). It is not part of the identifier, so it must be removed
        before a value is normalized, script-checked, collision-checked, or
        measured.

        This docstring previously said ``match``, ``case``, ``type`` and ``_``
        carry the marker. No shipped pack does that — all 204 such entries are
        plain — and since CORE-1839 a starless term with a starred value fails
        validation outright, so following the old wording would have broken a
        whole pack load. Corrected to describe the rule the gate enforces.
        """
        return value[:-1] if value.endswith("*") else value

    @staticmethod
    def check_ascii_digits(pack_schema: "LanguagePackSchema") -> list["Finding"]:
        """Flag identifiers that contain non-ASCII decimal digits.

        Style guides require ASCII digits 0-9 in identifiers: native digit
        systems (Arabic-Indic ٠-٩, Devanagari १-९, Thai ๑-๙, …) are
        identifier-legal but mixing digit systems in one file is a UTS #39
        confusable hazard and complicates bidi runs. Emitted as a warning (the
        ASCII-digit policy is advisory). The trailing ``*`` of a soft-keyword
        translation is stripped before scanning, matching the other checks.
        """
        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            core = SchemaValidator._strip_soft_keyword_marker(value)
            bad = sorted(
                {
                    c
                    for c in core
                    if unicodedata.category(c) == "Nd" and not ("0" <= c <= "9")
                }
            )
            if bad:
                cps = ", ".join(f"U+{ord(c):04X}" for c in bad)
                findings.append(
                    Finding(
                        severity="warning",
                        code="non-ascii-digit",
                        location=f"{section}.{key}",
                        message=(
                            f"Value '{core}' uses non-ASCII digit(s) ({cps}); "
                            "identifiers must use ASCII digits 0-9."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_term_length(pack_schema: "LanguagePackSchema") -> list["Finding"]:
        """Flag sentence-length values — a description used where a term belongs.

        Length is measured in CODE POINTS on the soft-keyword-stripped core, so a
        short multi-byte native word (e.g. a 10-character Thai term whose UTF-8
        length exceeds the threshold) is not penalised. Emitted as a WARNING: a
        long identifier is valid Python, so this is a quality signal for native
        review, not a safety failure. See :data:`MAX_TERM_LENGTH`.
        """
        findings: list[Finding] = []
        for section, key, value in SchemaValidator._iter_translation_items(pack_schema):
            core = SchemaValidator._strip_soft_keyword_marker(value)
            if len(core) >= MAX_TERM_LENGTH:
                findings.append(
                    Finding(
                        severity="warning",
                        code="descriptions-as-terms",
                        location=f"{section}.{key}",
                        message=(
                            f"Value '{value}' is {len(core)} code points — a "
                            f"sentence, not a term (limit {MAX_TERM_LENGTH}). A "
                            "translation should be a short native word; this "
                            "looks like a definition and needs retranslation."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_vocabulary_inventory(
        pack_schema: "LanguagePackSchema",
    ) -> list["Finding"]:
        """Flag partial or unknown vocabulary sections (CORE-1396).

        A vocabulary section is all-or-nothing: it ships with every slug the
        canonical inventory declares, or it does not ship. A pack carrying
        20 of 33 symbol names is worse than a pack carrying none — the
        consumer cannot tell "this language has no word for it" from "nobody
        has generated it yet", and it will render an English fallback in the
        middle of localized teaching text without saying so.

        The exporter enforces the same rule on the way out, by skipping an
        incomplete section rather than emitting it. This check is the
        matching gate on the way in, for a pack edited by hand.
        """
        findings: list[Finding] = []
        for section in _VOCABULARY_SECTIONS:
            present: dict[str, str] = getattr(pack_schema, section, {}) or {}
            if not present:
                continue
            expected = set(slugs_for_section(section))
            unknown = sorted(set(present) - expected)
            missing = sorted(expected - set(present))
            for slug in unknown:
                findings.append(
                    Finding(
                        severity="error",
                        code="unknown-vocabulary-slug",
                        location=f"{section}.{slug}",
                        message=(
                            f"'{slug}' is not in the canonical {section} "
                            "inventory (legesher_i18n/vocabulary_definitions.py). "
                            "Add it there first — the inventory is shared by "
                            "the database, the exporter and the prompt."
                        ),
                    )
                )
            if missing:
                findings.append(
                    Finding(
                        severity="error",
                        code="partial-vocabulary-section",
                        location=section,
                        message=(
                            f"Section '{section}' carries {len(present)} of "
                            f"{len(expected)} inventory slugs; missing "
                            f"{missing[:8]}{' ...' if len(missing) > 8 else ''}. "
                            "A vocabulary section ships complete or not at all."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_symbols(pack_schema: "LanguagePackSchema") -> list["Finding"]:
        """Validate symbol NAMES: prose, publishable, normalization-stable.

        The publishability half delegates to
        :func:`legesher_i18n.selection.vocabulary_value_error`, the same
        function the database write boundary calls, so a value can never be
        publishable in one layer and not the other.

        On top of that: a name must be NFC-stable. Symbol names are
        rendered into teaching text and error messages and compared by
        downstream tooling; an unnormalized name compares unequal to its own
        rendered form. NFKC is deliberately NOT required here — unlike an
        identifier, a name may legitimately contain a character NFKC would
        fold, and nothing about it is executed.
        """
        from .selection import vocabulary_value_error

        findings: list[Finding] = []
        for slug, value in (pack_schema.symbols or {}).items():
            error = vocabulary_value_error("symbols", slug, value)
            if error is not None:
                findings.append(
                    Finding(
                        severity="error",
                        code="invalid-symbol-name",
                        location=f"symbols.{slug}",
                        message=error,
                    )
                )
                continue
            if value != unicodedata.normalize("NFC", value):
                findings.append(
                    Finding(
                        severity="error",
                        code="unnormalized-symbol-name",
                        location=f"symbols.{slug}",
                        message=(
                            f"Symbol name '{value}' is not NFC-stable; store the "
                            "NFC form so it compares equal to its rendered form."
                        ),
                    )
                )
        return findings

    @staticmethod
    def check_variable_conventions(
        pack_schema: "LanguagePackSchema",
    ) -> list["Finding"]:
        """Validate recommended variable names (CORE-1396).

        These are names a developer is being told to type, so the failure
        modes are the ones that bite at the keyboard:

        * **not an identifier** (error) — it would not parse.
        * **a trailing ``*``** (error) — the starred soft-keyword form is a
          term-section device; a recommended name cannot carry one, and the
          gate refuses it before the identifier check so the literal
          ``except*`` cannot ride the ``SOFT_KEYWORDS`` short-circuit.
        * **not normalization-stable** (error) — Python NFKC-folds
          identifiers at parse time, so a fullwidth ``ｉ`` would silently
          bind ``i``. Same SARA-AM allowance as :meth:`check_normalization`
          (CORE-1514): NFC-stable, sara-am-only deltas pass.
        * **an identifier character CPython 3.13, 3.14 or 3.15 added**
          (error) — it would not parse on the 3.10 floor, and advice has no
          version overlay to be tiered into.
        * **a live Python keyword** (error) — ``for`` as a variable name is
          a SyntaxError. Checked against ``keyword.kwlist`` only: the soft
          keywords are excluded on purpose, because ``_`` is one of them and
          ``_`` is the canonical throwaway name this section exists to
          record.
        * **a translated surface this very pack already uses** (error) — the
          engine rewrites that token, so following the advice would silently
          turn a variable into a keyword.
        * **a builtin's name** (warning) — shadowing ``list`` or ``id``
          parses fine and is merely a smell, so it is advisory.
        * **two roles sharing one name** (warning) — legal (``x`` can be
          both a coordinate and a generic first value), but usually a sign
          the model reached for the same answer twice.
        """
        from .selection import vocabulary_value_error

        conventions: dict[str, str] = pack_schema.variable_conventions or {}
        if not conventions:
            return []

        import builtins as _builtins

        hard_keywords = frozenset(keyword.kwlist)
        builtin_names = frozenset(dir(_builtins))
        translated_surfaces = {
            value: f"{section}.{key}"
            for section, key, value in SchemaValidator._iter_translation_items(
                pack_schema
            )
        }

        findings: list[Finding] = []
        by_value: dict[str, list[str]] = {}
        for slug, value in conventions.items():
            by_value.setdefault(value, []).append(slug)

            error = vocabulary_value_error("variable_conventions", slug, value)
            if error is not None:
                findings.append(
                    Finding(
                        severity="error",
                        code="invalid-variable-convention",
                        location=f"variable_conventions.{slug}",
                        message=error,
                    )
                )
                continue

            if value in hard_keywords:
                findings.append(
                    Finding(
                        severity="error",
                        code="variable-convention-keyword",
                        location=f"variable_conventions.{slug}",
                        message=(
                            f"'{value}' is a Python keyword; recommending it as "
                            "a variable name would produce a SyntaxError."
                        ),
                    )
                )
                continue

            shadowed = translated_surfaces.get(value)
            if shadowed is not None:
                findings.append(
                    Finding(
                        severity="error",
                        code="variable-convention-shadows-term",
                        location=f"variable_conventions.{slug}",
                        message=(
                            f"'{value}' is this pack's translated surface for "
                            f"{shadowed}; the engine rewrites that token, so a "
                            "variable named it would not survive translation."
                        ),
                    )
                )
                continue

            if value in builtin_names:
                findings.append(
                    Finding(
                        severity="warning",
                        code="variable-convention-shadows-builtin",
                        location=f"variable_conventions.{slug}",
                        message=(
                            f"'{value}' shadows the builtin of the same name. "
                            "Legal, but a smell worth a native reviewer's eye."
                        ),
                    )
                )

        for value, slugs in by_value.items():
            if len(slugs) > 1:
                findings.append(
                    Finding(
                        severity="warning",
                        code="duplicate-variable-convention",
                        location=f"variable_conventions.{'/'.join(sorted(slugs))}",
                        message=(
                            f"'{value}' is recommended for {len(slugs)} different "
                            f"roles ({', '.join(sorted(slugs))}). Legal, but "
                            "often a sign the same answer was given twice."
                        ),
                    )
                )
        return findings

    @staticmethod
    def validate_pack_strict(
        pack_schema: "LanguagePackSchema",
        language: str | None = None,
        *,
        run_min_interpreter: bool = True,
        run_cross_section: bool = True,
    ) -> list["Finding"]:
        """Run every safety check and return all Findings (empty == clean).

        The gate is safety/correctness-first: every ``error`` flags something
        that breaks code or is a Unicode/confusable hazard. A small set of
        advisory ``warning`` checks (non-ASCII digits, description-length) ride
        along so the audit can surface them for native review — ``audit_packs``
        fails CI on errors only, never on these warnings. Stylistic preferences
        beyond them (naming, phrasing) stay guidance for the translation prompt
        (PromptBuilder, CORE-1395), so this takes no style guide. Aggregates,
        in order:

        1. :meth:`check_normalization`
        2. :meth:`check_script_consistency`, then
           :meth:`check_forbidden_letters` (same-script orthography leakage)
        3. :meth:`check_format_chars`
        4. :meth:`check_keyword_collisions`
        5. :meth:`check_min_interpreter_identifier`
        6. the previously-dead :meth:`check_duplicates`
           (via :meth:`_strict_duplicate_findings`, type==type allow-listed)
        7. the previously-dead :meth:`check_identifier_validity`
           (via :meth:`_strict_identifier_findings`)
        8. :meth:`check_ascii_digits` — the ASCII-digit policy (warning)
        9. :meth:`check_term_length` — description-as-term length (warning)
        10. :meth:`check_vocabulary_inventory` — vocabulary sections ship
            complete or not at all (CORE-1396)
        11. :meth:`check_symbols` — symbol names are publishable prose
        12. :meth:`check_variable_conventions` — recommended names parse,
            and do not collide with a keyword or with the pack's own
            translated surfaces

        The last three are unconditional: both vocabulary sections default
        empty, so every pack predating the partition runs them over nothing.

        Two of the aggregated checks are Python-specific and are gated by the
        ``run_min_interpreter`` / ``run_cross_section`` toggles (CORE-1372):

        * ``check_min_interpreter_identifier`` guards the per-release CPython
          XID trap (3.13, 3.14, 3.15), meaningless for a non-CPython runtime.
        * the cross-section collision pass inside ``_strict_duplicate_findings``
          guards CPython's flat ``tokenize`` dispatch; JavaScript's acorn AST is
          category-aware, so cross-partition homonyms are legal there (D4).

        Both default to ``True`` (today's Python behaviour). Callers auditing a
        non-Python target pass ``False``. The toggles are booleans, not a target
        string: the target→toggle mapping stays in the caller so the engine never
        forks on ``if target == "python"`` (CORE-1503's "per-target data, not
        per-target code paths" rule). The remaining Python-isms — the keyword
        set in :meth:`check_keyword_collisions` and the ``str.isidentifier``
        grammar in :meth:`check_identifier_validity` — are the per-target
        identifier/keyword profile owned by CORE-1503, not gated here.

        Args:
            pack_schema: Validated, inheritance-merged pack.
            language: Language code to police against. Defaults to
                ``pack_schema.language``.
            run_min_interpreter: Run the CPython-XID min-interpreter check.
                Set ``False`` for non-CPython targets.
            run_cross_section: Run the cross-partition collision pass. Set
                ``False`` for targets whose runtime dispatches by AST category
                (e.g. JavaScript) rather than a flat token stream.

        Returns:
            A flat ``list[Finding]`` mixing errors and advisory warnings. No
            ``severity == "error"`` finding means the pack passes the blocking
            gate; an entirely empty list means it is clean of warnings too.
        """
        lang = language or pack_schema.language
        findings: list[Finding] = []
        findings += SchemaValidator.check_normalization(pack_schema)
        findings += SchemaValidator.check_script_consistency(pack_schema, lang)
        findings += SchemaValidator.check_forbidden_letters(pack_schema, lang)
        findings += SchemaValidator.check_format_chars(pack_schema, lang)
        findings += SchemaValidator.check_keyword_collisions(pack_schema)
        if run_min_interpreter:
            findings += SchemaValidator.check_min_interpreter_identifier(
                pack_schema, lang
            )
        findings += SchemaValidator._strict_duplicate_findings(
            pack_schema, include_cross_section=run_cross_section
        )
        findings += SchemaValidator._strict_identifier_findings(pack_schema)
        findings += SchemaValidator.check_ascii_digits(pack_schema)
        findings += SchemaValidator.check_term_length(pack_schema)
        findings += SchemaValidator.check_vocabulary_inventory(pack_schema)
        findings += SchemaValidator.check_symbols(pack_schema)
        findings += SchemaValidator.check_variable_conventions(pack_schema)
        return findings
