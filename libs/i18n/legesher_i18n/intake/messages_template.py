"""The messages review template: one pack's error messages, laid out for review.

A pack's ``messages`` section carries its sentences for Python's error
messages and traceback lines (``legesher_i18n.pack_messages``). The messages
review template shows each English message beside the pack's sentence, with a
Response sign to give, room for the reviewer's own sentence and a Comments
column. It is generated beside the pack as ``MESSAGES.md`` and follows the
words review template (``REFERENCE.md``, ``review_template``) in shape, with
its own hidden first line::

    <!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-ar
         pack_version=0.0.8 python=3.15 code=ar bcp47=ar digest=0123456789ab -->

What the file holds, in order:

* a checklist for the reviewer;
* "The names in braces": every ``{name}`` the messages carry, what Python puts
  there, examples and how many messages use it. The catalog has no description
  for a name, so those sentences come from ``messages_review.json`` beside this
  module;
* "Punctuation": the sentence marks the English messages use beside the marks
  the pack's sentences use, worked out from the sentences themselves
  (:func:`sentence_marks`);
* "How to answer": the five Response signs the words review uses
  (``review_parser.RESPONSES``), described for a sentence;
* "Right to left", for a right-to-left language only;
* one table per group of messages (``groups`` in ``messages_review.json``).

Rules a reader of the file can rely on:

* A message is listed when its English wording has words of its own and the
  pack carries a sentence for that wording that passes the join rules an
  install applies (``pack_messages.entry_problem``). A message whose English is
  empty or is only a name in braces has nothing to review and is left out.
* A key with two wordings (a later Python reworded it) has one row per
  wording; ``Applies to`` says which Python versions print each.
* Sentences are plain text, byte for byte as the catalog and the pack store
  them. A sentence Markdown would alter is written as a code span instead
  (:func:`sentence_cell`); :func:`read_sentence_cell` reads either form back.
* For a right-to-left language (the registry's ``rtl`` flag) every sentence in
  that language sits inside ``<div dir="rtl">``, its columns are right-aligned
  and the answer cell starts as an empty pair.
* The digest covers every listed row: key, both version bounds, the English
  wording and its names in braces, the pack's sentence, its ``src`` and its
  status. A change to any of them changes the digest.

The module is pure: the caller supplies the pack's version files as parsed
YAML, so the same code renders in the generator, in a test and in a check.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from legesher_i18n.intake.review_parser import (
    DESCRIPTORS,
    FLAG_HASHTAGS,
    RESPONSES,
    UNANSWERED,
)
from legesher_i18n.intake.review_template import (
    ReviewTemplateError,
    code_span,
    messages_review_file_name,
    review_folder,
)
from legesher_i18n.language_registry import LANGUAGE_METADATA
from legesher_i18n.messages import SEED_DIR
from legesher_i18n.pack_messages import (
    DEFAULT_STATUS,
    MESSAGES_SECTION,
    PLACEHOLDER,
    entry_problem,
)

__all__ = [
    "FORMAT_VERSION",
    "METADATA_PREFIX",
    "READ_FORMATS",
    "REVIEW_TEXT_PATH",
    "EnglishMessage",
    "MessageRow",
    "MessagesTemplateMetadata",
    "MessagesView",
    "Placeholder",
    "applies_to",
    "build_messages_view",
    "english_messages",
    "group_of",
    "load_review_text",
    "needs_code_span",
    "parse_metadata_line",
    "placeholder_slots",
    "read_sentence_cell",
    "render_messages_template",
    "render_metadata_line",
    "reviewable",
    "sentence_cell",
    "sentence_marks",
]

#: Bumped only on a deliberate change to the template's shape.
FORMAT_VERSION = 1

#: The formats a messages review file may carry.
READ_FORMATS = (1,)

METADATA_PREFIX = "legesher-messages-review-template"

#: Descriptions of the names in braces, and the table groups.
REVIEW_TEXT_PATH = Path(__file__).with_name("messages_review.json")

IN_YOUR_LANGUAGE_URL = "https://github.com/legesher/in-your-language"

#: The column a reviewer writes their own sentence in.
OWN_COLUMN = "Your translation"

#: What a right-to-left sentence is wrapped in, and what the answer cell of a
#: right-to-left file starts as. GitHub keeps ``<div dir>`` inside a table
#: cell; a cell has no direction of its own.
RTL_OPEN = '<div dir="rtl">'
RTL_CLOSE = "</div>"
RTL_EMPTY = f"{RTL_OPEN} {RTL_CLOSE}"

_FIELDS = ("format", "pack", "pack_version", "python", "code", "bcp47", "digest")
_LINE_RE = re.compile(
    rf"^<!--\s*{re.escape(METADATA_PREFIX)}\s+(?P<body>.*?)\s*-->\s*$"
)
_PAIR_RE = re.compile(r"(?P<key>[a-z_0-9]+)=(?P<value>\S+)")


@dataclass(frozen=True)
class MessagesTemplateMetadata:
    """The values stamped on a messages template's first line."""

    format: int
    pack: str
    pack_version: str
    python: str
    code: str
    bcp47: str
    digest: str

    @property
    def kit_version(self) -> str:
        """The ``kit_version`` of a review made from this template."""
        return (
            f"messages-md/format-{self.format}/{self.pack}@{self.pack_version}"
            f"+py{self.python}#{self.digest}"
        )


