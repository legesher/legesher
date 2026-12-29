"""What the server holds for a file is what the editor holds, after every edit (CORE-3288).

Every release through 0.4.0 told its client to send each edit as a range and
its new text, then read the first edit of each notification as the whole file.
One keystroke after a file opened, the server's copy of it was the single
character typed: hover and highlighting stopped, and the diagnostics described
that character, so a valid file showed a syntax error after a `(` or a `:`.

The server now asks the client for the whole document, and reads a ranged edit
too. Three layers, each closer to an editor than the one before:

- the functions that place a ranged edit in the text, on exact strings and
  against a second implementation that keeps the document in the client's own
  units;
- the server's change handler, called with the edits a client sends;
- a real ``legesher-lsp`` process over stdio. Only there can a test read what
  a client is told at ``initialize``, and only there does an edit pass through
  pygls on its way to the handler. After an edit, the document must be
  answered exactly like the same text opened whole, which is the case that
  always worked.

The documents put Spanish keywords around names in scripts where a character
is not one position unit, or a letter not one code point: vocalised Arabic,
Devanagari, an ideograph outside the Basic Multilingual Plane and an emoji.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import itertools
import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import attrs
import pytest
from legesher_i18n import LanguagePackLoader, get_active_language_codes
from lsprotocol.types import (
    ClientCapabilities,
    DidChangeTextDocumentParams,
    DidOpenTextDocumentParams,
    InitializeParams,
    Position,
    Range,
    TextDocumentContentChangeEvent,
    TextDocumentContentChangePartial,
    TextDocumentContentChangeWholeDocument,
    TextDocumentItem,
    VersionedTextDocumentIdentifier,
)

from legesher_language_server.config import LanguageServerConfig
from legesher_language_server.document import (
    POSITION_ENCODINGS,
    apply_content_changes,
    offset_at_position,
)
from legesher_language_server.enhanced_intelligence import EnhancedIntelligenceProxy
from legesher_language_server.incremental_translator import MAX_CACHED_TRANSLATIONS
from legesher_language_server.server import TEXT_DOCUMENT_SYNC_KIND, LegesherLanguageServer

# -- the documents ---------------------------------------------------------

#: The file from the report, typed into an empty editor.
REPORTED = 'definir saludar(nombre):\n    imprimir("¡Hola, " + nombre + "!")\n'

#: Spanish keywords around vocalised Arabic names: each name carries harakat.
ARABIC = 'definir مَرْحَبًا(اِسْم):\n    imprimir("¡Hola, " + اِسْم + "!")\n    devolver اِسْم\n'

#: Spanish keywords around Devanagari names, with an emoji and an ideograph
#: from outside the Basic Multilingual Plane. Each of those two is one code
#: point, two UTF-16 units and four UTF-8 bytes, and the ideograph is a
#: letter, so it is a name.
DEVANAGARI = (
    'definir नमस्ते(नाम, 𠀋):\n    संदेश = "🌍 " + नाम + 𠀋\n    imprimir(संदेश)\n    devolver संदेश\n'
)

SAMPLES = {"reported": REPORTED, "arabic": ARABIC, "devanagari": DEVANAGARI}

#: Pack words the samples and the edits below use. A hover is asked for inside
#: each one a document holds, so an answer depends on where the server thinks
#: the word is.
WORDS = ("definir", "pasar", "imprimir", "devolver", "longitud")

#: How this module measures a position encoding: by encoding the text and
#: counting, never with the per-character table the server uses.
CODECS = {"utf-8": ("utf-8", 1), "utf-16": ("utf-16-le", 2), "utf-32": ("utf-32-le", 4)}


def units(text: str, encoding: str) -> int:
    codec, width = CODECS[encoding]
    return len(text.encode(codec)) // width


def position_at(text: str, index: int, encoding: str) -> tuple[int, int]:
    """The line and character an editor counting in ``encoding`` gives ``text[index]``.

    For text whose only line terminator is a line feed, which is all the
    documents typed here use.
    """
    before = text[:index]
    line_start = before.rfind("\n") + 1
    return before.count("\n"), units(before[line_start:], encoding)


def ranged(
    start: tuple[int, int], end: tuple[int, int], text: str
) -> TextDocumentContentChangeEvent:
    return TextDocumentContentChangePartial(
        range=Range(start=Position(*start), end=Position(*end)), text=text
    )


def whole(text: str) -> TextDocumentContentChangeEvent:
    return TextDocumentContentChangeWholeDocument(text=text)


def test_the_documents_are_what_they_claim():
    """The guard under every assertion below: Latin text would prove nothing."""
    assert POSITION_ENCODINGS == set(CODECS)
    for name, text in SAMPLES.items():
        assert unicodedata.is_normalized("NFC", text), f"{name} is not NFC"
    marks = {unicodedata.category(character) for character in ARABIC + DEVANAGARI}
    assert {"Mn", "Mc"} <= marks, "no combining marks in the Arabic and Devanagari documents"
    assert any(unicodedata.category(c) == "Mn" for c in ARABIC), "the Arabic is not vocalised"
    beyond = [c for c in DEVANAGARI if ord(c) > 0xFFFF]
    assert "🌍" in beyond and "𠀋" in beyond and "𠀋".isidentifier()
    for name in ("مَرْحَبًا", "اِسْم", "नमस्ते", "नाम", "संदेश"):
        assert name.isidentifier(), f"{name!r} is not a name Python accepts"


# -- placing an edit: exact strings ----------------------------------------


@dataclass(frozen=True)
class Edit:
    """One edit with its positions written out, not computed by the code under test."""

    before: str
    start: tuple[int, int]
    end: tuple[int, int]
    text: str
    after: str
    encoding: str = "utf-16"


#: The last code point that takes one, two and three UTF-8 bytes, each followed
#: by the first that takes one more. U+FFFF and U+10000 are also where one
#: UTF-16 unit becomes two.
BOUNDARIES = "\x7f\x80\u07ff\u0800\uffff\U00010000"

EDITS = {
    "a character typed after an emoji, counted in UTF-16": Edit(
        's = "🌍"', (0, 7), (0, 7), "!", 's = "🌍!"'
    ),
    "the same keystroke counted in UTF-8": Edit(
        's = "🌍"', (0, 9), (0, 9), "!", 's = "🌍!"', "utf-8"
    ),
    "the same keystroke counted in UTF-32": Edit(
        's = "🌍"', (0, 6), (0, 6), "!", 's = "🌍!"', "utf-32"
    ),
    "a name replaced after an ideograph outside the Basic Multilingual Plane": Edit(
        "𠀋 = नाम", (0, 5), (0, 8), "संदेश", "𠀋 = संदेश"
    ),
    "a value replaced after a vocalised Arabic name, counted in UTF-8": Edit(
        "اِسْم = 1", (0, 13), (0, 14), "2", "اِسْم = 2", "utf-8"
    ),
    "a mark added inside a vocalised Arabic name": Edit(
        "مَرحَبًا = 1", (0, 3), (0, 3), "\u0652", "مَرْحَبًا = 1"
    ),
    "a selection across two lines replaced": Edit(
        "definir नमस्ते():\n    pasar\n    devolver नाम\n",
        (1, 4),
        (2, 12),
        "devolver",
        "definir नमस्ते():\n    devolver नाम\n",
    ),
    "a line deleted": Edit("नाम\nसंदेश\nनमस्ते\n", (1, 0), (2, 0), "", "नाम\nनमस्ते\n"),
    "several lines pasted at the end": Edit(
        "नाम = 1\n", (1, 0), (1, 0), "संदेश = 2\nनमस्ते = 3\n", "नाम = 1\nसंदेश = 2\nनमस्ते = 3\n"
    ),
    "a character past the end of its line is the end of that line": Edit(
        "नाम\nसंदेश\n", (0, 5), (0, 5), "!", "नाम!\nसंदेश\n"
    ),
    "a line past the end of the document is its end": Edit(
        "नाम", (5, 0), (5, 0), "\nसंदेश", "नाम\nसंदेश"
    ),
    "a line separator inside a string is not a line break": Edit(
        'x = "\u2028"\nनाम = 1\n', (1, 0), (1, 3), "संदेश", 'x = "\u2028"\nसंदेश = 1\n'
    ),
    "a form feed is not a line break": Edit(
        "\x0cनाम = 1\nसंदेश = 2\n", (1, 0), (1, 5), "नमस्ते", "\x0cनाम = 1\nनमस्ते = 2\n"
    ),
    "a carriage return and line feed are one line break": Edit(
        "नाम = 1\r\nसंदेश = 2\r\n", (1, 0), (1, 0), "# ", "नाम = 1\r\n# संदेश = 2\r\n"
    ),
    "a lone carriage return is a line break": Edit(
        "नाम = 1\rसंदेश = 2\r", (1, 0), (1, 0), "# ", "नाम = 1\r# संदेश = 2\r"
    ),
    "the end of a line is before its carriage return": Edit(
        "नाम = 1\r\nसंदेश = 2\r\n", (0, 9), (0, 9), "0", "नाम = 10\r\nसंदेश = 2\r\n"
    ),
    "a range written backwards covers the same text": Edit(
        "नाम = 1", (0, 7), (0, 6), "2", "नाम = 2"
    ),
    "the first character of an empty document": Edit("", (0, 0), (0, 0), "न", "न"),
    "the second half of a surrogate pair is the boundary after it": Edit(
        '"🌍"', (0, 2), (0, 2), "!", '"🌍!"'
    ),
    "a keystroke after the first and last character of each UTF-8 length": Edit(
        BOUNDARIES + "ab", (0, 16), (0, 16), "!", BOUNDARIES + "a!b", "utf-8"
    ),
    "the same keystroke after those characters, counted in UTF-16": Edit(
        BOUNDARIES + "ab", (0, 8), (0, 8), "!", BOUNDARIES + "a!b"
    ),
    "the same keystroke after those characters, counted in UTF-32": Edit(
        BOUNDARIES + "ab", (0, 7), (0, 7), "!", BOUNDARIES + "a!b", "utf-32"
    ),
}


class TestPlacingAnEdit:
    """`apply_content_changes`, which every change notification goes through."""

    @pytest.mark.parametrize("name", EDITS)
    def test_an_edit_lands_where_the_editor_made_it(self, name: str):
        edit = EDITS[name]
        change = ranged(edit.start, edit.end, edit.text)

        result = apply_content_changes(edit.before, [change], edit.encoding)

        assert result == edit.after, (
            f"{name}: the edit at {edit.start} to {edit.end} ({edit.encoding}) "
            f"left {result!r}, and the editor holds {edit.after!r}"
        )

    def test_each_edit_is_written_against_the_document_the_one_before_left(self):
        """Line 1 exists only once the first edit has added it."""
        changes = [ranged((0, 3), (0, 3), "\n"), ranged((1, 0), (1, 0), "संदेश")]

        assert apply_content_changes("नाम", changes) == "नाम\nसंदेश"

    def test_edits_sent_from_the_end_of_the_document_backwards_all_land(self):
        """How an editor sends one multi-cursor edit: the last position first."""
        before = "नाम = 1\nनाम = 2\nनाम = 3\n"
        changes = [ranged((line, 0), (line, 3), "संदेश") for line in (2, 1, 0)]

        assert apply_content_changes(before, changes) == "संदेश = 1\nसंदेश = 2\nसंदेश = 3\n"

    def test_an_edit_without_a_range_is_the_whole_document(self):
        assert apply_content_changes("नाम = 1\n", [whole(ARABIC)]) == ARABIC

    def test_a_ranged_edit_after_a_whole_document_edit_is_applied_to_the_new_document(self):
        changes = [whole("नाम = 1\n"), ranged((0, 6), (0, 7), "2")]

        assert apply_content_changes(DEVANAGARI, changes) == "नाम = 2\n"

    def test_no_edits_leave_the_document_as_it_was(self):
        assert apply_content_changes(DEVANAGARI, []) == DEVANAGARI

    def test_an_encoding_no_client_can_negotiate_is_refused(self):
        with pytest.raises(KeyError):
            offset_at_position("नाम", 0, 1, "utf-7")


# -- placing an edit: against an editor that counts in its own units -------

#: What the random documents and edits are made of. Every line terminator the
#: protocol has, then the separators Python's own `splitlines` also splits on
#: and an editor does not.
SEPARATORS = ("\n", "\r\n", "\r", "\u2028", "\u2029", "\x0b", "\x0c", "\x1c", "\x85")
#: Characters of one, two, three and four UTF-8 bytes: Latin, Arabic with
#: harakat, Devanagari with a vowel sign and a virama, a Sinhala conjunct
#: joined by U+200D, Thai, CJK, and two from outside the Basic Multilingual Plane.
LETTERS = (" ", "a", "definir", "ñ", "م", "َ", "ّ", "न", "ा", "्", "ක්\u200dෂ", "ไ", "語", "🌍", "𠀋")
PIECES = SEPARATORS + LETTERS
#: How often each is drawn. A line break often enough that a document has
#: several lines, and a character outside the Basic Multilingual Plane often
#: enough that one sits before many of the columns edited.
LINE_BREAKS = ("\n", "\r\n", "\r")
WEIGHTS = tuple(
    3 if piece in LINE_BREAKS else 4 if ord(piece[0]) > 0xFFFF else 1 for piece in PIECES
)


def random_text(rng: random.Random, most: int) -> str:
    return "".join(rng.choices(PIECES, WEIGHTS, k=rng.randrange(most + 1)))


def to_units(text: str, encoding: str) -> list[int]:
    codec, width = CODECS[encoding]
    data = text.encode(codec)
    return [
        int.from_bytes(data[index : index + width], "little")
        for index in range(0, len(data), width)
    ]


def from_units(values: list[int], encoding: str) -> str:
    codec, width = CODECS[encoding]
    return b"".join(value.to_bytes(width, "little") for value in values).decode(codec)


def unit_lines(values: list[int]) -> list[tuple[int, int]]:
    """Where each line starts and ends in a document held as position units.

    A line feed and a carriage return are the same number in all three
    encodings, and no other unit of a character equals either.
    """
    lines, start, index = [], 0, 0
    while index < len(values):
        if values[index] == 0x0D:
            lines.append((start, index))
            index += 2 if values[index + 1 : index + 2] == [0x0A] else 1
            start = index
        elif values[index] == 0x0A:
            lines.append((start, index))
            index += 1
            start = index
        else:
            index += 1
    lines.append((start, len(values)))
    return lines


def unit_offset(values: list[int], position: tuple[int, int]) -> int:
    lines = unit_lines(values)
    line, character = position
    if line >= len(lines):
        return len(values)
    first, last = lines[line]
    return min(first + character, last)


def between_characters(values: list[int], first: int, last: int, encoding: str) -> list[int]:
    """The columns of one line that do not fall inside a character."""
    columns = []
    for index in range(first, last + 1):
        if index < last:
            if encoding == "utf-8" and values[index] & 0xC0 == 0x80:
                continue
            if encoding == "utf-16" and 0xDC00 <= values[index] <= 0xDFFF:
                continue
        columns.append(index - first)
    return columns


def random_position(rng: random.Random, values: list[int], encoding: str) -> tuple[int, int]:
    lines = unit_lines(values)
    if rng.randrange(10) == 0:
        # One time in ten, a line past the last one.
        return len(lines) + rng.randrange(3), rng.randrange(4)
    first, last = lines[line := rng.randrange(len(lines))]
    columns = between_characters(values, first, last, encoding)
    # And one column past the end of the line.
    columns.append(last - first + rng.randrange(1, 6))
    return line, rng.choice(columns)


def column_is_not_an_index(values: list[int], position: tuple[int, int], encoding: str) -> bool:
    """Whether a position's column and its code point index on the line are different numbers."""
    lines = unit_lines(values)
    if position[0] >= len(lines):
        return False
    first, last = lines[position[0]]
    before = values[first : min(first + position[1], last)]
    return len(from_units(before, encoding)) != len(before)


