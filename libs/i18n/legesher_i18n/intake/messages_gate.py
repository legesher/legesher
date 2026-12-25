"""The mechanical gate on a messages review file.

A messages review file is a filled-in copy of a pack's ``MESSAGES.md``
(``messages_template``): every error message in English beside the pack's
sentence, with a Response sign, room for the reviewer's own sentence and a
Comments column. This module reads one and reports, row by row, what the
reviewer still has to do. It follows the words review gate (``review_gate``)
in shape and in its rules, and needs no database, no salt and no identity.

What fails, each finding naming the message key and the English message:

* ``response``: a message still shows the not-answered sign, or its Response
  cell is not one sign. The cell is read by the words review's own reader
  (``review_parser._response``), so the same spellings read alike in both.
* ``also-fill-in``: the legend's "Also fill in" column. A limit for
  ``endorse + note``, a different sentence for ``prefer another``, a reason
  for ``flag`` and ``unsure``; a flag-only hashtag (``#harmful``) on any
  other row.
* ``names-in-braces``: the reviewer's sentence drops, adds or renames a name
  in braces. The sentence is held to the rule a pack entry must pass
  (``pack_messages.entry_problem``), so a sentence the gate accepts is one a
  pack could ship.
* ``direction``: a hidden direction character (the twelve in
  ``pack_messages.FORBIDDEN_BIDI``) in ``Your translation`` or ``Comments``.
  ZWJ and ZWNJ are not among them and pass.
* ``structure``: the first line is not the messages metadata line or is not
  the template's; a second metadata line; a table header changed or missing; a
  line longer than :data:`MAX_LINE`; a fixed cell
  (Key, English, the pack's sentence, Applies to) changed; a row missing,
  added or repeated; a row with another number of cells.
* ``pin`` and ``submitter``: a pack version, Python version or language the
  template never carried (``review_template.check_review_pin``), and a file
  that is not ``reviews/<tag>/<tag>-messages-v<pack-version>-<username>.md``
  with the pull request author's name in it.

What only warns (the file still passes):

* ``script``: for a language whose script policy names no Latin script, the
  reviewer's sentence has no letter of the language's own script once its
  names in braces and quoted code are set aside.
* ``punctuation``: the sentence uses the Latin comma, semicolon or question
  mark as sentence punctuation where the pack's own sentences never do and
  use another mark for it (the derivation behind the template's Punctuation
  table, ``messages_template.sentence_marks``).
* ``privacy``: an email address in ``Comments``.

The expected content is the template text the caller passes. The command
renders it from the pack an install serves (:func:`pack_messages_template`),
so the check needs no copy of the template beside the review.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, cast

import yaml

from legesher_i18n.intake.messages_template import (
    _CODE_MARK,
    METADATA_PREFIX,
    OWN_COLUMN,
    RTL_CLOSE,
    RTL_OPEN,
    EnglishMessage,
    MessageRow,
    MessagesTemplateMetadata,
    MessagesView,
    build_messages_view,
    english_messages,
    parse_metadata_line,
    read_sentence_cell,
    render_messages_template,
    sentence_marks,
)
from legesher_i18n.intake.review_gate import Finding, GateReport

# The words review's own readers, so one spelling of a sign, one idea of an
# empty comment and one hashtag reader serve both checks.
from legesher_i18n.intake.review_parser import (
    RESPONSES,
    UNANSWERED,
    _echo,
    _hashtags,
    _lines,
    _response,
    _visible,
)
from legesher_i18n.intake.review_template import (
    MESSAGES_REVIEW_FILE_MARK,
    REVIEW_FILE_VERSION_PREFIX,
    ReviewTemplateError,
    TemplateMetadata,
    check_review_pin,
    code_span,
    known_pack_versions,
    known_python_versions,
    messages_review_file_name,
    review_file_name,
    review_folder,
)
from legesher_i18n.intake.review_template import (
    METADATA_PREFIX as WORDS_METADATA_PREFIX,
)
from legesher_i18n.pack_loader import LanguagePackLoader, read_pack_version
from legesher_i18n.pack_messages import (
    MESSAGE_KEY_PATTERN,
    bidi_controls,
    entry_problem,
    message_fingerprint,
    used_placeholders,
)
from legesher_i18n.script_policy import scripts_of
from legesher_i18n.surface_validation import allowed_scripts_for
from legesher_i18n.term_definitions import NEWEST_REGISTERED_VERSION

__all__ = [
    "MESSAGES",
    "WARNED_MARK_ROLES",
    "WORDS",
    "MessagesGateReport",
    "check_messages_submitter",
    "gate_messages_review_file",
    "load_messages_view",
    "pack_messages_template",
    "review_file_kind",
]

#: The two kinds of review file :func:`review_file_kind` tells apart.
WORDS = "words"
MESSAGES = "messages"

#: Cells in one message row, and the four a reviewer leaves as they are.
_COLUMNS = 7
_FIXED_COLUMNS = ("Key", "English", "pack sentence", "Applies to")

#: The Punctuation table's roles the punctuation warning reads.
WARNED_MARK_ROLES = ("Comma", "Semicolon", "Question mark")

_KEY_CELL_RE = re.compile(rf"`({MESSAGE_KEY_PATTERN.pattern})`")
_CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")
#: Bounded, and never started mid-word, so a long run of letters is read once.
_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,}"
)
#: The longest line the check reads. The longest template row is a tenth of
#: this; the bound keeps the time a contributor's file can take small.
MAX_LINE = 5000
_EMPTY_PAIR = rf"{re.escape(RTL_OPEN)}\s*{re.escape(RTL_CLOSE)}"
_EMPTY_PAIR_AT_AN_END_RE = re.compile(rf"^{_EMPTY_PAIR}|{_EMPTY_PAIR}$")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
_TAG_RE = re.compile(r"</?[A-Za-z][^<>]*>")
_SEPARATOR_RE = re.compile(r"[|:\s-]*-[|:\s-]*")
_PAIR_PART_RE = re.compile(r"</?div\b", re.IGNORECASE)
_WORDS_LINE_RE = re.compile(rf"^<!--\s*{re.escape(WORDS_METADATA_PREFIX)}\s")
_MESSAGES_LINE_RE = re.compile(rf"^<!--\s*{re.escape(METADATA_PREFIX)}\s")
_VERSION = r"[0-9]+(?:\.[0-9]+)"
#: A messages review's file name. The dotted version after the mark is what no
#: words review name can carry there: a GitHub username holds no dot.
_MESSAGES_NAME_RE = re.compile(
    rf".+-{re.escape(MESSAGES_REVIEW_FILE_MARK)}-"
    rf"{re.escape(REVIEW_FILE_VERSION_PREFIX)}{_VERSION}+-.+\.md"
)
#: The part of a messages review name after ``<tag>-``, read from the left.
_NAME_REST_RE = re.compile(
    rf"{re.escape(MESSAGES_REVIEW_FILE_MARK)}-{re.escape(REVIEW_FILE_VERSION_PREFIX)}"
    rf"(?P<version>{_VERSION}*)-(?P<user>.+)"
)
#: The part of a words review name (format 2) after ``<tag>-``.
_WORDS_REST_RE = re.compile(rf"{re.escape(REVIEW_FILE_VERSION_PREFIX)}{_VERSION}*-.+")
_QUOTES = "'\"`\u2018\u2019\u201c\u201d\u00ab\u00bb"
#: A name in braces with the quote marks directly around it and a comma,
#: semicolon or question mark that touches those. They mark where a value from
#: the code goes, so none of it is the sentence's own punctuation.
_NAME_WITH_MARKS = re.compile(rf"[,;?]?[{_QUOTES}]?\{{\w+\}}[{_QUOTES}]?[,;?]?")
#: What the "Read:" line counts, in order: ``(count key, one, many)``.
_COUNTED = (
    ("endorsement", "endorsement", "endorsements"),
    (
        "preference",
        "preference for another sentence",
        "preferences for another sentence",
    ),
    ("flag", "flag", "flags"),
    ("unsure", "unsure answer", "unsure answers"),
    ("sentence", "sentence of your own", "sentences of your own"),
    ("unanswered", "unanswered message", "unanswered messages"),
)


# ---------------------------------------------------------------------------
# Which check reads a file
# ---------------------------------------------------------------------------


def review_file_kind(text: str, path: str) -> tuple[str, str | None]:
    """Which check reads the review file at *path*: ``(kind, problem)``.

    The first line decides: the messages metadata line means
    :data:`MESSAGES`, the words review's means :data:`WORDS`. A file whose
    first line is neither is read by the check its name asks for, which then
    refuses the line. A file named as a messages review whose first line is
    the words review's is refused here, by name, in *problem*; the other way
    round (a messages first line under a words name) is refused by the
    messages check's own name rule.
    """
    first = text.lstrip("\ufeff").split("\n", 1)[0]
    name = PurePosixPath(path).name
    named_messages = _MESSAGES_NAME_RE.fullmatch(name) is not None
    if _MESSAGES_LINE_RE.match(first):
        return MESSAGES, None
    if _WORDS_LINE_RE.match(first):
        if named_messages:
            return WORDS, (
                f"{code_span(path)} is named as a messages review "
                f"(`-{MESSAGES_REVIEW_FILE_MARK}-` before the version), but its first "
                "line is the words review template's. If you reviewed the words, name "
                f"the file `<tag>-{REVIEW_FILE_VERSION_PREFIX}<pack-version>-"
                "<username>.md`. If you reviewed the error messages, start again from "
                "the pack's `MESSAGES.md` and keep its first line"
            )
        return WORDS, None
    return (MESSAGES if named_messages else WORDS), None


# ---------------------------------------------------------------------------
# The template of the pack an install serves
# ---------------------------------------------------------------------------


def _module_dir(code: str, packs_root: Path | None) -> Path | None:
    """The directory that holds the pack's ``packs/`` and its ``__init__.py``.

    From *packs_root* (a pack tree laid out as the monorepo's
    ``language-packs/python``) when given, and from nowhere else then.
    Otherwise the pack this install serves, by the loader's own discovery.
    """
    if packs_root is not None:
        found = sorted((packs_root / code).glob("legesher_i18n_python_*/packs"))
        return found[0].parent if len(found) == 1 else None
    return LanguagePackLoader()._discover_packs().get(f"python-{code}")


def _minor(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split(".")[:2])


def load_messages_view(
    code: str,
    *,
    packs_root: Path | None = None,
    registry: Mapping[str, Mapping[str, Any]] | None = None,
    english: Sequence[EnglishMessage] | None = None,
    review_text: Mapping[str, Any] | None = None,
) -> MessagesView:
    """The messages view of the pack for *code*, read from its files.

    The pack is the one under *packs_root* when given, otherwise the one this
    install serves. Its distribution name is its package directory's
    (``legesher_i18n_python_ar`` is ``legesher-i18n-python-ar``) and its
    version the ``__version__`` beside its tables, the two values a pack
    carries wherever it is installed. The Python on the first line is the
    newest registered release, or the pack's newest version file when that is
    newer.

    Raises:
        ReviewTemplateError: when no pack for *code* is found, it states no
            version or it has no version file.
    """
    module_dir = _module_dir(code, packs_root)
    if module_dir is None:
        raise ReviewTemplateError(
            f"no language pack for {code_span(code)} is installed here, so its "
            "messages template cannot be rendered"
        )
    version = read_pack_version(module_dir)
    if version is None:
        raise ReviewTemplateError(
            f"the language pack for {code_span(code)} states no version"
        )
    files = sorted((module_dir / "packs").glob("3.*.yml"), key=lambda p: _minor(p.stem))
    if not files:
        raise ReviewTemplateError(
            f"the language pack for {code_span(code)} has no version file"
        )
    layers = [
        (path.stem, yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for path in files
    ]
    return build_messages_view(
        code,
        pack_name=module_dir.name.replace("_", "-"),
        pack_version=version,
        python=max(NEWEST_REGISTERED_VERSION, files[-1].stem, key=_minor),
        layers=layers,
        english=english,
        review_text=review_text,
        registry=registry,
    )


def pack_messages_template(
    code: str, *, packs_root: Path | None = None
) -> tuple[str, set[str], set[str]]:
    """The messages template of the pack for *code*, and the pins it may carry.

    ``(template text, pack versions, Python versions)``. The text is what the
    generator writes as the pack's ``MESSAGES.md``, rendered here from the
    pack's own files, so a check that runs where only the package is
    installed needs no copy of the template. The pack versions are the one the
    pack states plus whatever a pack tree records
    (``review_template.known_pack_versions``).

    Raises:
        ReviewTemplateError: when the pack cannot be read
            (:func:`load_messages_view`), carries no messages, or has a
            message with no usable sentence.
    """
    view = load_messages_view(code, packs_root=packs_root)
    if view.lacking:
        raise ReviewTemplateError(
            f"the language pack for {code_span(code)} has no usable sentence for "
            f"{code_span(view.lacking[0])}, so its messages template cannot be rendered"
        )
    if not view.rows:
        raise ReviewTemplateError(
            f"the language pack for {code_span(code)} carries no error messages, so "
            "there is no messages template to review"
        )
    module_dir = _module_dir(code, packs_root)
    assert module_dir is not None  # load_messages_view found it
    pack_root = module_dir.parent
    versions = known_pack_versions(pack_root) | {view.pack_version}
    return render_messages_template(view), versions, known_python_versions(pack_root)


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------


def _printable(text: str) -> str:
    """*text* with every control and hidden direction character as ``U+XXXX``.

    A report quotes the review file and is printed to a terminal and a CI log,
    where a raw escape sequence would act and a direction character would
    reorder the line. Line breaks and tabs stay.
    """
    return "".join(
        f"U+{ord(char):04X}"
        if (unicodedata.category(char) == "Cc" and char not in "\n\t")
        or bidi_controls(char)
        else char
        for char in text
    )


@dataclass
class MessagesGateReport(GateReport):
    """Everything the gate found in one messages review file.

    A :class:`~legesher_i18n.intake.review_gate.GateReport` whose markdown is
    written to the reviewer: the problems first, each with what to do, then
    the warnings under their own heading. A warning never fails the file.
    """

    def to_dict(self) -> dict:
        def printable(value: Any) -> Any:
            if isinstance(value, str):
                return _printable(value)
            if isinstance(value, list):
                return [printable(item) for item in value]
            if isinstance(value, dict):
                return {key: printable(item) for key, item in value.items()}
            return value

        return {"kind": MESSAGES, **printable(super().to_dict())}

    def to_markdown(self) -> str:
        def plural(count: int, one: str, many: str) -> str:
            return f"{count} {one if count == 1 else many}"

        def table(findings: list[Finding], last: str) -> list[str]:
            lines = [f"| Message | Check | {last} |", "| --- | --- | --- |"]
            for finding in findings:
                where = code_span(finding.key) if finding.key else "(file)"
                detail = finding.detail.replace("|", "\\|").replace("\n", " ")
                lines.append(f"| {where} | {finding.check} | {detail} |")
            return lines

        lines = [f"### Messages review file check: {code_span(self.path)}", ""]
        if self.pin:
            lines += [f"Pin: {code_span(self.pin)}", ""]
        if self.counts:
            lines += [
                "Read: "
                + ", ".join(
                    plural(self.counts[name], one, many)
                    for name, one, many in _COUNTED
                    if name in self.counts
                )
                + f" over {plural(self.counts.get('message', 0), 'message', 'messages')}.",
                "",
            ]
        failing = [f for f in self.findings if f.severity == "fail"]
        warnings = [f for f in self.findings if f.severity == "warn"]
        notes = [f for f in self.findings if f.severity not in ("fail", "warn")]
        keys = sorted({f.key for f in failing if f.key})
        if self.passed:
            lines.append("**Passes.** No failing messages.")
        else:
            lines.append(
                f"**Fails.** {plural(len(failing), 'problem', 'problems')}"
                + (
                    f" on {plural(len(keys), 'message', 'messages')}: "
                    + ", ".join(f"`{k}`" for k in keys)
                    if keys
                    else ""
                )
                + "."
            )
        if failing:
            lines += ["", "#### To fix", "", *table(failing, "What to do")]
        if warnings:
            lines += [
                "",
                "#### Warnings",
                "",
                "Worth a second look. None of these fails the check, and a sentence "
                "you mean as written can stay as it is.",
                "",
                *table(warnings, "What to look at"),
            ]
        if notes:
            lines += ["", "#### Notes", "", *table(notes, "Note")]
        return _printable("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Reading the tables
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _TemplateRow:
    key: str
    english: str
    text: str
    applies_to: str
    cells: tuple[str, ...]
    line: int


def _raw_cells(line: str) -> list[str]:
    """One table line as its cells, each as written (a ``\\|`` stays escaped)."""
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    return [cell.strip() for cell in _CELL_SPLIT_RE.split(body)]


def _message_rows(lines: list[str]) -> list[tuple[int, list[str]]]:
    """``(line number, cells)`` of every message row outside code fences."""
    rows: list[tuple[int, list[str]]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or not line.lstrip().startswith("|"):
            continue
        cells = _raw_cells(line)
        if cells and _KEY_CELL_RE.fullmatch(cells[0]):
            rows.append((index + 1, cells))
    return rows


def _header_lines(lines: list[str]) -> list[tuple[int, str]]:
    return [
        (index + 1, line)
        for index, line in enumerate(lines)
        if line.lstrip().startswith("| Key |")
    ]


def _stray_rows(lines: list[str]) -> list[tuple[int, str]]:
    """``(line number, first cell)`` of table rows that name no message key.

    Read from the first message table on, where the template holds nothing but
    message rows: headers (the line above a ``| --- |`` line), those lines and
    code fences aside. Without this a row whose key lost its backticks would be
    dropped without a word.
    """
    headers = _header_lines(lines)
    if not headers:
        return []
    stray: list[tuple[int, str]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or index + 1 <= headers[0][0] or not line.lstrip().startswith("|"):
            continue
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if (
            _SEPARATOR_RE.fullmatch(line)
            or (following and _SEPARATOR_RE.fullmatch(following))
            or line.lstrip().startswith("| Key |")
        ):
            continue
        first = _raw_cells(line)[0]
        if _KEY_CELL_RE.fullmatch(first) is None:
            stray.append((index + 1, first))
    return stray


def _template_rows(template_lines: list[str]) -> list[_TemplateRow]:
    rows = []
    for number, cells in _message_rows(template_lines):
        if len(cells) != _COLUMNS:
            raise ValueError(
                f"line {number} of the messages template has {len(cells)} cells, "
                f"not {_COLUMNS}"
            )
        rows.append(
            _TemplateRow(
                key=cells[0].strip("`"),
                english=read_sentence_cell(cells[1]),
                text=read_sentence_cell(cells[2]),
                applies_to=cells[3],
                cells=tuple(cells[:4]),
                line=number,
            )
        )
    return rows


def _own_sentence(cell: str) -> str:
    """The sentence a reviewer wrote in a ``Your translation`` cell.

    Read as the template's own sentences are (``read_sentence_cell``): inside
    the right-to-left pair or without it, as plain text or as a code span. A
    pair left half deleted is read through too, since deleting it is allowed,
    and so is an empty pair with the sentence typed before or after it.
    """
    text = _EMPTY_PAIR_AT_AN_END_RE.sub("", cell.strip()).strip()
    text = text.removeprefix(RTL_OPEN).removesuffix(RTL_CLOSE)
    text = read_sentence_cell(text).strip().replace("\\|", "|")
    return unicodedata.normalize("NFC", text) if _says_something(text) else ""


def _says_something(text: str) -> bool:
    """Whether *text* shows a letter or a digit once rendered.

    A cell with only a dash, a line break tag, an HTML comment or characters
    that draw nothing holds no sentence.
    """
    shown = html.unescape(_TAG_RE.sub("", _HTML_COMMENT_RE.sub("", text)))
    return any(unicodedata.category(char)[0] in "LN" for char in shown)


# ---------------------------------------------------------------------------
# What is the sentence's own
# ---------------------------------------------------------------------------


def _wordish(char: str) -> bool:
    return unicodedata.category(char)[0] in "LMN"


def _without_quoted(text: str) -> str:
    """*text* without what stands between a pair of straight quotes or backticks.

    A quoted run is code or a value (``'=='``, ``"await"``). The opening quote
    must not follow a letter, mark or digit and the closing one must not
    precede one, so an apostrophe inside a word opens nothing.
    """
    out: list[str] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in "'\"`" and (index == 0 or not _wordish(text[index - 1])):
            close = text.find(char, index + 1)
            if close > index + 1 and (
                close + 1 == len(text) or not _wordish(text[close + 1])
            ):
                out.append(" ")
                index = close + 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def _own_words(sentence: str) -> str:
    """The part of *sentence* that is the reviewer's own writing.

    Without its names in braces, the quote marks and sentence marks that touch
    them, and quoted code. What is left is what the script and punctuation
    warnings read; a Python word left in it is Latin and counts for nothing
    either way.
    """
    return _without_quoted(_NAME_WITH_MARKS.sub(" ", sentence))


def _script_warning(sentence: str, own_scripts: frozenset[str] | None) -> str | None:
    """Why *sentence* may not be in the language's script, or ``None``."""
    if not own_scripts or "Latin" in own_scripts:
        return None
    if scripts_of(_own_words(sentence)) & own_scripts:
        return None
    scripts = " or ".join(sorted(own_scripts))
    return (
        f"your sentence has no {scripts} letter outside its names in braces and "
        "quoted code. If it is meant to be in another script, say why in `Comments`"
    )


