"""Which keyword's word a localized file uses as a name (CORE-3053).

A pack word is exactly as reserved as the English word it stands for, so a
hard keyword's word cannot be a name: Swedish writes ``in`` as ``i``, and
``för i i omfattning(3):`` reads as ``for in in range(3):``, which Python
refuses with a bare "invalid syntax". This module says which word did it.

The English the file reads as is given, already made by the engine and the
pack in use, so nothing here names a word. When it does not compile, each
word on the logical line Python's error points to that the engine read as a
hard keyword is tried as a name instead, one at a time. A word is reported
when reading it as a name lets the file compile, or moves the error past
that line. When no single word does, every pair is tried, for a line that
uses two such words as names. A line where nothing qualifies (an ordinary
syntax error, such as a missing colon) gives no finding: a wrong hint is
worse than none.

The trial is the parser's verdict on one line, not a reading of the file:
which occurrence is meant as a name is a question of position that the
engine does not answer (CORE-2548). Where more than one occurrence would
compile, each is a separate reading and the caller says so.

The two texts must tokenize to the same tokens one for one, as a token
swap does. Where they do not (on CPython 3.10 and 3.11 a word that carries
a combining mark is split, CORE-2192), there is no finding.
"""

from __future__ import annotations

import io
import itertools
import keyword
import tokenize
import warnings
from dataclasses import dataclass

__all__ = ["KeywordAsName", "keyword_words_used_as_names"]

_BOM = "﻿"

#: Bounds on the trials, each a compile of the whole file. A line holds a
#: handful of keywords; past these the line is left without a finding.
_MAX_SINGLE_TRIALS = 16
_MAX_PAIR_CANDIDATES = 8


@dataclass(frozen=True)
class KeywordAsName:
    """One occurrence of a keyword's word that reads as a name.

    ``word`` is as written in the localized file; ``keyword`` is the English
    keyword the engine read it as; ``line`` and ``column`` are 1-based, in
    the localized file (a byte-order mark is not a column).
    """

    word: str
    keyword: str
    line: int
    column: int


def _tokens(text: str) -> list[tokenize.TokenInfo] | None:
    try:
        return list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return None


def _syntax_error(text: str) -> SyntaxError | None:
    """The error Python gives compiling ``text``; None when it compiles.

    Compiled, never run, with Python's own warnings kept quiet. A file the
    compiler refuses for another reason (a null byte, too deep) is not a
    question this module can answer, so it counts as compiling.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(text, "<localized>", "exec")
    except SyntaxError as error:
        return error
    except (ValueError, RecursionError, MemoryError, OverflowError):
        return None
    return None


def _logical_line(tokens: list[tokenize.TokenInfo], line: int) -> list[int]:
    """Indices of the tokens of the logical line that holds ``line``."""
    group: list[int] = []
    for index, token in enumerate(tokens):
        group.append(index)
        if token.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
            first, last = tokens[group[0]].start[0], token.end[0]
            if first <= line <= last:
                return group
            group = []
    return []


def keyword_words_used_as_names(
    localized: str, english: str
) -> list[tuple[KeywordAsName, ...]]:
    """The readings under which ``localized`` would compile as English.

    ``english`` is what the engine made of ``localized``. Returns one tuple
    per reading: the occurrences that, read as names instead of keywords,
    let the file compile or move its error past the line. An empty list
    means the English compiles, or nothing on the failing line qualifies.
    """
    localized = localized.removeprefix(_BOM)
    english = english.removeprefix(_BOM)
    error = _syntax_error(english)
    if error is None or not error.lineno:
        return []
    written, read = _tokens(localized), _tokens(english)
    if written is None or read is None or len(written) != len(read):
        return []
    if any(a.type != b.type or a.start[0] != b.start[0] for a, b in zip(written, read)):
        return []

    group = _logical_line(read, error.lineno)
    if not group:
        return []
    last_line = read[group[-1]].end[0]
    candidates = [
        index
        for index in group
        if written[index].type == tokenize.NAME
        and written[index].string != read[index].string
        and keyword.iskeyword(read[index].string)
    ]
    if not candidates:
        return []

    lines = english.splitlines(keepends=True)

    def compiles_past(indices: tuple[int, ...]) -> bool:
        trial = list(lines)
        # Right to left, so an earlier swap does not move a later column.
        for index in sorted(indices, key=lambda i: read[i].start, reverse=True):
            (row, start), (_, end) = read[index].start, read[index].end
            text = trial[row - 1]
            trial[row - 1] = text[:start] + written[index].string + text[end:]
        moved = _syntax_error("".join(trial))
        return moved is None or (moved.lineno or 0) > last_line

    def finding(index: int) -> KeywordAsName:
        token = written[index]
        return KeywordAsName(
            word=token.string,
            keyword=read[index].string,
            line=token.start[0],
            column=token.start[1] + 1,
        )

    singles = [
        (index,) for index in candidates[:_MAX_SINGLE_TRIALS] if compiles_past((index,))
    ]
    if singles:
        return [tuple(finding(i) for i in reading) for reading in singles]
    if len(candidates) > _MAX_PAIR_CANDIDATES:
        return []
    pairs = [
        pair for pair in itertools.combinations(candidates, 2) if compiles_past(pair)
    ]
    return [tuple(finding(i) for i in reading) for reading in pairs]