class TestAgainstAnEditorCountingInItsOwnUnits:
    """The same edits made in a document held as UTF-8 bytes, UTF-16 units or code points.

    The reference never converts a position: it splices the unit array the
    position already indexes. The server converts every position to an index
    into a Python string. Two different routes to the same document.
    """

    @pytest.mark.parametrize("encoding", sorted(CODECS))
    def test_random_edits_leave_the_document_the_editor_holds(self, encoding: str):
        """One to three edits a notification, each written against what the one before left."""
        apart = 0
        for seed in range(400):
            rng = random.Random(f"{encoding}-{seed}")
            text = random_text(rng, 40)
            values = to_units(text, encoding)
            edits = []
            for _ in range(rng.randrange(1, 4)):
                held = values
                first, second = sorted(
                    (random_position(rng, held, encoding) for _ in range(2)),
                    key=lambda position: unit_offset(held, position),
                )
                new_text = random_text(rng, 4)
                apart += any(column_is_not_an_index(held, at, encoding) for at in (first, second))
                start, end = unit_offset(held, first), unit_offset(held, second)
                values = held[:start] + to_units(new_text, encoding) + held[end:]
                edits.append((first, second, new_text))
            expected = from_units(values, encoding)

            result = apply_content_changes(text, [ranged(*edit) for edit in edits], encoding)

            assert result == expected, (
                f"seed {seed} ({encoding}): the edits {edits!r} to {text!r} left {result!r}, "
                f"and an editor counting in {encoding} holds {expected!r}"
            )
        if encoding != "utf-32":
            assert apart > 150, (
                f"only {apart} edits were at a {encoding} column that is not a code point "
                "index: the comparison says little about counting units"
            )


