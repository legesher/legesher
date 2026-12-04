"""Which keyword's word a localized file uses as a name (CORE-3053).

A pack word is exactly as reserved as the English word it stands for, so a
hard keyword's word cannot be a name: Swedish writes ``in`` as ``i``, and
``för i i omfattning(3):`` reads as ``for in in range(3):``, which Python
refuses with a bare "invalid syntax". This module says which word did it.

The English the file reads as is given, already made by the engine and the
pack in use, so nothing here names a word. Only a file Python cannot parse
is examined: an error the compiler finds in a file that parses (``break``
outside a loop, ``return`` outside a function) is never about a name, since
every keyword in it was read as one.

On the logical line the parse error points to, each word the engine read as
a hard keyword is tried as a name instead, nearest the error first. A
reading counts when the file then parses, or when its parse error moves to a
later line that holds one of the same words, which is where a name used
again would fail next. An error that only moves to the next line's
indentation does not count. When no single word qualifies, pairs are tried,
then every use of one word on the line (``[i * i för i i ...]``) and each
of those but one. A line where nothing qualifies (an ordinary syntax error,
such as a missing colon) gives no finding: a wrong hint is worse than none.
One case cannot be told apart: an expression cut short right after a
keyword's word (``x = no`` meant as ``x = not ...``) reads exactly like that
word used as a name, and is named.

The trial is the parser's verdict on one line, not a reading of the file:
which occurrence is meant as a name is a question of position that the
engine does not answer (CORE-2548). Where more than one reading would parse,
each is returned and the caller lists them.

The two texts must tokenize to the same tokens one for one, as a token
swap does. Where they do not (on CPython 3.10 and 3.11 a word that carries
a combining mark is split, CORE-2192), there is no finding.
"""

from __future__ import annotations

import ast
import io
import itertools
import keyword
import tokenize
import warnings
from dataclasses import dataclass

__all__ = ["KeywordAsName", "keyword_words_used_as_names"]

#: Bounds on the trials, each a parse of the whole file. A line holds a
#: handful of keywords; past these the line is left without a finding.
_MAX_SINGLE_TRIALS = 16
_MAX_PAIR_CANDIDATES = 8

#: Keywords whose own statement is the keyword and a colon. Read as a name
#: there, ``else: x = 2`` becomes an annotated assignment that parses, so
#: at the start of a line before a colon such a word is the keyword.
_KEYWORD_COLON = frozenset({"else", "try", "finally"})


@dataclass(frozen=True)
class KeywordAsName:
    """One occurrence of a keyword's word that reads as a name.

    ``word`` is as written in the localized file; ``keyword`` is the English
    keyword the engine read it as; ``line`` and ``column`` are 1-based, in
    the localized file.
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


def _parse_error(text: str) -> SyntaxError | None:
    """The error Python gives parsing ``text``; None when it parses.

    Parsed only, never compiled or run, with Python's own warnings kept
    quiet and none of this module's future flags. A file the parser refuses
    for another reason (a null byte, too deep) is not a question this module
    can answer, so it counts as parsing.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(text, "<localized>", "exec", ast.PyCF_ONLY_AST, dont_inherit=True)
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
    """The readings under which ``localized`` would parse as English.

    ``english`` is what the engine made of ``localized``. Returns one tuple
    per reading, in the order the occurrences stand: the occurrences that,
    read as names instead of keywords, let the file parse or move its error
    on to a later use of the same word. An empty list means the English
    parses, or nothing on the failing line qualifies.
    """
    error = _parse_error(english)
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
    significant = [
        i
        for i in group
        if read[i].type
        not in (tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT)
    ]

    def keyword_before_colon(index: int) -> bool:
        position = significant.index(index)
        return (
            read[index].string in _KEYWORD_COLON
            and position == 0
            and position + 1 < len(significant)
            and read[significant[position + 1]].string == ":"
        )

    candidates = [
        index
        for index in group
        if written[index].type == tokenize.NAME
        and written[index].string != read[index].string
        and keyword.iskeyword(read[index].string)
        and not keyword_before_colon(index)
    ]
    if not candidates:
        return []
    # Nearest Python's error first, so the cap drops the far ones.
    where = (error.lineno, (error.offset or 1) - 1)
    candidates.sort(
        key=lambda i: (
            abs(read[i].start[0] - where[0]),
            abs(read[i].start[1] - where[1]),
        )
    )

    # Split exactly as the tokenizer counts rows, never on the other line
    # boundaries str.splitlines knows (a form feed, U+2028).
    lines = io.StringIO(english).readlines()

    def parses_past(indices: tuple[int, ...]) -> bool:
        trial = list(lines)
        # Right to left, so an earlier swap does not move a later column.
        for index in sorted(indices, key=lambda i: read[i].start, reverse=True):
            (row, start), (_, end) = read[index].start, read[index].end
            text = trial[row - 1]
            trial[row - 1] = text[:start] + written[index].string + text[end:]
        moved = _parse_error("".join(trial))
        if moved is None:
            return True
        if isinstance(moved, IndentationError) or (moved.lineno or 0) <= last_line:
            return False
        # The error moved on: count it only where a word read as a name here
        # is used again, the place a name would fail next.
        words = {written[i].string for i in indices}
        return any(
            t.start[0] == moved.lineno and t.type == tokenize.NAME and t.string in words
            for t in written
        )

    def finding(index: int) -> KeywordAsName:
        token = written[index]
        return KeywordAsName(
            word=token.string,
            keyword=read[index].string,
            line=token.start[0],
            column=token.start[1] + 1,
        )

    def readings(trials) -> list[tuple[KeywordAsName, ...]]:
        found = sorted(tuple(sorted(t)) for t in trials if parses_past(tuple(t)))
        return [tuple(finding(i) for i in reading) for reading in found]

    found = readings((index,) for index in candidates[:_MAX_SINGLE_TRIALS])
    if found:
        return found
    if len(candidates) > _MAX_PAIR_CANDIDATES:
        return []
    found = readings(itertools.combinations(candidates, 2))
    if found:
        return found
    # One word used as a name three or more times on the line: all of its
    # uses, or all but one (the one that is the keyword).
    by_word: dict[tuple[str, str], list[int]] = {}
    for index in candidates:
        by_word.setdefault((written[index].string, read[index].string), []).append(
            index
        )
    groups: list[tuple[int, ...]] = []
    for uses in by_word.values():
        if len(uses) >= 3:
            groups.append(tuple(uses))
            groups.extend(tuple(u for u in uses if u != left) for left in uses)
    return readings(dict.fromkeys(groups))
