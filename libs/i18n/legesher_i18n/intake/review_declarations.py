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

:func:`read_declarations` reads a description as GitHub renders it:

* line endings ``\\r\\n``, ``\\r`` or ``\\n``; a tick is ``[x]`` or ``[X]``;
* a box is a ``-``, ``*`` or ``+`` list item indented at most three spaces,
  with one to four spaces between the marker and the box (five or more make
  it code, which GitHub shows as no box);
* a statement wrapped onto the lines below its box reads as one, as GitHub
  joins a paragraph: a line indented to the box's words continues them unless
  it opens a quote, a heading, a thematic break, a fence, an HTML block, a
  bullet item with words or a numbered item from 1 with words, and a line not
  indented to them continues them unless it opens a block, any list item
  included; a ``===`` or ``---`` line indented to the words makes them a
  heading, and GitHub then shows no box;
* nothing GitHub shows as code or hides is read: a fenced code block
  (CommonMark's fences: three or more backticks or tildes indented at most
  three spaces, closed only by a fence of the same character, at least as
  long, with nothing after it; a line that opens with an inline code span is
  not a fence), a ``<pre>``, ``<script>``, ``<style>`` or ``<textarea>``
  block, an HTML block opened by one of CommonMark's block tags (``<div>``,
  ``<table>``, ``<details>`` and the rest), which runs to the next blank
  line, and HTML comments (``<!-->`` and ``<!--->`` are complete; a comment
  that opens a line and never closes hides the rest, as GitHub renders it);
  a block opened inside a box's list item ends with the item, at the first
  line not indented to the box's words;
* a backslash escape or a character reference reads as the character it
  renders (``\\"`` and ``&quot;`` are ``"``), except inside a code span;
* other text before and after the block is not read, and boxes may be in any
  order: a box is known by its words, spacing aside;
* a Required statement is named when it is missing, unticked, reworded (a
  change of case included) or listed more than once, and when its box is
  quoted, numbered or indented four spaces or more, where the template never
  puts it; when none of the block is there, that is one problem, and the
  check prints the block to paste;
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

import difflib
import html
import re
import unicodedata
from dataclasses import dataclass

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
#: The credit choices, in template order; the third carries a name in a code span.
CREDITS: tuple[str, ...] = ("anonymous", "my GitHub handle", "this name: `<name>`")
#: The credit preference each choice records.
CREDIT_KEYS: tuple[str, ...] = ("anonymous", "handle", "name")
NAME_PLACEHOLDER = "<name>"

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

#: One to four spaces between the marker and the box: five or more open an
#: indented code block, which GitHub shows as code.
_CHECKBOX_RE = re.compile(
    r"^ {0,3}[-*+][ \t]{1,4}(?P<box>\[)(?P<mark>[ xX])\](?:[ \t]+(?P<label>.*))?$"
)
#: A box GitHub shows that the template never writes: in a quote, in a
#: numbered list, or indented four spaces or more. Each quote marker takes the
#: space before it, never the space after it, so a line of nested markers is
#: read in one pass: where a space could belong to either side of a marker, a
#: line that fails to match is retried in every split, twice as long for each
#: marker.
_ELSEWHERE_RE = re.compile(
    r"^(?:[ \t]*>)*[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+\[(?P<mark>[ xX])\]"
    r"(?:[ \t]+(?P<label>.*))?$"
)
_FENCE_RE = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
#: The HTML blocks whose lines GitHub shows as they are, never as Markdown.
_RAW_BLOCK_RE = re.compile(
    r"^ {0,3}<(?:pre|script|style|textarea)(?:[ \t>]|$)", re.IGNORECASE
)
_RAW_BLOCK_END_RE = re.compile(r"</(?:pre|script|style|textarea)>", re.IGNORECASE)
_COMMENT_BLOCK_RE = re.compile(r"^ {0,3}<!--")
_COMMENT_END_RE = re.compile(r"-->")
#: CommonMark's block tags: a line that opens or closes one starts an HTML
#: block that runs to the next blank line, and may end a box's words. GitHub
#: shows the lines inside as they are, a box among them included.
_HTML_BLOCK_TAGS = (
    "address article aside base basefont blockquote body caption center col "
    "colgroup dd details dialog dir div dl dt fieldset figcaption figure footer "
    "form frame frameset h1 h2 h3 h4 h5 h6 head header hr html iframe legend li "
    "link main menu menuitem nav noframes ol optgroup option p param search "
    "section summary table tbody td tfoot th thead title tr track ul"
).split()
_HTML_BLOCK_RE = re.compile(
    r"^ {0,3}</?(?:" + "|".join(_HTML_BLOCK_TAGS) + r")(?:[ \t>]|/>|$)",
    re.IGNORECASE,
)
_BLANK_RE = re.compile(r"^[ \t]*$")
#: A line that starts a block of its own, so it never continues a box's words.
_NEW_BLOCK_RE = re.compile(
    r"^(?:[ \t]*>|[ \t]*(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)| {0,3}#{1,6}(?:[ \t]|$)"
    r"| {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$)"
)
#: The same inside a box's list item, read from the item's column: there a
#: numbered item from 2, or a list item with no words, cannot interrupt the
#: box's words, and continues them.
_ITEM_BLOCK_RE = re.compile(
    r"^ {0,3}(?:>|#{1,6}(?:[ \t]|$)|[-*+][ \t]+\S|0{0,8}1[.)][ \t]+\S"
    r"|(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})$)"
)
#: A setext underline: under the box's words, inside its item, it makes them a
#: heading.
_SETEXT_RE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
#: A backslash escape (ASCII punctuation) or a character reference.
_RENDERED_RE = re.compile(
    r"\\(?P<escaped>[!-/:-@\[-`{-~])"
    r"|(?P<reference>&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});)"
)
_CODE_SPAN_SPLIT_RE = re.compile(r"(`[^`]*`)")
_CODE_SPAN_RE = re.compile(r"`([^`]*)`")
_VERSION_RE = re.compile(r"version (?P<version>\d+(?:\.\d+)*)")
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
    return " ".join(label.split())


