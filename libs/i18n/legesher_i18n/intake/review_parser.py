"""Markdown review lane: a filled review template → canonical review bundle.

A reviewer copies a pack's generated ``REFERENCE.md`` (``reference/<tag>.md`` in
the in-your-language repository) to
``reviews/<tag>/<tag>-v<pack-version>-<github-username>.md`` (format 1:
``reviews/<tag>/<tag>-<github-username>.md``), answers the term rows and opens a
pull request. A format 2 review's declarations (relationship, credit, the
Required and Optional statements) are in the pull request description
(CORE-3167, :mod:`review_declarations`); a format 1 file carries them under
"About you" and "Before you submit". Once it merges, this module turns the file
into the SAME bundle every other lane produces, so one pipeline imports it.

The reader keys on structure, never on prose: the hidden first line, the
checkbox lines under "Before you submit" in format 1 (a checklist anywhere else
in the file is the reviewer's own and never consent), the column positions and
the row keys. Every cell a reviewer is not meant to touch is compared with the template
the file was copied from, byte for byte, so a review always says which exact
words it judged. Wording the reviewer is meant to change (the About-you answers,
the credit line) is read against the template's own options by position.

A file is read in the format of the template it was copied from (the
``format=`` field of the hidden first line, :mod:`review_template`).

Format 2 (CORE-3137): columns Key, English, current word, Applies to,
Response, Suggested, Comments. The Response is about the word already in the
pack, and every row needs one:

* ``🟢 endorse``: an endorsement of the current word; Comments, when given,
  ride as its comment.
* ``🟡 endorse + note``: an endorsement of the current word with the limit in
  Comments as its comment (format 1's ``Keep``). Comments are required.
* ``🔵 prefer another``: an endorsement of the word in Suggested (a new option
  when the corpus has not met it), with Comments as its comment. Suggested is
  required and must not repeat the current word.
* ``🔴 flag``: a flag on the current word (``option_flags``, Comments as its
  note), the moderation path that
  ``rescreen-flagged`` holds an option behind. Comments are required. When the
  current word is not an option in the target database (a dialect row the
  corpus has not met for the dialect), the flag is recorded as commentary
  starting ``flag:``, and a parse note says so: minting an option from a
  report would credit the reporter as its author.
* ``🟣 unsure``: a pass. Comments (the reason) are required and recorded as
  commentary starting ``unsure:``.
* ``⬜`` or an empty cell: not answered yet. The file is refused, naming every
  such row by key and line. A deleted row is refused the same way.

The answer is the sign alone (``🟢``). An optional U+FE0F (or U+FE0E) may
follow it, and so may the tag's own name (``🟢 endorse``, case and spacing
aside); format characters such as a bidi mark are dropped. A name without its
sign (``endorse``) is refused with the sign to write, a sign followed by
another tag's name (``🟢 flag``) is refused as ambiguous, and so is any other
text in the cell. A
Comments cell that shows nothing (spaces, U+200B, an HTML comment, ``&nbsp;``)
counts as empty. Suggested is independent of the response: a word there on
any row is also an endorsement of that word, so ``🟢 endorse`` with a word in
Suggested endorses both. A Suggested cell that shows nothing (a zero-width
space, a direction mark, a Hangul filler, an HTML comment) is read as empty,
with a note. A Suggested that repeats the current word (compared
NFKC plus casefold, spaces inside the code span aside) is refused on ``prefer
another`` and ``flag`` (it contradicts them) and dropped with a note on the
other responses. Tables in the other format's shape are one problem, said
once.

Descriptor hashtags in Comments become ``option_annotations`` rows
(:data:`DESCRIPTORS`: ``#established``, ``#loanword``, ``#coinage``,
``#transliteration``, ``#region``, ``#formal``, ``#informal``). On a 🟢, 🟡
or 🔵 row a hashtag describes the word in Suggested when the row has one,
otherwise the current word, and rides on that word's endorsement. On a 🔴 row
the hashtags describe the flagged word only, with or without a word in
Suggested, and ride on the flag (bundle 1.2 ``flags[].annotations``); the
suggested word is still endorsed, with no descriptors. On a 🟣 row with no
word in Suggested they stay in the comment and a note says so. Hashtags stay
in the comment text; an unknown one is only text, and the retired
``#register`` gets a note. A hashtag is read wherever it stands: straight
after a word in any script (``insulto#harmful``, ``คำหยาบ#harmful``) as after a
space; a name that runs on into Latin letters, digits, ``_`` or ``-``
(``#regional``) is another word, and text inside a link (a URL, or a Markdown
link target and its title) is never a hashtag. A URL runs to the next space,
so when it has swallowed the words after it, a hashtag the reader knows at its
end gets a note saying to put a space before it (:func:`_hashtags_in_links`).
The descriptors, the flag reason and the
``#harmful`` rule all come from that one reading (:func:`_hashtags`). Format 1
files are not read for hashtags.

On a 🔴 row the hashtags in Comments also give the flag its reason:
``#harmful`` records ``offensive``, ``#formal`` or ``#informal`` records
``register_mismatch``, ``#transliteration`` records ``transliteration``, and
with none of them the reason is ``wrong_meaning``. ``#harmful`` always wins,
wherever it stands, and a note names the reason it outranked; between the
other two, the first in reading order is recorded and a note says so.
``#harmful`` (:data:`FLAG_HASHTAGS`) is a flag reason only, never a
descriptor: nothing reaches ``option_annotations`` for it, and on any row but
🔴 it is refused by key, so a harmful report never passes as another answer.

A 🟡 (endorse + note) row's endorsement carries ``limited`` (bundle 1.2), and
the importer records it in ``endorsement_limits``, so endorsements given with
a limit can be counted apart from plain ones. Format 1's ``Keep`` is the same
answer but is not marked: a format 1 bundle's canonical bytes mint its session
uid, and marking it would re-key format 1 sessions already imported.

Format 1 (the template before CORE-3137): no Response column, and the verdict
is read from the two cells a reviewer fills:

* ``✓`` in Comments, Suggested empty: an endorsement of the current word. Text
  after the tick rides as the endorsement's comment (``✓ Good: reads well``).
* ``Keep`` plus a note (``✓ Keep: …`` reads the same): an endorsement of the
  current word with the note as its comment, the recorded limitation.
* A word in Suggested, reasoning in Comments: an endorsement of the SUGGESTED
  word (a new option when the corpus has not met it), never of the current one.
* Comments with neither: commentary on the concept, no vote either way. When
  they open with a format 2 tag (``🔴 flag: …``), a parse note says the row
  was read as format 1 commentary.
* Untouched or deleted: no opinion, nothing minted.

In both formats, "Notes for Future Updates" is locale-wide commentary (no
concept).

In both formats the file is a contributor's, read before anyone has looked at
it. A file with a line longer than :data:`~review_template.MAX_LINE`
characters is refused before anything is read, naming the line, and every
line is read in time that grows with its length and no faster. A table that
holds term rows must start with the template's header row: the cells are read
by position, so a table whose header was removed or reworded is refused,
naming its first line. A table deleted whole from a format 1 file is every
row of it deleted. Every value a message takes from the file, its first line
or its path goes through :func:`~review_template.code_span`, which also
writes a control or hidden direction character as its code point. A row's
key is the one exception: a cell is read as a key only when it holds no
backtick (:data:`_KEY_CELL_RE`), so a message writes it between two.

Two row kinds need a decision, recorded here and tested:

* A dialect row marked ``inherited from <base>`` judges the word FOR THE
  DIALECT: an endorsement records that word in the dialect's locale, and a
  suggestion proposes a dialect word. Nothing is recorded against the base
  locale. A parse note names each such row so the import ritual sees it.
* A ``(no word in this pack)`` row has no word to endorse or flag. In format 1
  a tick or a ``Keep`` there is refused by key; a suggestion proposes the
  first word for the term; a comment is commentary. In format 2 the answer
  must be ``🔵 prefer another`` with the first word in Suggested, or ``🟣
  unsure`` with the reason in Comments; ``endorse``, ``endorse + note`` and
  ``flag`` are refused by key.

Identity comes from the pull request, never from the file: the username in
the file name (and, in format 1, the one typed under About you) is checked
against the PR author and refused on a mismatch (GitHub logins compare
case-insensitively). A format 2 review's pull request description counts only
when its author saved it last. A
submission may assert its own words, never facts about a person (CORE-1688).

The lane's importer parameters are :data:`REVIEW_LANE`: ``method='github'``,
``elicited='after_reveal'`` on every row (the reviewer saw the current word
before answering; that is the lane record the promotion gate reads), and the
full attestation set, because the template collects a DCO sign-off.
"""

from __future__ import annotations

import html
import re
import sqlite3
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from legesher_i18n.db.schema_v2 import normalize_surface_form, option_uid
from legesher_i18n.intake.review_declarations import (
    CREDIT_KEYS,
    REQUIRED,
    Declarations,
    _line_numbers,
    editor_problems,
    read_declarations,
)
from legesher_i18n.intake.review_template import (
    MAX_LINE,
    METADATA_PREFIX,
    ReviewTemplateError,
    code_span,
    TemplateMetadata,
    parse_metadata_line,
    REVIEW_FILE_VERSION_PREFIX,
    review_file_name,
    review_folder,
    split_lines,
)

