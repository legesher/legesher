"""Document management for Language Server.

This module handles tracking open documents, their content, versions,
and cached translations.
"""

# Known gap — non-BMP offsets. The proportional interior mapping in
# source_map.py (SourceMap._map_to_translated / _map_to_original) measures
# positions in Python str characters, while a client counts LSP
# Position.character in the encoding agreed with the server, UTF-16 code units
# unless it asked for another. For non-BMP characters (emoji, astral CJK) the
# two disagree and offsets drift. The failing case is pinned by the xfail
# regression test tests/test_source_map_offset_gap.py, so the gap stays visible
# rather than being silently shipped; closing it means reworking the offset
# model.

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from lsprotocol.types import TextDocumentContentChangeEvent

#: The unit a client counts ``Position.character`` in when it negotiated
#: nothing else. The protocol makes UTF-16 the default.
DEFAULT_POSITION_ENCODING = "utf-16"

# The only line terminators the protocol has, the same three `split_lines_lsp`
# splits on, and for the reason given there.
_LINE_TERMINATOR = re.compile(r"\r\n|\r|\n")


def _utf8_units(character: str) -> int:
    # By code point, not by encoding the character: a document can hold an
    # unpaired surrogate, which has no UTF-8 encoding to measure.
    code_point = ord(character)
    if code_point < 0x80:
        return 1
    if code_point < 0x800:
        return 2
    if code_point < 0x10000:
        return 3
    return 4


def _utf16_units(character: str) -> int:
    return 2 if ord(character) > 0xFFFF else 1


def _utf32_units(character: str) -> int:
    return 1


# How many position units one character takes, per position encoding.
_UNITS = {"utf-8": _utf8_units, "utf-16": _utf16_units, "utf-32": _utf32_units}

#: The position encodings a change can be applied in.
POSITION_ENCODINGS = frozenset(_UNITS)


def _line_bounds(text: str, line: int) -> tuple[int, int]:
    """Where line ``line`` starts and ends in ``text``, its terminator left out.

    A line past the last one is the end of the document.
    """
    start = 0
    if line > 0:
        for count, terminator in enumerate(_LINE_TERMINATOR.finditer(text), start=1):
            if count == line:
                start = terminator.end()
                break
        else:
            return len(text), len(text)
    line_end = _LINE_TERMINATOR.search(text, start)
    return start, line_end.start() if line_end else len(text)


def offset_at_position(
    text: str, line: int, character: int, encoding: str = DEFAULT_POSITION_ENCODING
) -> int:
    """The index into ``text`` of a position counted the way the client counts it.

    ``character`` is in ``encoding`` units, so an emoji before it on the line
    is two of them in UTF-16 and four in UTF-8, and one index here. As the
    protocol says, a character past the end of its line is the end of that
    line. A character inside a code point (the second half of a surrogate
    pair, which no editor sends) is the boundary after it.
    """
    start, end = _line_bounds(text, line)
    units_of = _UNITS[encoding]
    units = 0
    for index in range(start, end):
        if units >= character:
            return index
        units += units_of(text[index])
    return end


def apply_content_changes(
    text: str,
    changes: Sequence[TextDocumentContentChangeEvent],
    encoding: str = DEFAULT_POSITION_ENCODING,
) -> str:
    """The document after a client's edits, applied in the order it sent them.

    One notification carries any number of edits, and each is written against
    the document the edit before it left. An edit without a range is the whole
    new document; an edit with one replaces that range. The server asks for
    whole documents and reads both kinds, so what a client sends is what the
    server holds (CORE-3288).
    """
    for change in changes:
        change_range = getattr(change, "range", None)
        if change_range is None:
            text = change.text
            continue
        start = offset_at_position(
            text, change_range.start.line, change_range.start.character, encoding
        )
        end = offset_at_position(text, change_range.end.line, change_range.end.character, encoding)
        if end < start:
            # A range written backwards covers the same text.
            start, end = end, start
        text = text[:start] + change.text + text[end:]
    return text