def render_metadata_line(meta: MessagesTemplateMetadata) -> str:
    """The HTML comment that opens a messages template, without a newline."""
    pairs = " ".join(f"{name}={getattr(meta, name)}" for name in _FIELDS)
    return f"<!-- {METADATA_PREFIX} {pairs} -->"


def parse_metadata_line(text: str) -> MessagesTemplateMetadata:
    """Read the metadata line from the first line of *text*.

    Raises:
        ReviewTemplateError: when the first line is not a messages metadata
            line, a field is missing or repeated, or the format is one this
            code does not read. The message names the offender.
    """
    first_line = text.lstrip("\ufeff").split("\n", 1)[0]
    match = _LINE_RE.match(first_line)
    if match is None:
        raise ReviewTemplateError(
            f"the first line is not a {METADATA_PREFIX} metadata line: "
            f"{code_span(first_line)}"
        )
    pairs = [
        (m.group("key"), m.group("value"))
        for m in _PAIR_RE.finditer(match.group("body"))
    ]
    keys = [key for key, _ in pairs]
    repeated = sorted({key for key in keys if keys.count(key) > 1})
    if repeated:
        raise ReviewTemplateError(
            f"metadata line repeats {', '.join(repeated)}: {code_span(first_line)}"
        )
    values = dict(pairs)
    missing = [name for name in _FIELDS if name not in values]
    if missing:
        raise ReviewTemplateError(
            f"metadata line is missing {', '.join(missing)}: {code_span(first_line)}"
        )
    readable = {str(version): version for version in READ_FORMATS}
    if values["format"] not in readable:
        raise ReviewTemplateError(
            f"metadata line says format={values['format']}; this code reads "
            + " and ".join(f"format={version}" for version in READ_FORMATS)
        )
    return MessagesTemplateMetadata(
        format=readable[values["format"]],
        pack=values["pack"],
        pack_version=values["pack_version"],
        python=values["python"],
        code=values["code"],
        bcp47=values["bcp47"],
        digest=values["digest"],
    )


# ---------------------------------------------------------------------------
# The English side
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Placeholder:
    """One name in braces, as the catalog declares it."""

    name: str
    example: str
    kind: str | None


@dataclass(frozen=True)
class EnglishMessage:
    """One wording of one message, from the English catalog."""

    key: str
    template: str
    version_added: str
    version_removed: str | None
    placeholders: tuple[Placeholder, ...]


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def english_messages(
    implementation: str = "cpython", seed_dir: Path = SEED_DIR
) -> tuple[EnglishMessage, ...]:
    """Every wording in the English catalog for *implementation*, in file order.

    Reads the seed files the installed catalog reads
    (``legesher_i18n.messages``), by the same rule: a template with no matcher
    is not part of the catalog, and a template's own ``version_added``
    overrides the file's.
    """
    found: list[EnglishMessage] = []
    for path in sorted(seed_dir.glob("*.json")):
        seed = json.loads(path.read_text(encoding="utf-8"))
        if seed.get("implementation") != implementation:
            continue
        for template in seed.get("templates", []):
            if template.get("matcher") is None:
                continue
            found.append(
                EnglishMessage(
                    key=template["key"],
                    template=template["template_en"],
                    version_added=str(
                        template.get("version_added", seed.get("version_added"))
                    ),
                    version_removed=template.get("version_removed"),
                    placeholders=tuple(
                        Placeholder(
                            name=declared["name"],
                            example=str(declared.get("example", "")),
                            kind=declared.get("kind"),
                        )
                        for declared in template.get("placeholders", [])
                    ),
                )
            )
    return tuple(found)