__all__ = [
    "BUNDLE_VERSION",
    "description_problems",
    "REVIEW_LANE",
    "ParsedReview",
    "PullRequest",
    "ReviewFile",
    "ReviewFileRefused",
    "ReviewRow",
    "DESCRIPTORS",
    "DESCRIPTOR_MEANINGS",
    "FLAG_HASHTAGS",
    "FLAG_HASHTAG_MEANINGS",
    "RESPONSES",
    "UNANSWERED",
    "check_submitter",
    "code_span",
    "parse_review_file",
    "read_review",
    "read_review_file",
    "template_words",
]

#: Bundle 1.1 adds the pull-request source and locale-wide commentary. A
#: format 1 file keeps it, so its canonical bytes (and session uid) never move.
BUNDLE_VERSION = "1.1"
#: Bundle 1.2 (format 2 files) adds ``endorsements[].limited`` and
#: ``flags[].annotations``.
FORMAT_2_BUNDLE_VERSION = "1.2"

#: ``BundleImporter`` keyword arguments for this lane.
REVIEW_LANE: dict[str, object] = {
    "method": "github",
    "elicited_default": "after_reveal",
    "required_attestations": ("original_work", "coc_agreed", "dco"),
}

NO_WORD = "(no word in this pack)"
TICKS = ("✓", "✔", "✅")
#: ``Keep`` only as a whole verdict: alone, or followed by punctuation and a note.
#: "Keep in mind this reads as when" is a comment, never an endorsement.
_KEEP_RE = re.compile(
    r"^keep(?=\s*(?:$|[:,.\-\u2013\u2014]))[\s:,.\-\u2013\u2014]*", re.IGNORECASE
)
_INHERITED_RE = re.compile(r" · inherited from (?P<base>\S+)$")
_KEY_CELL_RE = re.compile(r"^`(?P<key>[a-z_]+\.[^`]+)`$")
_CODE_SPAN_RE = re.compile(r"`([^`]*)`")
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
_CHECKBOX_RE = re.compile(r"^- \[(?P<mark>[ xX])\] (?P<label>.*)$")
_PRIVACY_VERSION_RE = re.compile(r"version (?P<version>\d+(?:\.\d+)*)")
# The title ends at the last character that shows (``.*\S``, never a lazy
# ``.+?`` before ``\s*``), so a heading is read in one pass however many spaces
# it holds. A ``##`` with only spaces after it has no title and is no heading;
# no template has one, so no section is found or lost by it.
_HEADING_RE = re.compile(r"^## (?P<title>.*\S)\s*$")

#: Format 2's Response tags, ``tag -> sign``, in template order (CORE-3137).
RESPONSES: dict[str, str] = {
    "endorse": "\U0001f7e2",
    "endorse + note": "\U0001f7e1",
    "prefer another": "\U0001f535",
    "flag": "\U0001f534",
    #: Purple, not white: a white circle reads too close to ⬜ on screen.
    "unsure": "\U0001f7e3",
}
#: The sign every format 2 row ships with: not answered yet.
UNANSWERED = "\u2b1c"
#: The legend's name for :data:`UNANSWERED`; after its sign it reads as the sign.
_UNANSWERED_NAME = "not answered"
_SIGNS = {sign: tag for tag, sign in RESPONSES.items()} | {UNANSWERED: None}
#: The tag's words, spaces folded and ``+`` closed up: ``Endorse  + note``.
_WORDS = {tag.replace(" + ", "+"): tag for tag in RESPONSES}
#: The signs a message lists: alone, so none reads as a spelling to copy.
_TAG_LIST = ", ".join(RESPONSES.values())
#: GitHub's shortcodes for the signs (``gh api emojis``): a cell typed as
#: ``:green_circle:`` renders as 🟢 on GitHub and reads as it here.
_SHORTCODES = {
    "green_circle": RESPONSES["endorse"],
    "yellow_circle": RESPONSES["endorse + note"],
    "large_blue_circle": RESPONSES["prefer another"],
    "red_circle": RESPONSES["flag"],
    "purple_circle": RESPONSES["unsure"],
    "white_large_square": UNANSWERED,
}
_SHORTCODE_RE = re.compile(r":([a-z0-9_+-]+):", re.IGNORECASE)
#: The ``ReviewRow.verdict`` each format 2 tag records. ``endorse + note``
#: is format 1's ``keep``: an endorsement whose comment is its limit.
_RESPONSE_VERDICTS = {
    "endorse": "endorse",
    "endorse + note": "keep",
    "prefer another": "prefer",
    "flag": "flag",
    "unsure": "unsure",
}
#: Format 2 descriptor hashtags in Comments (``#loanword``), each recorded as
#: an ``option_annotations`` kind on the word the row describes. In template
#: order; the generator lists them from here.
DESCRIPTORS: dict[str, str] = {
    "established": "established_term",
    "loanword": "cognate_loanword",
    "coinage": "coined_neologism",
    "transliteration": "transliteration",
    "region": "regional",
    "formal": "register_formal",
    "informal": "register_informal",
}
#: What each descriptor hashtag says about a word, for reviewers. The
#: template's hashtag table is rendered from this, in :data:`DESCRIPTORS`
#: order; a test holds the two to the same keys.
DESCRIPTOR_MEANINGS: dict[str, str] = {
    "established": (
        "People already use it: in classrooms, textbooks or programming communities."
    ),
    "loanword": (
        "Borrowed from another language, often English, and used as it is or adapted."
    ),
    "coinage": "A new word, made for this concept.",
    "transliteration": (
        "A word from another language, written in your script by how it sounds."
    ),
    "region": "Used in one region or dialect, not everywhere the language is spoken.",
    "formal": "Formal register, the language of textbooks and official writing.",
    "informal": "Everyday, casual register.",
}
#: Format 2 hashtags that only give a 🔴 row's flag its reason
#: (``option_flags.reason``), never a descriptor of a word: nothing reaches
#: ``option_annotations`` for them, and on any other row they are refused. In
#: template order, after :data:`DESCRIPTORS`.
FLAG_HASHTAGS: dict[str, str] = {"harmful": "offensive"}
#: What each flag-only hashtag says, for reviewers; the template's hashtag table
#: lists these after :data:`DESCRIPTOR_MEANINGS`.
FLAG_HASHTAG_MEANINGS: dict[str, str] = {
    "harmful": f"Offensive or harmful. Use it with {RESPONSES['flag']} only.",
}
#: Hashtags no longer read, with what replaced them.
_RETIRED_HASHTAGS = {"register": "#formal or #informal"}
#: ``#`` and a name. What comes before the ``#`` does not matter: a reviewer may
#: type a hashtag straight after a word, in any script. Whether the name stops
#: there is checked after the match (:func:`_runs_on`).
_HASHTAG_RE = re.compile(r"#([A-Za-z]+)")
#: A link: a URL with a scheme or a ``www.`` address up to the next space, or a
#: Markdown link target, which may hold one level of balanced parentheses
#: (``…/Register_(sociolinguistics)#formal``) and be followed by a title in
#: ``"…"``, ``'…'`` or ``(…)``, which GitHub shows only on hover. Its
#: ``#fragment`` and its title are never a hashtag.
#:
#: A URL is tried only where a run of scheme characters starts, so a long run
#: with no ``://`` after it is read once. Its scheme starts at the run's first
#: letter; what the run holds before that letter is ``before``, which is not
#: part of the link (:func:`_link_text`).
#:
#: A Markdown target is read one way only as well: the spaces after ``](`` are
#: taken whole, then the address with an optional title, or a title alone
#: (which needs a space before it), or nothing. No two parts of the pattern
#: can share one run of spaces, so a long run is read once.
_LINK_TITLE = r"""(?:"[^"]*"|'[^']*'|\([^()]*\))"""
_LINK_RE = re.compile(
    r"(?<![A-Za-z0-9+.-])(?P<before>[0-9+.-]*)[A-Za-z][A-Za-z0-9+.-]*://\S+|www\.\S+"
    r"|\]\(\s*(?!\s)"
    rf"(?:(?:[^()\s]|\([^()\s]*\))+(?:\s+{_LINK_TITLE})?|(?<=\s){_LINK_TITLE})?"
    r"\s*\)"
)
#: Where a bare link's own text starts: after its scheme's ``://``, or after ``www.``.
_LINK_START_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://|www\.")
#: A hashtag as typed: ``#`` or a full-width ``＃``, its name in ASCII or
#: full-width letters (NFKC reads both alike).
_TYPED_HASHTAG_RE = re.compile(r"[#\uff03]([A-Za-z\uff21-\uff3a\uff41-\uff5a]+)")
#: Every code point a Latin letter can stand on, as ``(first, last)`` ranges: the
#: letters whose Unicode name starts ``LATIN``, and the code points still
#: unassigned in the blocks named Latin (Basic Latin to Latin Extended-G). Derived
#: from Unicode 17.0 (Python 3.15), so :func:`_runs_on` reads a Latin letter alike
#: on every supported Python, a letter a newer Unicode added included. A digit or
#: combining mark from a newer Unicode, or a character whose NFKC form changed,
#: still follows the running interpreter. A test holds the table to the running
#: interpreter's letter names.
_LATIN_LETTERS: tuple[tuple[int, int], ...] = (
    (0x0041, 0x005A), (0x0061, 0x007A), (0x00C0, 0x00D6), (0x00D8, 0x00F6),
    (0x00F8, 0x02AF), (0x1D00, 0x1D25), (0x1D62, 0x1D65), (0x1D6B, 0x1D77),
    (0x1D79, 0x1D9A), (0x1E00, 0x1EFF), (0x2090, 0x209C), (0x2184, 0x2184),
    (0x2C60, 0x2C7C), (0x2C7E, 0x2C7F), (0xA722, 0xA76F), (0xA771, 0xA787),
    (0xA78B, 0xA7F0), (0xA7F5, 0xA7F7), (0xA7FA, 0xA7FF), (0xAB30, 0xAB5A),
    (0xAB60, 0xAB64), (0xAB66, 0xAB68), (0xAB6C, 0xAB6F), (0xFB00, 0xFB06),
    (0x10786, 0x10786), (0x107B1, 0x107B1), (0x107BB, 0x107BF), (0x1DF00, 0x1DFFF),
)  # fmt: skip

