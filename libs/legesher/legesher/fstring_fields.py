"""Code inside an f-string's braces, on the interpreters that hide it (CORE-3029).

From CPython 3.12 the tokenizer returns the code inside ``{...}`` as ordinary
tokens, and Legesher localizes it like any other code. On 3.10 and 3.11 an
f-string is one string token, so that code is never seen and stays as written.

The rule is the 3.12 one: code inside an f-string's braces is localized on
Python 3.12 and later. The older interpreters do not get a scanner of their
own that would make them agree. They say so instead: this module finds the
pack words sitting inside f-string braces that the running interpreter will
not read, so a command can print a note in place of the author meeting a bare
``NameError``.

The reading here is a note's, not a parser's. It finds the words inside the
braces of one literal well enough to name them: doubled braces, nested
quotes, a name after a dot, the name of a keyword argument, a conversion
(``!r``), a format spec and a named escape (``\\N{...}``) are left out. Two
places are not looked into: a format spec that itself holds braces, and an
f-string nested inside the braces of another.
"""

from __future__ import annotations

import io
import sys
import tokenize
import unicodedata
from dataclasses import dataclass
from typing import Protocol

__all__ = [
    "READS_FSTRINGS_AS_ONE_STRING",
    "UnreadWord",
    "field_words",
    "note_lines",
    "unread_pack_words",
]

#: True where ``tokenize`` returns an f-string as a single STRING token
#: (CPython before 3.12), so the code inside its braces is not localized.
READS_FSTRINGS_AS_ONE_STRING: bool = sys.version_info < (3, 12)

_QUOTES = ("'", '"')
_OPENERS = "([{"
_CLOSERS = ")]}"
#: Format characters that occur inside words: ZWNJ and ZWJ.
_JOINERS = frozenset({"‌", "‍"})


class _Mapper(Protocol):
    def get_keyword(self, keyword: str) -> str | None: ...

    def get_builtin(self, builtin: str) -> str | None: ...

    def get_implicit_param(self, implicit_param: str) -> str | None: ...


@dataclass(frozen=True)
class UnreadWord:
    """A pack word inside an f-string's braces that this interpreter leaves
    as written. ``line`` and ``column`` are 1-based."""

    word: str
    reads_as: str
    line: int
    column: int


def _in_word(ch: str) -> bool:
    """Whether ``ch`` can be part of a name, combining marks and joiners
    included (``str.isalnum`` alone splits a word at a vowel sign)."""
    return (
        ch == "_"
        or ch.isalnum()
        or ch in _JOINERS
        or unicodedata.category(ch)[0] == "M"
    )


def _split_literal(literal: str) -> tuple[str, int, str] | None:
    """The prefix, the offset of the body and the body of one string literal,
    or None when the text is not a whole literal."""
    for index, ch in enumerate(literal):
        if ch in _QUOTES:
            break
    else:
        return None
    prefix = literal[:index].lower()
    quote = literal[index : index + 3]
    if len(quote) < 3 or quote != ch * 3:
        quote = ch
    if len(literal) < index + 2 * len(quote) or not literal.endswith(quote):
        return None
    start = index + len(quote)
    return prefix, start, literal[start : len(literal) - len(quote)]


def _expression_end(body: str, start: int) -> tuple[int, int]:
    """Where the expression that opens at ``body[start]`` stops being code,
    and where its closing brace is.

    The code ends at a conversion (``!r``), a format spec (``:``) or the
    closing brace, whichever comes first outside brackets and quotes.
    """
    depth = 0
    quote: str | None = None
    code_end: int | None = None
    index = start
    while index < len(body):
        ch = body[index]
        if quote is not None:
            if ch == quote:
                quote = None
        elif ch in _QUOTES:
            quote = ch
        elif ch in _OPENERS:
            depth += 1
        elif ch in _CLOSERS:
            if depth == 0:
                if ch == "}":
                    return (index if code_end is None else code_end), index
            else:
                depth -= 1
        elif depth == 0 and code_end is None:
            following = body[index + 1 : index + 2]
            if ch == ":" and following != "=":
                code_end = index
            elif ch == "!" and following != "=":
                code_end = index
        index += 1
    return (len(body) if code_end is None else code_end), len(body)