def reviewable(message: EnglishMessage) -> bool:
    """Whether *message* has words of its own for a reviewer to read.

    An empty template, and one that is only a name in braces with its quotes,
    has nothing to translate.
    """
    return any(ch.isalpha() for ch in PLACEHOLDER.sub("", message.template))


def _applicable(
    messages: Sequence[EnglishMessage], key: str, version: tuple[int, ...]
) -> EnglishMessage | None:
    """The wording of *key* that Python *version* prints.

    The rule the installed catalog joins by: the highest ``version_added`` at
    or below the version wins, skipping a wording whose ``version_removed`` is
    at or below it.
    """
    best: EnglishMessage | None = None
    for message in messages:
        if message.key != key or _version(message.version_added) > version:
            continue
        if message.version_removed and _version(message.version_removed) <= version:
            continue
        if best is None or _version(message.version_added) > _version(
            best.version_added
        ):
            best = message
    return best


def applies_to(message: EnglishMessage, messages: Sequence[EnglishMessage]) -> str:
    """Which Python versions print *message*: ``Python 3.10+``, ``Python 3.10 only``.

    A wording ends where the catalog says it was removed or where a later
    wording of the same key begins, whichever comes first.
    """
    added = _version(message.version_added)
    ends = [
        _version(other.version_added)
        for other in messages
        if other.key == message.key and _version(other.version_added) > added
    ]
    if message.version_removed:
        ends.append(_version(message.version_removed))
    if not ends:
        return f"Python {message.version_added}+"
    end = min(ends)
    last = (end[0], end[1] - 1)
    if last <= added[:2]:
        return f"Python {message.version_added} only"
    return f"Python {message.version_added} to {last[0]}.{last[1]}"


# ---------------------------------------------------------------------------
# Reviewer-facing text and groups
# ---------------------------------------------------------------------------


def load_review_text(path: Path = REVIEW_TEXT_PATH) -> dict[str, Any]:
    """The descriptions of the names in braces and the table groups."""
    return json.loads(path.read_text(encoding="utf-8"))


def group_of(key: str, review_text: Mapping[str, Any]) -> tuple[int, str]:
    """The table a message is listed in: ``(position, title)``.

    Decided by the part of the key before the first dot. A key no group names
    is listed in the last table, ``other_group``.
    """
    prefix = key.split(".", 1)[0]
    groups = review_text["groups"]
    for position, group in enumerate(groups):
        if prefix in group["prefixes"]:
            return position, group["title"]
    return len(groups), review_text["other_group"]


# ---------------------------------------------------------------------------
# One pack's view
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MessageRow:
    """One wording of one message beside one pack's sentence for it."""

    key: str
    english: str
    text: str
    src: str
    status: str
    version_added: str
    version_removed: str | None
    applies_to: str
    placeholders: tuple[Placeholder, ...]
    group: str