# -- the server's change handler -------------------------------------------

_LOADER = LanguagePackLoader()


def make_server(language: str = "es") -> LegesherLanguageServer:
    config = LanguageServerConfig(
        source_language="en",
        target_language=language,
        file_language=language,
        working_language=language,
        python_version="3.10",
        enhanced_intelligence_enabled=False,
    )
    return LegesherLanguageServer(config)


async def opened(server: LegesherLanguageServer, uri: str, text: str) -> None:
    await server.on_did_open(
        DidOpenTextDocumentParams(
            text_document=TextDocumentItem(uri=uri, language_id="python", version=1, text=text)
        )
    )


async def changed(
    server: LegesherLanguageServer, uri: str, version: int, *changes: TextDocumentContentChangeEvent
) -> None:
    await server.on_did_change(
        DidChangeTextDocumentParams(
            text_document=VersionedTextDocumentIdentifier(uri=uri, version=version),
            content_changes=list(changes),
        )
    )


async def typed(server: LegesherLanguageServer, uri: str, text: str) -> None:
    """Open an empty document and type ``text`` into it, one character an edit."""
    await opened(server, uri, "")
    for index, character in enumerate(text):
        at = position_at(text, index, server.position_encoding())
        await changed(server, uri, index + 2, ranged(at, at, character))


@functools.cache
def lesson(language: str) -> str:
    """A short program in ``language``, spelled from its own pack, around Devanagari names.

    The emoji sits before the last name on its line, so an edit to that name
    is at a different UTF-16 column than its index in the line.
    """
    pack = _LOADER.load(language=language, target="python", version="3.10")
    return (
        f"{pack.keywords['def']} नमस्ते(नाम):\n"
        f'    {pack.builtins["print"]}("🌍", नाम)\n'
        f"    {pack.keywords['return']} नाम\n"
    )


