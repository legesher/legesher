"""Move code from one release of a language pack's words to another (CORE-1893).

A file is stored in its author's language, with the words of the pack release
it was written in. When a release changes a word, the file has to move to the
new words before it is read with them. This module moves one file's text.

The swap is the localizer's own, one token for one. The file is read with the
old release's words, which gives its English; that English is written with the
new release's words; and only the names that were the old release's words take
the new spelling. Everything else stays byte for byte: names the author chose,
strings, comments, docstrings, whitespace, line endings, digits, punctuation,
and any English word the file holds.

The English the file reads as must be the same before and after. A name that
reads as another word under the new release (``inom`` when the new release
writes ``in`` that way, or a name spelled like the new release's word for a
builtin) changes it: that is a conflict, reported with where it is and a name
to use instead. The rename is the author's to make; this module never
rewrites a name.
"""

from __future__ import annotations

import io
import keyword
import re
import sys
import tokenize
import unicodedata
from dataclasses import dataclass, field

from .native_digits import read_native_code
from .round_trip import compiles, first_divergence
from .transformer import TokenTranslator

#: Python's soft keywords (``match``, ``case``, ``type``, ``_``).
_SOFT_KEYWORDS = frozenset(keyword.softkwlist)


@dataclass(frozen=True)
class Conflict:
    """A name whose English reading the new words would change.

    ``line`` and ``column`` are 1-based, in the file as stored.
    """

    name: str
    reads_as: str
    line: int
    column: int
    suggestion: str


@dataclass(frozen=True)
class TextMigration:
    """What moving one file's text gives.

    Attributes:
        text: The file with the new words, or the text unchanged when it
            does not read with the old words or cannot be lined up.
        words_changed: How many words took a new spelling.
        conflicts: Names whose English reading would change.
        unreadable: Why the text does not read with the old words, or why
            this interpreter cannot line it up; None when it reads.
        english: The file's English reading with the old words.
    """

    text: str
    words_changed: int = 0
    conflicts: list[Conflict] = field(default_factory=list)
    unreadable: str | None = None
    english: str | None = None

    @property
    def ok(self) -> bool:
        """Whether the move can be written: it reads, and nothing conflicts."""
        return self.unreadable is None and not self.conflicts


def _tokens(text: str) -> list[tokenize.TokenInfo] | None:
    try:
        return list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, ValueError, UnicodeError):
        return None


