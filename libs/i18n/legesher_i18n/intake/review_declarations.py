"""The reviewer's declarations, written once, and read from a pull request description.

A format 2 review (CORE-3137) carries only the answers. The declarations about
the person who wrote them (CORE-3167) are in the pull request description,
where GitHub shows the boxes as boxes: the relationship to the language and
the credit choice (tick one each) and five Required statements. Nothing else:
a format 2 review asks no research question. A format 1 review keeps its
declarations in the file, its Optional research box included, read against
the template it was copied from (:mod:`review_parser`).

The statements are written here once. The Required statements are the words
the format 1 templates printed, byte for byte, and the test suite holds them to
a shipped format 1 template. :func:`pull_request_block` renders the block the
in-your-language pull request template carries; the reference generator
writes it to :data:`TEMPLATE_FILE`, and the generated-files check keeps that
file current.

:func:`read_declarations` refuses a description before reading it when it
holds a less-than sign (``<``) or a footnote marker (``[^``), anywhere, code
included. Without ``<`` a description holds no HTML, and without ``[^`` no
footnote, so GitHub's Markdown engine, its HTML filter and a browser have
nothing there to read differently from one another. The refusal names the
character, the lines it is on and what to remove, and prints nothing from the
description. The block :func:`pull_request_block` renders holds neither
character, so a description kept as the template gives it is never refused.

Any other description is read by :func:`_read`, as GitHub renders it. It
builds the blocks as cmark-gfm, GitHub's Markdown engine, does, and it keeps
its own rules for HTML and footnotes: a second layer behind the refusal,
which no description reaches through :func:`read_declarations`:

* line endings ``\\r\\n``, ``\\r`` or ``\\n``; a tab reaches the next stop of
  four columns;
* a box is GitHub's task list item: a ``-``, ``*`` or ``+`` item, its marker
  at most three spaces in, with one to four spaces before the box (five or
  more make the rest code) and a space or tab after it, on a line that opens
  with that marker (cmark-gfm reads the whole line: a box after a second
  marker, in a quote or at the end of its line is text); GitHub ticks it when
  ``[x]`` or ``[X]`` stands anywhere on that line, and a box ticked only that
  way is doubtful;
* a box's words are its item's paragraph, as CommonMark joins one: a line
  indented to the words continues them unless it opens a block that may
  interrupt a paragraph (a numbered item from 2 or an empty item may not); a
  line not indented to them continues them, lazily, unless it opens any
  block; a box with nothing after it on its line takes words only from a
  line indented into its item; an underline makes the words a heading, and
  GitHub keeps the box;
* a list item without a box holds its blocks the same way, and a block
  opened inside an item ends with the item, at the first line not indented
  to its words; so does a footnote definition (``[^1]:``), its blocks after
  it on its line and four columns in on the lines that follow: GitHub shows
  it, boxes and all, at the end of the description once something refers to
  it, and the reader takes every one as shown;
* nothing GitHub shows as code or hides is read: a fenced code block
  (CommonMark's fences: three or more backticks or tildes indented at most
  three spaces, closed only by a fence of the same character, at least as
  long, with nothing after it; a line that opens with an inline code span is
  not a fence), indented code, and CommonMark's seven HTML blocks (``<pre>``
  and its kin to their closing tag, a comment to ``-->``, a block tag such as
  ``<div>``, ``<table>`` or ``<details>`` (cmark-gfm's list, ``<source>``
  among them, ``<search>`` not), or any other tag alone on a line
  where it does not interrupt a paragraph, to the next blank line); an HTML
  comment GitHub passes on unclosed hides what follows up to the next
  ``-->`` a browser reads, boxes included, and one left open in a quote
  leaves what follows inside the quote; inside a box's words ``<!-->`` and
  ``<!--->`` are complete comments;
* a box GitHub can hide, or show with other words, struck through or folded
  away, is never read as ticked: one whose words hold HTML other than a tag
  that only styles them; one whose words an HTML block breaks into, inside
  its item (in a tight list GitHub shows the block and what follows it in
  the item right after the words); one whose item holds a comment GitHub
  passes on unclosed, and every box after such a comment (a browser ends it
  at a ``-->`` that may sit inside other HTML, a declaration or an attribute,
  and what follows can land in a box's words); a numbered or quoted box
  whose list or quote lost its opening tag to a ``<?…`` or ``<!…`` left open;
  every box after a quoted line four spaces or more in, once a list item has
  opened in that quote (the reader keeps no items in a quote); and every box
  after any element opens that is not safe (one that shows what follows as
  it is; not an ordered list, which, left open in a list item, takes in the
  items after it), after a third element GitHub shows smaller opens, closed or not,
  or after a tag GitHub's tag filter passes on (``<title/x>``), or after a
  strikethrough that shares a paragraph with the opening tag of a block
  element other than a rule or a line break (a browser may carry it on past
  where GitHub closes it), or after a bulleted list's end tag (``</ul>``:
  the items after it leave the list); it is named with the advice to remove
  the HTML, and counts as a copy of its words and of the words GitHub may
  show; after any of these, a line that looks like a box inside a fence or
  an HTML block counts as a copy too;
* a backslash escape or a character reference reads as the character it
  renders (``\\"`` and ``&quot;`` are ``"``), and an inline tag that only
  styles words shows nothing, all except inside a code span;
* other text before and after the block is not read, and boxes may be in any
  order: a box is known by its words, spacing aside (any Unicode space is a
  space; a control or format character, a line separator, a line tabulation
  or a form feed is not); a box whose words GitHub may show as a statement or
  a choice though they are not its words (a mark GitHub hides, a character
  that shows nothing, a letter from another script that looks Latin, a
  direction control that reorders them) counts as a copy of it, never a
  tick; so does a box GitHub shows numbered, in a list inside a numbered
  item (HTML in the item can end that list early, and the items after it
  join the numbered list), indented four spaces or more or in a footnote,
  ticked or not, read for HTML in or after its words as any box is, and one
  of those ticked may show its choice ticked;
* a Required statement is named when it is missing, unticked, reworded (a
  change of case included) or listed more than once (such a box counts), and
  when its only box is quoted, numbered, in a list inside a numbered item,
  indented four spaces or more, in a footnote or shown as code, where the
  template never puts it; when none of the block is there, that is one
  problem, and the check prints the block to paste;
* the relationship and the credit choice keep the format 1 rule: none or
  several ticked is a note, never a failure, and the safe default is
  recorded; any other box or text (an old research box pasted in) is not
  read;
* a typed credit name is kept in NFC, as names are stored, joiners and
  combining marks included; each run of spaces in it, of any kind, reads as
  one space;
* the work is bounded: the reader reads at most the 65,536 characters GitHub
  keeps of a description, in time that grows with its length and no faster,
  and compares at most 64 boxes it does not know with the Required
  statements.

:func:`editor_problems` refuses a description whose last editor is not the
pull request's author, or is unknown: a maintainer may edit a description,
and the declarations count only as the author saved them.
"""

from __future__ import annotations

import bisect
import difflib
import functools
import html
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from legesher_i18n.intake.review_template import code_span

__all__ = [
    "CREDITS",
    "CREDIT_HEADING",
    "CREDIT_KEYS",
    "Declarations",
    "NAME_PLACEHOLDER",
    "RELATIONSHIPS",
    "RELATIONSHIP_HEADING",
    "REQUIRED",
    "TEMPLATE_FILE",
    "editor_problems",
    "pull_request_block",
    "read_declarations",
]

#: The Required statements, in template order, by the bundle field each sets.
#: The words are the format 1 template's, byte for byte; never reword them here.
REQUIRED: dict[str, str] = {
    "original_work": (
        "These suggestions and comments are my own work. AI help with formatting "
        "is fine; the linguistic judgment is mine."
    ),
    "dco": "I sign off under the Developer Certificate of Origin.",
    "license_grant": "I license my suggestions and comments under Apache-2.0.",
    "coc_agreed": "I agree to the Code of Conduct.",
    "privacy": (
        'I have read "Your contributions and your data" (CONTRIBUTOR_PRIVACY.md, '
        "version 1.0) and agree."
    ),
}
#: The relationship choices, in template order (``review_parser`` maps each to
#: a rung by position).
RELATIONSHIPS: tuple[str, ...] = (
    "native speaker",
    "fluent",
    "professional",
    "learning",
)
#: What the name choice's code span holds until the reviewer types a name. It
#: has no angle brackets (format 1 wrote ``<name>``): the block may hold no
#: ``<``, which :func:`read_declarations` refuses.
NAME_PLACEHOLDER = "your name"
#: The credit choices, in template order; the third carries a name in a code span.
CREDITS: tuple[str, ...] = (
    "anonymous",
    "my GitHub handle",
    f"this name: `{NAME_PLACEHOLDER}`",
)
#: The credit preference each choice records.
CREDIT_KEYS: tuple[str, ...] = ("anonymous", "handle", "name")

#: The two lines with new wording: one pull request template serves every
#: language, and a box is ticked, not kept.
RELATIONSHIP_HEADING = "Your relationship to the language (tick one):"
CREDIT_HEADING = "Credit me as (tick one):"
_REQUIRED_HEADING = "Required:"

#: Where the reference generator writes :func:`pull_request_block`, from the
#: repository root. The in-your-language pull request template carries it.
TEMPLATE_FILE = "libs/i18n/templates/pull-request-declarations.md"

#: GitHub keeps at most this many characters of a pull request description,
#: and the reader reads no more.
_MAX_DESCRIPTION = 65_536
#: At most this many boxes the reader does not know are compared with the
#: Required statements to find a rewording.
_MAX_COMPARED = 64

#: What a description may not hold: the characters, their name, why a
#: description with them is not read, and what to remove.
_REFUSED: tuple[tuple[str, str, str, str], ...] = (
    (
        "<",
        "a less-than sign (`<`)",
        "HTML can make GitHub show a box differently from how it is written",
        "Remove each one (an HTML tag, an HTML comment, a link in angle brackets)",
    ),
    (
        "[^",
        "a footnote marker (`[^`)",
        "GitHub moves a footnote, boxes and all, to the end of the page",
        "Remove each footnote and its marker",
    ),
)
#: A refusal names at most this many lines, then counts the rest.
_MOST_REFUSED_LINES = 3
_LINE_END_RE = re.compile(r"\r\n|\r|\n", re.ASCII)