class RecordingProxy:
    """Stands in for the type-checker proxy, and keeps what the server sends it."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def is_running(self) -> bool:
        return True

    async def translate_document_for_server(self, uri: str, text: str, language: str) -> None:
        self.sent.append((uri, text, language))


class TestTheChangeHandler:
    """`on_did_change`, with the edits a client sends."""

    URI = "file:///class/saludo.py"

    async def test_a_keystroke_adds_to_the_document(self):
        """The defect itself: after this edit the server held only the letter typed."""
        server = make_server()
        await opened(server, self.URI, "definir ")

        await changed(server, self.URI, 2, ranged((0, 8), (0, 8), "न"))

        document = server.document_manager.get_document(self.URI)
        assert document.text == "definir न", (
            f"after one keystroke the server holds {document.text!r}, not the line typed so far"
        )
        assert document.version == 2

    @pytest.mark.parametrize("name", sorted(SAMPLES))
    async def test_a_typed_document_is_the_document(self, name: str):
        server = make_server()

        await typed(server, self.URI, SAMPLES[name])

        document = server.document_manager.get_document(self.URI)
        assert document.text == SAMPLES[name]
        assert document.version == len(SAMPLES[name]) + 1

    async def test_every_edit_of_one_notification_is_applied(self):
        """A multi-cursor rename arrives as one notification with three edits."""
        server = make_server()
        await opened(server, self.URI, DEVANAGARI)
        renamed = DEVANAGARI.replace("संदेश", "नया")
        starts = [match.start() for match in re.finditer("संदेश", DEVANAGARI)]
        assert len(starts) == 3

        await changed(
            server,
            self.URI,
            2,
            *(
                ranged(
                    position_at(DEVANAGARI, start, "utf-16"),
                    position_at(DEVANAGARI, start + len("संदेश"), "utf-16"),
                    "नया",
                )
                for start in reversed(starts)
            ),
        )

        assert server.document_manager.get_document(self.URI).text == renamed

    async def test_an_edit_carrying_the_whole_document_replaces_it(self):
        server = make_server()
        await opened(server, self.URI, DEVANAGARI)

        await changed(server, self.URI, 2, whole(ARABIC))

        assert server.document_manager.get_document(self.URI).text == ARABIC

    async def test_a_notification_with_no_edits_leaves_the_document_as_it_was(self):
        server = make_server()
        await opened(server, self.URI, DEVANAGARI)

        await changed(server, self.URI, 2)

        assert server.document_manager.get_document(self.URI).text == DEVANAGARI

    async def test_an_edit_to_a_document_that_is_not_open_opens_nothing(self):
        server = make_server()

        await changed(server, self.URI, 2, ranged((0, 0), (0, 0), "न"))

        assert not server.document_manager.has_document(self.URI)

    async def test_the_type_checker_is_sent_the_whole_document_after_an_edit(self):
        """It was sent the first edit's text, so it checked the letter typed."""
        server = make_server()
        proxy = RecordingProxy()
        server.intelligence_proxy = proxy
        await opened(server, self.URI, DEVANAGARI)
        at = position_at(DEVANAGARI, DEVANAGARI.index("नाम +"), "utf-16")

        await changed(server, self.URI, 2, ranged(at, at, "longitud("))

        assert proxy.sent[-1] == (self.URI, DEVANAGARI.replace("नाम +", "longitud(नाम +"), "es")

    async def test_the_translations_kept_for_the_type_checker_stop_adding_up(self, monkeypatch):
        """Each is a copy of the whole document and its source map, one for every keystroke.

        The text as it now stands is the one asked about next, so its
        translation is one of those kept.
        """
        server = make_server()
        proxy = EnhancedIntelligenceProxy(server.config)
        monkeypatch.setattr(proxy, "is_running", lambda: True)
        server.intelligence_proxy = proxy

        await typed(server, self.URI, DEVANAGARI)

        kept = proxy.get_performance_stats()["translation_cache_size"]
        assert kept == MAX_CACHED_TRANSLATIONS, (
            f"{len(DEVANAGARI)} keystrokes left {kept} translations of the document in memory, "
            f"and the limit is {MAX_CACHED_TRANSLATIONS}"
        )
        translator = proxy.translator_for("es")
        newest = await translator.translate_to_english(DEVANAGARI)
        assert await translator.translate_to_english(DEVANAGARI) is newest, (
            "the text as it now stands is translated again each time it is asked about"
        )

    async def test_a_file_shown_beside_the_edited_one_keeps_its_translation(self):
        """The one dropped is the one unused for longest, not the one translated first."""
        translator = EnhancedIntelligenceProxy(make_server().config).translator
        beside = await translator.translate_to_english(ARABIC)

        for count in range(2 * MAX_CACHED_TRANSLATIONS):
            await translator.translate_to_english(f"नाम = {count}\n")
            assert await translator.translate_to_english(ARABIC) is beside, (
                f"translated again after {count + 1} edits to another document"
            )

    def test_positions_are_utf16_units_until_a_client_negotiates_otherwise(self):
        assert make_server().position_encoding() == "utf-16"

    @pytest.mark.parametrize("language", sorted(get_active_language_codes()))
    async def test_a_file_typed_in_any_pack_language_is_the_file(self, language: str):
        """Every pack's own words, typed a character at a time, then one edit after the emoji."""
        text = lesson(language)
        server = make_server(language)

        await typed(server, self.URI, text)

        document = server.document_manager.get_document(self.URI)
        assert document.text == text, f"typing the {language} lesson left {document.text!r}"

        name = text.index("नाम", text.index("🌍"))
        await changed(
            server,
            self.URI,
            len(text) + 2,
            ranged(position_at(text, name, "utf-16"), position_at(text, name + 3, "utf-16"), "संदेश"),
        )

        assert document.text == text[:name] + "संदेश" + text[name + 3 :]


# -- a real server over stdio ----------------------------------------------

#: Typed over the wire, with the server asked about it after every keystroke.
#: A vocalised Arabic name and a Devanagari one between Spanish keywords, and
#: short, because each answer costs the server tens of milliseconds.
TYPED = "definir نَصّ(नाम):\n    pasar\n"

KINDS = ("diagnostics", "semantic tokens", "hover", "completion")

#: Seconds a request waits for its answer before the test fails.
ANSWER_TIMEOUT = 60.0

#: What pygls logs for each ranged edit sent to a server that asks for whole
#: documents. It reports no failure here: the server applies the edit itself.
RANGED_EDIT_LOGGED = "Unsupported client-provided TextDocumentContentChangeEvent"

Place = tuple[int, int]