def reads_in_pieces(text: str) -> bool:
    """Whether this interpreter's tokenizer splits a word of ``text`` into
    pieces, as the pure-Python tokenizer of 3.10 and 3.11 does to words with
    combining marks: a letter or mark it cannot place in a name."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError, ValueError, UnicodeError):
        return False
    return any(
        token.type == tokenize.ERRORTOKEN
        and token.string.strip()
        and unicodedata.category(token.string.strip()[0])[0] in "LM"
        for token in tokens
    )


def _line_starts(text: str) -> list[int]:
    """The offset of each line's first character, as ``tokenize`` numbers
    lines when it reads ``text`` through ``io.StringIO`` (split at ``\\n``)."""
    return [0] + [match.end() for match in re.finditer("\n", text)]


def _splice(text: str, edits: list[tuple[tokenize.TokenInfo, str]]) -> str:
    starts = _line_starts(text)
    out: list[str] = []
    position = 0
    for token, replacement in sorted(edits, key=lambda edit: edit[0].start):
        begin = starts[token.start[0] - 1] + token.start[1]
        end = starts[token.end[0] - 1] + token.end[1]
        out.append(text[position:begin])
        out.append(replacement)
        position = end
    out.append(text[position:])
    return "".join(out)


#: Why a text whose tokens do not line up with its reading is not moved.
_UNMATCHED = (
    "this Python reads some of its words in pieces, so they cannot be matched "
    "one for one; run the migration on Python 3.12 or later"
    if sys.version_info < (3, 12)
    else "its words cannot be matched one for one with how it reads (check its "
    "line endings and line continuations)"
)


def _localize(translator: TokenTranslator, text: str) -> str:
    result = translator.translate_code(text)
    assert isinstance(result, str)  # no metadata was asked for
    return result


def _term_for(reader: TokenTranslator, word: str) -> str | None:
    """The English term a reader takes ``word`` for, or None."""
    mapper = reader.mapper
    return (
        mapper.get_keyword(word)
        or mapper.get_builtin(word)
        or mapper.get_implicit_param(word)
    )


def _words_of(translator: TokenTranslator) -> set[str]:
    """Every word a translator writes: the spellings a name must avoid."""
    mapper = translator.mapper
    words: set[str] = set()
    for table in (mapper.keyword_map, mapper.builtin_map, mapper.implicit_param_map):
        words.update(table.values())
    return words


def suggest_name(name: str, avoid: set[str]) -> str:
    """A name to use instead of ``name``: ``name_``, then ``name_2`` and on,
    the first that is an identifier and none of ``avoid``, an English
    keyword or a soft keyword."""
    candidates = [f"{name}_"] + [f"{name}_{n}" for n in range(2, 1000)]
    for candidate in candidates:
        if (
            candidate.isidentifier()
            and candidate not in avoid
            and not keyword.iskeyword(candidate)
            and candidate not in _SOFT_KEYWORDS
        ):
            return candidate
    return f"{name}_renamed"


def migrate_text(
    text: str, old: TokenTranslator, new: TokenTranslator
) -> TextMigration:
    """``text`` moved from ``old``'s words to ``new``'s.

    ``old`` and ``new`` localize from English into one language with two
    releases' words, for one Python tier. A name changes only where it is
    one of the old words and that term's word differs between the two, so
    a word written another way (NFD), digits and punctuation stay as they
    are. The result is written only when :attr:`TextMigration.ok`; this
    function writes nothing.
    """
    read_old = old.reverse()
    read_new = new.reverse()
    try:
        english = _localize(read_old, text)
    except (ValueError, UnicodeError) as exc:
        return TextMigration(text, unreadable=f"it cannot be read ({exc})")
    if not compiles(english):
        return TextMigration(
            text,
            unreadable="it does not read as Python with these words",
            english=english,
        )
    # The stored text as the localizer reads it: native punctuation and
    # digits in code read as ASCII, one character for one, so every token
    # stands where it stands in the text and lines up with the English.
    as_read = read_native_code(text, read_old.source_language)
    stored = _tokens(as_read)
    read = _tokens(english)
    was = _tokens(_localize(old, english))
    becomes = _tokens(_localize(new, english))
    if (
        stored is None
        or read is None
        or was is None
        or becomes is None
        or not len(stored) == len(read) == len(was) == len(becomes)
    ):
        return TextMigration(text, unreadable=_UNMATCHED, english=english)
    edits = [
        (token, new_word.string)
        for token, english_token, old_word, new_word in zip(stored, read, was, becomes)
        if token.type == tokenize.NAME
        and token.string != english_token.string
        and new_word.string != old_word.string
    ]
    migrated = _splice(text, edits)

    english_after = _localize(read_new, migrated)
    after_tokens = _tokens(english_after)
    taken = {token.string for token in stored if token.type == tokenize.NAME}
    avoid = _words_of(new) | taken
    conflicts: list[Conflict] = []
    if after_tokens is None or len(after_tokens) != len(read):
        if english_after != english:
            return TextMigration(text, unreadable=_UNMATCHED, english=english)
    else:
        for token, english_token, english_after_token in zip(
            stored, read, after_tokens
        ):
            if english_after_token.string == english_token.string:
                continue
            # A conflict is a name the new words read as a term. Any other
            # difference means the tokens fell out of line, and blaming a
            # token there would send the author to rename the wrong thing.
            if (
                token.type != tokenize.NAME
                or _term_for(read_new, token.string) != english_after_token.string
            ):
                return TextMigration(text, unreadable=_UNMATCHED, english=english)
            conflicts.append(
                Conflict(
                    name=token.string,
                    reads_as=english_after_token.string,
                    line=token.start[0],
                    column=token.start[1] + 1,
                    suggestion=suggest_name(token.string, avoid),
                )
            )
    if not conflicts and english_after != english:
        # The English changed somewhere no name lines up with: report the
        # first place it differs, with no name to rename.
        divergence = first_divergence(english, english_after)
        conflicts.append(
            Conflict(
                name="",
                reads_as="",
                line=divergence.line if divergence else 1,
                column=(divergence.offset or 1) if divergence else 1,
                suggestion="",
            )
        )
    return TextMigration(
        migrated if not conflicts else text,
        words_changed=len(edits),
        conflicts=conflicts,
        english=english,
    )


__all__ = [
    "Conflict",
    "TextMigration",
    "migrate_text",
    "reads_in_pieces",
    "suggest_name",
]