#: A box GitHub shows that the template never writes: in a quote, in a
#: numbered list, in another list item, or in code. Each quote marker takes
#: the space before it, never the space after it, so a line of nested markers
#: is read in one pass: where a space could belong to either side of a marker,
#: a line that fails to match is retried in every split, twice as long for
#: each marker.
_ELSEWHERE_RE = re.compile(
    r"^(?:[ \t]*>)*[ \t]*(?:[-*+]|[0-9]{1,9}[.)])[ \t]+\[(?P<mark>[ xX])\]"
    r"(?:[ \t]+(?P<label>.*))?$",
    re.ASCII,
)
# The blocks a line opens, each matched where its first character stands,
# after at most three spaces (CommonMark, as cmark-gfm builds GitHub's pages).
_FENCE_RE = re.compile(r"(?P<fence>`{3,}|~{3,})(?P<info>.*)$", re.ASCII)
_HEADING_RE = re.compile(r"#{1,6}(?:[ \t]|$)", re.ASCII)
_UNDERLINE_RE = re.compile(r"(?:=+|-+)[ \t]*$", re.ASCII)
_MARKER_RE = re.compile(r"(?:[-*+]|(?P<number>[0-9]{1,9})[.)])(?=[ \t]|$)", re.ASCII)
#: A footnote definition, which GitHub turns on: ``[^``, a label without a
#: space or ``]``, and ``]:``. It holds the blocks after it on its line and
#: those four columns past its container on the lines that follow, and GitHub
#: shows it, boxes and all, at the end of the description once something
#: refers to it. The reader takes every one as shown.
_FOOTNOTE_RE = re.compile(r"\[\^[^\] ]+\]:")
#: GitHub's task list: a list item whose words open with a box. The label
#: keeps the space after the box, and a line tabulation or form feed there.
_TASK_RE = re.compile(r"\[(?P<mark>[ xX])\](?P<label>[ \t\v\f].*)?$", re.ASCII)
#: cmark-gfm's task list reads a box only on a line that opens, from its first
#: column, with one list marker and the box, a space or tab after it: a box
#: after a second marker, in a quote or at the end of its line is text.
_TASKLIST_RE = re.compile(
    r"[ \t\v\f]*(?:[-+*]|[0-9]+[.)])[ \t\v\f]+\[[ xX]\][ \t\v\f]", re.ASCII
)
#: cmark-gfm's space inside a tag: a line tabulation and a form feed are
#: spaces there, as are a line ending, a space and a tab.
_TAG_SPACE_CLASS = r"[ \t\n\v\f\r]"
_TAG_NAME = r"[A-Za-z][A-Za-z0-9-]*"
_ATTRIBUTE = (
    rf"{_TAG_SPACE_CLASS}+[A-Za-z_:][A-Za-z0-9_.:-]*"
    rf"(?:{_TAG_SPACE_CLASS}*={_TAG_SPACE_CLASS}*"
    r"(?:[^ \t\n\v\f\r\"'=<>`\x00]+|'[^'\x00]*'|\"[^\"\x00]*\"))?"
)
_OPEN_TAG = rf"<{_TAG_NAME}(?:{_ATTRIBUTE})*{_TAG_SPACE_CLASS}*/?>"
_CLOSING_TAG = rf"</{_TAG_NAME}{_TAG_SPACE_CLASS}*>"
#: cmark-gfm's block tags (CommonMark 0.29's: ``source``, not ``search``): a
#: line that opens or closes one starts an HTML block that runs to the next
#: blank line.
_HTML_BLOCK_TAGS = (
    "address article aside base basefont blockquote body caption center col "
    "colgroup dd details dialog dir div dl dt fieldset figcaption figure footer "
    "form frame frameset h1 h2 h3 h4 h5 h6 head header hr html iframe legend li "
    "link main menu menuitem nav noframes ol optgroup option p param section "
    "source summary table tbody td tfoot th thead title tr track ul"
).split()
#: The HTML blocks, in CommonMark's order, each with what ends it (``None``:
#: a blank line). GitHub shows their lines as they are, a box among them.
_HTML_BLOCKS: tuple[tuple[re.Pattern[str], re.Pattern[str] | None], ...] = (
    (
        re.compile(
            r"<(?:pre|script|style|textarea)(?:[ \t\v\f\r>]|$)",
            re.IGNORECASE | re.ASCII,
        ),
        re.compile(r"</(?:pre|script|style|textarea)>", re.IGNORECASE | re.ASCII),
    ),
    (re.compile(r"<!--", re.ASCII), re.compile(r"-->", re.ASCII)),
    (re.compile(r"<\?", re.ASCII), re.compile(r"\?>", re.ASCII)),
    # cmark-gfm keeps CommonMark 0.29's rule: an uppercase letter only.
    (re.compile(r"<![A-Z]", re.ASCII), re.compile(r">", re.ASCII)),
    (re.compile(r"<!\[CDATA\[", re.ASCII), re.compile(r"\]\]>", re.ASCII)),
    (
        re.compile(
            r"</?(?:" + "|".join(_HTML_BLOCK_TAGS) + r")(?:[ \t\v\f\r>]|/>|$)",
            re.IGNORECASE | re.ASCII,
        ),
        None,
    ),
)
#: The seventh kind: any other complete tag alone on its line, which cannot
#: interrupt a paragraph.
_TAG_LINE_RE = re.compile(rf"(?:{_OPEN_TAG}|{_CLOSING_TAG})[ \t\f]*$", re.ASCII)
#: The tags GitHub's tag filter shows as text, never as HTML, when a space,
#: ``>`` or ``/>`` follows the name. After ``/`` and anything else (``<title/x>``)
#: the filter passes the tag on, and a browser reads what follows as its text.
_FILTERED_TAGS = frozenset(
    "iframe noembed noframes plaintext script style textarea title xmp".split()
)
#: What a browser and GitHub show as a space. A control or format character
#: (U+001F, U+0085, U+200B, U+FEFF), a line or paragraph separator, a line
#: tabulation and a form feed are not spaces: they stay in a box's words.
_SPACE_RE = re.compile(r"[ \t\n\r\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]+")
#: The characters that reorder what follows them on GitHub's page.
_DIRECTION_CONTROLS = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)
#: The direction controls that can reorder any letters, not only whole runs
#: of them: embeddings, overrides and isolates.
_REORDERING_CONTROLS = frozenset("\u202a\u202b\u202d\u202e\u2066\u2067\u2068")
#: Characters that look alike in GitHub's fonts, once case is folded, read as one.
_LOOKALIKE = str.maketrans({"i": "l", "1": "l", "|": "l", "0": "o"})
#: What :func:`_key` drops from ASCII words, case folded: all but letters and digits.
_NOT_ASCII_KEY_RE = re.compile(r"[^a-z0-9]+", re.ASCII)
#: Letters and digits of other scripts that a reader can take for an ASCII
#: letter or digit, as they stand once compatibility forms are decomposed and
#: case is folded: the ones VS Code flags as ambiguous (microsoft/vscode
#: ``strings.ts``, copied in ``libs/vs-code/src/unicodeHighlight.ts``), in hex.
_CONFUSABLE_RANGES = (
    "131 185 18D 1A8 1BD 1C0 1C3 21D 223 242 251 25C 261 263 269-26A 26F 280 28B "
    "28F 292 294 29D 2B9 2BB-2BE 2C6 2C8 2CA-2CB 2D0 3B1-3B3 3B5-3B7 3B9-3BA "
    "3BC-3BD 3BF 3C1 3C3-3C5 3C7 3DD 3E9 3F3 3FB 430-433 435 437 43A 43C-43E "
    "440-443 445 44C 455-456 458 461 475 4AF 4BB 4BD 4CF 4E1 501 50D 51B 51D 561 "
    "563 566 570 578 57C-57D 57F 581 584-585 5D5 5D8-5D9 5DF 5E1 627 647 660-661 "
    "665 667 6BE 6C1 6D5 6F0-6F1 6F5 6F7 7C0 7CA 7F4-7F5 7FA 966 97D 9E6 9EA 9ED "
    "A66-A67 A6A AE6 B20 B66 B68 BE6 C66 CE6 D20 D66 D6D E50 ED0 101D 1040 10E7 "
    "10FF 1200 12D0 13A0-13A2 13A5 13A9-13AC 13AE 13B1 13B3 13B7 13BB 13BD 13C0 "
    "13C2-13C3 13CE-13CF 13D2 13D4-13D5 13D9-13DA 13DE-13DF 13E2 13E6-13E7 13EE "
    "13F3-13F4 142F 1433 1438 144A 144C 146D 146F 1472 148D 14AA 14BF 1541 "
    "157C-157D 1587 15AF 15B4 15C5 15DE 15EA 15F0 15F7 16B2 16B7 16C1 16CC "
    "16D5-16D6 1D04 1D0F 1D11 1D1C 1D20-1D22 1D26 1D83 1D8C 1E9D 1EFF 2C85 2C8F "
    "2C93 2C95 2C99 2C9B 2C9F 2CA3 2CA5 2CA7 2CA9 2CAD 2CBB 2CC7 2CCB 2CCD 2CD1 "
    "2CD3 2D38-2D39 2D4F 2D51 2D54-2D55 2D5D 3007 3033 30CE 4E36 4E3F A4D0-A4D4 "
    "A4D6-A4D7 A4D9-A4DA A4DC-A4DD A4DF-A4E3 A4E6-A4E7 A4EA-A4EC A4EE A4F0 "
    "A4F2-A4F4 A4F8-A4F9 A4FD A645 A647 A6DF A6EB A6EF A731 A75B A76B A76F A778 "
    "A78C A799 A79F A7B5 AB32 AB35 AB3D AB47-AB48 AB4E AB52-AB53 AB5A 10282 "
    "10286-10287 1028A 10290 10292 10295-10297 1029B 102A0-102A2 102A5 102AB "
    "102B0-102B2 102B4 102CF 102F5 10301-10302 10309 10311 10315 10317 1031A "
    "1031F-10320 10322 1042C 1043D 10443 10448 104DC 104EA 104F6 104FA 10513 "
    "10516 10518 1051C-1051D 10525-10527 114D0 11706 1170A 1170E-1170F "
    "118C0-118C4 118C6 118C8-118CA 118CC 118CE-118CF 118D2 118D5-118D8 "
    "118DB-118DC 118E0 118E5-118E6 118E9 118EC 118EF 118F2 16F08 16F0A 16F16 "
    "16F28 16F35 16F3A-16F3B 16F3F-16F40 16F42-16F43 1E8C7 1E8CB"
)


def _code_points(ranges: str) -> frozenset[str]:
    """The characters hex *ranges* (``"131 3B1-3B3"``) name."""
    found: set[str] = set()
    for each in ranges.split(" "):
        first, _, last = each.partition("-")
        found.update(map(chr, range(int(first, 16), int(last or first, 16) + 1)))
    return frozenset(found)


_CONFUSABLE = _code_points(_CONFUSABLE_RANGES)
#: Letters that show nothing on the page (the Hangul fillers).
_BLANK_LETTERS = frozenset("\u115f\u1160\u3164\uffa0")
#: A key's mark for a letter that may look like any ASCII letter.
_ANY = "\x00"
#: The mark of a doubtful box's words that may run on into any words: the
#: words GitHub shows for sure at its start follow it (:func:`_runs_on_from`).
_ANY_WORDS = "\x00 any words \x00"
#: Math between dollar signs, which the browser draws on GitHub's page, and
#: a command in it (``\text``), which shows no letters of its own. Tried only
#: where a run of dollar signs starts, so a long run is read once.
_MATH_RE = re.compile(r"(?<!\$)\$+[^$]+\$+", re.ASCII)
_COMMAND_RE = re.compile(r"\\[A-Za-z]+", re.ASCII)
#: A backslash escape (ASCII punctuation), a character reference, or an
#: inline HTML tag, which shows nothing unless GitHub filters it.
_RENDERED_RE = re.compile(
    r"\\(?P<escaped>[!-/:-@\[-`{-~])"
    r"|(?P<reference>&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});)"
    rf"|(?P<tag>{_OPEN_TAG}|{_CLOSING_TAG})",
    re.ASCII,
)
_CODE_SPAN_RE = re.compile(r"`([^`]*)`", re.ASCII)
_VERSION_RE = re.compile(r"version (?P<version>[0-9]+(?:\.[0-9]+)*)", re.ASCII)
_NAME_PREFIX = CREDITS[2].split("`", 1)[0].strip().casefold()
#: How close a box's words must be to a Required statement to be read as that
#: statement reworded rather than as some other box.
_REWORDED = 0.6


def pull_request_block() -> str:
    """The declarations block for the pull request template, every box unticked."""

    def boxes(labels) -> str:
        return "\n".join(f"- [ ] {label}" for label in labels)

    return (
        f"{RELATIONSHIP_HEADING}\n\n{boxes(RELATIONSHIPS)}\n\n"
        f"{CREDIT_HEADING}\n\n{boxes(CREDITS)}\n\n"
        f"{_REQUIRED_HEADING}\n\n{boxes(REQUIRED.values())}\n"
    )


def consent_version() -> str:
    """The privacy notice version the Required statement names."""
    match = _VERSION_RE.search(REQUIRED["privacy"])
    if match is None:  # pragma: no cover - a statement edit the tests catch
        raise ValueError("the privacy statement names no notice version")
    return match.group("version")


@dataclass(frozen=True)
class Declarations:
    """What a pull request description declares, and what it still needs.

    ``ticked`` holds every Required field. ``relationship`` is an
    index into :data:`RELATIONSHIPS` and ``credit`` a ``(preference, name)``
    pair, each ``None`` when the description does not tick exactly one.
    ``problems`` fail the check and the import; ``notes`` do not.
    """

    ticked: dict[str, bool]
    relationship: int | None
    credit: tuple[str, str | None] | None
    consent_version: str
    problems: tuple[str, ...]
    notes: tuple[str, ...]
    missing_block: bool


def _words(label: str) -> str:
    """*label* with each run of spaces (:data:`_SPACE_RE`) read as one, none at either end."""
    return " ".join(part for part in _SPACE_RE.split(label) if part)


#: How deep a link destination's parentheses may nest (cmark-gfm's limit).
_LINK_DEPTH = 32
#: What ends a destination not in ``<…>``: cmark-gfm's ``cmark_isspace``. A
#: line tabulation, a form feed and any other space stay in it.
_DESTINATION_END = " \t\n\r"
#: What cmark-gfm skips before a destination, between it and a title, and
#: after the title.
_LINK_SPACE = " \t\n\v\f\r"
#: What a destination's end depends on: an escape (a backslash before ASCII
#: punctuation, which it hides), a parenthesis and a space.
_LINK_TOKEN_RE = re.compile(r"\\[!-/:-@\[-`{-~]|[()]|[ \t\n\r]")
#: ASCII punctuation, which a backslash escapes, as a character class body.
_PUNCTUATION = r"!-/:-@\[-`{-~"
#: Where cmark-gfm may start an inline element as it reads a box's words left
#: to right: an escape, a run of backticks, a ``<``, an image's or a link's
#: opening bracket, and a closing bracket.
_INLINE_TOKEN_RE = re.compile(rf"\\[{_PUNCTUATION}]|`+|<|!\[|\[|\]", re.ASCII)
_BACKTICKS_RE = re.compile(r"`+", re.ASCII)
#: cmark-gfm opens no code span with a run of more backticks than this, and
#: notes where it last saw a run of each length up to it.
_MAX_BACKTICKS = 80
#: An autolink, which cmark-gfm tries first at a ``<``: a scheme and what
#: follows it, or an email address.
_AUTOLINK_RE = re.compile(
    r"<[A-Za-z][A-Za-z0-9.+-]{1,31}:[^\x00-\x20<>]*>"
    r"|<[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*>",
    re.ASCII,
)
_HTML_TAG_RE = re.compile(rf"{_OPEN_TAG}|{_CLOSING_TAG}", re.ASCII)
_DECLARATION_RE = re.compile(r"<![A-Z]+[ \t\n\v\f\r]+", re.ASCII)
#: The inline comment, processing instruction and CDATA section, by their
#: opening: each closes at the first ``>`` after a run of its mark, counted
#: from the end of the opening, whose length leaves the remainder by the
#: modulus (a comment after two, five, eight… dashes). Before that ``>`` a
#: run of any other length is part of what it holds.
_HTML_CLOSERS = {"<!--": ("-", 3, 2), "<?": ("?", 2, 1), "<![CDATA[": ("]", 3, 2)}
#: A link label after a link's text (``[label]``): at most 999 characters,
#: without a bracket a backslash does not escape.
_LABEL_RE = re.compile(
    rf"\[(?:\\[{_PUNCTUATION}]|\\(?![{_PUNCTUATION}])|[^\\\[\]]){{0,999}}\]", re.ASCII
)
#: A footnote's mark as written, which GitHub shows as a small number.
_FOOTNOTE_WRITTEN_RE = re.compile(
    rf"\[\^(?:\\[{_PUNCTUATION}]|\\(?![{_PUNCTUATION}])|[^\\\[\]])+\]", re.ASCII
)