class Client:
    """A language client on the stdio of a server it starts.

    Written out, as the clean-environment check's client is, so that these
    tests share no code with the server they test. This one also keeps what
    the server says without being asked: a handler that fails on a
    notification answers nothing, and the error the server then shows or logs
    to its client is the only trace of the failure.
    """

    def __init__(self, command: list[str], cwd: Path, env: dict[str, str]) -> None:
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
        )
        self.notifications: list[dict[str, Any]] = []
        self._inbox: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self._stderr: list[bytes] = []
        self._ids = itertools.count(1)
        self._stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self._stderr_reader.start()
        threading.Thread(target=self._read_messages, daemon=True).start()

    @property
    def stderr(self) -> str:
        return b"".join(self._stderr).decode("utf-8", errors="replace")

    def _read_messages(self) -> None:
        stream = self.process.stdout
        assert stream is not None
        try:
            while True:
                length = None
                while (header := stream.readline()).strip():
                    name, _, value = header.decode("ascii").partition(":")
                    if name.strip().lower() == "content-length":
                        length = int(value)
                if length is None:
                    return
                self._inbox.put(json.loads(stream.read(length)))
        finally:
            # However the stream ends, a waiting request fails at once and
            # with the server's stderr, instead of sitting out its timeout.
            self._inbox.put(None)

    def _read_stderr(self) -> None:
        stream = self.process.stderr
        assert stream is not None
        for chunk in iter(lambda: os.read(stream.fileno(), 4096), b""):
            self._stderr.append(chunk)

    def _ended(self, at: str) -> AssertionError:
        """The failure for a server whose output has ended, with everything it said.

        Its end shows on one pipe and its reason on another, which is read to
        the end first: a crash is often only explained there. The server can
        be running all the same, after a line on stdout that is no message, so
        the failure says which it was.
        """
        self._stderr_reader.join(timeout=5)
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.process.wait(timeout=1)
        code = self.process.returncode
        state = "still running" if code is None else f"exit code {code}"
        return AssertionError(f"the server's output had ended at {at} ({state}):\n{self.stderr}")

    def _send(self, message: dict[str, Any]) -> None:
        # UTF-8 as it is, the way an editor sends a document: no escapes.
        body = json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False).encode("utf-8")
        stdin = self.process.stdin
        assert stdin is not None
        try:
            stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
            stdin.flush()
        except OSError as error:
            raise self._ended(message.get("method", "an answer to its own request")) from error

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        self._send({"method": method, "params": params})

    def request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        request_id = next(self._ids)
        self._send({"id": request_id, "method": method, "params": params})
        deadline = time.monotonic() + ANSWER_TIMEOUT
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                message = self._inbox.get(timeout=remaining)
            except queue.Empty:
                break
            if message is None:
                raise self._ended(method)
            if "method" not in message:
                if message.get("id") == request_id:
                    assert "error" not in message, f"{method} failed: {message['error']}"
                    return message.get("result")
            elif "id" in message:
                # A request from the server. Answered, so that nothing on the
                # server's side waits on this client.
                self._send({"id": message["id"], "result": None})
            else:
                self.notifications.append(message)
        raise AssertionError(f"no answer to {method} in {ANSWER_TIMEOUT:.0f}s:\n{self.stderr}")

    def close(self) -> int:
        """Shut the server down the way an editor does, and return its exit code."""
        try:
            self.request("shutdown")
            self.notify("exit")
            return self.process.wait(timeout=ANSWER_TIMEOUT)
        except subprocess.TimeoutExpired as error:
            raise AssertionError(
                f"the server was still running {ANSWER_TIMEOUT:.0f}s after `exit`:\n{self.stderr}"
            ) from error
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
            # Its exit shows before the last of what it printed has been read.
            self._stderr_reader.join(timeout=5)
            assert self.process.stdin is not None
            with contextlib.suppress(OSError):
                # Whatever a dead server never read is dropped here, not
                # reported as an unraisable error when the pipe is collected.
                self.process.stdin.close()


class Wire:
    """One running ``legesher-lsp``, and what its client was told at ``initialize``."""

    def __init__(self, client: Client, encoding: str, initialize: dict[str, Any]) -> None:
        self.client = client
        self.encoding = encoding
        self.initialize = initialize
        self._references = itertools.count(1)
        self._opened: dict[tuple, dict[str, Any]] = {}
        self._read = 0

    def open(self, uri: str, text: str) -> None:
        self.client.notify(
            "textDocument/didOpen",
            {"textDocument": {"uri": uri, "languageId": "python", "version": 1, "text": text}},
        )

    def errors_reported(self) -> list[str]:
        """The errors the server has shown its user or logged since this was last asked.

        pygls shows one when a handler fails on a notification, which answers
        nothing by itself. One the server catches is only logged, and while a
        client is connected its log goes there and not to stderr. Read after an
        answer has come back, so that what the server said about the
        notifications before that request has arrived.
        """
        said, self._read = self.client.notifications[self._read :], len(self.client.notifications)
        return [
            note["params"]["message"]
            for note in said
            if note["method"] in ("window/showMessage", "window/logMessage")
            and note["params"]["type"] == 1
            and RANGED_EDIT_LOGGED not in note["params"]["message"]
        ]

    def answers(
        self, uri: str, kinds: tuple[str, ...], hover_at: tuple[Place, ...], cursor: Place
    ) -> dict[str, Any]:
        """What the server says about one document, for each kind of answer asked for."""

        def ask(method: str, place: Place | None = None) -> Any:
            params: dict[str, Any] = {"textDocument": {"uri": uri}}
            if place is not None:
                params["position"] = {"line": place[0], "character": place[1]}
            return self.client.request(f"textDocument/{method}", params)

        answer = {
            "diagnostics": lambda: ask("diagnostic")["items"],
            "semantic tokens": lambda: ask("semanticTokens/full")["data"],
            "hover": lambda: [ask("hover", place) for place in hover_at],
            "completion": lambda: sorted(
                item["label"] for item in ask("completion", cursor)["items"]
            ),
        }
        answers = {kind: answer[kind]() for kind in kinds}
        errors = self.errors_reported()
        assert not errors, f"the server reported {errors!r} before answering for {uri}"
        return answers

    def answers_when_opened(
        self, text: str, kinds: tuple[str, ...], hover_at: tuple[Place, ...], cursor: Place
    ) -> dict[str, Any]:
        """What the server says about ``text`` opened whole and never edited.

        Each reference is a document of its own, opened once, so that nothing
        the server kept about an earlier text can be part of the answer.
        """
        key = (text, kinds, hover_at, cursor)
        if key not in self._opened:
            uri = f"file:///opened/{next(self._references)}.py"
            self.open(uri, text)
            self._opened[key] = self.answers(uri, kinds, hover_at, cursor)
            self.client.notify("textDocument/didClose", {"textDocument": {"uri": uri}})
        return self._opened[key]