def _mark_warnings(
    sentence: str, marks: Sequence[tuple[str, str, tuple[str, ...]]]
) -> list[str]:
    """One line per Latin mark the pack's own sentences never use for its role."""
    used_by_pack = {mark for _, _, local in marks for mark in local}
    prose = _CODE_MARK.sub("", _own_words(sentence))
    warnings = []
    for role, mark, local in marks:
        if role not in WARNED_MARK_ROLES or not local or mark in used_by_pack:
            continue
        if mark in prose:
            shown = " ".join(code_span(ch) for ch in local)
            warnings.append(
                f"your sentence uses the Latin {role.lower()} {code_span(mark)}, and "
                f"the sentences in the pack use {shown}. Keep it if that is how you "
                "would write it"
            )
    return warnings


# ---------------------------------------------------------------------------
# Where the file sits and who it names
# ---------------------------------------------------------------------------


def check_messages_submitter(
    meta: MessagesTemplateMetadata, *, path: str, author: str
) -> list[str]:
    """Problems with where a messages review sits and whom its name names.

    The words review's rule (``review_parser.check_submitter``, format 2)
    with the messages mark in the name:
    ``reviews/<tag>/<tag>-messages-v<pin>-<author>.md``, the version being the
    template's ``pack_version`` pin and the username the pull request author.
    """
    folder = review_folder(meta.code, meta.bcp47)
    # The version and the tag come from the file's own first line.
    expected = code_span(
        f"reviews/{folder}/"
        + messages_review_file_name(folder, author, meta.pack_version)
    )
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
    pinned = (
        f"{MESSAGES_REVIEW_FILE_MARK}-{REVIEW_FILE_VERSION_PREFIX}{meta.pack_version}-"
    )
    if rest is not None and rest.startswith(pinned) and len(rest) > len(pinned):
        version, named = meta.pack_version, rest[len(pinned) :]
    else:
        match = _NAME_REST_RE.fullmatch(rest or "")
        if match is None:
            words_name = _WORDS_REST_RE.fullmatch(rest or "") is not None
            return [
                f"{code_span(path)} is not where a messages review of this pack "
                f"version lives: expected {expected}"
                + (
                    ". The name it has is a words review's ("
                    + code_span(
                        review_file_name(folder, "<username>", "<pack-version>")
                    )
                    + f"); a messages review has `-{MESSAGES_REVIEW_FILE_MARK}` "
                    "before the version"
                    if words_name
                    else ""
                )
            ]
        version, named = match["version"], match["user"]
    problems = []
    if version != meta.pack_version:
        problems.append(
            f"{code_span(path)}: the file name names pack version {code_span(version)}, "
            f"but the template it was copied from pins {code_span(meta.pack_version)}. "
            f"The version in the name must be the pin: expected {expected}"
        )
    if named.casefold() != author.casefold():
        problems.append(
            f"{code_span(path)}: the file name names {code_span(named)}, but the pull "
            f"request was opened by {author}. The username in the name must be the "
            f"account that opens it: expected {expected}"
        )
    return problems


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------