class _LinkScan:
    """What the links in *words* need, found in one pass for all of them.

    A destination not in ``<…>`` runs to a space, to a ``)`` that closes
    nothing, or fails where its parentheses nest more than
    :data:`_LINK_DEPTH` deep; each of those is looked up from where the
    depth of parentheses changes. Each closing mark (``>``, a quote, ``)``)
    is looked up among the places it stands, found once for that mark. So
    links left open cost one pass however many there are.
    """

    def __init__(self, words: str) -> None:
        self.words = words
        #: Each position just after a parenthesis outside an escape, the
        #: depth from there on, and for each depth the positions that reach it.
        self.changes: list[int] = []
        self.depths: list[int] = []
        self.reaching: dict[int, list[int]] = {}
        self.spaces: list[int] = []
        #: Where each mark stands, by the backslashes just before it.
        self.marks: dict[tuple[str, str], list[int]] = {}
        #: Each link end found, by where its destination starts.
        self.ends: dict[int, int | None] = {}
        #: Every run of backticks, in order: where each starts, and its length.
        self.backticks: tuple[list[int], list[int]] | None = None
        #: For each closing mark of inline HTML, the ``>`` after a run of it,
        #: where each run starts, and the ``>`` after a run of a closing length.
        self.closers: dict[str, tuple[list[int], list[int], list[int]]] = {}
        depth = 0
        for token in _LINK_TOKEN_RE.finditer(words):
            character = token.group()
            if character in _DESTINATION_END:
                self.spaces.append(token.start())
                continue
            if character == "(":
                depth += 1
            elif character == ")":
                depth -= 1
            else:  # an escape
                continue
            self.changes.append(token.end())
            self.depths.append(depth)
            self.reaching.setdefault(depth, []).append(token.end())

    def where(self, mark: str, backslashes: str) -> list[int]:
        """Where *mark* stands, in order, by the *backslashes* just before it.

        ``"none"``; ``"some"``; or ``"even"``, none or pairs that escape each
        other, so the backslashes leave *mark* unescaped.
        """
        found = self.marks.get((mark, backslashes))
        if found is None:
            words = self.words
            none: list[int] = []
            some: list[int] = []
            even: list[int] = []
            at = words.find(mark)
            while at != -1:
                run = 0
                while run < at and words[at - run - 1] == "\\":
                    run += 1
                (some if run else none).append(at)
                if run % 2 == 0:
                    even.append(at)
                at = words.find(mark, at + 1)
            self.marks.update(
                {(mark, "none"): none, (mark, "some"): some, (mark, "even"): even}
            )
            found = self.marks[mark, backslashes]
        return found

    def first_from(self, mark: str, backslashes: str, start: int) -> int:
        """Where *mark* stands next from *start* on (:meth:`where`); the length of the words if nowhere."""
        found = self.where(mark, backslashes)
        index = bisect.bisect_left(found, start)
        return found[index] if index < len(found) else len(self.words)

    def angle_end(self, start: int) -> int:
        """Where a destination in ``<…>`` from *start*, just after its ``<``, closes; -1 if it does not.

        A backslash hides the character after it. A ``<`` or a line break
        before the ``>`` leaves no destination.
        """
        close = self.first_from(">", "even", start)
        stop = min(
            self.first_from("<", "even", start), self.first_from("\n", "even", start)
        )
        return close if close < stop else -1

    def title_end(self, start: int, opening: str) -> int:
        """Where a title from *start*, just after its *opening* quote or ``(``, closes; -1 if it does not.

        cmark-gfm takes the longest title. A closing mark with a backslash
        just before it may close the title or stay in it, so the title runs
        to the first closing mark without one, or else to the last with one.
        A title in parentheses holds no ``(`` without a backslash before it.
        """
        close = ")" if opening == "(" else opening
        first = self.first_from(close, "none", start)
        limit = first
        if opening == "(":
            limit = min(limit, self.first_from("(", "none", start))
        if first < len(self.words) and first <= limit:
            return first
        escaped = self.where(close, "some")
        index = bisect.bisect_left(escaped, limit) - 1
        return escaped[index] if index >= 0 and escaped[index] >= start else -1

    def destination_end(self, start: int) -> int | None:
        """Where a destination that starts at *start*, not in ``<…>``, ends.

        ``None``: its parentheses nest too deep. *start* is never escaped: a
        ``(`` or a space comes before it.
        """
        index = bisect.bisect_right(self.changes, start) - 1
        base = self.depths[index] if index >= 0 else 0
        index = bisect.bisect_left(self.spaces, start)
        end = self.spaces[index] if index < len(self.spaces) else len(self.words)
        # Each position in ``reaching`` is just after the character that
        # brings the depth there: a ``)`` that closes nothing, or a ``(`` one
        # too deep.
        closing = self.reaching.get(base - 1, ())
        index = bisect.bisect_right(closing, start)
        if index < len(closing):
            end = min(end, closing[index] - 1)
        deep = self.reaching.get(base + _LINK_DEPTH + 1, ())
        index = bisect.bisect_right(deep, start)
        return None if index < len(deep) and deep[index] - 1 < end else end

    def link_end(self, start: int) -> int | None:
        """:func:`_link_end` from *start*, each found once."""
        if start not in self.ends:
            self.ends[start] = _link_end(self, start)
        return self.ends[start]

    def runs(self) -> tuple[list[int], list[int]]:
        """Where each run of backticks starts, in order, and its length."""
        if self.backticks is None:
            found = list(_BACKTICKS_RE.finditer(self.words))
            self.backticks = (
                [each.start() for each in found],
                [len(each.group()) for each in found],
            )
        return self.backticks

    def closer(self, mark: str, start: int) -> int:
        """Where inline HTML closed by *mark* (:data:`_HTML_CLOSERS`) that holds what follows *start* closes; -1 if it does not."""
        found = self.closers.get(mark)
        if found is None:
            _, modulus, residue = next(
                each for each in _HTML_CLOSERS.values() if each[0] == mark
            )
            words, positions, runs, closing = self.words, [], [], []
            at = words.find(">")
            while at != -1:
                run = at
                while run and words[run - 1] == mark:
                    run -= 1
                if run < at:
                    positions.append(at)
                    runs.append(run)
                    if (at - run) % modulus == residue:
                        closing.append(at)
                at = words.find(">", at + 1)
            found = self.closers[mark] = (positions, runs, closing)
        positions, runs, closing = found
        _, modulus, residue = next(
            each for each in _HTML_CLOSERS.values() if each[0] == mark
        )
        index = bisect.bisect_right(positions, start)
        after = start
        if index < len(positions) and runs[index] < start:
            # The run that reaches back into the opening counts from its end.
            if (positions[index] - start) % modulus == residue:
                return positions[index]
            after = positions[index]
        index = bisect.bisect_right(closing, after)
        return closing[index] if index < len(closing) else -1

    def html_end(self, start: int) -> tuple[int, str]:
        """Where an autolink or inline HTML that cmark-gfm reads at *start*, a ``<``, ends, and its kind; ``(-1, "")`` if none starts there.

        The kinds: ``"autolink"``, ``"tag"`` (an opening or closing tag),
        ``"comment"``, and ``"other"`` (a ``<?…?>``, a CDATA section or a
        declaration).
        """
        words = self.words
        found = _AUTOLINK_RE.match(words, start)
        if found is not None:
            return found.end(), "autolink"
        found = _HTML_TAG_RE.match(words, start)
        if found is not None:
            return found.end(), "tag"
        for whole in ("<!-->", "<!--->"):
            if words.startswith(whole, start):
                return start + len(whole), "comment"
        for opening, (mark, _, _) in _HTML_CLOSERS.items():
            if words.startswith(opening, start):
                close = self.closer(mark, start + len(opening))
                kind = "comment" if mark == "-" else "other"
                return (-1, "") if close == -1 else (close + 1, kind)
        found = _DECLARATION_RE.match(words, start)
        if found is None:
            return -1, ""
        close = words.find(">", found.end())
        return (-1, "") if close == -1 else (close + 1, "other")


class _CodeSpans:
    """Where code spans end, as cmark-gfm finds them in one reading of a box's words.

    cmark-gfm's ``scan_to_closing_backticks``: a run of more than
    :data:`_MAX_BACKTICKS` backticks opens nothing; any other closes at the
    next run of as many. Each search notes where it passed the last run of
    each length. Once one has reached the end without a closer, an opening
    whose length was last seen before it finds none, though one may follow:
    in ``a ``` `b` `c```, ``c`` is no code span. Openings must come in the
    order cmark-gfm meets them, each after the end of the last code span, so
    each search after the first that fails stops at a closer, and the runs
    are passed once in all.
    """

    def __init__(self, scan: _LinkScan) -> None:
        self.starts, self.lengths = scan.runs()
        self.seen = [0] * (_MAX_BACKTICKS + 1)
        self.searched = False  # a search has reached the end without a closer

    def end(self, start: int, run: int) -> int:
        """Where a code span its *run* backticks open at *start* ends; -1 if it does not."""
        if run > _MAX_BACKTICKS:
            return -1
        after = start + run
        if self.searched and self.seen[run] <= after:
            return -1
        index = bisect.bisect_left(self.starts, after)
        while index < len(self.starts):
            at, length = self.starts[index], self.lengths[index]
            if length <= _MAX_BACKTICKS:
                self.seen[length] = at
            if length == run:
                return at + length
            index += 1
        self.searched = True
        return -1


def _link_end(scan: _LinkScan, start: int) -> int | None:
    """Where the destination and title of a link that opens at *start* (after ``](``) end, past its ``)``.

    CommonMark's link destination: in ``<…>``, or up to a space with its
    parentheses balanced, at most :data:`_LINK_DEPTH` deep; then, after a
    space, an optional title in quotes or parentheses. ``None``: no
    destination GitHub reads there.
    """
    words = scan.words
    length, position = len(words), start
    while position < length and words[position] in _LINK_SPACE:
        position += 1
    if words.startswith("<", position):
        close = scan.angle_end(position + 1)
        if close == -1:
            return None
        position = close + 1
    else:
        end = scan.destination_end(position)
        if end is None:
            return None
        position = end
    after = position
    while position < length and words[position] in _LINK_SPACE:
        position += 1
    if after < position < length and words[position] in "\"'(":
        close = scan.title_end(position + 1, words[position])
        if close == -1:
            return None
        position = close + 1
        while position < length and words[position] in _LINK_SPACE:
            position += 1
    return position + 1 if words.startswith(")", position) else None


#: A piece of a box's words cmark-gfm reads as one: ``(start, end, kind)``,
#: the kind ``"code"`` or one of :meth:`_LinkScan.html_end`'s.
_Piece = tuple[int, int, str]


def _inline_links(
    scan: _LinkScan, html: bool, references: bool
) -> tuple[list[tuple[int, int, int, bool]], list[_Piece], bool, bool]:
    """The links and images cmark-gfm finds in a box's words, read left to right as it reads them.

    Each is ``(opening, closing, end, image)``: where its ``[`` or ``![``
    and its ``]`` stand, and where what follows that ``]`` (a destination
    and title, or a label) ends. A code span, an autolink and, if *html*,
    inline HTML hold every bracket in them. With *references* every label is
    defined, so ``[text][label]``, ``[text][]`` and ``[text]`` are links
    too. A ``]`` closes the last bracket still open, and a link holds no
    link: once one is found, the link brackets open before it open none
    (counted, not walked, so many images left open cost nothing). Code spans
    follow cmark-gfm's rules for long runs and for what it remembers of the
    runs it passed (:class:`_CodeSpans`). Also the code spans, autolinks and inline HTML found, in
    order (never inside a destination, a title or a label), whether inline
    HTML held anything, and whether a ``]`` closed a bracket with no
    destination after it, where a defined label would make a link.
    """
    words = scan.words
    found: list[tuple[int, int, int, bool]] = []
    pieces: list[_Piece] = []
    spans = _CodeSpans(scan)
    #: Each bracket still open: where it stands, whether it opens an image,
    #: its number in the order they opened, and whether one opened after it.
    openers: list[list[int | bool]] = []
    opened = 0  # brackets opened so far
    closed_before = 0  # a link bracket numbered below this opens no link
    held = labelled = False
    position = 0
    while (token := _INLINE_TOKEN_RE.search(words, position)) is not None:
        start, text = token.start(), token.group()
        position = token.end()
        if text[0] == "\\":
            continue
        if text[0] == "`":
            end = spans.end(start, len(text))
            if end != -1:
                pieces.append((start, end, "code"))
                position = end
            continue
        if text == "<":
            if html:
                end, kind = scan.html_end(start)
                if end != -1:
                    pieces.append((start, end, kind))
                    position, held = end, True
            continue
        if text != "]":
            if openers:
                openers[-1][3] = True
            openers.append([start, text == "![", opened, False])
            opened += 1
            continue
        if not openers:
            continue
        opening, image, number, bracket_after = openers.pop()
        if not image and number < closed_before:
            continue
        link: int | None = None
        if words.startswith("(", position):
            link = scan.link_end(position + 1)
        if link is None:
            labelled = True
            if not references:
                continue
            label = _LABEL_RE.match(words, position)
            if label is not None and label.end() - position > 2:
                link = label.end()
            elif not bracket_after and start - opening - (2 if image else 1) <= 999:
                link = label.end() if label is not None else position
            else:
                continue
        found.append((int(opening), start, link, bool(image)))
        position = link
        if not image:
            closed_before = opened
    return found, pieces, held, labelled


def _cuts(
    links: list[tuple[int, int, int, bool]], images: bool
) -> list[tuple[int, int]]:
    """Where each link's destination and title or label stands, and, if *images*, each image whole."""
    return [
        (opening, end) if images and image else (closing + 1, end)
        for opening, closing, end, image in links
        if (images and image) or end > closing + 1
    ]


def _key(words: str) -> str:
    """What *words* look like on GitHub's page: letters and digits alone, case and lookalikes aside.

    A mark GitHub hides, a character that shows nothing, an accent, a space
    and any punctuation leave no trace; a compatibility form reads as its
    plain letter (fullwidth ``ａ`` as ``a``). A letter of another script that
    may look like an ASCII letter (:data:`_CONFUSABLE`, or a Latin letter
    outside ASCII) is kept as :data:`_ANY`; any other stays itself, and never
    matches an ASCII letter.
    """
    if words.isascii():  # the same, letter for letter, in one pass
        return _NOT_ASCII_KEY_RE.sub("", words.lower().translate(_LOOKALIKE)).replace(
            "rn", "m"
        )
    text = unicodedata.normalize("NFKD", words).casefold().translate(_LOOKALIKE)
    kept: list[str] = []
    for c in text:
        if c in _BLANK_LETTERS or unicodedata.category(c)[0] not in "LN":
            continue
        if c.isascii():
            kept.append(c)
        elif c in _CONFUSABLE or unicodedata.name(c, "").startswith("LATIN "):
            kept.append(_ANY)
        else:
            kept.append(c)
    # ``m`` and ``rn`` look alike; a known key holds ``m`` for both, and
    # :func:`_pattern` lets two letters stand for its ``m`` or ``w``.
    return "".join(kept).replace("rn", "m")


def _keys(words: str) -> set[str]:
    """The keys of what *words* may show on GitHub's page.

    Math shows its letters or nothing, as the browser draws it. Links,
    images, labels and footnotes' marks are read from the words as written
    (:func:`_links_out`).
    """
    forms = {
        words,
        _MATH_RE.sub(lambda math: _COMMAND_RE.sub("", math.group()), words),
        _MATH_RE.sub("", words),
    }
    return {_key(form) for form in forms}


#: The letter pairs that show as one letter (``rn`` as ``m``), in a key.
_PAIRS = {"m": "rn", "w": "vv"}


@functools.cache
def _pattern(known: str) -> re.Pattern[str]:
    """The keys that may show as the *known* one, in its order.

    :data:`_ANY` stands for any one letter, and for the two letters of a
    pair (``rn``, which shows as ``m``); a letter of another script that
    looks like none never matches (it is not in *known*).
    """
    parts: list[str] = []
    for c in known:
        part = f"[{c}\\x00]"
        if c in _PAIRS:
            first, second = _PAIRS[c][0], _PAIRS[c][1]
            part = f"(?:{part}|[{first}\\x00][{second}\\x00])"
        parts.append(part)
    return re.compile("".join(parts), re.ASCII)


def _expanded(key: str) -> str:
    """*key* with each letter that a pair shows as written as that pair (``m`` as ``rn``)."""
    for letter, pair in _PAIRS.items():
        key = key.replace(letter, pair)
    return key


def _uncovered(key: str, known: str) -> tuple[int, int] | None:
    """The fewest and most :data:`_ANY` marks that can stand for the letters of *known* a *key* lacks, in any order.

    A mark stands for one letter or for a pair. ``None``: *key* holds a
    letter that is not in *known*.
    """
    left = Counter(_expanded(known))
    left.subtract(_expanded(key.replace(_ANY, "")))
    if min(left.values(), default=0) < 0:
        return None
    rest = sum(left.values())
    return rest - min(left["r"], left["n"]) - left["v"] // 2, rest


def _same(key: str, known: str, reordered: bool) -> bool:
    """Whether a box's *key* may show as the *known* one.

    *reordered*: the words hold a direction control, which can show their
    letters in another order.
    """
    if not reordered:
        return _pattern(known).fullmatch(key) is not None
    bounds = _uncovered(key, known)
    return bounds is not None and bounds[0] <= key.count(_ANY) <= bounds[1]


def _visible(words: str) -> str:
    """*words* with each character that shows no glyph named, as ``[U+200B]``."""
    return "".join(
        f"[U+{ord(c):04X}]"
        if unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") or c in _BLANK_LETTERS
        else c
        for c in words
    )


def _without_comments(label: str, browser: bool = False) -> str:
    """*label* with its HTML comments taken out, in one pass over it.

    A comment is read as CommonMark 0.31 reads one, as GitHub renders it:
    ``<!-->`` and ``<!--->`` are complete, and any other runs to the first
    ``-->`` after its opening, or, as a *browser* reads it, to the first
    ``-->`` or ``--!>``. With no end left, no later opening can close either,
    so the rest is kept as it is.
    """
    kept: list[str] = []
    position = 0
    while (start := label.find("<!--", position)) != -1:
        after = start + 4
        if label.startswith(">", after):
            end = after + 1
        elif label.startswith("->", after):
            end = after + 2
        else:
            if browser:
                found = _COMMENT_END_RE.search(label, after)
                if found is None:
                    break
                end = found.end()
            else:
                close = label.find("-->", after)
                if close == -1:
                    break
                end = close + 3
        kept.append(label[position:start])
        position = end
    kept.append(label[position:])
    return "".join(kept)