class Buffer:
    """An editor's side of one document: its text, and the edits it sends about it."""

    def __init__(self, wire: Wire, name: str, mode: str, past_the_end: int = 0) -> None:
        assert mode in ("ranged", "whole")
        self.wire = wire
        self.mode = mode
        self.past_the_end = past_the_end
        self.uri = f"file:///edited/{name}-{mode}-{wire.encoding}.py"
        self.text = ""
        self.version = 1
        self.cursor = 0
        wire.open(self.uri, "")

    def _place(self, index: int) -> Place:
        """Where ``text[index]`` is, as this editor names it.

        The protocol lets a client name the end of a line by any column past
        it, and ``past_the_end`` is how far past this one goes.
        """
        line, character = position_at(self.text, index, self.wire.encoding)
        at_the_end = index == len(self.text) or self.text[index] == "\n"
        return line, character + (self.past_the_end if at_the_end else 0)

    def edit(self, *replacements: tuple[int, int, str]) -> None:
        """Replace ``text[start:end]`` for each replacement, in one notification.

        Each replacement is written against the text the one before left, as
        the protocol has it. In whole mode the editor sends the document that
        results, once, with no position in it: what the server asks for.
        """
        changes = []
        for start, end, new_text in replacements:
            first, last = self._place(start), self._place(end)
            changes.append(
                {
                    "range": {
                        "start": {"line": first[0], "character": first[1]},
                        "end": {"line": last[0], "character": last[1]},
                    },
                    "text": new_text,
                }
            )
            self.text = self.text[:start] + new_text + self.text[end:]
            self.cursor = start + len(new_text)
        if self.mode == "whole":
            changes = [{"text": self.text}]
        self.version += 1
        self.wire.client.notify(
            "textDocument/didChange",
            {"textDocument": {"uri": self.uri, "version": self.version}, "contentChanges": changes},
        )

    def type(self, character: str) -> None:
        self.edit((len(self.text), len(self.text), character))

    def replace(self, old: str, new: str, after: str = "") -> None:
        """Replace the first ``old`` that follows ``after``."""
        start = self.text.index(old, self.text.index(after))
        self.edit((start, start + len(old), new))

    def _asked_at(self) -> tuple[tuple[Place, ...], Place]:
        """Inside each pack word the document holds, and at the cursor."""
        hover_at = tuple(
            self._place(match.start() + 1)
            for word in WORDS
            for match in re.finditer(word, self.text)
        )
        return hover_at, self._place(self.cursor)

    def answers(self, *kinds: str) -> dict[str, Any]:
        return self.wire.answers(self.uri, kinds or KINDS, *self._asked_at())

    def check(self, when: str, *kinds: str) -> dict[str, Any]:
        """Fail unless the server answers for this document as for the same text opened whole."""
        edited = self.answers(*kinds)
        opened_whole = self.wire.answers_when_opened(self.text, kinds or KINDS, *self._asked_at())
        differing = [
            f"  {kind}, edited: {edited[kind]!r}\n  {kind}, opened: {opened_whole[kind]!r}"
            for kind in edited
            if edited[kind] != opened_whole[kind]
        ]
        assert not differing, (
            f"{when} ({self.mode} edits, {self.wire.encoding} positions), the server answers "
            "differently for the edited document and for the same text opened whole.\n"
            f"  the editor holds {self.text!r}\n" + "\n".join(differing)
        )
        return edited


def server_environment() -> dict[str, str]:
    """The environment a server under test starts in.

    This process's own, as an editor's server inherits its editor's, without
    what would change the server: a ``LEGESHER_*`` setting of the machine
    running the tests, a ``PYTHON*`` variable, a coverage measurement started
    inside the server. The type-checker proxy is off, so that every answer is
    the server's own.
    """
    changes_the_server = ("LEGESHER_", "PYTHON", "COV_", "COVERAGE_")
    inherited = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith(changes_the_server)
    }
    return {**inherited, "LEGESHER_ENHANCED_INTELLIGENCE_ENABLED": "false"}


@pytest.fixture(scope="module")
def sessions(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Callable[[str], Wire]]:
    """One ``legesher-lsp`` per position encoding, started when a test first asks for it.

    Each is the server an editor would start: this interpreter's
    ``legesher_language_server``, from an unrelated directory. UTF-16 is what
    a client that offers nothing gets; the other two are offered alone.
    """
    workdir = tmp_path_factory.mktemp("elsewhere")
    started: dict[str, Wire] = {}

    def start(encoding: str) -> Wire:
        if encoding not in started:
            client = Client(
                [sys.executable, "-m", "legesher_language_server"], workdir, server_environment()
            )
            offered = {} if encoding == "utf-16" else {"general": {"positionEncodings": [encoding]}}
            initialize = client.request(
                "initialize",
                {
                    "processId": None,
                    "rootUri": None,
                    "capabilities": offered,
                    "initializationOptions": {
                        "sourceLanguage": "en",
                        "fileLanguage": "es",
                        "workingLanguage": "es",
                    },
                },
            )
            client.notify("initialized", {})
            started[encoding] = Wire(client, encoding, initialize)
        return started[encoding]

    try:
        yield start
    finally:
        failures = []
        for encoding, wire in started.items():
            try:
                exit_code = wire.client.close()
            except AssertionError as error:
                failures.append(f"the {encoding} server did not shut down: {error}")
                continue
            if exit_code != 0 or "Traceback" in wire.client.stderr:
                failures.append(f"the {encoding} server exited {exit_code}:\n{wire.client.stderr}")
            if errors := wire.errors_reported():
                failures.append(f"the {encoding} server reported {errors!r}")
            if not wire.client.notifications:
                failures.append(
                    f"the {encoding} server said nothing unasked in a whole session, its "
                    "start-up log included: the check for errors it reports saw nothing to check"
                )
        assert not failures, "\n".join(failures)


def test_a_server_that_exits_is_reported_with_what_it_said(tmp_path: Path):
    """What a crashed server printed is the only clue to the crash in a CI log.

    Once for a server that exits instead of answering, and once for one that
    is gone before it is asked, which is how the tests after a crash and the
    fixture's own shutdown find it.
    """
    dies = "import sys; sys.stdin.readline(); sys.exit('no such pack')"
    client = Client([sys.executable, "-c", dies], tmp_path, server_environment())

    with pytest.raises(AssertionError, match=r"at initialize \(exit code 1\):\nno such pack"):
        client.request("initialize")
    client.process.wait(timeout=ANSWER_TIMEOUT)
    with pytest.raises(AssertionError, match=r"at shutdown \(exit code 1\):\nno such pack"):
        client.close()