#: A flag's reason when its Comments name none: the tag covers a wrong
#: meaning, a harmful word and a wrong register, and Comments says which.
_FLAG_REASON = "wrong_meaning"
#: Descriptor kinds that name a flag's reason (``option_flags.reason``).
_FLAG_REASONS = {
    "register_formal": "register_mismatch",
    "register_informal": "register_mismatch",
    "transliteration": "transliteration",
}

#: The columns a reviewer must leave as they are, by position.
_FIXED_COLUMNS = ("Key", "English", "current word", "Applies to")
#: Columns per term row, by template format.
_COLUMNS = {1: 6, 2: 7}

#: The boxes under a format 1 file's "Before you submit", in template order:
#: the five Required statements :mod:`review_declarations` holds, then the
#: Optional research box, which only format 1 asks.
_CONSENT_FIELDS = (*REQUIRED, "research_use")
_REQUIRED_BOXES = len(REQUIRED)

#: The About-you relationship options, in template order: (rung, native_or_fluent).
#: Only a native claim earns ``native_claimed``: the rung is a published weight,
#: and "fluent" must not inherit a native speaker's (the issue lane's rule).
_RELATIONSHIPS = (
    ("native_claimed", True),
    ("contributor", True),
    ("contributor", False),
    ("contributor", False),
)

#: The credit options, in template order. The third carries a name in a code span.
_CREDITS = CREDIT_KEYS
_NAME_PLACEHOLDER = "<name>"
_USERNAME_PLACEHOLDER = "<your-github-username>"

#: ``terms.category`` values a template section's keys resolve through.
_SECTION_CATEGORIES: dict[str, tuple[str, ...]] = {
    "keywords": ("keyword",),
    "builtins": ("builtin_func", "builtin_type", "special_constant"),
    "exceptions": ("exception",),
    "implicit_params": ("implicit_param",),
}

_ABOUT = "About you"
_CONSENT = "Before you submit"
_NOTES = "Notes for Future Updates"