def _inline_comments(text: str, before: bool) -> tuple[bool, bool]:
    """Whether a comment is open after *text*, and whether one ended in it.

    *before*: whether one was open before it. ``<!-->`` and ``<!--->`` are
    complete comments, as in :func:`_without_comments`.
    """
    position, completed = 0, False
    while True:
        if before:
            close = text.find("-->", position)
            if close == -1:
                return True, completed
            position, before, completed = close + 3, False, True
        start = text.find("<!--", position)
        if start == -1:
            return False, completed
        position = start + 4
        if text.startswith(">", position):
            position, completed = position + 1, True
        elif text.startswith("->", position):
            position, completed = position + 2, True
        else:
            before = True


def _comments_after(raw: str, before: bool) -> tuple[bool, int | None]:
    """How a browser reads the HTML comments in *raw*.

    Returns whether a comment is open after it, and where in *raw* a comment
    open before it (*before*) closed, if one did. A comment runs to the first
    ``-->``, and ``<!-->`` and ``<!--->`` open and close one. What GitHub
    passes on inside an open comment is hidden, boxes included.
    """
    position: int = 0
    closed: int | None = None
    while True:
        if before:
            close = raw.find("-->", position)
            if close == -1:
                return True, closed
            position, before = close + 3, False
            if closed is None:
                closed = position
        start = raw.find("<!--", position)
        if start == -1:
            return False, closed
        position = start + 4
        if raw.startswith(">", position):
            position += 1
        elif raw.startswith("->", position):
            position += 2
        else:
            before = True


#: Where a browser ends a comment: the first ``-->`` or ``--!>``.
_COMMENT_END_RE = re.compile(r"--!?>", re.ASCII)
_TAG_SPACE = "\t\n\f "


def _left_in_tag(raw: str) -> str | None:
    """Whether a browser reading HTML *raw* ends inside a tag, as GitHub passes it on.

    ``"quote"``: inside a quoted attribute value, which runs on to the next
    such quote mark wherever it is, hiding every box until then. ``"tag"``:
    inside a tag, or a ``<?…`` or ``<!…``, which runs on to the next ``>``, the
    end of the next element's opening tag. ``None``: neither, or inside a
    comment. Read in one pass, as a browser reads it: a comment ends at the
    first ``-->`` or ``--!>``. A comment open before *raw* is not followed:
    every box after it is doubtful already.
    """
    raw += "\n"  # GitHub ends every HTML block with a line ending
    position = 0
    while (start := raw.find("<", position)) != -1:
        following = raw[start + 1 : start + 2]
        if raw.startswith("<!--", start):
            if raw.startswith(">", start + 4):
                position = start + 5
            elif raw.startswith("->", start + 4):
                position = start + 6
            elif (close := _COMMENT_END_RE.search(raw, start + 4)) is None:
                return None
            else:
                position = close.end()
            continue
        name = start + 1
        if following == "/":
            name += 1
            if raw.startswith(">", name):  # ``</>`` shows nothing
                position = name + 1
                continue
        letter = raw[name : name + 1]
        if following in ("!", "?") or (
            following == "/" and not (letter.isascii() and letter.isalpha())
        ):
            close_at = raw.find(">", start + 2)
            if close_at == -1:
                return "tag"
            position = close_at + 1
            continue
        if not (letter.isascii() and letter.isalpha()):
            position = start + 1  # a ``<`` that opens nothing is text
            continue
        ended = _tag_end(raw, name)
        if isinstance(ended, str):
            return ended
        position = ended
    return None


def _tag_end(raw: str, position: int) -> int | str:
    """Where the tag whose name starts at *position* ends, or where *raw* leaves it open.

    The HTML tokenizer's tag states: an attribute value opens with a quote
    mark only right after its ``=``, and runs to the same mark.
    """
    length = len(raw)
    while position < length and raw[position] not in _TAG_SPACE + "/>":
        position += 1
    while position < length:
        character = raw[position]
        if character in _TAG_SPACE + "/":
            position += 1
            continue
        if character == ">":
            return position + 1
        position += 1  # an attribute's name, which may start with ``=``
        while position < length and raw[position] not in _TAG_SPACE + "/>=":
            position += 1
        while position < length and raw[position] in _TAG_SPACE:
            position += 1
        if not raw.startswith("=", position):
            continue
        position += 1
        while position < length and raw[position] in _TAG_SPACE:
            position += 1
        if position >= length:
            return "tag"
        if raw[position] in "\"'":
            close_at = raw.find(raw[position], position + 1)
            if close_at == -1:
                return "quote"
            position = close_at + 1
            continue
        while position < length and raw[position] not in _TAG_SPACE + ">":
            position += 1
    return "tag"


def _irregular_comment(text: str, before: bool) -> tuple[bool, bool]:
    """Whether *text* holds a comment GitHub may end elsewhere than a browser, and whether one is open after it.

    A browser ends a comment at the first ``-->`` or ``--!>``. GitHub ends one
    at that ``-->`` unless a dash comes right before it (``--->``): then GitHub
    shows the comment as text, or runs it on to a later ``-->`` and passes what
    lies between on as HTML. *before*: whether one was open before *text*.
    Code spans are read too, and the text in one pass.
    """
    position = 0
    while True:
        if before:
            close = _COMMENT_END_RE.search(text, position)
            if close is None:
                return False, True
            if close.group() == "--!>" or (
                close.start() > position and text[close.start() - 1] == "-"
            ):
                return True, False
            position, before = close.end(), False
        start = text.find("<!--", position)
        if start == -1:
            return False, False
        position = start + 4
        if text.startswith(">", position):
            position += 1
        elif text.startswith("->", position):
            position += 2
        else:
            before = True


#: A processing instruction or CDATA section GitHub passes on inline. GitHub
#: ends one at ``?>`` or ``]]>``; a browser at its first ``>``.
_EARLY_RE = re.compile(r"<(?:\?|!\[CDATA\[)", re.ASCII)


def _ends_early(text: str) -> bool:
    """Whether a browser may read HTML in *text* that GitHub passes on inside a ``<?…?>`` or ``<![CDATA[…]]>``.

    What follows the browser's end up to GitHub's is read as HTML: a ``<`` there
    can open a comment or a tag that hides or changes every box after it. One
    GitHub may end on a later line counts too. Read in one pass: GitHub's end
    is the first after the opening, and the next opening is looked for after it.
    """
    position = 0
    while (opening := _EARLY_RE.search(text, position)) is not None:
        close = "?>" if opening.group() == "<?" else "]]>"
        end = text.find(close, opening.end())
        if end == -1:
            return True
        stop = text.find(">", opening.end())
        if "<" in text[stop + 1 : end]:
            return True
        position = end + len(close)
    return False


#: What a browser shows nothing of in raw HTML: a tag, and a bogus comment
#: (``<?…>``, ``<!…>``, a CDATA section), which runs to the first ``>``, or
#: on past the end when none follows.
_HIDDEN_HTML_RE = re.compile(
    rf"{_OPEN_TAG}|{_CLOSING_TAG}|<[!?][^>]*(?:>|\Z)", re.ASCII
)


#: Elements GitHub keeps and a browser shows as blocks of their own: text
#: inside or after one never runs on from a box's words. GitHub drops the tags
#: of others (``<section>``, ``<form>``) and shows their text, and a browser
#: drops a table's tags outside a table and moves text after a table before it.
_BLOCK_ELEMENTS = frozenset(
    "blockquote dd details div dl dt figcaption figure h1 h2 h3 h4 h5 h6 hr li ol "
    "p pre summary ul".split()
)
_FIRST_TAG_RE = re.compile(r"\s*<(?P<name>[A-Za-z][A-Za-z0-9-]*)", re.ASCII)
#: Elements whose opening tag ends the line a box's words stand on when it
#: stands among them: a browser starts a block or a line there, so GitHub
#: shows the box with only the words before it, and the rest below. Their
#: closing tag does the same when the element is open: ``</li>``, ``</ul>``
#: and ``</ol>`` close the box's own item and list, ``</p>`` with no
#: paragraph open makes an empty one, ``</br>`` is a line break, and any
#: ``</h1>`` to ``</h6>`` closes whichever heading is open, the one cmark-gfm
#: opens for a box whose words become a setext heading among them
#: (:data:`_CLOSES_ALWAYS`); any other only once the description opens one
#: (``<section>`` too once it defines a footnote, whose boxes GitHub shows
#: in a section of its own).
_BREAKING_ELEMENTS = frozenset(
    "address article aside blockquote br center dd details dialog dir div dl dt "
    "fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr li "
    "listing main menu nav ol p plaintext pre search section summary table ul "
    "xmp".split()
)
_CLOSES_ALWAYS = frozenset("br h1 h2 h3 h4 h5 h6 li ol p ul".split())
#: An opening tag of one of those elements other than a line break or a
#: rule, which hold nothing: a browser may start it inside a strikethrough
#: whose holder it has closed, and carry the strikethrough on to what follows.
_BLOCK_TAG_RE = re.compile(
    r"<(?:"
    + "|".join(sorted(_BREAKING_ELEMENTS - {"br", "hr"}, key=len, reverse=True))
    + r")(?=[\t\n\f\r />]|$)",
    re.ASCII | re.IGNORECASE,
)


@functools.lru_cache(maxsize=4096)
def _breaks(tag: str, opened: frozenset[str]) -> bool:
    """Whether an inline *tag* ends the line a box's words stand on (:data:`_BREAKING_ELEMENTS`); *opened*: the names of the elements the description opens anywhere."""
    name = _tag_name(tag)
    return name in _BREAKING_ELEMENTS and (
        not tag.startswith("</") or name in _CLOSES_ALWAYS or name in opened
    )


def _bogus_left_open(raw: str) -> bool:
    """Whether HTML *raw* ends inside a ``<?…`` or ``<!…`` a browser runs to the next ``>``.

    The next ``>`` is the end of the next element's opening tag, which is lost.
    An unclosed comment is read by :func:`_comments_after` instead.
    """
    text = _without_comments(raw)
    if "<!--" in text:
        return False
    start = max(text.rfind("<?"), text.rfind("<!"))
    return start != -1 and text.find(">", start) == -1


def _runs_on(raw: str) -> bool:
    """Whether the text of HTML *raw* runs on from the words before it."""
    first = _FIRST_TAG_RE.match(raw)
    return first is None or first.group("name").lower() not in _BLOCK_ELEMENTS


def _html_text(raw: str) -> str:
    """The words a browser shows of HTML *raw*: comments and tags taken out."""
    text = _without_comments(raw, browser=True)
    if (unclosed := text.find("<!--")) != -1:  # hides the rest
        text = text[:unclosed]
    return _words(html.unescape(_HIDDEN_HTML_RE.sub(" ", text)))


#: Inline tags that only style words GitHub shows as they are: taken out of a
#: box's words, as every closing tag is. A box whose words hold any other
#: HTML (a tag, a comment, ``<?…?>``, ``<!…>``, ``<![CDATA[…]]>``, or a
#: ``<`` escaped before one) is doubtful: GitHub may hide it, show it as text
#: or show it otherwise (:func:`_readings`). GitHub shows the tags its tag
#: filter names as text.
_PLAIN_TAGS = frozenset(
    "a abbr b big br cite code data dfn em font i ins kbd mark small span "
    "strong sub sup time tt u var wbr".split()
)
#: Every element HTML names, obsolete ones and ``<svg>`` and ``<math>``
#: included. A name HTML does not have is no element: GitHub drops its tags
#: and shows its words, and a browser reads it as it reads ``<span>``.
_ELEMENTS = frozenset(
    "a abbr acronym address applet area article aside audio b base basefont bdi "
    "bdo bgsound big blink blockquote body br button canvas caption center cite "
    "code col colgroup data datalist dd del details dfn dialog dir div dl dt em "
    "embed fieldset figcaption figure font footer form frame frameset h1 h2 h3 h4 "
    "h5 h6 head header hgroup hr html i iframe image img input ins isindex kbd "
    "keygen label legend li link listing main map mark marquee math menu menuitem "
    "meta meter multicol nav nextid nobr noembed noframes noscript object ol "
    "optgroup option output p param picture plaintext pre progress q rb rp rt rtc "
    "ruby s samp script search section select selectedcontent slot small source "
    "spacer span strike strong style sub summary sup svg table tbody td template "
    "textarea tfoot th thead time title tr track tt u ul var video wbr xmp".split()
)
#: Elements that show what follows them as it is: GitHub keeps them, or drops
#: their tags and shows their words, or shows them as text (its tag filter's);
#: and the void elements, which hold nothing. Not ``<ol>``: left open in a list
#: item, it takes in the items after it, and GitHub shows them numbered.
_SAFE_ELEMENTS = frozenset(
    "a abbr address area article aside b base basefont bgsound big br center cite "
    "col data dd dfn dir div dl dt em embed figcaption figure font footer h1 h2 h3 "
    "h4 header hgroup hr i iframe image img input ins kbd keygen li link main mark "
    "menu meta nav nobr noembed noframes p param picture plaintext q script "
    "search section source span strong style summary textarea time title track u "
    "ul var wbr xmp".split()
)
#: Elements GitHub's style sheet shows smaller than the words around them:
#: nested, they shrink what follows out of sight. Two openings are allowed.
_SHRINKING_ELEMENTS = frozenset("code h5 h6 pre samp small sub sup tt".split())
_SHRINKS_ALLOWED = 2
#: Every other element: one that, left open, can strike, reverse, fold away,
#: move, number, quote or hide what follows, or that a browser reads differently from
#: GitHub. Where a browser closes one is not followed: an opening anywhere
#: before a box, in code or other HTML too, makes the box doubtful.
_WRAPPING_ELEMENTS = _ELEMENTS - _SAFE_ELEMENTS - _SHRINKING_ELEMENTS
#: An element's opening, its name ended as a browser ends it.
_OPENING_RE = re.compile(
    r"<(?P<name>[A-Za-z][A-Za-z0-9-]*)(?=[\t\n\f\r />]|$)", re.ASCII
)
#: A bulleted list's end tag. A browser closes the list there, and the items
#: after it leave the list (in a list inside a numbered item, they join the
#: numbered list). Where it stands is not followed: it makes every box after
#: it doubtful, as an element that is not safe does. It is read on lines whose
#: tabs are expanded, so a form feed, a space, a slash, ``>`` or the line's
#: end ends the name.
_LIST_END_RE = re.compile(r"</ul(?=[\f />]|$)", re.ASCII | re.IGNORECASE)
_SPAN_RE = re.compile(r"`[^`]*`", re.ASCII)
#: Where HTML may start in a box's words once its plain tags are out.
_HTML_START_RE = re.compile(r"<[A-Za-z!?]", re.ASCII)
#: The inline HTML that is neither a tag nor a comment, each with what ends it.
_OTHER_HTML = (("<?", "?>"), ("<![CDATA[", "]]>"), ("<!", ">"))


def _reference_read(match: re.Match[str]) -> str:
    """An escape or character reference as GitHub shows it; a tag as written."""
    if match.group("escaped") is not None:
        return match.group("escaped")
    if match.group("reference") is not None:
        return html.unescape(match.group("reference"))
    return match.group()


@functools.lru_cache(maxsize=4096)
def _tag_name(tag: str) -> str:
    """The name of an inline *tag*, opening or closing, in lower case."""
    return tag.lstrip("</").split(None, 1)[0].split("/", 1)[0].split(">", 1)[0].lower()