def _indent(line: str) -> int:
    """The columns of space *line* opens with, a tab reaching the next stop of four."""
    words = line.lstrip(" \t")
    return len(line[: len(line) - len(words)].expandtabs(4))


def _dedent(line: str, columns: int) -> str:
    """*line* with up to *columns* columns of its opening space taken off."""
    words = line.lstrip(" \t")
    return " " * max(_indent(line) - columns, 0) + words


def _without_comments(label: str) -> str:
    """*label* with its HTML comments taken out, in one pass over it.

    A comment is read as CommonMark 0.31 reads one, as GitHub renders it:
    ``<!-->`` and ``<!--->`` are complete, and any other runs to the first
    ``-->`` after its opening. With no ``-->`` left, no later opening can close
    either, so the rest is kept as it is.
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
            close = label.find("-->", after)
            if close == -1:
                break
            end = close + 3
        kept.append(label[position:start])
        position = end
    kept.append(label[position:])
    return "".join(kept)


def _rendered(label: str) -> str:
    """A box's words as GitHub shows them: comments gone, escapes and references read."""
    pieces = _CODE_SPAN_SPLIT_RE.split(_without_comments(label))
    for index in range(0, len(pieces), 2):  # code spans keep every character
        pieces[index] = _RENDERED_RE.sub(
            lambda match: (
                match.group("escaped") or html.unescape(match.group("reference"))
            ),
            pieces[index],
        )
    return _words("".join(pieces))


def _boxes(description: str) -> tuple[list[tuple[bool, str]], list[str]]:
    """``(ticked, words)`` of every box GitHub shows, and the words of boxes set elsewhere.

    The second list holds the boxes in a quote, a numbered list or indented
    four spaces or more, which the template never writes.
    """
    text = description[:_MAX_DESCRIPTION].lstrip("\ufeff")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    boxes: list[tuple[bool, list[str]]] = []
    elsewhere: list[str] = []
    # The last box's list item, by the column its words start at, while it
    # lasts: a line indented that far is inside it.
    item: int | None = None
    # An open fence (its character and length), or the end of an open comment
    # or HTML block, with the column of the item it opened in (0 outside one).
    fence: tuple[str, int, int] | None = None
    until: tuple[re.Pattern[str], int] | None = None
    joining = False  # the line may continue the last box's words
    for line in text.split("\n"):
        blank = not line.strip()
        if fence is not None:
            character, length, base = fence
            if base and not blank and _indent(line) < base:
                # A line not indented to the item ends it, and the fence in it.
                fence = item = None
            else:
                closing = _FENCE_RE.match(_dedent(line, base))
                if (
                    closing is not None
                    and closing.group("fence")[0] == character
                    and len(closing.group("fence")) >= length
                    and not closing.group("info").strip()
                ):
                    fence = None
                continue
        elif until is not None:
            end, base = until
            if base and not blank and _indent(line) < base:
                until = item = None  # the item ends, and the block in it
            else:
                if end.search(line):
                    until = None
                continue
        inside = item is not None and (blank or _indent(line) >= item)
        column = item if inside and item is not None else 0
        body = _dedent(line, column) if column else line
        opening = _FENCE_RE.match(body)
        if opening is not None and not (
            opening.group("fence")[0] == "`" and "`" in opening.group("info")
        ):
            fence = (opening.group("fence")[0], len(opening.group("fence")), column)
            item = item if inside else None
            joining = False
            continue
        for start, end in (
            (_COMMENT_BLOCK_RE, _COMMENT_END_RE),
            (_RAW_BLOCK_RE, _RAW_BLOCK_END_RE),
            (_HTML_BLOCK_RE, _BLANK_RE),
        ):
            if start.match(body):
                if not end.search(line):
                    until = (end, column)
                item = item if inside else None
                joining = False
                break
        else:
            box = _CHECKBOX_RE.match(line)
            if box is not None:
                boxes.append((box.group("mark") in "xX", [box.group("label") or ""]))
                item = len(line[: box.start("box")].expandtabs(4))
                joining = True
                continue
            moved = _ELSEWHERE_RE.match(line)
            if moved is not None:
                elsewhere.append(moved.group("label") or "")
                item = item if inside else None
                joining = False
                continue
            if joining and not blank:
                if inside and _SETEXT_RE.match(body):
                    # The words are a heading now, and GitHub shows no box.
                    boxes.pop()
                    joining = False
                    continue
                if not (_ITEM_BLOCK_RE if inside else _NEW_BLOCK_RE).match(body):
                    # Inside the item, or a lazy line that keeps it open.
                    boxes[-1][1].append(line.strip())
                    continue
            joining = False
            if not inside and not blank:
                item = None
    read = [(ticked, _rendered(" ".join(parts))) for ticked, parts in boxes]
    moved_words = [_rendered(words) for words in elsewhere]
    return [box for box in read if box[1]], [words for words in moved_words if words]