def _code_words(code: str, offset: int) -> list[tuple[int, str]]:
    """The words of one expression, with where each starts.

    Left out, because the engine leaves them as written everywhere: what sits
    inside a quoted string, a name after a dot, and the name of a keyword
    argument (a word inside brackets followed by a single ``=``).
    """
    words: list[tuple[int, str]] = []
    quote: str | None = None
    depth = 0
    index = 0
    previous = ""
    while index < len(code):
        ch = code[index]
        if quote is not None:
            if ch == quote:
                quote = None
            index += 1
            continue
        if ch in _QUOTES:
            quote = ch
            index += 1
            previous = ch
            continue
        if _in_word(ch):
            end = index
            while end < len(code) and _in_word(code[end]):
                end += 1
            word = code[index:end]
            rest = code[end:].lstrip()
            keyword_argument = (
                depth > 0 and rest.startswith("=") and not rest.startswith("==")
            )
            if previous != "." and not word[0].isdigit() and not keyword_argument:
                words.append((offset + index, word))
            index = end
            previous = word
            continue
        if ch in _OPENERS:
            depth += 1
        elif ch in _CLOSERS and depth:
            depth -= 1
        if not ch.isspace():
            previous = ch
        index += 1
    return words


def field_words(literal: str) -> list[tuple[int, str]]:
    """The code words inside the braces of one f-string literal.

    Returns ``(offset, word)`` pairs, the offset counted from the start of
    the literal. A literal that is not an f-string has none.
    """
    split = _split_literal(literal)
    if split is None:
        return []
    prefix, start, body = split
    if "f" not in prefix:
        return []
    words: list[tuple[int, str]] = []
    index = 0
    while index < len(body):
        ch = body[index]
        if ch == "\\" and "r" not in prefix:
            # A backslash escape. ``\N{...}`` names a character; its braces
            # are not a field.
            if body.startswith("\\N{", index):
                closing = body.find("}", index)
                index = len(body) if closing == -1 else closing + 1
            else:
                index += 2
            continue
        if ch == "{":
            if body.startswith("{{", index):
                index += 2
                continue
            code_end, closing = _expression_end(body, index + 1)
            words.extend(_code_words(body[index + 1 : code_end], start + index + 1))
            index = closing + 1
        else:
            index += 1
    return words


def _place(token: tokenize.TokenInfo, offset: int) -> tuple[int, int]:
    """The 1-based line and column of ``offset`` inside ``token``'s text."""
    before = token.string[:offset]
    newlines = before.count("\n")
    if newlines == 0:
        return token.start[0], token.start[1] + offset + 1
    return token.start[0] + newlines, len(before) - before.rfind("\n")


def unread_pack_words(source: str, mapper: _Mapper) -> list[UnreadWord]:
    """Pack words inside f-string braces that this interpreter leaves as written.

    ``mapper`` is the mapper of the translator being applied to ``source``:
    it maps a word of the source's language to the word it would become.
    Returns nothing on CPython 3.12 and later, where the code inside the
    braces is tokens and is localized with the rest.
    """
    if not READS_FSTRINGS_AS_ONE_STRING:
        return []
    found: list[UnreadWord] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type != tokenize.STRING:
                continue
            for offset, word in field_words(token.string):
                lookup = word if word.isascii() else unicodedata.normalize("NFC", word)
                reads_as = (
                    mapper.get_keyword(lookup)
                    or mapper.get_builtin(lookup)
                    or mapper.get_implicit_param(lookup)
                )
                if reads_as and reads_as != word:
                    line, column = _place(token, offset)
                    found.append(UnreadWord(word, reads_as, line, column))
    except (tokenize.TokenError, SyntaxError):
        # Unfinished source: the words found so far are still there.
        pass
    return found


def note_lines(
    words: list[UnreadWord], label: str, language: str, *, from_english: bool
) -> list[str]:
    """What a command prints for the words :func:`unread_pack_words` found.

    One line per distinct word, at the first place it stands, then one line
    saying why. ``language`` is the name of the language the pack is for.
    ``from_english`` says which way the file is being read: English source
    being localized, or a localized file being read back.
    """
    if not words:
        return []
    first: dict[tuple[str, str], tuple[int, int, int]] = {}
    for item in words:
        key = (item.word, item.reads_as)
        line, column, count = first.get(key, (item.line, item.column, 0))
        first[key] = (line, column, count + 1)
    lines = []
    for (word, reads_as), (line, column, count) in first.items():
        places = "" if count == 1 else f" ({count} places)"
        if from_english:
            detail = (
                f"'{word}' inside an f-string's braces is left in English"
                f"{places}; on Python 3.12 and later it becomes the {language} "
                f"word '{reads_as}'."
            )
        else:
            detail = (
                f"'{word}' inside an f-string's braces is {language} for "
                f"'{reads_as}'{places} and is left as written, so the English "
                "will fail there as an unknown name."
            )
        lines.append(f"Note: {label}:{line}:{column}: {detail}")
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    lines.append(
        f"  Python {version} hands a whole f-string over as one piece of text. "
        "Legesher localizes the code inside its braces on Python 3.12 and later."
    )
    return lines