#: A server that shuts down when it is asked to, prints a traceback on the way
#: out and exits 0 all the same.
FAILS_ON_THE_WAY_OUT = """
import json, sys

def read():
    length = int(sys.stdin.buffer.readline().split(b":")[1])
    sys.stdin.buffer.readline()
    return json.loads(sys.stdin.buffer.read(length))

body = json.dumps({"id": read()["id"], "result": None}).encode()
sys.stdout.buffer.write(b"Content-Length: %d\\r\\n\\r\\n" % len(body) + body)
sys.stdout.buffer.flush()
read()
sys.stderr.write("Traceback (most recent call last):")
"""


def test_what_a_server_prints_as_it_exits_is_read_by_the_time_it_is_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """The fixture looks there for a traceback, the one sign of a failure that exits 0.

    The text can be read later than the exit is seen, on a busy machine. Here
    it always is: the reader starts once the server is gone.
    """
    read = Client._read_stderr

    def read_late(client: Client) -> None:
        client.process.wait(timeout=ANSWER_TIMEOUT)
        time.sleep(0.2)
        read(client)

    monkeypatch.setattr(Client, "_read_stderr", read_late)
    client = Client([sys.executable, "-c", FAILS_ON_THE_WAY_OUT], tmp_path, server_environment())

    assert client.close() == 0
    assert "Traceback" in client.stderr