def _one(
    boxes: list[tuple[bool, str]],
    choices: tuple[str, ...],
    *,
    prefixed: int | None = None,
) -> tuple[int | None, list[str]]:
    """The one choice ticked, by position, and the words of the ticked boxes that matched."""
    ticked: list[tuple[int, str]] = []
    for mark, words in boxes:
        folded = words.casefold()
        for index, choice in enumerate(choices):
            if folded == _words(choice).casefold() or (
                index == prefixed and folded.startswith(_NAME_PREFIX)
            ):
                if mark:
                    ticked.append((index, words))
                break
    if len({index for index, _ in ticked}) != 1 or len(ticked) != 1:
        return None, [words for _, words in ticked]
    return ticked[0][0], [ticked[0][1]]


def _typed_name(words: str) -> str | None:
    """The name typed on the name choice: its code span, or the words after the colon."""
    span = _CODE_SPAN_RE.search(words)
    typed = span.group(1) if span else words.split(":", 1)[1] if ":" in words else ""
    typed = unicodedata.normalize("NFC", typed.strip())
    return None if typed in ("", NAME_PLACEHOLDER) else typed


def _known(words: str) -> bool:
    """A Required statement word for word, a choice (case aside) or the name choice."""
    folded = words.casefold()
    return (
        folded.startswith(_NAME_PREFIX)
        or any(words == _words(statement) for statement in REQUIRED.values())
        or any(
            folded == _words(choice).casefold()
            for choice in (*RELATIONSHIPS, *CREDITS[:2])
        )
    )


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


def read_declarations(description: str | None) -> Declarations:
    """Read the declarations a pull request *description* carries."""
    boxes, elsewhere = _boxes(description or "")
    problems: list[str] = []
    notes: list[str] = []
    ticked: dict[str, bool] = {}

    matchers = {
        field: difflib.SequenceMatcher(None, "", statement.casefold())
        for field, statement in REQUIRED.items()
    }
    unknown = [words for _, words in boxes if not _known(words)]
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
        any(_known(words) for _, words in boxes) or bool(reworded) or bool(moved)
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

    for field, statement in REQUIRED.items():
        marks = [mark for mark, words in boxes if words == _words(statement)]
        ticked[field] = len(marks) == 1 and marks[0]
        if len(marks) > 1:
            problems.append(
                f"Required: the box '{statement}' appears {len(marks)} times; keep it "
                "once and tick it"
            )
        elif field in moved and not marks:
            problems.append(
                f"Required: the box '{statement}' is quoted, numbered or indented, where "
                "the pull request template never puts it; keep the block as the pull "
                "request template gives it and tick the box there"
            )
        elif field in reworded and not marks:
            problems.append(
                f"Required: the box '{statement}' was reworded (it reads "
                f"'{reworded[field]}'); put back its words and tick it"
            )
        elif not marks:
            problems.append(
                f"Required: the box '{statement}' is missing; copy it back from the "
                "pull request template and tick it"
            )
        elif not marks[0]:
            problems.append(f"Required: the box '{statement}' is not ticked")

    relationship, _ = _one(boxes, RELATIONSHIPS)
    if relationship is None:
        notes.append(
            "the relationship boxes in the pull request description do not tick "
            "exactly one: recorded at the 'contributor' rung, the safe default; ask in "
            "the reply"
        )
    choice, words = _one(boxes, CREDITS, prefixed=2)
    credit: tuple[str, str | None] | None = None
    if choice is not None and CREDIT_KEYS[choice] == "name":
        name = _typed_name(words[0])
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
            f"account for the last edit), so it cannot be read as `{author}`'s "
            f"declarations: `{author}`, edit the description and save it again."
        ]
    if editor.casefold() != author.casefold():
        return [
            f"The pull request description was last edited by `{editor}`, not by "
            f"`{author}`, who opened the pull request. The declarations count only as "
            f"the author saved them: `{author}`, edit the description and save it again."
        ]
    return []