@dataclass(frozen=True)
class MessagesView:
    """A pack's messages, with every string the template needs."""

    code: str
    bcp47: str
    name: str
    native: str
    rtl: bool
    pack_name: str
    pack_version: str
    python: str
    rows: tuple[MessageRow, ...]
    #: ``<key> (Python <version_added>)`` for each reviewable wording the pack
    #: carries no usable sentence for. Such a message is not listed.
    lacking: tuple[str, ...]

    @property
    def digest(self) -> str:
        """First 12 hex digits of a SHA-256 over every listed row."""
        digest = hashlib.sha256()
        for row in self.rows:
            fields = [
                row.key,
                row.version_added,
                row.version_removed or "",
                row.english,
                *(
                    f"{p.name}\x1d{p.example}\x1d{p.kind or ''}"
                    for p in row.placeholders
                ),
                row.text,
                row.src,
                row.status,
            ]
            digest.update("\x1f".join(fields).encode("utf-8"))
            digest.update(b"\x1e")
        return digest.hexdigest()[:12]

    @property
    def metadata(self) -> MessagesTemplateMetadata:
        return MessagesTemplateMetadata(
            format=FORMAT_VERSION,
            pack=self.pack_name,
            pack_version=self.pack_version,
            python=self.python,
            code=self.code,
            bcp47=self.bcp47,
            digest=self.digest,
        )

    def groups(self) -> list[tuple[str, list[MessageRow]]]:
        """The tables, in order: ``(title, rows)``."""
        tables: dict[str, list[MessageRow]] = {}
        for row in self.rows:
            tables.setdefault(row.group, []).append(row)
        return list(tables.items())


def _entry_at(
    layers: Sequence[tuple[str, Mapping[str, Any]]],
    implementation: str,
    key: str,
    tier: tuple[int, ...],
) -> Any:
    """The pack's entry for *key* as the version file *tier* serves it.

    A later version file replaces an earlier file's entry for the same key,
    whole (``LanguagePackLoader._merge_messages``), so the entry is the one in
    the newest file at or below the tier that carries the key.
    """
    found: Any = None
    for stem, data in layers:
        if _version(stem) > tier:
            continue
        section = (data or {}).get(MESSAGES_SECTION)
        entries = section.get(implementation) if isinstance(section, dict) else None
        if isinstance(entries, dict) and key in entries:
            found = entries[key]
    return found


def build_messages_view(
    code: str,
    *,
    pack_name: str,
    pack_version: str,
    python: str,
    layers: Sequence[tuple[str, Mapping[str, Any]]],
    english: Sequence[EnglishMessage] | None = None,
    review_text: Mapping[str, Any] | None = None,
    registry: Mapping[str, Mapping[str, Any]] | None = None,
    implementation: str = "cpython",
) -> MessagesView:
    """Build the view of one pack's messages.

    Args:
        code: The pack's registry code.
        pack_name: The pack's distribution name.
        pack_version: The pack's version.
        python: The Python version stamped on the first line: the newest one
            the pack's words template shows.
        layers: ``(python version, parsed YAML)`` per version file of the
            pack, oldest first.
        english: The English catalog; read from the seed when omitted.
        review_text: The descriptions and groups; read from
            ``messages_review.json`` when omitted.
        registry: The language registry; ``LANGUAGE_METADATA`` when omitted.
        implementation: Which implementation's messages to show.

    A wording is listed when it is :func:`reviewable`, some version file of
    the pack serves a Python that prints it, and the pack's entry there passes
    ``pack_messages.entry_problem`` with a sentence that is not empty. Rows
    are ordered by group, then as the catalog orders them.
    """
    info = (registry if registry is not None else LANGUAGE_METADATA)[code]
    catalog = (
        tuple(english) if english is not None else english_messages(implementation)
    )
    text = review_text if review_text is not None else load_review_text()
    tiers = sorted((_version(stem) for stem, _ in layers))

    placed: list[tuple[int, int, MessageRow]] = []
    lacking: list[str] = []
    for position, message in enumerate(catalog):
        if not reviewable(message):
            continue
        served = [
            tier for tier in tiers if _applicable(catalog, message.key, tier) is message
        ]
        if not served:
            continue
        entry = _entry_at(layers, implementation, message.key, served[0])
        problem = (
            "the pack has no entry"
            if entry is None
            else entry_problem(
                entry,
                template_en=message.template,
                placeholders=[p.name for p in message.placeholders],
            )
        )
        if problem is not None or not entry["text"]:
            lacking.append(f"{message.key} (Python {message.version_added})")
            continue
        order, title = group_of(message.key, text)
        placed.append(
            (
                order,
                position,
                MessageRow(
                    key=message.key,
                    english=message.template,
                    text=entry["text"],
                    src=entry["src"],
                    status=entry.get("status", DEFAULT_STATUS),
                    version_added=message.version_added,
                    version_removed=message.version_removed,
                    applies_to=applies_to(message, catalog),
                    placeholders=message.placeholders,
                    group=title,
                ),
            )
        )
    placed.sort(key=lambda item: (item[0], item[1]))
    return MessagesView(
        code=code,
        bcp47=str(info["bcp47"]),
        name=str(info["name"]),
        native=str(info["native"]),
        rtl=bool(info["rtl"]),
        pack_name=pack_name,
        pack_version=pack_version,
        python=python,
        rows=tuple(row for _, _, row in placed),
        lacking=tuple(lacking),
    )


