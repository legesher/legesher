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

:func:`read_declarations` reads a description as GitHub sends it:

* line endings ``\\r\\n`` or ``\\n``; a tick is ``[x]`` or ``[X]``;
* HTML comments (a template's instructions) and fenced code are not read, so
  a box in either is never a declaration; an unterminated comment hides the
  rest of the text, as GitHub renders it;
* other text before and after the block is not read, and boxes may be in any
  order: a box is known by its words, spacing aside;
* a Required statement is named when it is missing, unticked, reworded or
  listed more than once; when none of the block is there, that is one
  problem, and the check prints the block to paste;
* the relationship and the credit choice keep the format 1 rule: none or
  several ticked is a note, never a failure, and the safe default is
  recorded; any other box or text (an old research box pasted in) is not
  read;
* a typed credit name keeps every byte it was typed with (NFC, as names are
  stored), joiners and combining marks included.

:func:`editor_problems` refuses a description whose last editor is not the
pull request's author: a maintainer may edit a description, and the
declarations count only as the author saved them.
"""

from __future__ import annotations

import difflib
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

_CHECKBOX_RE = re.compile(
    r"^ {0,3}[-*+][ \t]+\[(?P<mark>[ xX])\](?:[ \t]+(?P<label>.*))?$"
)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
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


def _boxes(description: str) -> list[tuple[bool, str]]:
    """``(ticked, words)`` of every box outside HTML comments and fenced code."""
    text = description.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    text = _HTML_COMMENT_RE.sub("", text)
    # An unterminated comment hides everything after it, as GitHub renders it.
    text = text.split("<!--", 1)[0]
    boxes: list[tuple[bool, str]] = []
    fence: str | None = None
    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[:3]
            fence = None if fence == marker else (fence or marker)
            continue
        if fence is not None:
            continue
        match = _CHECKBOX_RE.match(line)
        if match and match.group("label"):
            boxes.append((match.group("mark") in "xX", _words(match.group("label"))))
    return boxes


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
    folded = words.casefold()
    statements = [*REQUIRED.values(), *RELATIONSHIPS, *CREDITS[:2]]
    return folded.startswith(_NAME_PREFIX) or any(
        folded == _words(statement).casefold() for statement in statements
    )


def read_declarations(description: str | None) -> Declarations:
    """Read the declarations a pull request *description* carries."""
    boxes = _boxes(description or "")
    problems: list[str] = []
    notes: list[str] = []
    ticked: dict[str, bool] = {}

    unknown = [words for _, words in boxes if not _known(words)]
    reworded: dict[str, str] = {}
    for words in unknown:
        scores = {
            field: difflib.SequenceMatcher(
                None, words.casefold(), statement.casefold()
            ).ratio()
            for field, statement in REQUIRED.items()
        }
        field = max(scores, key=scores.__getitem__)
        if scores[field] >= _REWORDED and field not in reworded:
            reworded[field] = words

    found_any = any(_known(words) for _, words in boxes) or bool(reworded)
    if not found_any:
        return Declarations(
            ticked={field: False for field in REQUIRED},
            relationship=None,
            credit=None,
            consent_version=consent_version(),
            problems=(
                "The pull request description has none of the declarations. Paste the "
                "block below into it and tick its boxes.",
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
    """A description counts only as its author saved it last (logins compare case-insensitively)."""
    if editor is None:
        return [
            f"The pull request description's last editor is unknown, so it cannot be "
            f"read as `{author}`'s declarations"
        ]
    if editor.casefold() != author.casefold():
        return [
            f"The pull request description was last edited by `{editor}`, not by "
            f"`{author}`, who opened the pull request. The declarations count only as "
            f"the author saved them: `{author}`, edit the description and save it again."
        ]
    return []