class ReviewFileRefused(ValueError):
    """A review file the lane will not import, with every problem found.

    Each problem names the row key or the line it is about, so the report can
    go back to the reviewer as it is.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = list(problems)
        super().__init__("review file refused:\n- " + "\n- ".join(self.problems))


@dataclass(frozen=True)
class PullRequest:
    """The pull request that carried the file, as GitHub reports it."""

    url: str
    number: int
    author: str
    created_at: str | None = None
    #: The pull request description, as GitHub returns it. A format 2 review's
    #: declarations are read from it (CORE-3167).
    description: str | None = None
    #: The login of whoever saved the description last (the author when it was
    #: never edited; ``None`` when GitHub names no account for the last edit),
    #: and when.
    description_editor: str | None = None
    description_edited_at: str | None = None


@dataclass(frozen=True)
class ReviewRow:
    """One term row of a review file, with the verdict its cells carry.

    ``verdict`` is format 1's ``endorse``, ``keep``, ``suggest``, ``comment``
    or ``untouched``, or format 2's ``endorse``, ``keep`` (endorse + note),
    ``prefer``, ``flag``, ``unsure`` or ``unanswered``. ``response`` is the
    format 2 tag as the template spells it (``None`` in format 1), and in
    format 2 ``suggested`` is read whatever the response.
    """

    key: str
    line: int
    current: str | None
    applies_to: str
    inherited_from: str | None
    suggested: str
    comments: str
    verdict: str
    comment: str | None
    response: str | None = None
    descriptors: tuple[str, ...] = ()
    flag_reason: str | None = None


@dataclass
class ReviewFile:
    """What a review file says, read against the template it was copied from."""

    meta: TemplateMetadata
    rows: list[ReviewRow]
    username: str | None
    relationship: int | None
    ticked: dict[str, bool]
    consent_version: str | None
    credit: tuple[str, str | None] | None
    locale_notes: str | None
    notes: list[str] = field(default_factory=list)

    @property
    def answered(self) -> list[ReviewRow]:
        return [
            row for row in self.rows if row.verdict not in ("untouched", "unanswered")
        ]


@dataclass
class ParsedReview:
    """The bundle plus everything the parser could not carry into it."""

    bundle: dict
    notes: list[str]
    review: ReviewFile
    #: What the pull request description declared (format 2), else ``None``.
    declarations: Declarations | None = None


# --- reading ---------------------------------------------------------------------


def _lines(text: str) -> list[str]:
    return split_lines(text)


def _sections(
    lines: list[str], titles: list[str]
) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """``title -> (first body line, end)`` for the *titles*, matched in order outside fences.

    In-order matching keeps a heading typed into an earlier section inert, as
    the issue lane does. A title that never appears is returned as missing.
    """
    found: list[tuple[str, int]] = []
    expected = 0
    in_fence = False
    for index, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        match = None if in_fence else _HEADING_RE.match(line)
        if match is None or expected >= len(titles):
            continue
        try:
            position = titles.index(match.group("title"), expected)
        except ValueError:
            continue
        found.append((titles[position], index))
        expected = position + 1
    spans: dict[str, tuple[int, int]] = {}
    for number, (title, index) in enumerate(found):
        end = found[number + 1][1] if number + 1 < len(found) else len(lines)
        spans[title] = (index + 1, end)
    return spans, [title for title in titles if title not in spans]


def _headings(lines: list[str]) -> list[str]:
    titles: list[str] = []
    in_fence = False
    for line in lines:
        if line.startswith(("```", "~~~")):
            in_fence = not in_fence
        elif not in_fence and (match := _HEADING_RE.match(line)):
            titles.append(match.group("title"))
    return titles


def _cells(line: str) -> list[str]:
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    return [cell.strip().replace("\\|", "|") for cell in _CELL_SPLIT_RE.split(body)]


def _term_rows(lines: list[str]) -> list[tuple[int, list[str]]]:
    """``(line index, cells)`` of every term row outside code fences."""
    rows: list[tuple[int, list[str]]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or not line.lstrip().startswith("|"):
            continue
        cells = _cells(line)
        if cells and _KEY_CELL_RE.match(cells[0]):
            rows.append((index, cells))
    return rows


def _header_rows(lines: list[str]) -> list[tuple[int, str]]:
    return [
        (index, line)
        for index, line in enumerate(lines)
        if line.lstrip().startswith("| Key |")
    ]


#: One cell of a table's separator row, as GitHub reads it: dashes, with a
#: colon at either end for the alignment.
_SEPARATOR_CELL_RE = re.compile(r":?-+:?")


def _is_separator(line: str, columns: int) -> bool:
    """Whether *line* is the separator row of a table of *columns* columns.

    Only spaces and tabs may stand around a cell's dashes. GitHub takes any
    other space (a no-break space, an ideographic space) as the cell's text,
    and then draws no table.
    """
    body = line.strip(" \t")
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") else body
    cells = body.split("|")
    return len(cells) == columns and all(
        _SEPARATOR_CELL_RE.fullmatch(cell.strip(" \t")) for cell in cells
    )


def _undrawn_tables(
    lines: list[str], rows: list[tuple[int, list[str]]]
) -> list[tuple[int, str]]:
    """``(line index, fault)`` for each table that holds term rows and is not drawn as it is read.

    A table is a run of lines that start with ``|``. GitHub draws the line
    directly above the separator row as the header, and draws a table only
    when the two have as many cells. The cells are read by position under the
    run's first line, so that line must be the header (fault ``header`` at
    the run's first line: the header was removed or reworded) and the next must
    be its separator (fault ``separator`` at the run's second line: a second
    header stands under a copy of the first, or the separator was removed).
    Otherwise the table would be read one way and shown another. One pass.
    """
    holds_row = {index for index, _ in rows}
    faults: list[tuple[int, str]] = []
    start: int | None = None
    checked = False
    for index, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            start = None
            continue
        if start is None:
            start, checked = index, False
        if index not in holds_row or checked:
            continue
        checked = True
        if not lines[start].lstrip().startswith("| Key |"):
            faults.append((start, "header"))
        elif start + 1 >= len(lines) or not _is_separator(
            lines[start + 1], len(_cells(lines[start]))
        ):
            faults.append((start + 1, "separator"))
    return faults


def _checkboxes(lines: list[str]) -> list[tuple[bool, str]]:
    """``(ticked, label)`` per checkbox item, continuation lines joined."""
    boxes: list[tuple[bool, list[str]]] = []
    for line in lines:
        match = _CHECKBOX_RE.match(line)
        if match:
            boxes.append((match.group("mark") in "xX", [match.group("label").strip()]))
        elif boxes and line.startswith("  ") and line.strip():
            boxes[-1][1].append(line.strip())
    # Joined once per box, so a label of many lines is built in one pass.
    return [(ticked, " ".join(parts)) for ticked, parts in boxes]


def _answer(line: str) -> str:
    """The part of a ``… (keep one): a · b · c`` line after the colon."""
    return line.split("):", 1)[1].strip() if "):" in line else ""


def _line_starting(lines: list[str], prefix: str) -> str | None:
    return next((line for line in lines if line.startswith(prefix)), None)


def _pick(
    answer: str, options: list[str], *, prefixed: int | None = None
) -> int | None:
    """The one option *answer* keeps, by position; ``None`` unless exactly one is kept.

    The kept answer must BE an option (split on ``·``, case and spacing aside),
    never merely contain one: "non-native speaker" contains "native speaker",
    and the rung it would earn is a published weight. The option at index
    *prefixed* carries a fill-in (``this name: `<name>```) and matches by its
    text before the code span.
    """
    parts = [part.strip().casefold() for part in answer.split("·") if part.strip()]
    if len(parts) != 1:
        return None
    for index, option in enumerate(options):
        folded = option.casefold()
        if parts[0] == folded or (index == prefixed and parts[0].startswith(folded)):
            return index
    return None


def _verdict(suggested: str, comments: str) -> tuple[str, str | None]:
    if suggested:
        return "suggest", comments or None
    if not comments:
        return "untouched", None
    rest = comments
    tick = next((mark for mark in TICKS if comments.startswith(mark)), None)
    if tick is not None:
        # U+FE0F is the emoji presentation selector some keyboards add after ✔.
        rest = comments[len(tick) :].lstrip("\ufe0f").strip()
    keep = _KEEP_RE.match(rest)
    if keep is not None:
        return "keep", rest[keep.end() :].strip() or None
    if tick is not None:
        return "endorse", rest or None
    return "comment", comments


def _latin_letter(char: str) -> bool:
    """Whether *char* is a Latin letter, or a code point one may yet be (:data:`_LATIN_LETTERS`)."""
    point = ord(char)
    return any(first <= point <= last for first, last in _LATIN_LETTERS)


def _runs_on(text: str, end: int) -> bool:
    """Whether the hashtag name ending at *end* continues as the same word.

    It does when the next character is a Latin letter, a digit, ``_`` or
    ``-`` (``#regional``, ``#loanword-ish``, ``#formal2``), or a mark that
    changes the name's last letter. A letter of another script, punctuation,
    a space or the end of the cell stops it. Which letters are Latin comes from
    :data:`_LATIN_LETTERS`, not from the interpreter's Unicode names, and a
    code point the interpreter has not assigned yet runs on when the table
    holds it.
    """
    if end >= len(text):
        return False
    char = text[end]
    if char in "_-" or char.isdigit():
        return True
    category = unicodedata.category(char)
    if category.startswith("M"):
        return True
    return (category.startswith("L") or category == "Cn") and _latin_letter(char)


def _link_text(link: re.Match[str]) -> str:
    """The link a :data:`_LINK_RE` match holds, without what stands before its scheme."""
    return link.group()[len(link.group("before") or "") :]


def _without_comments(text: str) -> str:
    """*text* without its HTML comments, ``<!--`` to the next ``-->``, in one pass.

    An opener with no closer after it is text, as are all the openers after it.
    """
    kept: list[str] = []
    position = 0
    while (start := text.find("<!--", position)) >= 0:
        end = text.find("-->", start + 4)
        if end < 0:
            break
        kept.append(text[position:start])
        position = end + 3
    return "".join(kept) + text[position:] if position else text


def _follows(text: str, start: int) -> str:
    """What follows *start* in *text*, NFKC, as far as its first character needs.

    :func:`_runs_on` reads one character, so the rest of a link is not read
    again for each hashtag in it. NFKC never joins an ASCII character, or a
    full-width form of one, to what stands before it, so the text up to the
    next of those gives the same first character.
    """
    end = start + 1
    while end < len(text) and not (
        text[end].isascii() or "\uff01" <= text[end] <= "\uff5e"
    ):
        end += 1
    return unicodedata.normalize("NFKC", text[start:end])


def _hashtags_in_links(comments: str) -> list[str]:
    """Hashtag names the reader knows that a bare link swallowed, in order, once each.

    A URL or ``www.`` address runs to the next space, as GitHub's own links do,
    so in text written without spaces it takes the words after it, and a
    hashtag after those words, with it: :func:`_hashtags` never reads that
    hashtag. A link has swallowed text when a character outside ASCII, a
    full-width one included, stands between its scheme or ``www.`` and the
    ``#``, so this reads the text as typed, before NFKC. A link's own anchor
    (``https://example.org/style#formal``) is ASCII all the way and is not
    counted, nor is a Markdown link target or its title.
    """
    text = _without_comments(comments)
    names: list[str] = []
    for link in _LINK_RE.finditer(text):
        found = _link_text(link)
        start = _LINK_START_RE.match(found)
        if start is None:  # a Markdown link target, ``](…)``
            continue
        # Where the link first holds a character outside ASCII, found once.
        outside = next(
            (i for i in range(start.end(), len(found)) if not found[i].isascii()),
            len(found),
        )
        for match in _TYPED_HASHTAG_RE.finditer(found, start.end()):
            name = unicodedata.normalize("NFKC", match.group(1)).casefold()
            if (
                (name in DESCRIPTORS or name in FLAG_HASHTAGS)
                and name not in names
                and outside < match.start()
                and not _runs_on(_follows(found, match.end()), 0)
            ):
                names.append(name)
    return names


def _hashtags(comments: str) -> tuple[tuple[str, ...], list[str], list[str]]:
    """``(annotation kinds, retired hashtags, flag-only hashtags)`` in a Comments cell.

    Each in order, once each. Case aside, and NFKC first, so a full-width
    ``＃`` reads as ``#``. A hashtag is read after a space or straight after a
    word in any script; one whose name runs on (:func:`_runs_on`) is another
    word. Links (:data:`_LINK_RE`) and HTML comments are never read. Unknown
    hashtags are left as comment text.
    """
    kinds: list[str] = []
    retired: list[str] = []
    flag_only: list[str] = []
    text = unicodedata.normalize("NFKC", _without_comments(comments))
    # A link leaves a space. What a run holds before its scheme (digits and
    # ``+.-``) goes with it: it holds no ``#``, and a hashtag's name cannot end
    # where it starts, since the name's letters would then open the run.
    text = _LINK_RE.sub(" ", text)
    for match in _HASHTAG_RE.finditer(text):
        if _runs_on(text, match.end()):
            continue
        name = match.group(1).casefold()
        if name in DESCRIPTORS and DESCRIPTORS[name] not in kinds:
            kinds.append(DESCRIPTORS[name])
        elif name in _RETIRED_HASHTAGS and name not in retired:
            retired.append(name)
        elif name in FLAG_HASHTAGS and name not in flag_only:
            flag_only.append(name)
    return tuple(kinds), retired, flag_only


def _starts_with_tag(comments: str) -> bool:
    """Whether a format 1 Comments cell opens with a format 2 sign or tag (``🔴 flag: rude``)."""
    text = comments.strip()
    if text[:1] in RESPONSES.values():
        return True
    head = re.split(r"[:,.\-]", text, maxsplit=1)[0]
    return bool(head.strip()) and _response(head)[0] is not None


def _descriptors_for(
    key: str,
    response: str,
    verdict: str,
    current: str | None,
    suggested: str,
    comments: str,
    notes: list[str],
) -> tuple[str, ...]:
    """The annotation kinds a format 2 row records, with a note for any it cannot.

    On a flag row they describe the flagged word, with or without a word in
    Suggested, and ride on the flag. On any other row a hashtag describes the
    word in Suggested when the row has one, otherwise the word already in the
    pack, and rides on that word's endorsement, so on an unsure row with no
    word in Suggested it stays in the comment and a note says so.
    """
    kinds, retired, _ = _hashtags(comments)
    for name in _hashtags_in_links(comments):
        notes.append(
            f"`{key}`: #{name} stands inside a link (a link runs to the next space), "
            "so it is not read as a hashtag; if it was meant as one, put a space "
            "before it"
        )
    for name in retired:
        notes.append(
            f"`{key}`: #{name} is no longer read; use {_RETIRED_HASHTAGS[name]}. "
            "It stays in the comment"
        )
    if {"register_formal", "register_informal"} <= set(kinds):
        notes.append(
            f"`{key}`: both #formal and #informal describe the same word; both are "
            "recorded, so ask which the reviewer meant"
        )
    if verdict == "flag":
        return kinds
    if kinds and not suggested and current is None:
        notes.append(
            f"`{key}`: the hashtags describe no word (the pack has none for this term "
            "and `Suggested` is empty), so they stay in the comment"
        )
        return ()
    if kinds and not suggested and verdict not in ("endorse", "keep"):
        notes.append(
            f"`{key}`: the hashtags describe the word already in the pack, which a "
            f"{RESPONSES[response]} ({response}) row does not endorse, so they stay "
            "in the comment and are not recorded as descriptors"
        )
        return ()
    return kinds


def _flag_reason(key: str, comments: str, notes: list[str]) -> str:
    """The reason a 🔴 row's flag records, from the hashtags in its Comments.

    ``#harmful`` names an offensive word and wins wherever it stands, with a
    note naming each reason it outranked: a harmful word in a shipped pack
    must be findable, never filed under a register. Otherwise ``#formal`` or
    ``#informal`` names the wrong register, ``#transliteration`` a
    transliteration; none of them leaves :data:`_FLAG_REASON`. When the
    Comments name both of those, the first in reading order wins and a note
    says so.
    """
    kinds, _, flag_only = _hashtags(comments)
    reasons = list(dict.fromkeys(_FLAG_REASONS[k] for k in kinds if k in _FLAG_REASONS))
    if flag_only:
        name = flag_only[0]
        kept = FLAG_HASHTAGS[name]
        outranked = [reason for reason in reasons if reason != kept]
        if outranked:
            notes.append(
                f"`{key}`: #{name} records the flag as {kept}; "
                f"{', '.join(outranked)} was not kept as its reason"
            )
        return kept
    if len(reasons) > 1:
        notes.append(
            f"`{key}`: the flag names more than one reason ({', '.join(reasons)}); "
            f"recorded as {reasons[0]}, the first in `Comments`"
        )
    return reasons[0] if reasons else _FLAG_REASON


def _same_word(suggested: str, current: str) -> bool:
    """Whether Suggested names the current word: the repository's text identity.

    Store NFC, compare NFKC plus casefold (``legesher_core.text_identity``,
    which this package cannot import; ``schema_v2.is_identity_translation``
    folds the same way). A case or compatibility variant is the same word.
    """

    def fold(text: str) -> str:
        return unicodedata.normalize("NFKC", text.strip()).casefold()

    return fold(suggested) == fold(current)


_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf", "Zs", "Zl", "Zp"})
#: Letters that draw nothing: the Hangul fillers and the blank Braille cell.
_FILLERS = frozenset("\u115f\u1160\u3164\uffa0\u2800")
#: Marks and reserved code points that draw nothing, as ``(first, last)``
#: ranges: what Unicode lists as ignorable by default and the categories above
#: do not cover (the grapheme joiner, the Khmer inherent vowels, the Mongolian
#: and the other variation selectors, and the reserved ranges beside them), and
#: two blanks it does not list (the Khitan filler, the null notehead).
_BLANK_RANGES: tuple[tuple[int, int], ...] = (
    (0x034F, 0x034F), (0x17B4, 0x17B5), (0x180B, 0x180F), (0x2065, 0x2065),
    (0xFE00, 0xFE0F), (0xFFF0, 0xFFF8), (0x16FE4, 0x16FE4), (0x1D159, 0x1D159),
    (0xE0000, 0xE0FFF),
)  # fmt: skip


def _hidden(char: str) -> bool:
    """Whether *char* draws nothing a reader can see (spaces aside).

    Not every such character can be listed: a word of one this misses is
    still a word here, and the gate's script check stops it.
    """
    point = ord(char)
    return (
        unicodedata.category(char) in _INVISIBLE_CATEGORIES - {"Zs"}
        or any(first <= point <= last for first, last in _BLANK_RANGES)
        or char in _FILLERS
    )


def _visible(text: str) -> bool:
    """Whether *text* shows anything once rendered.

    A required Comments cell holding only spaces, format characters (U+200B,
    a bidi mark), an HTML comment or ``&nbsp;`` says nothing, so it counts as
    empty.
    """
    rendered = html.unescape(_without_comments(text))
    return any(
        not char.isspace() and unicodedata.category(char) != "Zs" and not _hidden(char)
        for char in rendered
    )


_ECHO_LIMIT = 60


def _echo(cell: str) -> str:
    """*cell* as an inert code span a report can carry, long cells cut, hidden characters named."""
    shown = cell if len(cell) <= _ECHO_LIMIT else cell[:_ECHO_LIMIT] + "..."
    hidden = sorted({char for char in cell if _hidden(char)})
    named = ", ".join(
        f"U+{ord(char):04X} {unicodedata.name(char, 'an unnamed character')}"
        for char in hidden
    )
    return code_span(shown) + (f" (with {named}, which does not show)" if named else "")


def _format_2_problems(
    response: str,
    current: str | None,
    suggested: str,
    comment: str | None,
    notes: list[str],
    key: str,
) -> list[str]:
    """What a format 2 row still needs, in the reviewer's words; empty when it reads.

    A Suggested that repeats the current word contradicts ``prefer another``
    and ``flag``; on the other answers it says nothing more than the response
    does, so it is dropped with a note.
    """
    sign = RESPONSES[response]
    problems: list[str] = []
    if current is None and response in ("endorse", "endorse + note", "flag"):
        problems.append(
            f"this pack has no word for this term yet, so there is nothing to "
            f"{'flag' if response == 'flag' else 'endorse'}. Answer "
            f"{RESPONSES['prefer another']} (prefer another) with a first word in "
            f"Suggested, or {RESPONSES['unsure']} (unsure) with your reason in Comments"
        )
        return problems
    if response == "endorse + note" and comment is None:
        problems.append(
            f"{sign} (endorse + note) needs the limit in Comments; write it there, or "
            f"answer {RESPONSES['endorse']} (endorse)"
        )
    if suggested.startswith("#"):
        problems.append(
            f"`Suggested` holds {code_span(suggested)}, a hashtag; hashtags go in "
            "`Comments`, and `Suggested` holds a word you would teach"
        )
    if response == "prefer another" and not suggested:
        problems.append(
            f"{sign} (prefer another) needs the word you would teach in Suggested"
        )
    if response == "flag" and comment is None:
        problems.append(
            f"{sign} (flag) needs the reason in Comments: what is wrong with the word"
        )
    if response == "unsure" and comment is None:
        problems.append(
            f"{sign} (unsure) needs the reason in Comments: what you would need to "
            "know to answer"
        )
    if response != "flag" and comment is not None:
        flag = RESPONSES["flag"]
        problems += [
            f"#{name} gives a flag its reason and goes on a {flag} (flag) row only; "
            f"answer {flag} with the reason in Comments (a word in Suggested still "
            f"counts on a {flag} row)"
            for name in _hashtags(comment)[2]
        ]
    if suggested and current is not None and _same_word(suggested, current):
        if response in ("prefer another", "flag"):
            problems.append(
                f"Suggested repeats the word already in the pack, which contradicts "
                f"{sign} ({response}); put another word in Suggested"
                + (", or leave it empty" if response == "flag" else "")
            )
        else:
            notes.append(
                f"`{key}`: Suggested repeats the current word; read as no other word"
            )
    if response == "prefer another" and suggested and comment is None:
        notes.append(
            f"`{key}`: a suggestion without reasoning; ask for it in the reply"
        )
    return problems


def _unwrap(cell: str) -> str:
    match = re.fullmatch(r"`([^`]+)`", cell)
    return match.group(1) if match else cell


def _response(cell: str) -> tuple[str | None, str | None]:
    """A format 2 Response cell: ``(tag, None)``, ``(None, None)`` when not answered yet, or ``(None, why)``.

    The answer is a sign (``🟢``), or GitHub's shortcode for it
    (``:green_circle:``, :data:`_SHORTCODES`). An optional U+FE0F (or U+FE0E)
    may follow it, and so may the tag's own name, bare or in brackets
    (``🟢 endorse``, ``🟢 (endorse)``), case and spacing aside (NFKC first, so a
    full-width letter or plus reads as its ASCII form). A name that is not the
    sign's is ambiguous, and a name without its sign is refused with the sign
    to write.
    """
    # Format characters (a bidi mark from a right-to-left keyboard, U+200B)
    # carry nothing in a cell of fixed signs and names, so they are dropped.
    text = "".join(
        char
        for char in unicodedata.normalize("NFKC", _unwrap(cell.strip()))
        if unicodedata.category(char) != "Cf"
    ).strip()
    if not text:
        return None, None
    sign: str | None = None
    shortcode = _SHORTCODE_RE.match(text)
    if shortcode and shortcode.group(1).casefold() in _SHORTCODES:
        sign, text = _SHORTCODES[shortcode.group(1).casefold()], text[shortcode.end() :]
    elif text[0] in _SIGNS:
        sign, text = text[0], text[1:].lstrip("\ufe0e\ufe0f")
    words = "+".join(part.strip() for part in " ".join(text.split()).split("+"))
    words = words.casefold()
    if sign is not None and words.startswith("(") and words.endswith(")"):
        words = words[1:-1].strip()
    if not words or (sign == UNANSWERED and words == _UNANSWERED_NAME):
        return _SIGNS[sign] if sign is not None else None, None
    tag = _WORDS.get(words)
    if tag is None and any(char in _SIGNS for char in text):
        return None, (
            f"reads {_echo(cell)}: type the emoji only, first in the cell (for example "
            f"{RESPONSES['endorse']} for endorse); a word you would teach goes in "
            "Suggested and anything else in Comments"
        )
    if tag is None:
        return None, (
            f"reads {_echo(cell)}, which is not a Response tag. Write one emoji: "
            f"{_TAG_LIST}. A word you would teach goes in Suggested and anything else "
            "in Comments"
        )
    if sign is None:
        return None, (
            f"reads {_echo(cell)}: write the emoji, not the name. Use {RESPONSES[tag]} "
            f"for {tag}"
        )
    if _SIGNS[sign] != tag:
        if _SIGNS[sign] is None:
            return None, (
                f"reads {_echo(cell)}: the emoji {sign} means not answered yet, but the "
                f"words say {tag}. Replace the cell with {RESPONSES[tag]}"
            )
        return None, (
            f"reads {_echo(cell)}: the emoji {sign} means {_SIGNS[sign]} but the words "
            f"say {tag}. Keep one emoji: {RESPONSES[tag]} for {tag} or {sign} for "
            f"{_SIGNS[sign]}"
        )
    return tag, None


def _format_1_declarations(
    lines: list[str],
    spans: dict[str, tuple[int, int]],
    template_lines: list[str],
    template_spans: dict[str, tuple[int, int]],
    problems: list[str],
    notes: list[str],
) -> tuple[
    str | None, int | None, dict[str, bool], str | None, tuple[str, str | None] | None
]:
    """A format 1 file's About you and Before you submit, read against its template.

    ``(username, relationship, ticked, consent_version, credit)``; problems and
    notes are appended to the caller's lists.
    """

    def body(
        source: list[str], span_map: dict[str, tuple[int, int]], title: str
    ) -> list[str]:
        start, end = span_map.get(title, (0, 0))
        return source[start:end]

    # About you.
    about = body(lines, spans, _ABOUT)
    template_about = body(template_lines, template_spans, _ABOUT)
    username: str | None = None
    user_line = _line_starting(about, "- GitHub username:")
    if user_line is None:
        problems.append("About you: the '- GitHub username:' line is missing")
    else:
        span = _CODE_SPAN_RE.search(user_line)
        typed = span.group(1).strip() if span else ""
        username = None if typed in ("", _USERNAME_PLACEHOLDER) else typed
    relationship: int | None = None
    template_rel = _line_starting(template_about, "- Your relationship to")
    review_rel = _line_starting(about, "- Your relationship to")
    rel_options = [part.strip() for part in _answer(template_rel or "").split("·")]
    if len(rel_options) != len(_RELATIONSHIPS):
        raise ValueError(
            f"the template's relationship line changed shape: {template_rel!r}"
        )
    if review_rel is None:
        problems.append("About you: the '- Your relationship to' line is missing")
    elif _answer(review_rel) != _answer(template_rel or ""):
        relationship = _pick(_answer(review_rel), rel_options)
    if relationship is None:
        notes.append(
            "the relationship line under About you does not keep exactly one answer: "
            "recorded at the 'contributor' rung, the safe default; ask in the reply"
        )

    # Before you submit.
    consent = body(lines, spans, _CONSENT)
    template_consent = body(template_lines, template_spans, _CONSENT)
    boxes = _checkboxes(consent)
    template_boxes = _checkboxes(template_consent)
    if len(template_boxes) != len(_CONSENT_FIELDS):
        raise ValueError(
            f"the template carries {len(template_boxes)} boxes, not {len(_CONSENT_FIELDS)}"
        )
    ticked: dict[str, bool] = {}
    consent_version: str | None = None
    if [label for _, label in boxes] != [label for _, label in template_boxes]:
        problems.append(
            "Before you submit: the boxes differ from the template's "
            f"({len(boxes)} found, {len(template_boxes)} expected, or a label was "
            "reworded). Tick the boxes; do not edit their wording."
        )
    else:
        ticked = {name: mark for name, (mark, _) in zip(_CONSENT_FIELDS, boxes)}
        for name, (mark, label) in list(zip(_CONSENT_FIELDS, boxes))[:_REQUIRED_BOXES]:
            if not mark:
                problems.append(
                    f"Before you submit: the required box '{label}' is not ticked"
                )
        version = _PRIVACY_VERSION_RE.search(
            template_boxes[_CONSENT_FIELDS.index("privacy")][1]
        )
        if version is None:
            raise ValueError("the template's privacy box names no notice version")
        consent_version = version.group("version")

    credit: tuple[str, str | None] | None = None
    template_credit = _line_starting(template_consent, "Credit me as")
    review_credit = _line_starting(consent, "Credit me as")
    credit_options = [
        part.strip() for part in _answer(template_credit or "").split("·")
    ]
    if len(credit_options) != len(_CREDITS):
        raise ValueError(
            f"the template's credit line changed shape: {template_credit!r}"
        )
    if review_credit is not None and _answer(review_credit) != _answer(
        template_credit or ""
    ):
        name_prefix = credit_options[2].split("`", 1)[0].strip()
        choice = _pick(
            _answer(review_credit), [*credit_options[:2], name_prefix], prefixed=2
        )
        if choice is not None and _CREDITS[choice] == "name":
            span = _CODE_SPAN_RE.search(_answer(review_credit))
            name = span.group(1).strip() if span else ""
            credit = None if name in ("", _NAME_PLACEHOLDER) else ("name", name)
        elif choice is not None:
            credit = (_CREDITS[choice], None)
    if credit is None:
        notes.append(
            "the credit line does not keep exactly one choice (or names no name): "
            "recorded as 'anonymous', the default; ask in the reply"
        )

    return username, relationship, ticked, consent_version, credit


def read_review(text: str, template_text: str) -> tuple[ReviewFile | None, list[str]]:
    """Read *text* against *template_text*; the file (when readable) and every problem.

    The gate wants both halves: a report of what is wrong AND the rows it could
    still check. :func:`read_review_file` is the refusing form the importer uses.
    """
    problems: list[str] = []
    notes: list[str] = []
    template_lines = _lines(template_text)
    lines = _lines(text)
    template_meta = parse_metadata_line(template_text)

    # Before anything reads a line: what a line costs to read grows with its
    # length, and the file is a contributor's.
    too_long = [n for n, line in enumerate(lines, start=1) if len(line) > MAX_LINE]
    if too_long:
        return None, [
            f"{_line_numbers(too_long)} {'is' if len(too_long) == 1 else 'are'} longer "
            f"than {MAX_LINE} characters, so the file was not read. Shorten what is "
            "written there; a long note can be broken into shorter lines"
        ]
    try:
        meta = parse_metadata_line(text)
    except ReviewTemplateError as error:
        return None, [f"line 1: {error}"]
    if lines[0] != template_lines[0]:
        problems.append(
            "line 1: the hidden first line pins "
            + ", ".join(
                code_span(v)
                for v in (meta.pack, meta.pack_version, meta.python, meta.digest)
            )
            + "; the template it is checked against pins "
            + ", ".join(
                code_span(v)
                for v in (
                    template_meta.pack,
                    template_meta.pack_version,
                    template_meta.python,
                    template_meta.digest,
                )
            )
            + " (pack, version, Python, digest)"
            + (
                f", and format={meta.format} where the template has "
                f"format={template_meta.format}"
                if meta.format != template_meta.format
                else ""
            )
            + ". A review is read only against the exact template it was copied from."
        )
    for number, line in enumerate(lines[1:], start=2):
        if METADATA_PREFIX in line:
            problems.append(
                f"line {number}: a second {METADATA_PREFIX} line; a review file "
                "carries exactly one, on line 1"
            )

    titles = _headings(template_lines)
    spans, missing = _sections(lines, titles)
    template_spans, _ = _sections(template_lines, titles)
    for title in missing:
        problems.append(f"the section '## {title}' is missing; it is in the template")
    found = _headings(lines)
    for title in sorted({title for title in titles if found.count(title) > 1}):
        notes.append(
            f"the heading '## {title}' appears {found.count(title)} times; the section "
            "was read from the first, so text after a repeat may belong elsewhere"
        )

    def body(
        source: list[str], span_map: dict[str, tuple[int, int]], title: str
    ) -> list[str]:
        start, end = span_map.get(title, (0, 0))
        return source[start:end]

    # The declarations: a format 1 file carries them; a format 2 review's are
    # in the pull request description, read by parse_review_file.
    username: str | None = None
    relationship: int | None = None
    ticked: dict[str, bool] = {}
    consent_version: str | None = None
    credit: tuple[str, str | None] | None = None
    if template_meta.format == 1:
        username, relationship, ticked, consent_version, credit = (
            _format_1_declarations(
                lines, spans, template_lines, template_spans, problems, notes
            )
        )

    # Term tables. The notes section is free text: a table pasted there is prose.
    form = template_meta.format
    columns = _COLUMNS[form]
    tables = list(lines)
    start, end = spans.get(_NOTES, (0, 0))
    tables[start:end] = [""] * (end - start)
    template_rows = {cells[0]: cells for _, cells in _term_rows(template_lines)}
    template_headers = {line for _, line in _header_rows(template_lines)}
    headers = _header_rows(tables)
    # Tables in the other format's shape (a format 1 file given a Response
    # column, or a first line changed to the other format) are one problem,
    # said once, not one per row.
    other = next(
        (
            (version, count)
            for version, count in _COLUMNS.items()
            if count != columns
            and headers
            and all(len(_cells(line)) == count for _, line in headers)
        ),
        None,
    )
    if other is not None:
        problems.append(
            f"the term tables have {other[1]} columns, the shape of review file format "
            f"{other[0]}, but the template this file is read against is format {form} "
            f"with {columns}. Keep the first line exactly as you copied it, and the "
            "columns of the template it came from"
        )
    for index, line in headers:
        if line not in template_headers and other is None:
            problems.append(
                f"line {index + 1}: a table header differs from the template's; "
                f"it has {len(_cells(line))} columns where the template has {columns}"
            )
    term_rows = _term_rows(tables)
    for index, fault in _undrawn_tables(tables, term_rows):
        if fault == "header":
            problems.append(
                f"line {index + 1}: the table that starts here has no header row, so "
                "its cells cannot be told apart: the header was removed or reworded. "
                "Copy the header row (it starts `| Key |`) back from the template"
            )
        else:
            problems.append(
                f"line {index + 1}: the line under a table's header row must be its "
                "separator row (`| --- | --- |`, one `---` per column), and this one "
                "is not, so the page shows the table another way than it is read. "
                "Copy the header row and the line under it back from the template"
            )
    rows: list[ReviewRow] = []
    unanswered: list[str] = []
    seen: dict[str, int] = {}
    for index, cells in term_rows:
        key = _KEY_CELL_RE.match(cells[0]).group("key")  # type: ignore[union-attr]
        number = index + 1
        if key in seen:
            problems.append(
                f"`{key}` appears more than once (lines {seen[key]} and {number})"
            )
            continue
        seen[key] = number
        expected = template_rows.get(cells[0])
        if expected is None:
            problems.append(f"`{key}` (line {number}) is not a row of this template")
            continue
        if len(cells) != columns:
            if other is not None and len(cells) == other[1]:
                continue
            problems.append(
                f"`{key}` (line {number}) has {len(cells)} columns where the template "
                f"has {columns}; a '|' inside a comment must be written '\\|'"
            )
            continue
        edited = False
        for column, (got, want) in enumerate(zip(cells[:4], expected[:4])):
            if got == want:
                continue
            edited = True
            name = _FIXED_COLUMNS[column]
            if unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", want):
                problems.append(
                    f"`{key}` (line {number}): the {name} cell differs from the template "
                    "only in Unicode normalization (an editor rewrote it); restore the "
                    "template's text"
                )
            else:
                problems.append(
                    f"`{key}` (line {number}): the {name} cell was edited; it must read "
                    f"{want} exactly as in the template"
                )
        if edited:
            continue
        current = None if expected[2] == NO_WORD else _unwrap(expected[2])
        inherited = _INHERITED_RE.search(expected[3])
        if form == 1:
            suggested = _unwrap(cells[4])
            comments = cells[5]
            response = None
            descriptors = ()  # format 1 files are not read for hashtags
            flag_reason = None
            verdict, comment = _verdict(suggested, comments)
            if current is None and verdict in ("endorse", "keep"):
                problems.append(
                    f"`{key}` (line {number}): this pack has no word for the term, so there "
                    "is nothing to endorse; put a word in Suggested, or a note without ✓ "
                    "or Keep in Comments"
                )
                continue
            if verdict == "keep" and comment is None:
                notes.append(
                    f"`{key}`: Keep without a note, recorded as a plain endorsement"
                )
            if verdict == "suggest" and comment is None:
                notes.append(
                    f"`{key}`: a suggestion without reasoning; ask for it in the reply"
                )
            if verdict == "comment" and _starts_with_tag(comments):
                notes.append(
                    f"`{key}`: Comments start with a format 2 tag, but this file was "
                    "copied from a format 1 template, so the row is commentary and no "
                    "vote; ask in the reply"
                )
        else:
            suggested = _unwrap(cells[5]).strip()
            # A cell that holds something and shows nothing, a code span of
            # spaces included, is said, never read as empty in silence.
            if cells[5] and not _visible(suggested):
                notes.append(
                    f"`{key}`: `Suggested` shows nothing but is not empty (it holds "
                    f"{_echo(cells[5])}); read as empty"
                )
                suggested = ""
            comments = cells[6]
            response, problem = _response(cells[4])
            if problem is not None:
                problems.append(f"`{key}` (line {number}): the Response cell {problem}")
                continue
            comment = comments if _visible(comments) else None
            descriptors = ()
            flag_reason = None
            if response is None:
                unanswered.append(f"`{key}` (line {number})")
                verdict = "unanswered"
            else:
                verdict = _RESPONSE_VERDICTS[response]
                row_problems = _format_2_problems(
                    response, current, suggested, comment, notes, key
                )
                if row_problems:
                    problems += [f"`{key}` (line {number}): {p}" for p in row_problems]
                    continue
                if suggested and current is not None and _same_word(suggested, current):
                    suggested = ""
                descriptors = _descriptors_for(
                    key, response, verdict, current, suggested, comments, notes
                )
                if response == "flag":
                    flag_reason = _flag_reason(key, comments, notes)
        if inherited is not None and verdict not in ("untouched", "unanswered"):
            notes.append(
                f"`{key}` is inherited from {inherited.group('base')}: the verdict is "
                f"recorded for {code_span(meta.bcp47)}, never for "
                f"{inherited.group('base')}"
            )
        rows.append(
            ReviewRow(
                key=key,
                line=number,
                current=current,
                applies_to=expected[3],
                inherited_from=inherited.group("base") if inherited else None,
                suggested=suggested,
                comments=comments,
                verdict=verdict,
                comment=comment,
                response=response,
                descriptors=descriptors,
                flag_reason=flag_reason,
            )
        )
    absent = [cell.strip("`") for cell in template_rows if cell.strip("`") not in seen]
    if form == 1 and absent:
        notes.append(
            f"{len(absent)} template row(s) deleted from the file: read as no opinion"
        )
    if unanswered:
        problems.append(
            f"{len(unanswered)} row(s) have no answer yet: the Response cell still reads "
            f"{UNANSWERED} or is empty. Every term needs one emoji, one of {_TAG_LIST}. "
            "Put one in " + ", ".join(unanswered)
        )
    if form != 1 and absent:
        lines_of = {
            cells[0].strip("`"): index + 1
            for index, cells in _term_rows(template_lines)
        }
        problems.append(
            f"{len(absent)} row(s) are missing from the file, and every term needs an "
            "answer: copy each back from the template and give it a tag: "
            + ", ".join(
                f"`{key}` (line {lines_of[key]} of the template)" for key in absent
            )
        )

    # Notes for Future Updates: what the reviewer added to the template's paragraph.
    template_notes = "\n".join(body(template_lines, template_spans, _NOTES)).strip()
    review_notes = "\n".join(body(lines, spans, _NOTES)).strip()
    added = (
        review_notes.replace(template_notes, "", 1).strip()
        if template_notes
        else review_notes
    )

    review = ReviewFile(
        meta=meta,
        rows=rows,
        username=username,
        relationship=relationship,
        ticked=ticked,
        consent_version=consent_version,
        credit=credit,
        locale_notes=added or None,
        notes=notes,
    )
    return review, problems


def template_words(template_text: str) -> dict[str, tuple[str, str | None, str]]:
    """``key -> (English term, current word or None, Applies to)`` for every row of a template."""
    words: dict[str, tuple[str, str | None, str]] = {}
    for _, cells in _term_rows(_lines(template_text)):
        key = _KEY_CELL_RE.match(cells[0]).group("key")  # type: ignore[union-attr]
        current = None if cells[2] == NO_WORD else _unwrap(cells[2])
        words[key] = (_unwrap(cells[1]), current, cells[3])
    return words


def read_review_file(text: str, template_text: str) -> ReviewFile:
    """Read a review file, refusing it with every problem when it cannot be trusted.

    Raises:
        ReviewFileRefused: naming each row or line that is wrong.
    """
    review, problems = read_review(text, template_text)
    if problems or review is None:
        raise ReviewFileRefused(problems)
    return review


def check_submitter(
    meta: TemplateMetadata, username: str | None, *, path: str, author: str
) -> list[str]:
    """Problems with where the file sits and who it names, against the PR author."""
    problems: list[str] = []
    folder = review_folder(meta.code, meta.bcp47)
    parts = PurePosixPath(path).parts
    name = parts[-1] if parts else ""
    rest: str | None = None
    if (
        len(parts) == 3
        and parts[:2] == ("reviews", folder)
        and name.startswith(f"{folder}-")
        and name.endswith(".md")
    ):
        rest = name[len(folder) + 1 : -len(".md")]
    if meta.format >= 2:
        problems += _format_2_name_problems(
            meta, rest, folder, path=path, author=author
        )
    else:
        problems += _format_1_name_problems(
            meta, rest, folder, path=path, author=author
        )
    if username is not None and username.casefold() != author.casefold():
        problems.append(
            f"About you: the GitHub username reads {code_span(username)}, but the pull request "
            f"was opened by {code_span(author)}"
        )
    return problems


#: The part of a format 2 name after ``<tag>-``: the prefix, a dotted version, the
#: username. Read from the left, so hyphens in the username never move the split.
_FORMAT_2_REST_RE = re.compile(
    rf"{re.escape(REVIEW_FILE_VERSION_PREFIX)}(?P<version>\d+(?:\.\d+)*)-(?P<user>.+)"
)


def _format_2_name_problems(
    meta: TemplateMetadata, rest: str | None, folder: str, *, path: str, author: str
) -> list[str]:
    """``reviews/<tag>/<tag>-v<pin>-<author>.md``, the version being the pin."""
    # The folder and the version come from the review's own first line.
    expected = code_span(
        f"reviews/{folder}/"
        + review_file_name(folder, author, meta.pack_version, format=meta.format)
    )
    pinned = f"{REVIEW_FILE_VERSION_PREFIX}{meta.pack_version}-"
    if rest is not None and rest.startswith(pinned) and len(rest) > len(pinned):
        version, named = meta.pack_version, rest[len(pinned) :]
    else:
        match = _FORMAT_2_REST_RE.fullmatch(rest or "")
        if match is None:
            return [
                f"{code_span(path)} is not where a review of this pin lives: expected {expected}"
            ]
        version, named = match["version"], match["user"]
    problems = []
    if version != meta.pack_version:
        problems.append(
            f"{code_span(path)}: the file name names pack version {code_span(version)}, but the "
            f"template it was copied from pins {code_span(meta.pack_version)}. The version in "
            f"the name must be the pin: expected {expected}"
        )
    if named.casefold() != author.casefold():
        problems.append(
            f"{code_span(path)}: the file name names {code_span(named)}, but the pull request "
            f"was opened by {code_span(author)}. The username in the name must be the "
            "account that opens "
            f"it: expected {expected}"
        )
    return problems


def _format_1_name_problems(
    meta: TemplateMetadata, rest: str | None, folder: str, *, path: str, author: str
) -> list[str]:
    """``<tag>-<author>.md``, or ``<tag>-<author>-<pin>.md`` after a bump."""
    # The folder and the version come from the review's own first line.
    first = f"reviews/{folder}/" + review_file_name(folder, author, format=1)
    later = f"reviews/{folder}/" + review_file_name(
        folder, author, meta.pack_version, format=1
    )
    named = rest
    if named is not None:
        suffix = f"-{meta.pack_version}"
        if named.endswith(suffix):
            named = named[: -len(suffix)]
    if named is None:
        return [
            f"{code_span(path)} is not where a review of this pin lives: expected "
            f"{code_span(first)} (or {code_span(later)} after a pack version bump)"
        ]
    if named.casefold() != author.casefold():
        return [
            f"{code_span(path)}: the file name names {code_span(named)}, but the pull request was "
            f"opened by {code_span(author)}. The username in the name must be the account "
            "that opens it."
        ]
    return []


# --- the bundle ------------------------------------------------------------------


def _concept(conn: sqlite3.Connection, key: str) -> list[str]:
    section, term = key.split(".", 1)
    categories = _SECTION_CATEGORIES.get(section, ())
    marks = ",".join("?" for _ in categories)
    return [
        slug
        for (slug,) in conn.execute(
            "SELECT DISTINCT c.slug FROM terms t JOIN concepts c ON c.id = t.concept_id"
            f" WHERE t.name = ? AND t.programming_language = 'python' AND t.category IN ({marks})"
            " ORDER BY c.slug",
            (term, *categories),
        )
    ]


def _endorse(
    response: dict,
    surface: str,
    comment: str | None,
    annotations: tuple[str, ...] = (),
    *,
    limited: bool = False,
) -> None:
    endorsement = {
        "surface_form": surface,
        "annotations": list(annotations),
        "comment": comment,
    }
    if limited:
        endorsement["limited"] = True
    response["endorsements"].append(endorsement)


def _record(
    row: ReviewRow,
    response: dict,
    conn: sqlite3.Connection,
    *,
    locale: str,
    notes: list[str],
) -> None:
    """Add what one answered row says to its concept's *response*.

    Format 1 rows carry one verdict. A format 2 row carries its verdict on the
    current word and, independently, an endorsement of the word in Suggested.
    """
    slug = response["concept"]
    # Format 2 descriptors describe the word in Suggested, else the current
    # word; on a flag row they describe the flagged word only.
    flagging = row.verdict == "flag"
    on_current = () if row.suggested and not flagging else row.descriptors
    on_suggested = row.descriptors if row.suggested and not flagging else ()
    if row.verdict in ("endorse", "keep"):
        # A format 2 "endorse + note" is marked; format 1's Keep is not (its
        # bundle bytes, and so its session uid, must not move).
        limited = row.verdict == "keep" and row.response is not None
        _endorse(response, row.current, row.comment, on_current, limited=limited)  # type: ignore[arg-type]
    elif row.verdict in ("suggest", "prefer"):
        _endorse(response, row.suggested, row.comment, on_suggested)
    elif row.verdict == "flag":
        surface = normalize_surface_form(row.current)  # type: ignore[arg-type]
        known = conn.execute(
            "SELECT 1 FROM options WHERE uid = ?",
            (option_uid(slug, locale, surface, None),),
        ).fetchone()
        if known:
            flag = {
                "surface_form": row.current,
                "reason": row.flag_reason or _FLAG_REASON,
                "comment": row.comment,
            }
            if on_current:
                flag["annotations"] = list(on_current)
            response["flags"].append(flag)
        else:
            response["commentary"].append(
                {"topic": "general", "body": f"flag: {row.comment}"}
            )
            notes.append(
                f"`{row.key}`: flagged, but {code_span(surface)} is not an option for "
                f"{locale} in this database, so the flag is recorded as commentary"
                + ("; its hashtags stay in that text" if on_current else "")
            )
    elif row.verdict == "unsure":
        response["commentary"].append(
            {"topic": "general", "body": f"unsure: {row.comment}"}
        )
    else:
        response["commentary"].append({"topic": "general", "body": row.comment})
    if row.response is not None and row.verdict != "prefer" and row.suggested:
        _endorse(response, row.suggested, None, on_suggested)


def description_problems(
    pull_request: PullRequest,
) -> tuple[Declarations, list[str]]:
    """What a format 2 review's pull request description declares, and what it still needs.

    The description is read only as its author saved it last; a description
    GitHub did not return is refused, never read as empty.
    """
    if pull_request.description is None:
        return read_declarations(None), [
            "the pull request description was not read: a format 2 review's "
            "declarations are in it, so fetch it with the pull request"
        ]
    declarations = read_declarations(pull_request.description)
    said = editor_problems(pull_request.description_editor, pull_request.author)
    return declarations, said + list(declarations.problems)


def parse_review_file(
    text: str,
    *,
    template_text: str,
    path: str,
    pull_request: PullRequest,
    conn: sqlite3.Connection,
) -> ParsedReview:
    """Turn one merged review file into a review bundle.

    Args:
        text: the review file as it is on the merged branch.
        template_text: the template it was copied from (same hidden first line).
        path: its path in the in-your-language repository
            (``reviews/<tag>/<tag>-v<pack-version>-<user>.md``; format 1:
            ``reviews/<tag>/<tag>-<user>.md``).
        pull_request: the pull request that carried it; identity comes from here,
            and a format 2 review's declarations come from its description.
        conn: the target v2 database, used only to resolve row keys to concepts.

    Raises:
        ReviewFileRefused: naming every row or line that is wrong.
    """
    review, problems = read_review(text, template_text)
    if review is None:
        raise ReviewFileRefused(problems)
    problems += check_submitter(
        review.meta, review.username, path=path, author=pull_request.author
    )
    declarations: Declarations | None = None
    if review.meta.format >= 2:
        declarations, said = description_problems(pull_request)
        problems += said
        review.relationship = declarations.relationship
        review.ticked = dict(declarations.ticked)
        review.consent_version = declarations.consent_version
        review.credit = declarations.credit
        review.notes.extend(declarations.notes)

    responses: dict[str, dict] = {}
    for row in review.answered:
        slugs = _concept(conn, row.key)
        if len(slugs) != 1:
            problems.append(
                f"`{row.key}` (line {row.line}): resolves to "
                f"{len(slugs) or 'no'} concept(s) in this database"
                f"{' (' + ', '.join(slugs) + ')' if slugs else ''}; the database "
                "is older or newer than the template"
                + (
                    f". The term applies from Python {row.applies_to.split('+', 1)[0]}: "
                    "add its concept to the database, then import this file again"
                    if not slugs and row.response is not None
                    else ""
                )
            )
            continue
        response = responses.setdefault(
            slugs[0],
            {
                "concept": slugs[0],
                "blind": None,
                "endorsements": [],
                "ranking": [],
                "flags": [],
                "expansion": None,
                "commentary": [],
            },
        )
        _record(row, response, conn, locale=review.meta.bcp47, notes=review.notes)
    if problems:
        raise ReviewFileRefused(problems)

    rung, fluent = (
        _RELATIONSHIPS[review.relationship]
        if review.relationship is not None
        else ("contributor", False)
    )
    preference, credit_text = review.credit or ("anonymous", None)
    consent: dict[str, str] = {
        "consent_version": review.consent_version or "",
        "credit_preference": preference,
    }
    if credit_text:
        consent["credit_text"] = credit_text
    bundle: dict = {
        "bundle_version": (
            BUNDLE_VERSION if review.meta.format == 1 else FORMAT_2_BUNDLE_VERSION
        ),
        "kit_version": review.meta.kit_version,
        "locale": review.meta.bcp47,
        # Options are concept-wide, as the pack migration mints them.
        "programming_language": None,
        "track": "reserved_words",
        "contributor": {
            "source_key": pull_request.author,
            "claimed_rung": rung,
            "contact_captured": False,
            "consent": consent,
        },
        "attestations": {
            "native_or_fluent": fluent,
            "original_work": review.ticked["original_work"],
            "license_grant": "Apache-2.0",
            "coc_agreed": review.ticked["coc_agreed"],
            "dco": review.ticked["dco"],
            # Only format 1 asks the research question; a format 2 bundle
            # (1.2) carries no answer.
            **(
                {"research_use": review.ticked["research_use"]}
                if review.meta.format == 1
                else {}
            ),
        },
        "responses": [responses[slug] for slug in sorted(responses)],
        "source": {
            "kind": "github_pull_request",
            "url": pull_request.url,
            "id": pull_request.number,
            "created_at": pull_request.created_at,
            "path": path,
        },
    }
    if review.locale_notes:
        bundle["locale_commentary"] = [
            {"topic": "general", "body": review.locale_notes}
        ]
    return ParsedReview(
        bundle=bundle,
        notes=list(review.notes),
        review=review,
        declarations=declarations,
    )