def _tag_text(tag: str, bare: bool) -> str:
    """What GitHub shows of an inline *tag*: a tag its filter names as text, any other tag nothing, or, unless *bare*, an opening tag that is not plain as text."""
    name = _tag_name(tag)
    if name in _FILTERED_TAGS:
        return tag
    if bare or tag.startswith("</") or name in _PLAIN_TAGS:
        return ""
    return tag


def _without_other(text: str) -> str:
    """*text* with each ``<?…?>``, ``<![CDATA[…]]>`` and ``<!…>`` taken out, in one pass.

    Once one kind finds no end, no later one of that kind can, so each kind
    searches to the end of *text* at most once.
    """
    kept: list[str] = []
    position = 0
    closes = {opening: True for opening, _ in _OTHER_HTML}
    start = text.find("<")
    while start != -1:
        for opening, close in _OTHER_HTML:
            if not (closes[opening] and text.startswith(opening, start)):
                continue
            end = text.find(close, start + len(opening))
            if end == -1:
                closes[opening] = False
                continue
            kept.append(text[position:start])
            position = end + len(close)
            break
        start = text.find("<", max(start + 1, position))
    kept.append(text[position:])
    return "".join(kept)


def _segments(
    length: int, pieces: list[_Piece], cuts: list[tuple[int, int]]
) -> list[_Piece]:
    """A box's words, from 0 to *length*, as the *pieces* cmark-gfm reads and the text between them, without what *cuts* covers.

    A piece a cut covers in part leaves the rest as text. Both lists are
    walked once: each kept stretch is met only by the parts it overlaps.
    """
    kept: list[tuple[int, int]] = []
    position = 0
    for start, end in sorted(cuts):
        if start > position:
            kept.append((position, start))
        position = max(position, end)
    if position < length:
        kept.append((position, length))
    whole: list[_Piece] = []
    position = 0
    for start, end, kind in pieces:
        if start > position:
            whole.append((position, start, "text"))
        whole.append((start, end, kind))
        position = end
    if position < length:
        whole.append((position, length, "text"))
    found: list[_Piece] = []
    index = 0
    for start, end, kind in whole:
        while index < len(kept) and kept[index][1] <= start:
            index += 1
        parts: list[tuple[int, int]] = []
        later = index
        while later < len(kept) and kept[later][0] < end:
            parts.append((max(start, kept[later][0]), min(end, kept[later][1])))
            later += 1
        if parts == [(start, end)]:
            found.append((start, end, kind))
        else:
            found.extend((first, last, "text") for first, last in parts)
    return found


def _render(
    words: str,
    segments: list[_Piece],
    bare: bool,
    read: bool = True,
    emoji: bool = False,
) -> str:
    """*segments* of *words* (:func:`_segments`) as GitHub shows them.

    A code span keeps every character. A tag shows as :func:`_tag_text`
    gives it; a comment shows nothing, nor, if *bare*, does any other inline
    HTML; an autolink shows as written. In text, escapes and character
    references are read when *read*; if *bare*, what they leave that looks
    like HTML is hidden too. *emoji*: each emoji code in text
    (``:smile:``), which GitHub draws as an emoji, shows as a space.
    """
    return _joined(*_lines(words, segments, bare, read, None, emoji))


def _joined(lines: list[list[str]], between: list[str]) -> str:
    """The *lines* of :func:`_lines` as one, each tag that broke them shown as it is between them."""
    return "".join(
        "".join(parts) + (between[at] if at < len(between) else "")
        for at, parts in enumerate(lines)
    )


def _lines(
    words: str,
    segments: list[_Piece],
    bare: bool,
    read: bool,
    opened: frozenset[str] | None,
    emoji: bool,
) -> tuple[list[list[str]], list[str]]:
    """*segments* of *words* rendered as :func:`_render` does, line by line, and what each tag that broke a line shows (:func:`_tag_text`): a new line at each tag that breaks it (:func:`_breaks`, *opened* the elements the description opens), or never when *opened* is None."""
    lines: list[list[str]] = [[]]
    between: list[str] = []
    parts = lines[0]
    for start, end, kind in segments:
        piece = words[start:end]
        if kind == "text" and read:
            if "\\" in piece or "&" in piece:  # an escape or a reference
                piece = _RENDERED_RE.sub(_reference_read, piece)
            if emoji and ":" in piece:
                piece = _EMOJI_RE.sub(" ", piece)
            if bare and "<" in piece:
                piece = _without_other(
                    _HTML_TAG_RE.sub(
                        lambda tag: _tag_text(tag.group(), bare=True),
                        _without_comments(piece),
                    )
                )
        elif kind == "tag":
            if opened is not None and _breaks(piece, opened):
                between.append(_tag_text(piece, bare))
                parts = []
                lines.append(parts)
                continue
            piece = _tag_text(piece, bare)
        elif kind == "comment" or (kind == "other" and bare):
            piece = ""
        parts.append(piece)
    return lines, between


#: The most lines (:func:`_lines`) :func:`_shown_forms` reads one by one; a
#: box with more may show any words.
_MOST_LINES = 16


def _shown_forms(
    words: str,
    segments: list[_Piece],
    bare: bool,
    emoji: bool,
    opened: frozenset[str],
) -> list[str]:
    """The words *segments* of *words* may show as (:func:`_render`), and, with *emoji*, each with its emoji codes drawn.

    As they stand; and, when a tag breaks the line (:func:`_breaks`), each
    line between such tags, since a browser shows each on its own and a box
    may take its words from any of them, and each line with more after it
    as its start and then any words (:data:`_ANY_WORDS`), since the lines
    after it may read on from it. Empty lines are left out; more than
    :data:`_MOST_LINES` lines may show any words.
    """
    breaks = any(
        kind == "tag" and _breaks(words[start:end], opened)
        for start, end, kind in segments
    )
    forms: dict[str, None] = {}
    for drawn in (False, True) if emoji else (False,):
        if not breaks:
            forms.setdefault(_words(_render(words, segments, bare, emoji=drawn)))
            continue
        split, between = _lines(words, segments, bare, True, opened, drawn)
        forms.setdefault(_words(_joined(split, between)))
        lines = [line for parts in split if (line := _words("".join(parts)))]
        if len(lines) > _MOST_LINES:
            forms.setdefault(_ANY_WORDS)
            continue
        for at, line in enumerate(lines):
            forms.setdefault(line)
            if at + 1 < len(lines):
                forms.setdefault(_ANY_WORDS + line)
    return list(forms)


def _read_inline(label: str) -> tuple[list[tuple[int, int, int, bool]], list[_Piece]]:
    """The links and pieces cmark-gfm reads in a box's words, no label defined (:func:`_inline_links`)."""
    found, pieces, _, _ = _inline_links(_LinkScan(label), html=True, references=False)
    return found, pieces


def _readings(
    label: str, opened: frozenset[str] = frozenset()
) -> tuple[str, bool, tuple[str, ...]]:
    """A box's words as GitHub shows them, whether they hold HTML other than plain tags, and the words with every piece of HTML hidden.

    The words are read left to right as cmark-gfm reads them: a code span,
    an autolink or inline HTML holds whatever starts inside it (a backtick, a
    ``<``, a ``-->``), and a link's destination and title are plain text. A
    comment, a ``<?…?>``, ``<!…>`` or ``<![CDATA[…]]>``, an autolink, an
    opening tag that is not plain, or a ``<`` before a letter, ``!`` or ``?``
    that escapes or references leave in the text: GitHub may hide it, show
    it as text or show it otherwise, so the box is doubtful. So is a tag that
    breaks the line (:func:`_breaks`, *opened* the elements the description
    opens): the words hidden then come also up to that tag
    (:func:`_shown_forms`).
    """
    links, pieces = _read_inline(label)
    whole = _segments(len(label), pieces, [])
    holds_html = any(
        kind in ("comment", "other", "autolink")
        or (
            kind == "tag"
            and (
                _tag_text(label[start:end], bare=False)
                or _breaks(label[start:end], opened)
            )
        )
        for start, end, kind in pieces
    ) or any(
        kind == "text"
        and _HTML_START_RE.search(_RENDERED_RE.sub(_reference_read, label[start:end]))
        is not None
        for start, end, kind in _segments(len(label), pieces, _cuts(links, False))
    )
    return (
        _words(_render(label, whole, bare=False)),
        holds_html,
        tuple(_shown_forms(label, whole, True, False, opened)),
    )


def _rendered(label: str) -> str:
    """A box's words as GitHub shows them (:func:`_readings`)."""
    return _readings(label)[0]


def _links_out(
    label: str, bare: bool | tuple[bool, ...], opened: frozenset[str] = frozenset()
) -> tuple[str, ...]:
    """What a box's words may show as with their links read as cmark-gfm reads them, or their emoji codes drawn; nothing if they hold neither.

    cmark-gfm reads the words left to right (:func:`_inline_links`). A code
    span, an autolink or inline HTML that opens before a link's ``](``
    holds it; a destination, a title or a label is read as plain
    characters, so ``[anonymous](a\\)b)`` and ``[anonymous](x "<!--")[](-->)``
    both show as ``anonymous``. A label is read defined and not; a
    footnote's mark is read as written and taken out. Inline HTML is read as
    cmark-gfm reads it, and as text too (as a renderer that does not read it
    shows it). An image shows as its text or as nothing (a browser shows the
    text only when the image does not load). Any ``[…]`` may be a label
    (``![zzz]`` shows as an image once ``[zzz]: x`` is defined). What is left
    is read as :func:`_shown_forms` reads it (*bare*: every piece of HTML
    hidden; several: the forms of each in turn, from one reading of the
    words), with any emoji code drawn as GitHub draws it.
    """
    emoji = _EMOJI_RE.search(_RENDERED_RE.sub(_reference_read, label)) is not None
    if not emoji and ("[" not in label or "]" not in label):
        return ()
    bares = bare if isinstance(bare, tuple) else (bare,)
    scan = _LinkScan(label)
    forms: dict[bool, dict[str, None]] = {each: {} for each in bares}
    seen: set[tuple[_Piece, ...]] = set()
    marks = [mark.span() for mark in _FOOTNOTE_WRITTEN_RE.finditer(label)]
    for reads_html in (True, False):
        found, pieces, held, labelled = _inline_links(scan, reads_html, False)
        runs = [(found, pieces)]
        if labelled:
            runs.append(_inline_links(scan, reads_html, True)[:2])
        for links, run_pieces in runs:
            for images in (False, True):
                cuts = _cuts(links, images)
                for each in (cuts, cuts + marks):
                    if not each and not emoji:
                        continue
                    segments = _segments(len(label), run_pieces, each)
                    if (whole := tuple(segments)) in seen:
                        continue  # the same reading again: no new form
                    seen.add(whole)
                    for view in bares:
                        for form in _shown_forms(label, segments, view, emoji, opened):
                            forms[view].setdefault(form)
        if not held:
            break
    return tuple(dict.fromkeys(form for each in bares for form in forms[each]))


#: What may make GitHub show a name typed without a code span otherwise than
#: as typed, besides an escape or a character reference: emphasis (a ``_``
#: counts only beside a space, punctuation, a symbol or neither side, as
#: cmark-gfm opens or closes emphasis with it only there), a strikethrough, a
#: link or math. (A ``<`` before a letter makes the box doubtful already, and
#: an emoji code gives it a form with the emoji drawn: :func:`_links_out`.)
_MARKUP = frozenset("*~[$")
#: An emoji code as GitHub's emoji filter finds it in text outside code.
_EMOJI_RE = re.compile(r":[A-Za-z0-9_+-]+:", re.ASCII)


def _inside_a_word(character: str) -> bool:
    """Whether *character* beside a ``_`` keeps it from opening or closing emphasis: no space, punctuation or symbol."""
    return not character.isspace() and unicodedata.category(character)[0] not in "PSZ"


def _plain_name(parts: list[str]) -> bool:
    """Whether the name on a box that is the name choice shows on GitHub's page as the reader records it.

    *parts*: the box's words, line by line. In one code span, or typed after
    the colon without an escape, a character reference or :data:`_MARKUP`,
    with the opening words as written: ``this name: **Ana**`` shows ``Ana``,
    and ``this name: &#96;Ana&#96;`` shows its backticks. A line that ends in
    a backslash breaks the line there, which shows as a space.
    """
    if any(part.endswith("\\") for part in parts[:-1]):
        return False
    label = " ".join(parts)
    pieces = _read_inline(label)[1]
    written = _words(
        _render(label, _segments(len(label), pieces, []), bare=False, read=False)
    )
    if not written.casefold().startswith(_NAME_PREFIX):
        return False
    rest = written.split(":", 1)[1].strip(" ")
    if rest.startswith("`") and rest.endswith("`") and rest.count("`") == 2:
        return True
    loose = any(
        character == "_"
        and not (
            0 < index < len(rest) - 1
            and _inside_a_word(rest[index - 1])
            and _inside_a_word(rest[index + 1])
        )
        for index, character in enumerate(rest)
    )
    return (
        _RENDERED_RE.sub(_reference_read, rest) == rest
        and _MARKUP.isdisjoint(rest)
        and not loose
    )


def _ticks(line: str) -> bool:
    """Whether cmark-gfm ticks a box on *line*: ``[x]`` or ``[X]`` anywhere on it."""
    return "[x]" in line or "[X]" in line


def _rule_span(line: str, last: int) -> tuple[int, int] | None:
    """Where on *line* a thematic break may start: from the first to the last place.

    A break is three or more of one of ``*``, ``-`` or ``_``, with spaces
    between and nothing else to the end of the line, so the places it may
    start are found once, from the end, and a line of many list markers is
    still read in one pass. *last* is where the line's words end.
    """
    if not last or line[last - 1] not in "*-_":
        return None
    mark, seen, third, index = line[last - 1], 0, -1, last - 1
    while index >= 0 and line[index] in (mark, " "):
        if line[index] == mark:
            seen += 1
            if seen == 3:
                third = index
        index -= 1
    return None if third == -1 else (index + 1, third)


def _quote_content(line: str, position: int, last: int) -> int | None:
    """Where a quote's content starts on *line*, read from *position*, or ``None``.

    ``None`` when no quote marker stands there (at most three spaces in). Each
    marker may take one space after it, and nested markers are read in turn.
    """
    found = None
    while True:
        first = position
        while first < last and first - position < 3 and line[first] == " ":
            first += 1
        if first >= last or line[first] != ">":
            return found
        position = first + 1
        if position < len(line) and line[position] == " ":
            position += 1
        found = position