# ---------------------------------------------------------------------------
# Cells
# ---------------------------------------------------------------------------

#: Characters GitHub's Markdown gives a meaning to wherever they stand.
_MARKDOWN_ACTIVE = frozenset("*<>|`~\\#&$@")
#: Sequences it gives a meaning to: an underscore at the edge of a word
#: (emphasis), a link, a bare address, an emoji shortcode.
_MARKDOWN_SEQUENCE = re.compile(
    r"(?<![^\W_])_|_(?![^\W_])|\]\(|\]\[|://|www\.|:[A-Za-z0-9_+-]+:"
)


def needs_code_span(text: str) -> bool:
    """Whether Markdown would show *text* differently from how it is stored.

    True for a sentence carrying a character or sequence Markdown acts on, and
    for one whose spacing a renderer would fold (leading or trailing space, two
    spaces in a row, a tab or a line break).
    """
    if _MARKDOWN_ACTIVE & set(text) or _MARKDOWN_SEQUENCE.search(text):
        return True
    return text != text.strip() or "  " in text or any(ch in text for ch in "\t\n\r")


def sentence_cell(text: str, *, rtl: bool = False) -> str:
    """One sentence as a table cell.

    Plain text, byte for byte. A sentence :func:`needs_code_span` flags is
    written as a code span with any ``|`` escaped, which is the one way a
    table cell can carry a pipe. With *rtl*, the cell is wrapped in
    ``<div dir="rtl">``.
    """
    cell = code_span(text).replace("|", "\\|") if needs_code_span(text) else text
    return f"{RTL_OPEN}{cell}{RTL_CLOSE}" if rtl and text else cell


def read_sentence_cell(cell: str) -> str:
    """The sentence a cell written by :func:`sentence_cell` carries.

    Undoes the right-to-left wrapper, the code span and the pipe escape, so a
    sentence reads back byte for byte whichever form it was written in.
    """
    text = cell.strip()
    if text.startswith(RTL_OPEN) and text.endswith(RTL_CLOSE):
        text = text[len(RTL_OPEN) : -len(RTL_CLOSE)]
        if not text.strip():
            return ""
    fence = re.match(r"`+", text)
    if fence and text.endswith(fence.group()) and len(text) >= 2 * len(fence.group()):
        width = len(fence.group())
        inner = text[width:-width].replace("\\|", "|")
        # code_span pads a sentence that starts or ends with a backtick.
        if (
            inner.startswith(" ")
            and inner.endswith(" ")
            and "`" in (inner[1:2], inner[-2:-1])
        ):
            inner = inner[1:-1]
        return inner
    return text


# ---------------------------------------------------------------------------
# The names in braces
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlaceholderSlot:
    """One row of the key: a name in braces with one meaning."""

    name: str
    #: The message key this meaning is limited to, or ``None`` for the
    #: meaning the name has everywhere else.
    only_in: str | None
    meaning: str
    examples: tuple[str, ...]
    messages: int