def _response_problem(problem: str) -> str:
    """The words reader's reason for a Response cell, in this file's column names."""
    own = f"`{OWN_COLUMN}`"
    return (
        problem.replace(
            "a word you would teach goes in Suggested",
            f"a sentence of your own goes in {own}",
        )
        .replace(
            "A word you would teach goes in Suggested",
            f"A sentence of your own goes in {own}",
        )
        .replace("anything else in Comments", "anything else in `Comments`")
    )


def _names_problem(sentence: str, declared: Collection[str]) -> str | None:
    """Which names in braces *sentence* leaves out or adds, in a reviewer's words."""
    used = used_placeholders(sentence)
    missing = sorted(set(declared) - used)
    extra = sorted(used - set(declared))
    if not missing and not extra:
        return None

    def listed(names: list[str]) -> str:
        return ", ".join(code_span("{" + name + "}") for name in names)

    parts = []
    if missing:
        parts.append(f"leaves out {listed(missing)}")
    if extra:
        parts.append(f"has {listed(extra)}, which the English does not")
    return (
        f"your sentence {' and '.join(parts)}. Keep every name in braces exactly as "
        "the English has it, braces included, and do not translate it"
    )


def gate_messages_review_file(
    text: str,
    *,
    template_text: str,
    path: str,
    author: str,
    known_versions: Collection[str],
    python_versions: Collection[str],
    registry_entry: Mapping[str, object] | None,
    english: Sequence[EnglishMessage] | None = None,
) -> MessagesGateReport:
    """Check one messages review file and report every problem, row by row.

    Args:
        text: the review file.
        template_text: the messages template it is checked against: the
            pack's ``MESSAGES.md`` as the generator writes it.
        path: the file's path in the in-your-language repository.
        author: the pull request author's GitHub login.
        known_versions: every version the pinned pack has carried.
        python_versions: the Python versions the pack's template may pin.
        registry_entry: the registry entry for the pinned code, or ``None``.
        english: the English catalog, for the names in braces each message
            declares; read from the seed when omitted.
    """
    report = MessagesGateReport(path=path, pin=None)

    def add(key: str | None, check: str, severity: str, detail: str) -> None:
        report.findings.append(Finding(key, check, severity, detail))

    try:
        meta = parse_metadata_line(text)
    except ReviewTemplateError as error:
        add(
            None,
            "structure",
            "fail",
            f"line 1: {error}. Keep the first line exactly as it is in the pack's "
            "`MESSAGES.md`",
        )
        return report
    report.pin = meta.kit_version
    template_meta = parse_metadata_line(template_text)
    lines = _lines(text)
    too_long = [n for n, line in enumerate(lines, start=1) if len(line) > MAX_LINE]
    if too_long:
        for number in too_long:
            add(
                None,
                "structure",
                "fail",
                f"line {number}: the line is longer than {MAX_LINE} characters, so "
                "the file was not read. Shorten what you wrote on it",
            )
        return report
    template_lines = _lines(template_text)
    if lines[0] != template_lines[0]:
        add(
            None,
            "structure",
            "fail",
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
            + " (pack, version, Python, digest). A review is read only against the "
            "exact template it was copied from. If you changed the first line, copy "
            "it back from the pack's `MESSAGES.md`. If the pack has changed since you "
            "copied the file, start from the current `MESSAGES.md` and move your "
            "answers across: the rows below are compared with the current one, so a "
            "row the pack has changed reads as edited",
        )
    for number, line in enumerate(lines[1:], start=2):
        if METADATA_PREFIX in line or WORDS_METADATA_PREFIX in line:
            add(
                None,
                "structure",
                "fail",
                f"line {number}: a second review template line; a review file carries "
                "exactly one, on line 1. Remove this one",
            )
    for problem in check_review_pin(
        # The pin check reads the fields the two metadata lines share.
        cast(TemplateMetadata, meta),
        known_versions=known_versions,
        python_versions=python_versions,
        registry_entry=registry_entry,
    ):
        add(None, "pin", "fail", problem)
    for problem in check_messages_submitter(meta, path=path, author=author):
        add(None, "submitter", "fail", problem)

    template_rows = _template_rows(template_lines)
    by_key: dict[str, list[_TemplateRow]] = {}
    for row in template_rows:
        by_key.setdefault(row.key, []).append(row)
    template_headers = [line for _, line in _header_lines(template_lines)]
    headers = _header_lines(lines)
    if len(headers) < len(template_headers):
        add(
            None,
            "structure",
            "fail",
            f"the file has {len(headers)} table headers starting `| Key |` where the "
            f"template has {len(template_headers)}. Copy the missing header row back "
            "from the pack's `MESSAGES.md`",
        )
    for number, line in headers:
        if line not in template_headers:
            add(
                None,
                "structure",
                "fail",
                f"line {number}: a table header differs from the template's. Copy "
                "the header row back from the pack's `MESSAGES.md`",
            )

    for number, first in _stray_rows(lines):
        add(
            None,
            "structure",
            "fail",
            f"line {number}: the Key cell holds {_echo(first)}, which is not a "
            "message key in backticks, so the row was not read. Copy the cell back "
            "from the pack's `MESSAGES.md`, or remove the row if you added it",
        )

    catalog = tuple(english) if english is not None else english_messages()
    declared_by = {
        (message.key, message.template): {p.name for p in message.placeholders}
        for message in catalog
    }
    marks = sentence_marks(
        [
            MessageRow(
                key=row.key,
                english=row.english,
                text=row.text,
                src="",
                status="",
                version_added="",
                version_removed=None,
                applies_to=row.applies_to,
                placeholders=(),
                group="",
            )
            for row in template_rows
        ]
    )
    own_scripts = allowed_scripts_for(meta.code)
    rtl = bool(registry_entry is not None and registry_entry.get("rtl"))

    def label(row: _TemplateRow, number: int | None = None) -> str:
        shown = code_span(row.english)
        if len(by_key[row.key]) > 1:
            shown += f" ({row.applies_to})"
        return shown + (f" (line {number})" if number is not None else "")

    matched: dict[_TemplateRow, int] = {}
    counts = dict.fromkeys(
        (
            "message",
            "endorsement",
            "preference",
            "flag",
            "unsure",
            "sentence",
            "unanswered",
        ),
        0,
    )
    for number, cells in _message_rows(lines):
        key = cells[0].strip("`")
        candidates = by_key.get(key)
        if candidates is None:
            add(
                key,
                "structure",
                "fail",
                f"line {number}: this is not a message of this template. Remove the "
                "row; a message the pack does not list cannot be reviewed here",
            )
            continue
        free = [row for row in candidates if row not in matched]
        if not free:
            first = matched[candidates[-1]]
            add(
                key,
                "structure",
                "fail",
                f"{label(candidates[-1])}: the message appears more often than in "
                f"the template (lines {first} and {number}). Keep one row and remove "
                "the repeat",
            )
            continue
        english_cell = cells[1] if len(cells) > 1 else None
        row = next((r for r in free if r.cells[1] == english_cell), free[0])
        matched[row] = number
        where = label(row, number)
        if len(cells) != _COLUMNS:
            add(
                key,
                "structure",
                "fail",
                f"{where}: the row has {len(cells)} cells where the template has "
                f"{_COLUMNS}. A `|` inside your sentence or comment must be written "
                "`\\|`",
            )
            continue
        edited = False
        for column, (got, want) in enumerate(zip(cells[:4], row.cells)):
            if got == want:
                continue
            edited = True
            name = _FIXED_COLUMNS[column]
            if unicodedata.normalize("NFC", got) == unicodedata.normalize("NFC", want):
                add(
                    key,
                    "structure",
                    "fail",
                    f"{where}: the {name} cell differs from the template only in "
                    "Unicode normalization (an editor rewrote it). Copy the cell back "
                    "from the pack's `MESSAGES.md`",
                )
            else:
                add(
                    key,
                    "structure",
                    "fail",
                    f"{where}: the {name} cell was changed. It must read "
                    f"{code_span(want)} exactly as in the template; your own sentence "
                    f"goes in `{OWN_COLUMN}`",
                )
        if edited:
            continue

        counts["message"] += 1
        response_cell, own_cell, comments_cell = cells[4], cells[5], cells[6]
        for cell_name, cell in ((OWN_COLUMN, own_cell), ("Comments", comments_cell)):
            hidden = sorted(set(bidi_controls(cell)))
            if hidden:
                named = ", ".join(
                    f"{point} {unicodedata.name(chr(int(point[2:], 16)), '')}".strip()
                    for point in hidden
                )
                add(
                    key,
                    "direction",
                    "fail",
                    f"{where}: `{cell_name}` carries a hidden direction character "
                    f"({named}). Delete it: it does not show, and a language pack "
                    "refuses it"
                    + (
                        f". The `{RTL_OPEN}` pair around a sentence is what sets "
                        "its direction"
                        if rtl
                        else ""
                    ),
                )
        sentence = _own_sentence(own_cell)
        comments = comments_cell.replace("\\|", "|")
        comment = comments if _visible(comments) else None
        # Exactly the pack's sentence, not the words review's looser match: a
        # change of capital letter or of a mark's width is another sentence.
        same = bool(sentence) and sentence == unicodedata.normalize("NFC", row.text)

        response, unread = _response(response_cell)
        if unread is not None:
            add(
                key,
                "response",
                "fail",
                f"{where}: the Response cell {_response_problem(unread)}",
            )
        elif response is None:
            counts["unanswered"] += 1
            add(
                key,
                "response",
                "fail",
                f"{where}: not answered yet. Replace {UNANSWERED} in the Response "
                f"cell with one sign: {', '.join(RESPONSES.values())}",
            )
        else:
            sign = RESPONSES[response]
            counts[
                {
                    "endorse": "endorsement",
                    "endorse + note": "endorsement",
                    "prefer another": "preference",
                    "flag": "flag",
                    "unsure": "unsure",
                }[response]
            ] += 1
            if response == "endorse + note" and comment is None:
                add(
                    key,
                    "also-fill-in",
                    "fail",
                    f"{where}: {sign} (endorse + note) needs the limit in `Comments`. "
                    f"Write it there, or answer {RESPONSES['endorse']} (endorse)",
                )
            if response == "prefer another" and not sentence:
                add(
                    key,
                    "also-fill-in",
                    "fail",
                    f"{where}: {sign} (prefer another) needs the sentence you would "
                    f"show in `{OWN_COLUMN}`",
                )
            if response == "flag" and comment is None:
                add(
                    key,
                    "also-fill-in",
                    "fail",
                    f"{where}: {sign} (flag) needs the reason in `Comments`: what is "
                    "wrong with the sentence",
                )
            if response == "unsure" and comment is None:
                add(
                    key,
                    "also-fill-in",
                    "fail",
                    f"{where}: {sign} (unsure) needs the reason in `Comments`: what "
                    "you would need to know to answer",
                )
            if response != "flag" and comment is not None:
                flag = RESPONSES["flag"]
                for name in _hashtags(comment)[2]:
                    add(
                        key,
                        "also-fill-in",
                        "fail",
                        f"{where}: #{name} gives a flag its reason and goes on a "
                        f"{flag} (flag) row only. Answer {flag} with the reason in "
                        "`Comments`, or remove the hashtag",
                    )
            if same and response in ("prefer another", "flag"):
                add(
                    key,
                    "also-fill-in",
                    "fail",
                    f"{where}: `{OWN_COLUMN}` repeats the sentence already in the "
                    f"pack, which contradicts {sign} ({response}). Write another "
                    "sentence there"
                    + (", or leave it empty" if response == "flag" else ""),
                )
            elif same:
                add(
                    key,
                    "note",
                    "note",
                    f"{where}: `{OWN_COLUMN}` repeats the sentence already in the "
                    "pack, so it is read as no other sentence",
                )

        for address in _EMAIL_RE.findall(comments):
            add(
                key,
                "privacy",
                "warn",
                f"{where}: an email address ({code_span(address)}) is in `Comments`, "
                "and this file is public. Remove it unless you mean to publish it",
            )
        if not sentence or same:
            continue
        counts["sentence"] += 1
        if sentence.startswith("#"):
            add(
                key,
                "also-fill-in",
                "fail",
                f"{where}: `{OWN_COLUMN}` holds {_echo(sentence)}, a hashtag. "
                f"Hashtags go in `Comments`, and `{OWN_COLUMN}` holds a sentence",
            )
            continue
        if _PAIR_PART_RE.search(sentence):
            add(
                key,
                "sentence",
                "fail",
                f"{where}: `{OWN_COLUMN}` holds part of a `<div>` tag beside your "
                "sentence. Write the sentence inside the pair, or delete the pair",
            )
            continue
        declared = declared_by.get(
            (row.key, row.english), used_placeholders(row.english)
        )
        reason = entry_problem(
            {"text": sentence, "src": message_fingerprint(row.english)},
            template_en=row.english,
            placeholders=declared,
        )
        names = _names_problem(sentence, declared)
        if names is not None:
            add(key, "names-in-braces", "fail", f"{where}: {names}")
        elif reason is not None:
            add(
                key,
                "sentence",
                "fail",
                f"{where}: a language pack could not carry your sentence as written "
                f"({reason}). Remove what it names from `{OWN_COLUMN}`",
            )
        warning = _script_warning(sentence, own_scripts)
        if warning is not None:
            add(key, "script", "warn", f"{where}: {warning}")
        for warning in _mark_warnings(sentence, marks):
            add(key, "punctuation", "warn", f"{where}: {warning}")

    for row in template_rows:
        if row not in matched:
            add(
                row.key,
                "structure",
                "fail",
                f"{label(row)}: the row is missing from the file, and every message "
                f"needs an answer. Copy it back from the pack's `MESSAGES.md` (line "
                f"{row.line}) and give it a sign",
            )
    report.counts = counts
    return report