def _block(
    line: str,
    position: int,
    last: int,
    rule: tuple[int, int] | None,
    *,
    interrupting: bool,
    paragraph: bool,
) -> tuple[str, object, int] | None:
    """The block *line* opens at *position* (its container's column), or ``None``.

    Returns ``(kind, detail, first)``, *first* being where the block's first
    character stands. *last* is where the line's words end and *rule* where a
    thematic break may start (:func:`_rule_span`). *interrupting*: a paragraph
    is open in this container, so only a block that may interrupt one opens
    here. *paragraph*: a paragraph is open in this container or, for a lazy
    line, an inner one, so no indented code opens. ``None`` is paragraph text.
    """
    first = position
    while first < last and line[first] == " ":
        first += 1
    if first >= last:
        return None
    if first - position >= 4:
        return None if paragraph else ("code", None, first)
    if line[first] == ">":
        return ("quote", None, first)
    if _HEADING_RE.match(line, first):
        return ("heading", None, first)
    fence = _FENCE_RE.match(line, first)
    if fence is not None and not (
        fence.group("fence")[0] == "`" and "`" in fence.group("info")
    ):
        return ("fence", (fence.group("fence")[0], len(fence.group("fence"))), first)
    for start, end in _HTML_BLOCKS:
        if start.match(line, first):
            return ("html", end, first)
    if not interrupting and _TAG_LINE_RE.match(line, first):
        return ("html", None, first)
    if interrupting and _UNDERLINE_RE.match(line, first):
        return ("underline", None, first)
    if rule is not None and rule[0] <= first <= rule[1]:
        return ("rule", None, first)
    footnote = _FOOTNOTE_RE.match(line, first)
    if footnote is not None:  # it interrupts a paragraph
        return ("footnote", footnote, first)
    marker = _MARKER_RE.match(line, first)
    if marker is not None and (
        not interrupting
        or (
            marker.end() < last
            and (marker.group("number") is None or int(marker.group("number")) == 1)
        )
    ):
        return ("item", marker, first)
    return None


def _boxes(
    description: str,
) -> tuple[
    list[tuple[bool, str, tuple[str, ...] | None, tuple[str, ...]]],
    list[str],
    list[tuple[bool, str, tuple[str, ...], tuple[str, ...]]],
]:
    """``(ticked, words, doubt, linked)`` of every box GitHub shows, the words of boxes set elsewhere, and the ticked ones GitHub shows there (:func:`_copy`).

    *doubt* is ``None`` for a box GitHub shows with its own words alone, and
    otherwise the words GitHub may show instead (its own words among them
    when what may join them is not known). *linked* holds the words it may
    show with its links read as cmark-gfm reads them (:func:`_links_out`).

    The lines are read as cmark-gfm builds GitHub's pages: list items by the
    column their words start at, with the blocks inside them; footnote
    definitions, whose blocks stand four columns past their container on the
    lines after their own (:data:`_FOOTNOTE_RE`); paragraphs and
    their lazy lines; fences, HTML blocks and headings; and GitHub's task
    list, which takes a box when its item opens, so the box stays when its
    words become a setext heading. A quote is followed only far enough to
    know whether its paragraph takes lazy lines and whether an HTML block in
    it leaves a comment open. An HTML comment GitHub passes on unclosed hides
    what follows up to the next ``-->``; if a quote's comment did, what
    follows is shown inside the quote.

    A box is doubtful when GitHub may hide it, or show it with other words,
    struck through, reversed or folded away. That is so when its words hold
    HTML other than plain tags (:func:`_readings`); when HTML GitHub passes
    on breaks into its words inside its item and shows text or runs on from
    them (in a tight list GitHub shows it right after them); when its item
    holds a comment, a quoted attribute value, a ``<?…?>`` or a
    ``<![CDATA[…]]>`` that a browser may read differently from GitHub; and for
    every box after any of these, after any element that is not safe opens
    anywhere, or after a third shrinking one does (where a browser closes one
    is not followed). Inside a quote the reader keeps no list items: once one
    opens there, a quoted line four spaces or more in makes every box after
    it doubtful, and every quoted line is read for HTML whatever block it
    opens. After any of these, a line that looks like a box inside a fence or
    an HTML block is a doubtful copy of its words, ticked as it reads. A
    ``<?…``, ``<!…`` or tag an HTML block leaves open loses the next element's
    opening tag, so a numbered list or a quote right after it shows its boxes
    as plain ones, each a doubtful copy of its words. A box GitHub ticks only
    for an ``[x]`` later on its line is doubtful, and one it shows that the
    reader cannot place (a line tabulation or form feed before it) is a
    doubtful copy of what follows it. A box that is the name choice is
    doubtful when GitHub shows a name other than the one the reader would
    record (:func:`_plain_name`). The second list holds the boxes in a
    quote, a numbered list, a list inside a numbered item, a footnote or
    indented four spaces or more, the boxes GitHub shows as text (after a
    second marker, or at the end of their line), and lines shown as code that
    look like boxes, which the template never writes. The third holds those
    GitHub shows as boxes, ticked or not.
    """
    text = description[:_MAX_DESCRIPTION].lstrip("\ufeff")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # The elements the description opens anywhere, code and comments included:
    # a closing tag in a box's words may close one (:func:`_breaks`).
    opened = frozenset(
        found.group("name").lower() for found in _OPENING_RE.finditer(text)
    )
    boxes: list[tuple[bool, list[str]]] = []
    elsewhere: list[list[str]] = []
    items: list[int] = []  # the column each open list item's words start at
    empty: list[bool] = []  # whether that item holds nothing yet
    # Whether that item is numbered. A box in a list inside one is set where
    # the template never puts it: HTML in the item (a block element's end tag,
    # a tag or ``<?…`` left open) can end the list early, and the items after
    # it join the numbered list, which GitHub shows numbered.
    numbered: list[bool] = []
    # The box each item opened with, if any: its index, or the words of a
    # copy GitHub shows set elsewhere (the run-on rules below hold for both).
    owners: list[int | list[str] | None] = []
    # An HTML comment or quoted attribute value GitHub passes on unclosed: the
    # closing tags after it are lost in it, so once a browser ends it, what
    # follows can land in the words of a box whose item holds it. A browser
    # ends it where this reader does not follow (a ``-->`` inside other HTML,
    # a quote mark in GitHub's own HTML), so such a box, and every box after
    # it, is doubtful, including the boxes the reader takes as hidden. So is
    # every box after a line the reader cannot tell how GitHub reads.
    left_open = False  # one was left open, or such a line read, before this line
    tainted: dict[int, str] = {}  # box: words GitHub may show with its own
    # Boxes whose item holds such a thing: what follows, up to wherever a
    # browser ends it, may show as their words, so GitHub may show them with
    # any words (:data:`_ANY_WORDS`).
    unknown: set[int] = set()
    # The same for copies set elsewhere, by the identity of their words.
    copy_tainted: dict[int, str] = {}
    copy_unknown: set[int] = set()

    def run_on(inside: list[int | list[str] | None]) -> None:
        """What follows may join the words of the box of each item *inside*, unseen by the reader."""
        for box in inside:
            if isinstance(box, int):
                tainted.setdefault(box, "")
                unknown.add(box)
            elif box is not None:
                copy_tainted.setdefault(id(box), "")
                copy_unknown.add(id(box))

    def unsure() -> None:
        """What follows may not be what the reader reads: every open item's box and every later box are doubtful."""
        nonlocal left_open
        left_open = True
        run_on(owners)

    def read_html(
        html_text: str,
        before: bool,
        inside: list[int | list[str] | None],
        breaks_into: int | list[str] | None = None,
        in_quote: bool = False,
    ) -> bool:
        """Read HTML GitHub passes on; whether a comment is open after it.

        *breaks_into*: the box whose words the block broke into. In a tight
        list GitHub shows the block's own text right after those words, unless
        it opens a block element, so the box is doubtful. *in_quote*: the
        block is in a quote, whose closing tag a comment it leaves open
        swallows.
        """
        nonlocal left_open
        after, closed = _comments_after(html_text, before)
        if (
            breaks_into is not None
            and not before
            and _runs_on(html_text)
            and (not after or _html_text(html_text))
        ):
            # In a tight list GitHub shows the block, and any paragraph after
            # it in the item, right after the box's words. A comment the block
            # leaves open hides what follows it; a later ``-->`` is read below.
            if isinstance(breaks_into, int):
                tainted[breaks_into] = _html_text(html_text)
            else:
                copy_tainted[id(breaks_into)] = _html_text(html_text)
        if closed is not None and quote_state["comment"]:
            # The quote never closed: what follows is shown inside it.
            quote_state["comment"], quote_state["rest"] = False, True
        if after and (closed is not None or not before):  # it opened a comment
            left_open = True
            run_on(inside)
            quote_state["comment"] = quote_state["comment"] or in_quote
        left_in = _left_in_tag(html_text)
        if left_in == "quote":
            # A quoted attribute value runs on to the next such quote mark,
            # wherever GitHub's own HTML puts one: what it hides is not known.
            left_open = True
            run_on(inside)
        bogus = not after and (left_in == "tag" or _bogus_left_open(html_text))
        if bogus and in_quote:
            quote_state["rest"] = True  # it runs to the end of the quote's closing tag
        quote_state["swallow"] = bogus and not in_quote
        return after

    # A comment a quote's HTML block leaves open swallows the quote's closing
    # tag; once a later ``-->`` closes the comment, every box after it is shown
    # inside the quote ("rest"), and so is every box after a ``<?…`` or ``<!…``
    # the quote's HTML block leaves open. Outside a quote, a ``<?…``, ``<!…``
    # or tag an HTML block leaves open swallows the next element's opening tag
    # ("swallow"): a numbered list or a quote right after it shows its boxes
    # as plain ones ("unwrapped"), so each is a doubtful copy of its words.
    quote_state = {
        "comment": False,
        "rest": False,
        "swallow": False,
        "unwrapped": False,
    }
    unwrapped_copies: list[tuple[bool, list[str]]] = []
    # Boxes GitHub shows that the reader cannot place (a line tabulation or
    # form feed before the box), and boxes GitHub shows set where the template
    # never puts them (numbered, indented, in a footnote): never a tick, each
    # a copy of a statement it may show, and a ticked one that is a choice
    # leaves no choice.
    odd_boxes: list[tuple[bool, list[str]]] = []
    shown_elsewhere: list[tuple[bool, list[str]]] = []
    # Once the reader is unsure what follows (``left_open``, ``wrapped``), a
    # line that looks like a box inside a block the reader reads as code or
    # HTML may be one GitHub shows: a doubtful copy, ticked as it reads.
    block_copies: list[tuple[bool, list[str]]] = []

    def copied(line: str) -> None:
        if left_open or wrapped:
            found = _ELSEWHERE_RE.match(line)
            if found is not None:
                block_copies.append(
                    (
                        found.group("mark") in "xX" or _ticks(line),
                        [found.group("label") or ""],
                    )
                )

    paragraph = False  # a paragraph is open in the innermost container
    words: list[str] | None = None  # and it carries a box's words

    def footnotes_off() -> None:
        """A renderer without footnotes reads a definition as more of the open paragraph: the box whose words it carries may show any words after them.

        GitHub turns footnotes on, so the definition interrupts the paragraph;
        the reader takes both readings.
        """
        for index in range(len(boxes) - 1, -1, -1):
            if words is not None and boxes[index][1] is words:
                run_on([index])
                break

    quoted = False  # and it sits in a quote the reader does not follow
    quote_item = False  # a list item has opened in that quote
    fence: tuple[str, int] | None = None  # an open fence: its character and length
    raw: list[str] | None = None  # the lines of an open HTML block
    end: re.Pattern[str] | None = None  # and what ends it (None: a blank line)
    breaks_into: int | list[str] | None = None  # and the box whose words it broke into
    # An HTML block inside a quote: its lines, what ends it, and whether a
    # comment was open before it.
    quote_raw: list[str] | None = None
    quote_end: re.Pattern[str] | None = None
    quote_before = False
    depth_open = 0  # how many items the fence or HTML block sits in
    hidden = False  # a browser is inside an HTML comment GitHub passed on
    shown_before = False  # it was, before the open HTML block
    # Whether the open paragraph has an inline comment still open: one may
    # span its lines, and its ``-->`` ends a comment left open before.
    para_open = False
    raw_open = False  # the same, as a browser ends comments, code spans included

    def read_inline(raw_line: str, continues: bool) -> None:
        """Read a line of a paragraph, once; a complete comment in it ends an open one.

        A ``<?…?>``, ``<![CDATA[…]]>`` or comment a browser ends before GitHub
        does may leave a comment or a tag open in what GitHub passes on: every
        box after it is doubtful, and so is every box whose item is open. HTML
        in a code span counts too.
        """
        nonlocal hidden, para_open, raw_open
        irregular, raw_open = _irregular_comment(raw_line, raw_open and continues)
        if irregular or _ends_early(raw_line):
            unsure()
        para_open, completed = _inline_comments(
            _SPAN_RE.sub("", raw_line), para_open and continues
        )
        if hidden and completed:
            hidden = False
            if quote_state["comment"]:
                quote_state["comment"], quote_state["rest"] = False, True

    # An element that is not safe has opened (_WRAPPING_ELEMENTS), or a
    # bulleted list has ended (_LIST_END_RE).
    wrapped = False
    shrinks = 0  # how many shrinking elements have opened
    footnoted = False  # a footnote definition has opened
    # Since the last blank line: a strikethrough mark (``~``), and a tag
    # :data:`_BLOCK_TAG_RE` finds. Both in one paragraph, a browser may leave
    # the strikethrough open where GitHub closes it, over every later box: so
    # both read as an element that is not safe opening.
    struck_marks = struck_blocks = False
    for line in (row.expandtabs(4) for row in text.split("\n")):
        if line.strip(" "):
            struck_marks = struck_marks or "~" in line
            struck_blocks = struck_blocks or (
                "<" in line and _BLOCK_TAG_RE.search(line) is not None
            )
            wrapped = wrapped or (struck_marks and struck_blocks)
        else:
            struck_marks = struck_blocks = False
        if not wrapped and "<" in line:
            for opening in _OPENING_RE.finditer(line):
                name = opening.group("name").lower()
                shrinks += name in _SHRINKING_ELEMENTS
                if (
                    name in _WRAPPING_ELEMENTS
                    or shrinks > _SHRINKS_ALLOWED
                    # Past the tag filter (``<title/x>``), a browser reads
                    # every line after it as the element's text.
                    or (
                        name in _FILTERED_TAGS
                        and line.startswith("/", opening.end())
                        and not line.startswith("/>", opening.end())
                    )
                ):
                    wrapped = True
                    break
            wrapped = wrapped or _LIST_END_RE.search(line) is not None
        # Where the line's words end. Only spaces (tabs are spaces by now)
        # make a line blank; another kind of space is a character.
        last = len(line.rstrip(" "))
        blank = not last
        rule = _rule_span(line, last)
        indent = len(line) - len(line.lstrip(" "))
        if blank:  # an item that still holds nothing ends at a blank line
            depth = len(items) - (1 if empty and empty[-1] else 0)
        else:
            depth = bisect.bisect_right(items, indent)
        if fence is not None:
            if depth >= depth_open:
                base = items[depth_open - 1] if depth_open else 0
                first = base + len(line[base:]) - len(line[base:].lstrip(" "))
                closing = _FENCE_RE.match(line, first)
                if (
                    first - base <= 3
                    and closing is not None
                    and closing.group("fence")[0] == fence[0]
                    and len(closing.group("fence")) >= fence[1]
                    and not closing.group("info").strip(" \t")
                ):
                    fence = None
                copied(line)
                continue
            fence = None  # the item holding it ended, and the fence with it
        if raw is not None:
            if depth >= depth_open:
                raw.append(line)
                copied(line)
                if not (end.search(line) if end is not None else blank):
                    continue
            hidden = read_html(
                "\n".join(raw), shown_before, owners[:depth_open], breaks_into
            )
            raw, breaks_into = None, None
            if depth >= depth_open:
                continue
        column = items[depth - 1] if depth else 0
        if quote_raw is not None:
            inner = _quote_content(line, column, last)
            if inner is None:  # the quote ends, and the block in it
                hidden = read_html("\n".join(quote_raw), quote_before, [], None, True)
                quote_raw = None
            else:
                quote_raw.append(line[inner:])
                copied(line)
                if (
                    quote_end.search(line, inner)
                    if quote_end is not None
                    else inner >= last
                ):
                    hidden = read_html(
                        "\n".join(quote_raw), quote_before, [], None, True
                    )
                    quote_raw = None
                continue
        if depth < len(items):
            lazy = (
                _block(line, column, last, rule, interrupting=False, paragraph=True)
                if paragraph and not blank
                else ("blank", None, 0)
            )
            if lazy is None:
                if words is not None:  # a lazy line: its paragraph and items stay open
                    words.append(line.strip(" "))
                read_inline(line, True)
                continue
            if lazy[0] == "footnote":
                footnotes_off()
            del items[depth:], empty[depth:], owners[depth:], numbered[depth:]
            paragraph, words, quoted = False, None, False
        if quoted and not blank:
            first = column + len(line[column:]) - len(line[column:].lstrip(" "))
            if first - column > 3 or not line.startswith(">", first):
                # The quote does not go on: the line continues its paragraph
                # lazily, or opens a block outside it, as a line outside an
                # item does. Only a paragraph takes a lazy line.
                if (
                    paragraph
                    and _block(
                        line, column, last, rule, interrupting=False, paragraph=True
                    )
                    is None
                ):
                    if words is not None:
                        words.append(line.strip(" "))
                    read_inline(line, True)
                    continue
                paragraph, words, quoted = False, None, False
        if not blank and items:
            empty[-1] = False
        position = column
        # A footnote definition takes four columns from each line after its
        # own, and its marker and the spaces after it from its own: a block
        # opened after it on its line goes on from its column less the
        # difference.
        shift = 0
        while True:
            if position >= last:
                paragraph, words, quoted = False, None, False
                break
            block = _block(
                line, position, last, rule, interrupting=paragraph, paragraph=paragraph
            )
            if (
                quote_state["unwrapped"]
                and not items
                and position == 0
                and (block is None or block[0] not in ("item", "quote"))
            ):
                quote_state["unwrapped"] = False  # the list or quote has ended
            if block is None:
                if words is not None:
                    words.append(line[position:].strip(" "))
                read_inline(line[position:], paragraph)
                paragraph = True
                break
            kind, detail, first = block
            if quote_state["swallow"]:
                quote_state["swallow"] = False
                quote_state["unwrapped"] = kind == "quote" or (
                    kind == "item"
                    and isinstance(detail, re.Match)
                    and detail.group("number") is not None
                )
            was_quoted, quoted = quoted, kind == "quote"
            if kind == "item":
                marker = detail
                assert isinstance(marker, re.Match)
                after = marker.end()
                gap = 0
                while after + gap < last and line[after + gap] == " ":
                    gap += 1
                filled = after < last
                start = after + gap if filled and gap <= 4 else after + 1
                items.append(start - shift)
                empty.append(not filled)
                owners.append(None)
                numbered.append(marker.group("number") is not None)
                opens = filled and gap <= 4  # the item's words start on this line
                task = _TASK_RE.match(line, start) if opens else None
                # GitHub's task list reads the whole line (_TASKLIST_RE), ticks
                # the box when ``[x]`` or ``[X]`` stands anywhere on it, and
                # takes its words from three columns after the item's start.
                listed = _TASKLIST_RE.match(line) if opens else None
                if listed is not None and listed.end() - 4 != start:
                    # A line tabulation or form feed before the box: GitHub
                    # shows a box whose words the reader cannot place, a
                    # doubtful copy of what follows.
                    words = [line[start + 3 :]]
                    odd_boxes.append((_ticks(line), words))
                    owners[-1] = words
                    read_inline(line[start:], False)
                    paragraph = True
                    break
                if task is not None:
                    label = task.group("label") or ""
                    words = [label]
                    ticked = listed is not None and _ticks(line)
                    # A box GitHub shows as text (after a second marker, or at
                    # the end of its line), a numbered box, one in a list
                    # inside a numbered item, or one indented four spaces or
                    # more (every box in a footnote is), is set where the
                    # template never puts it. A box the reader takes as hidden
                    # in a comment is still read: a browser may end that
                    # comment earlier (at ``--!>``), and every box after a
                    # comment left open is doubtful.
                    if listed is None:
                        elsewhere.append(words)
                    elif (
                        quote_state["unwrapped"]
                        and marker.group("number") is not None
                        and first <= 3
                    ):
                        unwrapped_copies.append((ticked, words))
                        owners[-1] = words
                    elif any(numbered) or first > 3 or quote_state["rest"]:
                        elsewhere.append(words)
                        shown_elsewhere.append((ticked, words))
                        owners[-1] = words
                    else:
                        boxes.append((ticked, words))
                        owners[-1] = len(boxes) - 1
                        # Struck through, reversed or folded away on GitHub,
                        # or after a comment or tag left open, which can hide
                        # it; or ticked only by an ``[x]`` later on its line,
                        # which another task list reader may not tick.
                        if (
                            wrapped
                            or left_open
                            or (ticked and task.group("mark") == " ")
                        ):
                            tainted.setdefault(len(boxes) - 1, "")
                    read_inline(line[start:], False)
                    # A box with nothing after it on its line opens no
                    # paragraph: only a line indented into its item gives it
                    # words, never a lazy one.
                    paragraph = listed is None or bool(label.strip(" "))
                    break
                paragraph, words = False, None
                position = start
                continue
            if kind == "footnote":
                # GitHub shows its boxes at the end of the description, each
                # on a line four columns in or more (a box on the definition's
                # own line is text): set where the template never puts them.
                assert isinstance(detail, re.Match)
                if paragraph:
                    footnotes_off()
                footnoted = True
                content = detail.end()
                while content < last and line[content] == " ":
                    content += 1
                items.append(position - shift + 4)
                empty.append(False)  # a blank line never ends it
                owners.append(None)
                numbered.append(False)
                shift += content - (position + 4)
                paragraph, words = False, None
                position = content
                continue
            if kind == "quote":
                moved = _ELSEWHERE_RE.match(line)
                words = None if moved is None else [moved.group("label") or ""]
                if words is not None:  # GitHub shows a quoted box as text
                    if quote_state["unwrapped"]:
                        unwrapped_copies.append((False, words))
                    else:
                        elsewhere.append(words)
                inner = _quote_content(line, first, last)
                lead = inner
                while lead is not None and lead < last and line[lead] == " ":
                    lead += 1
                quote_item = quote_item and was_quoted
                if quote_item and lead is not None and inner is not None:
                    if lead - inner >= 4:
                        # The reader keeps no list items inside a quote, so
                        # once one opens it cannot tell whether GitHub reads
                        # words four spaces or more in as code or as the
                        # item's words and HTML.
                        unsure()
                within = (
                    None
                    if inner is None
                    else _block(
                        line,
                        inner,
                        last,
                        rule,
                        interrupting=False,
                        paragraph=paragraph and was_quoted,
                    )
                )
                if within is not None and within[0] == "footnote":
                    # GitHub moves it, and whatever it holds, out of the quote
                    # to the end of the description, and draws no box on a
                    # quoted line: the quote reads it as a paragraph's words.
                    within = None
                # The quote's words are read inline, a comment closing in them
                # included, whatever block they open, since the reader may
                # take a block GitHub reads as a paragraph's words; and only
                # words in a paragraph take a lazy line after the quote.
                quote_text = within is None or within[0] == "item"
                if within is not None and within[0] == "item":
                    quote_item = True
                    assert isinstance(within[1], re.Match)
                    gap = 0
                    while (
                        within[1].end() + gap < last
                        and line[within[1].end() + gap] == " "
                    ):
                        gap += 1
                    quote_text = within[1].end() < last and gap <= 4
                if within is not None and within[0] == "html":
                    # An HTML block in the quote, which matters for a comment
                    # it leaves open.
                    assert within[1] is None or isinstance(within[1], re.Pattern)
                    quote_end = within[1]
                    quote_raw, quote_before = [line[within[2] :]], hidden
                    if quote_end is not None and quote_end.search(line, within[2]):
                        hidden = read_html(quote_raw[0], quote_before, [], None, True)
                        quote_raw = None
                if inner is not None:
                    read_inline(line[inner:], paragraph and was_quoted)
                paragraph = quote_text
                break
            if kind == "code":
                moved = _ELSEWHERE_RE.match(line)
                if moved is not None:
                    elsewhere.append([moved.group("label") or ""])
            elif kind == "fence":
                assert isinstance(detail, tuple)
                fence, depth_open = detail, len(items)
            elif kind == "html":
                assert detail is None or isinstance(detail, re.Pattern)
                end, depth_open, shown_before = detail, len(items), hidden
                raw = [line[first:]]
                # The words of the item's own box, still open: the block breaks
                # into them.
                owner = owners[-1] if owners else None
                breaks_into = (
                    owner
                    if words is not None
                    and (
                        owner is words
                        or (isinstance(owner, int) and boxes[owner][1] is words)
                    )
                    else None
                )
                if end is not None and end.search(line, first):
                    hidden = read_html(raw[0], hidden, owners, breaks_into)
                    raw, breaks_into = None, None
            elif kind == "heading":
                read_inline(line[first:], False)
            # A heading, a rule or an underline ends the paragraph; a box keeps
            # the words it has.
            paragraph, words = False, None
            break
    if raw is not None:  # an HTML block open at the end
        read_html("\n".join(raw), shown_before, owners[:depth_open], breaks_into)
    if footnoted:  # GitHub shows its boxes inside a section it opens
        opened |= {"section"}
    read: list[tuple[bool, str, tuple[str, ...] | None, tuple[str, ...]]] = []
    for index, (ticked, parts) in enumerate(boxes):
        label = " ".join(parts)
        rendered, holds_html, bare = _readings(label, opened)
        shown = list(bare) if holds_html else []
        linked = list(_links_out(label, (False, True) if holds_html else False, opened))
        shown, linked = _run_on_apart(shown, linked)
        if index in tainted:
            shown += [
                _words(each + " " + tainted[index]) for each in (rendered, *shown)
            ]
            linked += [_words(each + " " + tainted[index]) for each in linked]
        if not shown and _named(rendered) and not _plain_name(parts):
            # GitHub shows a name other than the one the reader would record.
            shown = [rendered]
        if index in unknown:
            shown.append(_runs_on_from(label))
        read.append((ticked, rendered, tuple(shown) or None, tuple(linked)))

    def copy_of(
        ticked: bool, parts: list[str]
    ) -> tuple[bool, str, tuple[str, ...], tuple[str, ...]]:
        """:func:`_copy`, with what may join its words as for a box above."""
        mark, rendered, shown, linked = _copy(ticked, parts, opened)
        more = copy_tainted.get(id(parts))
        if more is not None:
            shown += tuple(_words(each + " " + more) for each in (rendered, *shown))
            linked += tuple(_words(each + " " + more) for each in linked)
        if id(parts) in copy_unknown:
            shown += (_runs_on_from(" ".join(parts)),)
        return mark, rendered, shown, linked

    read += [
        copy_of(ticked, parts)
        for ticked, parts in (*unwrapped_copies, *block_copies, *odd_boxes)
    ]
    moved_words = [_rendered(" ".join(parts)) for parts in elsewhere]
    placed = [
        copy
        for ticked, parts in shown_elsewhere
        if (copy := copy_of(ticked, parts))[1] or any(copy[2]) or copy[3]
    ]
    return (
        [box for box in read if box[1] or any(box[2] or ()) or box[3]],
        [words for words in moved_words if words],
        placed,
    )