def placeholder_slots(
    rows: Sequence[MessageRow], review_text: Mapping[str, Any]
) -> list[PlaceholderSlot]:
    """The key of the names in braces, one entry per name and meaning.

    Names are ordered as the rows first use them; a meaning limited to one
    message sits directly above the name's general meaning.

    Raises:
        KeyError: when a name in braces has no description. The message names
            the placeholder and the message key it appears in.
    """
    general = review_text["placeholders"]
    special = review_text.get("placeholders_by_message", {})
    order: list[str] = []
    slots: dict[tuple[str, str | None], dict[str, Any]] = {}
    for row in rows:
        for placeholder in row.placeholders:
            only_in = row.key if placeholder.name in special.get(row.key, {}) else None
            if only_in is None and placeholder.name not in general:
                raise KeyError(
                    f"no description for the name {{{placeholder.name}}} "
                    f"(used by {row.key}) in {REVIEW_TEXT_PATH.name}"
                )
            if placeholder.name not in order:
                order.append(placeholder.name)
            slot = slots.setdefault(
                (placeholder.name, only_in), {"examples": [], "messages": 0}
            )
            if placeholder.example and placeholder.example not in slot["examples"]:
                slot["examples"].append(placeholder.example)
            slot["messages"] += 1
    result = []
    for (name, only_in), slot in sorted(
        slots.items(), key=lambda item: (order.index(item[0][0]), item[0][1] is None)
    ):
        split = sum(1 for other_name, _ in slots if other_name == name) > 1
        if only_in is not None:
            meaning = f"In `{only_in}`: {_lower_first(special[only_in][name])}"
        elif split:
            meaning = f"Everywhere else: {_lower_first(general[name])}"
        else:
            meaning = general[name]
        result.append(
            PlaceholderSlot(
                name=name,
                only_in=only_in,
                meaning=meaning,
                examples=tuple(slot["examples"][:3]),
                messages=slot["messages"],
            )
        )
    return result


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


# ---------------------------------------------------------------------------
# Punctuation
# ---------------------------------------------------------------------------

#: Sentence marks by what they do: the mark English uses, then the marks other
#: writing systems use for the same job. Not a per-language table: which of
#: them a language uses is read from its pack's sentences.
_MARK_ROLES: tuple[tuple[str, str, str], ...] = (
    # Arabic, ideographic, fullwidth, Ethiopic, Myanmar, Armenian commas.
    ("Comma", ",", ",\u060c\u3001\uff0c\u1363\u104a\u055d"),
    # Arabic, fullwidth, Ethiopic semicolons; the Greek raised point.
    ("Semicolon", ";", ";\u061b\uff1b\u1364\u00b7"),
    # Arabic, fullwidth, inverted, Ethiopic, Armenian question marks.
    ("Question mark", "?", "?\u061f\uff1f\u00bf\u1367\u055e"),
    # Ideographic, Devanagari danda, Urdu, Ethiopic, Myanmar, Armenian, fullwidth.
    ("Full stop", ".", ".\u3002\u0964\u06d4\u1362\u104b\u0589\uff0e"),
    # Fullwidth and the two Ethiopic colons.
    ("Colon", ":", ":\uff1a\u1366\u1365"),
)
_QUESTION = "Question mark"
#: A mark that is code, not prose: one in quotes (``':'``), a run of dots
#: (``print(...)``, ``from ... import ...``), and a dot that joins two names
#: (``self.{name}``).
_CODE_MARK = re.compile(r"""(['"])[,;?.:]\1|\.{2,}|\.(?=[\w{])""")


def _prose(text: str) -> str:
    """*text* without its names in braces and without the marks that are code."""
    return PLACEHOLDER.sub("", _CODE_MARK.sub("", text))


def _final_mark(text: str) -> str | None:
    """The sentence mark *text* ends with, looking past a closing quote or bracket."""
    for ch in reversed(_prose(text).rstrip()):
        category = unicodedata.category(ch)
        if category == "Po" and ch not in "'\"":
            return ch
        if category in ("Pe", "Pf", "Pi") or ch in "'\"":
            continue
        return None
    return None