def split_lines_lsp(text: str) -> list[str]:
    r"""Split text into lines the way an LSP client counts them.

    The LSP spec (and every mainstream editor) treats only ``\n``, ``\r\n``,
    and a lone ``\r`` as line terminators. Python's ``str.splitlines()``
    additionally splits on Unicode line/paragraph separators (U+2028, U+2029),
    NEL (U+0085), vertical tab, form feed, and the file/group/record/unit
    separators (U+001C-U+001F). A single editor line containing a U+2028 would
    therefore become TWO Python lines, desyncing every line number the server
    returns. This splitter matches the editor.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized:
        return []
    lines = normalized.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


@dataclass
class DocumentState:
    """Tracks state of an open document.

    Attributes:
        uri: Document URI (e.g., 'file:///path/to/file.py')
        text: Current document content
        version: Document version number (incremented on each change)
        language_id: Language identifier (e.g., 'python')
        is_dirty: Whether document has unsaved changes
        translated_text: Cached translated content (None if not translated)
        last_modified: Timestamp of last modification
    """

    uri: str
    text: str
    version: int
    language_id: str
    is_dirty: bool = False
    translated_text: str | None = None
    last_modified: datetime = field(default_factory=datetime.now)

    def update(self, text: str, version: int) -> None:
        """Update document content and invalidate cache.

        Args:
            text: New document content
            version: New version number
        """
        self.text = text
        self.version = version
        self.is_dirty = True
        self.translated_text = None  # Invalidate translation cache
        self.last_modified = datetime.now()

    def set_translation(self, translated: str) -> None:
        """Cache translated content.

        Args:
            translated: Translated document content
        """
        self.translated_text = translated
        self.is_dirty = False

    def get_line_count(self) -> int:
        """Get number of lines in document.

        Returns:
            Number of lines
        """
        return len(split_lines_lsp(self.text))

    def get_line(self, line_number: int) -> str | None:
        """Get specific line from document.

        Args:
            line_number: Line number (0-indexed)

        Returns:
            Line content or None if line doesn't exist
        """
        lines = split_lines_lsp(self.text)
        if 0 <= line_number < len(lines):
            return lines[line_number]
        return None


class DocumentManager:
    """Manages open documents and their state.

    This class tracks all documents currently open in the editor,
    manages their versions, and handles caching of translations.
    """

    def __init__(self) -> None:
        """Initialize document manager."""
        self._documents: dict[str, DocumentState] = {}

    def open_document(self, uri: str, text: str, version: int, language_id: str) -> DocumentState:
        """Register a newly opened document.

        Args:
            uri: Document URI
            text: Initial document content
            version: Initial version number
            language_id: Language identifier

        Returns:
            Created DocumentState
        """
        doc = DocumentState(uri=uri, text=text, version=version, language_id=language_id)
        self._documents[uri] = doc
        return doc

    def update_document(self, uri: str, text: str, version: int) -> DocumentState | None:
        """Update an existing document.

        Args:
            uri: Document URI
            text: New document content
            version: New version number

        Returns:
            Updated DocumentState or None if document not found
        """
        if uri not in self._documents:
            return None

        self._documents[uri].update(text, version)
        return self._documents[uri]

    def apply_changes(
        self,
        uri: str,
        changes: Sequence[TextDocumentContentChangeEvent],
        version: int,
        encoding: str = DEFAULT_POSITION_ENCODING,
    ) -> DocumentState | None:
        """Apply a client's edits to an open document.

        Args:
            uri: Document URI
            changes: The edits of one change notification, in the order sent
            version: New version number
            encoding: The unit the client counts positions in

        Returns:
            Updated DocumentState or None if document not found
        """
        document = self._documents.get(uri)
        if document is None:
            return None

        return self.update_document(
            uri, apply_content_changes(document.text, changes, encoding), version
        )

    def close_document(self, uri: str) -> None:
        """Remove a document from tracking.

        Args:
            uri: Document URI to close
        """
        self._documents.pop(uri, None)

    def get_document(self, uri: str) -> DocumentState | None:
        """Retrieve document by URI.

        Args:
            uri: Document URI

        Returns:
            DocumentState or None if not found
        """
        return self._documents.get(uri)

    def get_all_documents(self) -> list[DocumentState]:
        """Get all open documents.

        Returns:
            List of all DocumentState objects
        """
        return list(self._documents.values())

    def get_document_count(self) -> int:
        """Get number of open documents.

        Returns:
            Count of open documents
        """
        return len(self._documents)

    def has_document(self, uri: str) -> bool:
        """Check if document is tracked.

        Args:
            uri: Document URI

        Returns:
            True if document exists
        """
        return uri in self._documents