#: What may change how the words after it show: an escape, a character
#: reference, inline HTML, a link or an image, a code span, emphasis, a
#: strikethrough, math or an emoji code.
_ACTIVE_RE = re.compile(r"[\\&<\[\]!`*_~$:]", re.ASCII)


def _runs_on_from(label: str) -> str:
    """A box's words that may run on into any words: :data:`_ANY_WORDS`, then the words GitHub shows for sure at their start.

    Those are the words before anything that may change how what follows
    shows (:data:`_ACTIVE_RE`), and none when a direction control stands
    among them.
    """
    found = _ACTIVE_RE.search(label)
    start = label if found is None else label[: found.start()]
    if not _DIRECTION_CONTROLS.isdisjoint(start):
        start = ""
    return _ANY_WORDS + _words(start)


def _starts(key: str, known: str) -> bool:
    """Whether a box's *key* may show as the start of the *known* one (:func:`_pattern`, cut short)."""
    reach = {0}
    for letter in known:
        if len(key) in reach:
            return True
        following: set[int] = set()
        for at in reach:
            if key[at] in (letter, _ANY):
                following.add(at + 1)
            if letter in _PAIRS and key[at] in (_PAIRS[letter][0], _ANY):
                if at + 1 == len(key):
                    return True  # the pair is cut short
                if key[at + 1] in (_PAIRS[letter][1], _ANY):
                    following.add(at + 2)
        if not following:
            return False
        reach = following
    return len(key) in reach


def _key_in(text: str, keys: dict[str, str] | None) -> str:
    """:func:`_key` of *text*, kept in *keys* (one reading's memo) when given."""
    if keys is None:
        return _key(text)
    found = keys.get(text)
    if found is None:
        found = keys[text] = _key(text)
    return found


def _runs_into(start: str, known: str, keys: dict[str, str] | None = None) -> bool:
    """Whether a box that shows *start* and then any words may show as *known*, case and lookalikes aside (*keys*: :func:`_key_in`)."""
    return known.casefold().startswith(start.casefold()) or _starts(
        _key_in(start, keys), _key_in(known, keys)
    )


def _open_choice(
    start: str,
    choices: tuple[str, ...],
    prefixed: int | None,
    keys: dict[str, str] | None = None,
) -> bool:
    """Whether a box that shows *start* and then any words may show as one of *choices* (:func:`_choice`)."""
    for index, choice in enumerate(choices):
        if index == prefixed:
            # Its opening words, or more: what follows them may be any name.
            if (
                _runs_into(start, _NAME_PREFIX, keys)
                or _NAME_PATTERN.match(_key_in(start, keys)) is not None
            ):
                return True
        elif _runs_into(start, _words(choice), keys):
            return True
    return False


def _copy(
    ticked: bool, parts: list[str], opened: frozenset[str] = frozenset()
) -> tuple[bool, str, tuple[str, ...], tuple[str, ...]]:
    """A doubtful copy of a box's words, ``(ticked, words, doubt, linked)``, read as every box is: every form GitHub may show among them."""
    label = " ".join(parts)
    rendered, holds_html, bare = _readings(label, opened)
    if holds_html:
        shown, more = _run_on_apart(
            [rendered, *bare], list(_links_out(label, (False, True), opened))
        )
        return ticked, rendered, tuple(shown), tuple(more)
    return ticked, rendered, (rendered,), _links_out(label, False, opened)


def _run_on_apart(shown: list[str], linked: list[str]) -> tuple[list[str], list[str]]:
    """*shown* with the forms in *linked* that run on into any words (:data:`_ANY_WORDS`), which only the doubtful forms are read for, and *linked* without them."""
    shown = shown + [
        each for each in linked if each.startswith(_ANY_WORDS) and each not in shown
    ]
    return shown, [each for each in linked if not each.startswith(_ANY_WORDS)]