def sentence_marks(
    rows: Sequence[MessageRow],
) -> list[tuple[str, str, tuple[str, ...]]]:
    """The sentence marks of the English messages beside the pack's.

    Returns ``(role, English mark, the pack's marks)`` for each role the
    English messages use, the pack's marks most used first. The pack's marks
    are counted in its own sentences: every mark of the role's kind, plus,
    for the question mark, whatever mark the pack ends a sentence with where
    the English ends with ``?`` (Greek writes its question mark as ``;``). A
    mark counted that way is not counted again as another role's mark. An
    empty tuple means the pack's sentences use no mark for that role.
    """
    english = Counter(ch for row in rows for ch in _prose(row.english))
    local = Counter(ch for row in rows for ch in _prose(row.text))
    question_class = next(marks for role, _, marks in _MARK_ROLES if role == _QUESTION)
    borrowed: Counter[str] = Counter()
    for row in rows:
        if _final_mark(row.english) != "?":
            continue
        final = _final_mark(row.text)
        if final is not None and final not in question_class:
            borrowed[final] += 1
    result = []
    for role, mark, marks in _MARK_ROLES:
        if not english[mark]:
            continue
        counts = {
            ch: local[ch] - borrowed[ch] for ch in marks if local[ch] > borrowed[ch]
        }
        if role == _QUESTION:
            counts.update(borrowed)
        ordered = sorted(counts, key=lambda ch: (-counts[ch], ord(ch)))
        result.append((role, mark, tuple(ordered)))
    return result


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

#: What each Response sign means for a sentence, and what else the row needs.
#: The signs and their names are the words review's (``RESPONSES``).
_LEGEND = {
    "endorse": (
        "I would show a learner this sentence as it is.",
        "`Comments`: optional",
    ),
    "endorse + note": ("I would show it, with a limit.", "`Comments`: the limit"),
    "prefer another": (
        "I would show a different sentence.",
        f"`{OWN_COLUMN}`: that sentence",
    ),
    "flag": (
        "Wrong meaning, misleading, harmful or wrong register.",
        "`Comments`: why",
    ),
    "unsure": ("I don't know this one well enough.", "`Comments`: why"),
}
#: The hashtags the guidance names. Each must be one the parser reads.
_HASHTAGS = ("formal", "informal", "region", "harmful")


def _legend() -> list[str]:
    if list(_LEGEND) != list(RESPONSES):
        raise ValueError(
            f"the legend's tags {list(_LEGEND)} differ from the parser's {list(RESPONSES)}"
        )
    unknown = [
        tag for tag in _HASHTAGS if tag not in DESCRIPTORS and tag not in FLAG_HASHTAGS
    ]
    if unknown:
        raise ValueError(f"the parser reads no hashtag named {unknown}")
    lines = [
        "| Tag | Name | It means | Also fill in |",
        "| --- | ---- | -------- | ------------ |",
    ]
    for tag, (meaning, also) in _LEGEND.items():
        lines.append(f"| {RESPONSES[tag]} | {tag} | {meaning} | {also} |")
    lines.append(
        f"| {UNANSWERED} | not answered | Not answered yet. Every message starts this way. "
        "| Replace it with one sign |"
    )
    return lines


def _key_table(view: MessagesView, review_text: Mapping[str, Any]) -> list[str]:
    lines = [
        "| In braces | What Python puts there | Examples | Messages |",
        "| --- | --- | --- | :---: |",
    ]
    for slot in placeholder_slots(view.rows, review_text):
        examples = ", ".join(code_span(example) for example in slot.examples)
        lines.append(
            f"| `{{{slot.name}}}` | {slot.meaning} | {examples} | {slot.messages} |"
        )
    return lines


def _marks_table(view: MessagesView) -> list[str]:
    lines = [
        f"| Mark | In the English | In the {view.name} sentences now |",
        "| --- | :---: | :---: |",
    ]
    for role, mark, local in sentence_marks(view.rows):
        shown = " ".join(code_span(ch) for ch in local) if local else "none"
        lines.append(f"| {role} | {code_span(mark)} | {shown} |")
    return lines


def _message_table(view: MessagesView, rows: Sequence[MessageRow]) -> list[str]:
    side = "---:" if view.rtl else "---"
    lines = [
        f"| Key | English | {view.name} · v{view.pack_version} | Applies to | Response "
        f"| {OWN_COLUMN} | Comments |",
        f"| --- | --- | {side} | --- | :---: | {side} | --- |",
    ]
    own = RTL_EMPTY if view.rtl else ""
    for row in rows:
        lines.append(
            f"| `{row.key}` | {sentence_cell(row.english)} "
            f"| {sentence_cell(row.text, rtl=view.rtl)} | {row.applies_to} "
            f"| {UNANSWERED} | {own} |  |"
        )
    return lines


