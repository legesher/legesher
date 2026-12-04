"""What the commands print when a localized file uses a keyword's word as a name.

``legesher_core.keyword_names`` finds the occurrences; this module words
them, for ``legesher run`` (after Python's error) and for ``legesher
translate`` into English (as a warning). One wording for both commands.
"""

from __future__ import annotations

from legesher_core.keyword_names import KeywordAsName


def _what(item: KeywordAsName, language: str) -> str:
    return f"'{item.word}' is the {language} word for the keyword '{item.keyword}'"


def note_lines(
    readings: list[tuple[KeywordAsName, ...]],
    label: str,
    language: str,
    *,
    prefix: str,
) -> list[str]:
    """The lines a command prints for ``readings``; none when it is empty.

    One reading names the occurrences to rename. Several readings mean
    Python's parser would accept any one of them as the name, so each is
    listed and the author chooses. ``language`` is the name of the language
    the pack is for; ``prefix`` starts each first-level line (``legesher: ``
    or ``Warning: ``).
    """
    if not readings:
        return []
    lines: list[str] = []
    if len(readings) == 1:
        for item in readings[0]:
            lines.append(
                f"{prefix}{label}:{item.line}:{item.column}: {_what(item, language)}, "
                "so it cannot be used as a name."
            )
    else:
        first = readings[0][0]
        lines.append(
            f"{prefix}{label}:{first.line}: one of these is used as a name, and a "
            "keyword's word cannot be:"
        )
        seen: set[tuple[int, int]] = set()
        for reading in readings:
            for item in reading:
                if (item.line, item.column) in seen:
                    continue
                seen.add((item.line, item.column))
                lines.append(f"  {item.line}:{item.column}: {_what(item, language)}")
    keywords = sorted({item.keyword for reading in readings for item in reading})
    like = f"as '{keywords[0]}' is" if len(keywords) == 1 else "as the keyword is"
    lines.append(
        f"  A keyword's word is reserved everywhere, {like} in English Python. "
        "Rename the name."
    )
    return lines