def _named(words: str) -> bool:
    """Whether *words* are the name choice as the template gives it.

    Its opening words (case aside), then one code span or words without a
    backtick, and nothing after: GitHub shows every word after the code
    span, and the reader records only the code span.
    """
    if not words.casefold().startswith(_NAME_PREFIX):
        return False
    rest = words.split(":", 1)[1].strip(" ")
    return "`" not in rest or (
        rest.startswith("`") and rest.endswith("`") and rest.count("`") == 2
    )


def _choice(words: str, choices: tuple[str, ...], prefixed: int | None) -> int | None:
    """Which of *choices* a box's *words* are (case aside), by position, if any."""
    folded = words.casefold()
    for index, choice in enumerate(choices):
        if folded == _words(choice).casefold() or (index == prefixed and _named(words)):
            return index
    return None


def _one(
    boxes: list[tuple[bool, str]],
    choices: tuple[str, ...],
    *,
    prefixed: int | None = None,
    doubtful: list[tuple[bool, str, tuple[str, ...]]] | None = None,
    keys: dict[str, str] | None = None,
) -> tuple[int | None, list[str]]:
    """The one choice ticked, by position, and the words of the ticked boxes that matched.

    A ticked *doubtful* box that is a choice, by its own words or any words
    GitHub may show, leaves none: GitHub may show it ticked too.
    """
    ticked = [
        (index, words)
        for mark, words in boxes
        if mark and (index := _choice(words, choices, prefixed)) is not None
    ]
    if any(
        mark
        and any(
            _open_choice(each[len(_ANY_WORDS) :], choices, prefixed, keys)
            if each.startswith(_ANY_WORDS)
            else _choice(each, choices, prefixed) is not None
            for each in (words, *shown)
        )
        for mark, words, shown in doubtful or ()
    ):
        return None, [words for _, words in ticked]
    if len({index for index, _ in ticked}) != 1 or len(ticked) != 1:
        return None, [words for _, words in ticked]
    return ticked[0][0], [ticked[0][1]]


def _typed_name(words: str) -> str | None:
    """The name typed on the name choice: its code span, or the words after the colon."""
    span = _CODE_SPAN_RE.search(words)
    typed = span.group(1) if span else words.split(":", 1)[1] if ":" in words else ""
    typed = unicodedata.normalize("NFC", typed.strip())
    return None if typed in ("", NAME_PLACEHOLDER) else typed


#: The Required statements as :func:`_words` gives them, and the choices
#: other than the name choice, case folded.
_STATEMENT_WORDS = frozenset(_words(statement) for statement in REQUIRED.values())
_CHOICE_WORDS = frozenset(
    _words(choice).casefold() for choice in (*RELATIONSHIPS, *CREDITS[:2])
)


def _known(words: str) -> bool:
    """A Required statement word for word, a choice (case aside) or the name choice."""
    return (
        _named(words) or words in _STATEMENT_WORDS or words.casefold() in _CHOICE_WORDS
    )


#: Every statement and choice the reader knows, each with its :func:`_key`.
_KNOWN_KEYS: tuple[tuple[str, str], ...] = tuple(
    (text, _key(text))
    for text in (
        *(_words(statement) for statement in REQUIRED.values()),
        *RELATIONSHIPS,
        *CREDITS[:2],
    )
)
#: Every key that may show as one of :data:`_KNOWN_KEYS` in its order: a
#: key it does not match is compared with none of them (:func:`_same`).
_ANY_KNOWN = re.compile(
    "|".join(_pattern(known_key).pattern for _, known_key in _KNOWN_KEYS), re.ASCII
)
_NAME_KEY = _key(_NAME_PREFIX)
_NAME_PATTERN = _pattern(_NAME_KEY)


def _alike(texts: tuple[str, ...], forms: tuple[str, ...] = ()) -> tuple[str, ...]:
    """The statements and choices any of *texts* may show as on GitHub's page, though not word for word.

    The name choice counts by its opening words, and so does a name choice
    with words after its code span. Words in another script are never alike:
    only a letter that may look like an ASCII one (:func:`_key`) matches.
    *forms*: other words the box may show (:func:`_links_out`), each alike
    even when word for word.
    """
    found: list[str] = []
    own = set(texts)
    for text in dict.fromkeys((*texts, *forms)):
        if text in own and _known(text):
            continue
        reordered = not _DIRECTION_CONTROLS.isdisjoint(text)
        # A name typed in any script may follow the opening words, so a
        # reordered name choice is found by those words' letters alone; a
        # direction mark beside letters of another script reorders whole
        # words, not letters.
        letters_move = not _REORDERING_CONTROLS.isdisjoint(text)
        for key in _keys(text):
            for known, known_key in (
                _KNOWN_KEYS if reordered or _ANY_KNOWN.fullmatch(key) else ()
            ):
                if known not in found and _same(key, known_key, reordered):
                    found.append(known)
            if CREDITS[2] in found:
                continue
            named = _NAME_PATTERN.match(key) is not None
            if not named and reordered:
                # The opening words' letters, a lookalike filling any gap;
                # the name's own letters may be anything.
                missing = Counter(_expanded(_NAME_KEY)) - Counter(
                    _expanded(key.replace(_ANY, ""))
                )
                fewest = sum(missing.values()) - min(missing["r"], missing["n"])
                fewest -= missing["v"] // 2
                named = (letters_move or key.isascii()) and fewest <= key.count(_ANY)
            if named:
                found.append(CREDITS[2])
    return tuple(found)


def _closest(words: str, matchers: dict[str, difflib.SequenceMatcher]) -> str | None:
    """The Required field whose statement *words* rewords, if any is close enough."""
    scores: dict[str, float] = {}
    for field, matcher in matchers.items():
        matcher.set_seq1(words.casefold())
        # Both quick ratios bound the real one from above, so a box they rule
        # out costs no full comparison.
        if (
            matcher.real_quick_ratio() >= _REWORDED
            and matcher.quick_ratio() >= _REWORDED
        ):
            scores[field] = matcher.ratio()
    if not scores:
        return None
    field = max(scores, key=scores.__getitem__)
    return field if scores[field] >= _REWORDED else None


def _line_numbers(numbers: list[int]) -> str:
    """``line 3``, ``lines 3 and 7`` or ``lines 3, 7, 12 and 5 more``."""
    named = [str(number) for number in numbers[:_MOST_REFUSED_LINES]]
    more = len(numbers) - len(named)
    if more:
        named.append(f"{more} more")
    if len(named) == 1:
        return f"line {named[0]}"
    return f"lines {', '.join(named[:-1])} and {named[-1]}"


def _refusals(description: str) -> tuple[str, ...]:
    """One problem for each of :data:`_REFUSED` that *description* holds anywhere.

    Each names the character, the lines it is on (line endings as GitHub
    reads them) and what to remove. Nothing from the description is printed.
    The whole description is searched, in one pass per character.
    """
    problems: list[str] = []
    lines: list[str] | None = None
    for characters, name, reason, remedy in _REFUSED:
        if characters not in description:
            continue
        if lines is None:
            lines = _LINE_END_RE.split(description)
        numbers = [number for number, line in enumerate(lines, 1) if characters in line]
        problems.append(
            f"The pull request description has {name} on {_line_numbers(numbers)}. "
            f"A description with one is not read, because {reason}. {remedy}, keep "
            "the declarations as the pull request template gives them and save the "
            "description again."
        )
    return tuple(problems)


def read_declarations(description: str | None) -> Declarations:
    """Read the declarations a pull request *description* carries.

    A description that holds ``<`` or ``[^`` is refused first
    (:func:`_refusals`): nothing in it is read, no box counts and no choice is
    recorded. Any other description is read by :func:`_read`.
    """
    text = description or ""
    refused = _refusals(text)
    if refused:
        return Declarations(
            ticked={field: False for field in REQUIRED},
            relationship=None,
            credit=None,
            consent_version=consent_version(),
            problems=refused,
            notes=(),
            missing_block=False,
        )
    return _read(text)


def _read(description: str) -> Declarations:
    """Read the declarations *description* carries, as GitHub renders it.

    The reader behind the refusal in :func:`read_declarations`. It reads any
    description, one with HTML or footnotes too, by the rules in the module
    docstring.
    """
    read, elsewhere, placed = _boxes(description)
    # A doubtful box (:func:`_boxes`) is a copy of its own words and of the
    # words GitHub may show instead, never a tick.
    boxes = [(mark, words) for mark, words, doubt, _ in read if doubt is None]
    doubted = [
        (mark, words, shown) for mark, words, shown, _ in read if shown is not None
    ]
    doubtful = [(words, doubt) for _, words, doubt in doubted]
    # A box whose words GitHub may show as a statement or a choice, though not
    # word for word (:func:`_alike`), is a copy of it, never a tick.
    near = [
        (mark, words, shown or (), lookalike)
        for mark, words, shown, linked in read
        if (
            lookalike := _alike(
                (
                    words,
                    *(each for each in shown or () if not each.startswith(_ANY_WORDS)),
                ),
                linked,
            )
        )
    ]
    # A box GitHub shows set where the template never puts it, ticked or
    # not, is a copy of its words and of every form GitHub may show; one
    # ticked may show a choice ticked too.
    placed_near = [
        (mark, words, shown, lookalike)
        for mark, words, shown, linked in placed
        if (
            lookalike := _alike(
                (words, *(each for each in shown if not each.startswith(_ANY_WORDS))),
                linked,
            )
        )
    ]
    problems: list[str] = []
    notes: list[str] = []
    ticked: dict[str, bool] = {}
    # The lookalike keys of the words compared below, made once per reading.
    keys: dict[str, str] = {}

    matchers = {
        field: difflib.SequenceMatcher(None, "", statement.casefold())
        for field, statement in REQUIRED.items()
    }
    unknown = [words for _, words in boxes if not _known(words)] + [
        words for words, _ in doubtful if not _known(words)
    ]
    reworded: dict[str, str] = {}
    for words in unknown[:_MAX_COMPARED]:
        field = _closest(words, matchers)
        if field is not None and field not in reworded:
            reworded[field] = words
    moved: dict[str, str] = {}
    for words in elsewhere[:_MAX_COMPARED]:
        field = _closest(words, matchers)
        if field is not None and field not in moved:
            moved[field] = words

    found_any = (
        any(_known(words) for _, words in boxes)
        or any(_known(words) for words, _ in doubtful)
        or bool(reworded)
        or bool(moved)
        or bool(near)
    )
    if not found_any:
        return Declarations(
            ticked={field: False for field in REQUIRED},
            relationship=None,
            credit=None,
            consent_version=consent_version(),
            problems=(
                "The pull request description has none of the declarations. Paste the "
                "block from the pull request template into it (the review check prints "
                "it too) and tick its boxes.",
            ),
            notes=(),
            missing_block=True,
        )

    def runs_into(known: str, shown: tuple[str, ...]) -> bool:
        return any(
            each.startswith(_ANY_WORDS)
            and _runs_into(each[len(_ANY_WORDS) :], known, keys)
            for each in shown
        )

    for field, statement in REQUIRED.items():
        known = _words(statement)
        marks = [mark for mark, words in boxes if words == known]
        set_elsewhere = sum(words == known for _, words, _, _ in placed)
        doubts = sum(
            known in (words, *shown) or runs_into(known, shown)
            for words, shown in doubtful
        ) + sum(
            words != known and (known in shown or runs_into(known, shown))
            for _, words, shown, _ in placed
        )
        # A box whose words may run on into the statement is counted above.
        alike = [
            words
            for _, words, shown, texts in (*near, *placed_near)
            if known in texts
            and known not in (words, *shown)
            and not runs_into(known, shown)
        ]
        copies = len(marks) + set_elsewhere + doubts + len(alike)
        ticked[field] = len(marks) == 1 and marks[0] and copies == 1
        if copies > 1 and doubts:
            # One of the copies may be a box GitHub shows with these words only
            # because of HTML in or above it: say so, since the reviewer may
            # have written the statement once.
            problems.append(
                f"Required: the box '{statement}' appears {copies} times, counting "
                "boxes that HTML in or above them can make GitHub show with these "
                "words; keep it once, remove that HTML and tick it"
            )
        elif copies > 1:
            problems.append(
                f"Required: the box '{statement}' appears {copies} times; "
                "keep it once and tick it"
            )
        elif doubts:
            problems.append(
                f"Required: HTML in or above the box '{statement}' can make GitHub hide "
                "it, or show it with other words, struck through, reversed or folded "
                "away; remove that HTML and tick the box"
            )
        elif field in moved and not marks:
            problems.append(
                f"Required: the box '{statement}' is quoted, numbered or indented, where "
                "the pull request template never puts it; keep the block as the pull "
                "request template gives it and tick the box there"
            )
        elif (field in reworded or alike) and not marks:
            problems.append(
                f"Required: the box '{statement}' was reworded (it reads "
                f"{code_span(_visible(alike[0] if alike else reworded[field]))}); put "
                "back its words and tick it"
            )
        elif not marks:
            problems.append(
                f"Required: the box '{statement}' is missing; copy it back from the "
                "pull request template and tick it"
            )
        elif not marks[0]:
            problems.append(f"Required: the box '{statement}' is not ticked")

    # A ticked box GitHub shows set elsewhere, or one alike a choice, may show
    # that choice ticked too.
    doubted += [(mark, words, shown) for mark, words, shown, _ in placed]
    doubted += [(mark, words, texts) for mark, words, _, texts in (*near, *placed_near)]
    relationship, _ = _one(boxes, RELATIONSHIPS, doubtful=doubted, keys=keys)
    if relationship is None:
        notes.append(
            "the relationship boxes in the pull request description do not tick "
            "exactly one: recorded at the 'contributor' rung, the safe default; ask in "
            "the reply"
        )
    choice, matched = _one(boxes, CREDITS, prefixed=2, doubtful=doubted, keys=keys)
    credit: tuple[str, str | None] | None = None
    if choice is not None and CREDIT_KEYS[choice] == "name":
        name = _typed_name(matched[0])
        credit = None if name is None else ("name", name)
    elif choice is not None:
        credit = (CREDIT_KEYS[choice], None)
    if credit is None:
        notes.append(
            "the credit boxes in the pull request description do not tick exactly one "
            "(or the name choice names no name): recorded as 'anonymous', the default; "
            "ask in the reply"
        )

    return Declarations(
        ticked=ticked,
        relationship=relationship,
        credit=credit,
        consent_version=consent_version(),
        problems=tuple(problems),
        notes=tuple(notes),
        missing_block=False,
    )


def editor_problems(editor: str | None, author: str) -> list[str]:
    """A description counts only as its author saved it last (logins compare case-insensitively).

    *editor* is ``None`` or empty when the last edit has no account GitHub can
    name (it names none once that account is deleted): refused, as an edit by
    someone else is.
    """
    if not editor:
        return [
            "The pull request description's last editor is unknown (GitHub names no "
            "account for the last edit), so it cannot be read as "
            f"{code_span(author)}'s declarations: {code_span(author)}, edit the "
            "description and save it again."
        ]
    if editor.casefold() != author.casefold():
        return [
            f"The pull request description was last edited by {code_span(editor)}, "
            f"not by {code_span(author)}, who opened the pull request. The declarations "
            f"count only as the author saved them: {code_span(author)}, edit the "
            "description and save it again."
        ]
    return []