def render_messages_template(
    view: MessagesView, review_text: Mapping[str, Any] | None = None
) -> str:
    """The MESSAGES.md of *view*: the messages review template of one pack."""
    text = review_text if review_text is not None else load_review_text()
    name = view.name
    own = f"`{OWN_COLUMN}`"
    folder = review_folder(view.code, view.bcp47)
    first_file = messages_review_file_name(
        folder, "<your-github-username>", view.pack_version
    )
    release = f"`{view.pack_name} v{view.pack_version}`"
    slots = placeholder_slots(view.rows, text)
    sample = (
        "line"
        if any(slot.name == "line" for slot in slots)
        else (slots[0].name if slots else "name")
    )
    lines = [
        render_metadata_line(view.metadata),
        f"# {name} ({view.native}) error messages | {release}",
        "",
        f"Read Python's error messages in {name}. This file lists the messages Python shows "
        f"when a program stops, each beside the {name} sentence shipped in the latest release "
        f"{release}. A person learning to program reads these at the moment they are stuck, so "
        "a clear sentence matters more than a literal one.",
        "",
        f"- [ ] Copy this file to `reviews/{folder}/{first_file}` in the "
        f"[in-your-language repository]({IN_YOUR_LANGUAGE_URL}).",
        f"- [ ] Answer every message ({len(view.rows)} messages).",
        "- [ ] Fill in the review declarations in the pull request description.",
        "- [ ] Open a pull request for this one language, with signed-off commits "
        "(`git commit -s`).",
        "",
        "## The names in braces",
        "",
        f"A name in braces, such as `{{{sample}}}`, is a gap that Python fills in when the "
        "message is shown. Read the table once before you start, so each sentence makes sense "
        "with its gaps.",
        "",
        *_key_table(view, text),
        "",
        "- Keep each name exactly as written, braces included. Do not translate it.",
        "- Put it wherever it reads naturally in your sentence. The order may differ from the "
        "English.",
        "- The review check fails when a name is missing, added or renamed.",
        "",
        "## Punctuation",
        "",
        f"Punctuation that belongs to the sentence follows {name}. Punctuation that belongs to "
        "the code stays as it is.",
        "",
        *_marks_table(view),
        "",
        "- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. "
        "They show where a value from the code starts and ends.",
        "- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the "
        "`()` after a function name.",
        f"- If a sentence in the pack uses a mark that {name} would not, say so in `Comments` "
        f"or write the sentence your way in {own}.",
        "",
        "## How to answer",
        "",
        f"Replace the {UNANSWERED} in a message's `Response` column with the sign of one tag "
        "below, about the sentence already in the pack. Type the sign only. Every message needs "
        f"one, and the review check fails while any message still shows {UNANSWERED}.",
        "",
        *_legend(),
        "",
        f"{own} is open on every message, so you can endorse the current sentence and still "
        "offer another one there. A sentence you write adds an option and never replaces the "
        "current one.",
        "",
        "Describe a sentence with hashtags in `Comments`: `#formal` or `#informal` for its "
        "register, `#region` when it belongs to one region or dialect, `#harmful` (with "
        f"{RESPONSES['flag']} only) when it is offensive or harmful.",
        "",
        "Leave the first line of the file, the key, the English sentence and the sentence in the "
        "pack as they are. They show which version of the language pack you are comparing "
        f"against. The full guide is [`REVIEWING.md`]({IN_YOUR_LANGUAGE_URL}/blob/main/REVIEWING.md).",
        "",
    ]
    if view.rtl:
        lines += [
            "## Right to left",
            "",
            f"{name} reads from the right. Each {name} sentence in this file sits between "
            f"`{RTL_OPEN}` and `{RTL_CLOSE}`, which is what makes GitHub show it from the right "
            "inside a table.",
            "",
            f"- The {own} cell already holds an empty pair. Type your sentence between the two "
            "parts.",
            "- If you delete the pair, your answer still counts. Only the way the cell is shown "
            "changes.",
            "- Do not add hidden direction characters to fix how a line looks. The review check "
            "refuses them, and so does the language pack.",
            "",
        ]
    for title, rows in view.groups():
        lines += [f"## {title}", "", *_message_table(view, rows), ""]
    return "\n".join(lines)