def _wire_shape(value: object) -> object:
    """A capability as the response would spell it: camelCase keys, unset fields left out."""
    if attrs.has(type(value)):
        value = {
            field.name: getattr(value, field.name)
            for field in attrs.fields(type(value))
            if getattr(value, field.name) is not None
        }
    if isinstance(value, dict):
        return {
            re.sub(r"_([a-z])", lambda match: match.group(1).upper(), key): _wire_shape(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_wire_shape(item) for item in value]
    return value.value if isinstance(value, Enum) else value


def _carries(sent: object, declared: object) -> bool:
    """Whether the response says everything the handler declared. It may say more."""
    if isinstance(declared, dict):
        return isinstance(sent, dict) and all(
            key in sent and _carries(sent[key], item) for key, item in declared.items()
        )
    return sent == declared


@functools.cache
def declared() -> dict[str, object]:
    """What `on_initialize` builds, which pygls does not send, in the response's shape."""
    result = asyncio.run(
        make_server().on_initialize(
            InitializeParams(process_id=None, root_uri=None, capabilities=ClientCapabilities())
        )
    )
    shaped = _wire_shape(result.capabilities)
    assert isinstance(shaped, dict)
    return {"serverInfo": _wire_shape(result.server_info), **shaped}


#: Declared by the handler and absent from the response a client receives,
#: each a strict xfail naming the ticket that settles it. Document sync was the
#: first of these, and is why the comparison exists.
DECLARED_BUT_NOT_SENT = {
    "completionProvider": (
        'CORE-3296: the handler declares "." as a completion trigger character; the '
        "completion feature is registered without it, so the response carries none"
    ),
}


class TestWhatAClientIsTold:
    """The ``initialize`` response as a client receives it, not the object the handler builds."""

    def test_the_client_is_told_to_send_the_edits_the_server_applies(self, sessions):
        sync = sessions("utf-16").initialize["capabilities"]["textDocumentSync"]

        assert sync["openClose"] is True
        assert sync["change"] == TEXT_DOCUMENT_SYNC_KIND.value, (
            f"the client is told to send edits of kind {sync['change']}, and the server "
            f"declares kind {TEXT_DOCUMENT_SYNC_KIND.value}"
        )

    @pytest.mark.parametrize("encoding", sorted(CODECS))
    def test_the_server_agrees_to_the_unit_the_client_offers(self, sessions, encoding: str):
        """The guard under the edits below: their positions are counted in this unit."""
        assert sessions(encoding).initialize["capabilities"]["positionEncoding"] == encoding

    def test_the_ledger_names_only_what_the_handler_declares(self):
        """A ledger row for a capability nobody declares is an xfail that never fires."""
        assert set(DECLARED_BUT_NOT_SENT) <= set(declared())
        assert {"textDocumentSync", "hoverProvider", "semanticTokensProvider"} <= set(declared())

    @pytest.mark.parametrize("capability", sorted(declared()))
    def test_a_declared_capability_reaches_the_client(self, sessions, request, capability: str):
        known = DECLARED_BUT_NOT_SENT.get(capability)
        if known:
            request.applymarker(pytest.mark.xfail(strict=True, reason=known))
        response = sessions("utf-16").initialize
        sent = {"serverInfo": response.get("serverInfo"), **response["capabilities"]}

        assert _carries(sent.get(capability), declared()[capability]), (
            f"`on_initialize` declares {capability} = {declared()[capability]!r}, and the "
            f"client receives {sent.get(capability)!r}. pygls builds the response from the "
            "server's constructor arguments and registered features, not from that object."
        )


class TestEditingOverTheWire:
    """A client's edits, answered by a real server.

    A ``whole`` editor sends what the server asks for: the document after each
    change. A ``ranged`` editor sends each edit as a range all the same, as
    every editor did to 0.4.0 and the releases before it.
    """

    def test_a_file_typed_both_ways_is_answered_the_same_after_every_keystroke(self, sessions):
        """The report: type a valid file into an empty editor, a character at a time.

        Once as whole documents and once as single-character ranged edits.
        Hover and diagnostics must match after every keystroke, and at the end
        both must match the same file opened whole.
        """
        wire = sessions("utf-16")
        whole_edits = Buffer(wire, "typed", "whole")
        ranged_edits = Buffer(wire, "typed", "ranged")
        seen = set()

        for count, character in enumerate(TYPED, start=1):
            whole_edits.type(character)
            ranged_edits.type(character)
            whole = whole_edits.answers("diagnostics", "hover")
            ranged = ranged_edits.answers("diagnostics", "hover")

            assert ranged == whole, (
                f"after keystroke {count} of {len(TYPED)} the server answers differently for "
                "the file typed as whole documents and as single-character ranged edits.\n"
                f"  the editor holds {TYPED[:count]!r}\n"
                f"  whole documents: {whole!r}\n  ranged edits: {ranged!r}"
            )
            seen.update(kind for kind, answer in whole.items() if any(answer))
            if count >= len("definir"):
                hover = whole["hover"][0]
                assert hover and "`def`" in hover["contents"]["value"], (
                    f"after keystroke {count} the hover on `definir` is {hover!r}"
                )

        assert seen == {"diagnostics", "hover"}, (
            f"only {sorted(seen)} ever had an answer while typing: the comparison after "
            "each keystroke was between empty answers"
        )
        finished = whole_edits.check("with the file finished")
        assert ranged_edits.check("with the file finished") == finished
        assert finished["diagnostics"] == [], (
            f"the finished file is valid and carries {finished['diagnostics']!r}"
        )
        assert finished["semantic tokens"][:3] == [0, 0, len("definir")]
        assert "`pass`" in finished["hover"][1]["contents"]["value"]
        assert "definir" in finished["completion"]

    def test_the_file_from_the_report_is_answered_the_same_three_ways(self, sessions):
        """Opened, typed as whole documents, and typed as single-character ranged edits."""
        wire = sessions("utf-16")
        whole_edits = Buffer(wire, "reported", "whole")
        ranged_edits = Buffer(wire, "reported", "ranged")
        for character in REPORTED:
            whole_edits.type(character)
            ranged_edits.type(character)

        answers = whole_edits.check("typed as whole documents")

        assert ranged_edits.check("typed as single-character ranged edits") == answers
        assert answers["diagnostics"] == [], (
            f"the false error of the report: a valid file carries {answers['diagnostics']!r}"
        )
        definir, imprimir = answers["hover"]
        assert "`def`" in definir["contents"]["value"]
        assert "`print`" in imprimir["contents"]["value"]
        assert answers["semantic tokens"][:3] == [0, 0, len("definir")]

    def test_a_ranged_edit_below_a_separator_that_is_not_a_line_break_lands_on_its_line(
        self, sessions
    ):
        """U+2028 in a string and a form feed: one line to an editor, three to ``splitlines``.

        pygls keeps a copy of each document, split the second way. Asked for
        ranged edits, it measures this edit's columns against the line its own
        copy has at that number, and rewrites them before the server sees them.
        Hover is left to the test after this one, which records that it fails.
        """
        buffer = Buffer(sessions("utf-16"), "separators", "ranged")
        buffer.edit((0, 0, 'नाम = "\u2028"\x0c\nimprimir(नाम)\n'))
        assert buffer._place(buffer.text.index("imprimir")) == (1, 0)

        buffer.replace("नाम)", "longitud(नाम))")

        assert buffer.text == 'नाम = "\u2028"\x0c\nimprimir(longitud(नाम))\n'
        answers = buffer.check("after an edit on the second line", "semantic tokens", "diagnostics")
        tokens = answers["semantic tokens"]
        assert (tokens[0:3], tokens[5:8]) == ([1, 0, len("imprimir")], [0, 9, len("longitud")]), (
            f"`imprimir` opens the editor's second line, `longitud` nine columns on: {tokens!r}"
        )
        assert answers["diagnostics"] == []

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "CORE-2168: hover splits a document with `str.splitlines`, so below a separator "
            "that is not a line break it reads the wrong line"
        ),
    )
    def test_a_word_below_such_a_separator_has_its_hover(self, sessions):
        """The server holds the right text here, edited or opened, and looks at the wrong line."""
        buffer = Buffer(sessions("utf-16"), "separators-hover", "ranged")
        buffer.edit((0, 0, 'नाम = "\u2028"\x0c\nimprimir(नाम)\n'))

        hover = buffer.answers("hover")["hover"][0]

        assert hover and "`print`" in hover["contents"]["value"], (
            f"the hover on `imprimir`, on the editor's second line, is {hover!r}"
        )

    def test_a_file_typed_at_columns_past_the_end_of_its_line_is_the_file(self, sessions):
        """A client may name the end of a line by any column past it.

        Asked for ranged edits, pygls moves such a column one character back
        on a last line with no line break after it, so each keystroke lands
        before the character typed last.
        """
        buffer = Buffer(sessions("utf-16"), "past-the-end", "ranged", past_the_end=7)

        for character in "imprimir(longitud(नाम))":
            buffer.type(character)

        assert buffer._place(buffer.cursor) == (0, len(buffer.text) + 7)
        answers = buffer.check("typed at columns past the end of the line")
        imprimir, longitud = answers["hover"]
        assert "`print`" in imprimir["contents"]["value"]
        assert "`len`" in longitud["contents"]["value"]
        assert answers["diagnostics"] == []

    @pytest.mark.parametrize(
        ("encoding", "mode"),
        [*((encoding, "ranged") for encoding in sorted(CODECS)), ("utf-16", "whole")],
    )
    def test_a_revised_file_is_answered_like_the_same_file_opened(self, sessions, encoding, mode):
        """Edits in the middle of lines, where the column depends on the unit it is counted in.

        A keystroke at the end of a line lands in the same place whatever the
        unit, since a column past the end is the end. These do not: each begins
        or ends after an emoji or a Devanagari name on its line, where a UTF-8
        column, a UTF-16 column and a code point index are three different
        numbers. The semantic tokens are compared after each, because they
        place every pack word in the server's copy. A whole-document edit
        carries no position, so one encoding is enough for it.
        """
        buffer = Buffer(sessions(encoding), "revised", mode)

        buffer.edit((0, 0, DEVANAGARI))
        buffer.check("after pasting the file", "semantic tokens")
        buffer.replace("नाम", "longitud(नाम)", after="🌍")
        buffer.check("after wrapping the name that follows the emoji in a call", "semantic tokens")
        buffer.replace(" + 𠀋", " + longitud(𠀋) + 𠀋", after="🌍")
        buffer.check("after adding a call between the emoji and the ideograph", "semantic tokens")
        rename = [match.start() for match in re.finditer("संदेश", buffer.text)]
        buffer.edit(*((start, start + len("संदेश"), "नया") for start in reversed(rename)))
        buffer.check("after renaming a name at three cursors", "semantic tokens")
        buffer.replace("    imprimir(नया)\n", "")
        buffer.check("after deleting a line", "semantic tokens")
        buffer.replace("    devolver", '    imprimir(नया, "🌍", longitud(𠀋))\n    devolver')
        answers = buffer.check("after pasting a line", "semantic tokens", "diagnostics")

        assert buffer.text == (
            "definir नमस्ते(नाम, 𠀋):\n"
            '    नया = "🌍 " + longitud(नाम) + longitud(𠀋) + 𠀋\n'
            '    imprimir(नया, "🌍", longitud(𠀋))\n'
            "    devolver नया\n"
        )
        assert answers["diagnostics"] == []
        pack_words = sum(len(re.findall(word, buffer.text)) for word in WORDS)
        assert pack_words == 6
        assert len(answers["semantic tokens"]) >= 5 * pack_words, (
            f"fewer tokens than the file has pack words: {answers['semantic tokens']!r}"
        )
