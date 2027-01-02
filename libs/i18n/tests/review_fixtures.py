"""Filled review files made from the real generated templates (CORE-2508, CORE-3137).

Every fixture starts from a pack's own ``REFERENCE.md`` on disk, the file a
reviewer copies, and edits it the way a reviewer does: the row cells, the
About-you lines, the boxes, the credit line, the notes section. Nothing here
types a template by hand, so a template change reaches the parser's tests the
moment it is regenerated.

The generator writes review file format 2 (:func:`reference_text`). The format
1 tests read :func:`template_text`: the same file in the format 1 shape it
replaced (no Response column, no top checklist, ``format=1`` on line 1), which
is what the reviews copied before the bump are read against. ``FORMAT_1_*``
are two real format 1 templates as they shipped, kept byte for byte.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path

from legesher_i18n.db.schema_v2 import apply_schema_v2
from legesher_i18n.intake.review_parser import NO_WORD, UNANSWERED
from legesher_i18n.surface_validation import allowed_scripts_for

ROOT = Path(__file__).resolve().parents[3]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
REGISTRY: dict[str, dict] = json.loads(
    (ROOT / "libs" / "i18n" / "legesher_i18n" / "languages.json").read_text(
        encoding="utf-8"
    )
)["languages"]
CODES = sorted(REGISTRY)

#: Scripts whose words carry combining marks or joiners. Latin proves nothing
#: about a parser that must keep every byte of a cell.
COMBINING_SCRIPTS = frozenset({"Sinhala", "Devanagari", "Arabic", "Thai"})
COMBINING_CODES = sorted(
    code for code in CODES if (allowed_scripts_for(code) or set()) & COMBINING_SCRIPTS
)

PR_AUTHOR = "native-reviewer"
PR_URL = "https://github.com/legesher/in-your-language/pull/400"

#: ``terms.category`` values per template section, as the v2 migration mints them.
SECTION_CATEGORIES = {
    "keywords": "keyword",
    "builtins": "builtin_func",
    "exceptions": "exception",
    "implicit_params": "implicit_param",
}

_CONSENT_BOXES = 6
_RELATIONSHIP_TAIL = "(keep one): native speaker · fluent · professional · learning"
_CREDIT_LINE = (
    "Credit me as (keep one): anonymous · my GitHub handle · this name: `<name>`"
)
_NOTES_ANCHOR = "published in the language corpus.\n"


#: The real format 1 templates of the two packs with format 1 reviews in flight.
FORMAT_1_SNAPSHOTS = Path(__file__).parent / "fixtures" / "review_templates"
#: The languages a format 1 template snapshot is kept for, read from the folder.
FORMAT_1_CODES = sorted(
    path.name.split(".")[1] for path in FORMAT_1_SNAPSHOTS.glob("format-1.*.txt")
)
_FORMAT_2_TAIL = f" | {UNANSWERED} | | |"
#: A term row starts with its key, ``section.term``, in a code span; other
#: tables (the sign legend, the hashtag table) do not.
_TERM_ROW_RE = re.compile(r"^\| `[a-z_]+\.[^`]+` \|")
_FORMAT_2_SEPARATOR = " | ---------- | -------- | --------- | -------- |"


def reference_text(code: str) -> str:
    """The pack's generated ``REFERENCE.md``: the format 2 template reviewers copy now."""
    return (PACKS_DIR / code / "REFERENCE.md").read_text(encoding="utf-8")


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def newest_pack_file(code: str) -> str:
    """The newest Python a pack has a version file for."""
    (packs,) = (PACKS_DIR / code).glob("legesher_i18n_python_*/packs")
    return max((path.stem for path in packs.glob("3.*.yml")), key=_version)


#: The Optional research box format 1 templates carried. Format 2 asks no
#: research question (CORE-3167), so the library no longer holds these words.
FORMAT_1_RESEARCH_STATEMENT = (
    "My contribution data may appear in research datasets and publications "
    "(never my identity)."
)


def format_1_declarations(name: str) -> list[str]:
    """The About you and Before you submit blocks of a format 1 template, from the library.

    The Required statements and the choices come from
    ``legesher_i18n.intake.review_declarations``; the lines are wrapped as the
    format 1 generator wrapped them, and a test holds the result to a shipped
    format 1 template, byte for byte.
    """
    from legesher_i18n.intake.review_declarations import (
        CREDITS,
        NAME_PLACEHOLDER,
        RELATIONSHIPS,
        REQUIRED,
    )

    boxes = [f"- [ ] {statement}" for statement in REQUIRED.values()]
    first = boxes[0].replace(" linguistic judgment", "\n      linguistic judgment", 1)
    assert first != boxes[0], "the first statement no longer wraps where format 1 did"
    boxes[0] = first
    return [
        "## About you",
        "",
        "- GitHub username: `<your-github-username>` (must be the account that opens the "
        "pull request)",
        f"- Your relationship to {name} (keep one): " + " · ".join(RELATIONSHIPS),
        "",
        "## Before you submit",
        "",
        "Required:",
        "",
        *"\n".join(boxes).split("\n"),
        "",
        "Optional:",
        "",
        f"- [ ] {FORMAT_1_RESEARCH_STATEMENT}",
        "",
        # Format 1 wrote the name choice's placeholder in angle brackets.
        "Credit me as (keep one): "
        + " · ".join(CREDITS).replace(f"`{NAME_PLACEHOLDER}`", "`<name>`"),
        "",
    ]


def as_format_1(text: str) -> str:
    """*text*, a format 2 template, in the format 1 shape it replaced.

    The parser reads structure, never prose, so this is the whole difference it
    sees: no Response column, no checklist above the first section,
    ``format=1``, the declarations back in the file (:func:`format_1_declarations`),
    and the pin and rows of the pack's newest version file, as format 1
    templates were rendered (no rows for a release the pack has no file for).
    Every term row must convert, or this raises.
    """
    lines = text.split("\n")
    assert " format=2 " in lines[0], lines[0]
    lines[0] = lines[0].replace(" format=2 ", " format=1 ", 1)
    code = re.search(r" code=(\S+) ", lines[0]).group(1)  # type: ignore[union-attr]
    pinned = re.search(r" python=(\S+) ", lines[0]).group(1)  # type: ignore[union-attr]
    newest = newest_pack_file(code)
    lines[0] = lines[0].replace(f" python={pinned} ", f" python={newest} ", 1)
    later = re.compile(rf"\| {re.escape(NO_WORD)} \| (?P<since>\d+\.\d+)\+ \|")
    first_section = next(i for i, line in enumerate(lines) if line.startswith("## "))
    converted: list[str] = []
    for index, line in enumerate(lines):
        if index < first_section and line.startswith("- [ ] "):
            continue
        match = later.search(line) if _TERM_ROW_RE.match(line) else None
        if match and _version(match["since"]) > _version(newest):
            continue
        if line.startswith("| Key |"):
            assert " | Response | Suggested |" in line, line
            line = line.replace(" | Response | Suggested |", " | Suggested |")
        elif line.startswith("| --- | ------- |"):
            assert line.endswith(_FORMAT_2_SEPARATOR), line
            line = (
                line[: -len(_FORMAT_2_SEPARATOR)]
                + " | ---------- | --------- | -------- |"
            )
        elif _TERM_ROW_RE.match(line):
            assert line.endswith(_FORMAT_2_TAIL), line
            line = line[: -len(_FORMAT_2_TAIL)] + " | | |"
        converted.append(line)
    if "## About you" not in converted:
        # Where format 1 templates carried them: just before Language Details.
        details = converted.index("## Language Details")
        converted[details:details] = format_1_declarations(REGISTRY[code]["name"])
    if "## How to submit this review" not in converted:
        # Format 1 templates ended with this section; the parser reads only its
        # heading, so its steps are the shipped format 1 template's, by tag.
        tag = REGISTRY[code]["bcp47"]
        footer = format_1_snapshot("ml").split("\n## How to submit this review\n", 1)[1]
        footer = footer.replace("reviews/ml/ml-", f"reviews/{tag}/{tag}-").replace(
            "`ml-<your-github-username>", f"`{tag}-<your-github-username>"
        )
        converted += ["## How to submit this review", *footer.rstrip("\n").split("\n")]
    return "\n".join(converted)


def template_text(code: str) -> str:
    """The pack's template in format 1, the shape the format 1 tests read."""
    return as_format_1(reference_text(code))


def format_1_snapshot(code: str) -> str:
    """A real format 1 template as it shipped (``ml`` and ``si``)."""
    return (FORMAT_1_SNAPSHOTS / f"format-1.{code}.txt").read_text(encoding="utf-8")


def pinned(code: str, field: str) -> str:
    """One field of the pin on a template's first line: ``pack_version``, ``python``.

    Read from the template, so a test that edits the pin keeps working when a
    pack's release number or its newest Python file moves.
    """
    first_line = template_text(code).split("\n", 1)[0]
    (value,) = [
        part.split("=", 1)[1]
        for part in first_line.split()
        if part.startswith(f"{field}=")
    ]
    return value


def bcp47(code: str) -> str:
    return REGISTRY[code]["bcp47"]


def review_path(code: str, username: str = PR_AUTHOR) -> str:
    """Where a format 1 review of *code* sits: ``reviews/<tag>/<tag>-<username>.md``."""
    tag = bcp47(code)
    return f"reviews/{tag}/{tag}-{username}.md"


def review_path_for(template: str, code: str, username: str = PR_AUTHOR) -> str:
    """Where a review copied from *template* sits, by the format and pin on its line 1.

    Format 2: ``reviews/<tag>/<tag>-v<pack-version>-<username>.md``, the version
    being the template's ``pack_version``. Format 1: :func:`review_path`.
    """
    fields = dict(
        part.split("=", 1) for part in template.split("\n", 1)[0].split() if "=" in part
    )
    if fields["format"] == "1":
        return review_path(code, username)
    tag = bcp47(code)
    return f"reviews/{tag}/{tag}-v{fields['pack_version']}-{username}.md"


def row_cells(text: str) -> dict[str, list[str]]:
    """Key -> stripped cells of every term row in *text*."""
    rows: dict[str, list[str]] = {}
    in_fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence and _TERM_ROW_RE.match(line):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            rows[cells[0].strip("`")] = cells
    return rows


def current_word(text: str, key: str) -> str:
    return row_cells(text)[key][2].strip("`")


def fill(
    template: str,
    rows: Mapping[str, tuple[str, str]] | None = None,
    *,
    username: str = PR_AUTHOR,
    relationship: str | None = "native speaker",
    credit: str | None = "my GitHub handle",
    ticked: Iterable[int] = range(_CONSENT_BOXES),
    notes: str | None = None,
) -> str:
    """A review of *template*: ``rows`` maps key -> (Suggested, Comments)."""
    text = template.replace("`<your-github-username>`", f"`{username}`", 1)
    if relationship is not None:
        text = text.replace(_RELATIONSHIP_TAIL, f"(keep one): {relationship}", 1)
    if credit is not None:
        text = text.replace(_CREDIT_LINE, f"Credit me as (keep one): {credit}", 1)
    # Only the boxes under "Before you submit" are consent; a format 2
    # template's checklist at the top stays as it is.
    boxes = set(ticked)
    head, marker, tail = text.partition("\n## Before you submit\n")
    assert marker, "the template has no Before you submit section"
    section, next_heading, rest = tail.partition("\n## ")
    parts = section.split("- [ ]")
    section = parts[0] + "".join(
        ("- [x]" if index in boxes else "- [ ]") + part
        for index, part in enumerate(parts[1:])
    )
    text = head + marker + section + next_heading + rest
    if rows:
        lines = text.split("\n")
        for index, line in enumerate(lines):
            for key, (suggested, comments) in rows.items():
                if line.startswith(f"| `{key}` |"):
                    assert line.endswith("| | |"), line
                    lines[index] = (
                        f"{line[: -len('| | |')]}| {suggested} | {comments} |"
                    )
        text = "\n".join(lines)
        missing = [key for key in rows if f"| `{key}` |" not in text]
        assert not missing, missing
    if notes is not None:
        assert _NOTES_ANCHOR in text
        text = text.replace(_NOTES_ANCHOR, f"{_NOTES_ANCHOR}\n{notes}\n", 1)
    return text


#: What :func:`answer` puts on a row it is not told about: the sign alone.
ENDORSE = ("\U0001f7e2", "", "")
UNSURE_NO_WORD = ("\U0001f7e3", "", "no word to judge yet")
_ROW_KEY_RE = re.compile(r"^\| `([^`]+)` \|")


def answer(
    template: str,
    rows: Mapping[str, tuple[str, str, str]] | None = None,
    *,
    rest: tuple[str, str, str] | None = ENDORSE,
    notes: str | None = None,
) -> str:
    """A format 2 review of *template*: ``rows`` maps key -> (Response, Suggested, Comments).

    Every other row gets *rest* (a ``(no word in this pack)`` row gets
    :data:`UNSURE_NO_WORD`, since nothing there can be endorsed), or keeps its
    ``⬜`` when *rest* is ``None``. *notes* is added under Notes for Future
    Updates. The declarations are not in a format 2 file: see :func:`description`.
    """
    text = template
    if notes is not None:
        assert _NOTES_ANCHOR in text
        text = text.replace(_NOTES_ANCHOR, f"{_NOTES_ANCHOR}\n{notes}\n", 1)
    lines = text.split("\n")
    filled: set[str] = set()
    for index, line in enumerate(lines):
        match = _ROW_KEY_RE.match(line)
        if match is None or not line.endswith(_FORMAT_2_TAIL):
            continue
        key = match.group(1)
        if rows and key in rows:
            cells = rows[key]
            filled.add(key)
        elif rest is None:
            continue
        else:
            cells = UNSURE_NO_WORD if f"| {NO_WORD} |" in line else rest
        lines[index] = (
            line[: -len(_FORMAT_2_TAIL) + 1] + "| " + " | ".join(cells) + " |"
        )
    missing = sorted(set(rows or ()) - filled)
    assert not missing, missing
    return "\n".join(lines)


def description(
    *,
    relationship: str | tuple[str, ...] | None = "native speaker",
    credit: str | tuple[str, ...] | None = "anonymous",
    name: str | None = None,
    required: Iterable[str] | None = None,
) -> str:
    """A pull request description: the generated block with its boxes ticked.

    *relationship* and *credit* name the choices to tick (a tuple ticks
    several, ``None`` none). *name* ticks the name choice with that name typed
    in its code span. *required* names the Required fields to tick (every one
    by default).
    """
    from legesher_i18n.intake.review_declarations import (
        CREDITS,
        REQUIRED,
        pull_request_block,
    )

    text = pull_request_block()

    def tick(label: str) -> None:
        nonlocal text
        assert f"- [ ] {label}\n" in text, label
        text = text.replace(f"- [ ] {label}\n", f"- [x] {label}\n", 1)

    picks = (relationship,) if isinstance(relationship, str) else relationship or ()
    for choice in picks:
        tick(choice)
    if name is not None:
        assert CREDITS[2] in text
        text = text.replace(CREDITS[2], f"this name: `{name}`", 1)
        tick(f"this name: `{name}`")
    else:
        for choice in (credit,) if isinstance(credit, str) else credit or ():
            tick(choice)
    for field in REQUIRED if required is None else required:
        tick(REQUIRED[field])
    return text


def pull_request(
    author: str = PR_AUTHOR,
    url: str = PR_URL,
    *,
    merged: bool = True,
    merge_commit: str | None = None,
    head: str | None = None,
    base: str | None = None,
    files: Iterable[str] = (),
) -> dict:
    """The ``gh pr view --json`` payload shape the import command reads."""
    number = int(url.rsplit("/", 1)[1])
    return {
        "number": number,
        "url": url,
        "author": {"login": author},
        "createdAt": "2026-10-28T09:00:00Z",
        "state": "MERGED" if merged else "OPEN",
        "mergedAt": "2026-10-29T09:00:00Z" if merged else None,
        "mergeCommit": {"oid": merge_commit} if merge_commit else None,
        "headRefOid": head,
        "baseRefOid": base,
        "files": [{"path": path} for path in files],
        # The description and its last editor, as `gh api graphql` returns
        # them; `editor` is null when the description was never edited.
        "body": description(),
        "editor": None,
        "lastEditedAt": None,
    }


def review_db(
    path: Path, codes: Iterable[str], keys: Iterable[str] | None = None
) -> Path:
    """A v2 database holding Python, the *codes*' locales and every template key's concept."""
    conn = sqlite3.connect(path)
    apply_schema_v2(conn)
    conn.execute(
        "INSERT INTO programming_languages(code, name, status)"
        " VALUES ('python', 'Python', 'shipping')"
    )
    for code in codes:
        entry = REGISTRY.get(code, REGISTRY.get(code.split("-")[0], {}))
        tag = entry.get("bcp47", code) if code in REGISTRY else code
        conn.execute(
            "INSERT OR IGNORE INTO locales(tag, language_subtag, name, native_name,"
            " direction, in_registry) VALUES (?, ?, ?, ?, ?, 1)",
            (
                tag,
                tag.split("-")[0],
                entry.get("name", tag),
                entry.get("native", tag),
                "rtl" if entry.get("rtl") else "ltr",
            ),
        )
    # One primary term per name, as the migration mints them: `type` is a
    # keyword and a builtin, two concepts, and the second term is secondary.
    named: set[str] = set()
    # Every key the current template has, the release the packs have no file
    # for yet included (``review_db(..., keys=...)`` narrows it).
    for key in keys if keys is not None else row_cells(reference_text("en")):
        section, term = key.split(".", 1)
        category = SECTION_CATEGORIES[section]
        slug = f"{section}-{term}".lower()
        cursor = conn.execute(
            "INSERT INTO concepts(slug, definition_en, category) VALUES (?, ?, ?)",
            (slug, f"the Python {term}", category),
        )
        conn.execute(
            "INSERT INTO terms(concept_id, programming_language, name, category,"
            " export_role) VALUES (?, 'python', ?, ?, ?)",
            (
                cursor.lastrowid,
                term,
                category,
                "secondary" if term in named else "primary",
            ),
        )
        named.add(term)
    conn.commit()
    conn.close()
    return path


def concept_slug(key: str) -> str:
    section, term = key.split(".", 1)
    return f"{section}-{term}".lower()


def outside_code_spans(markdown: str) -> str:
    """*markdown* with each code span taken out: what GitHub would render as Markdown.

    For values that hold no backtick, which is every value these tests plant.
    """
    return re.sub(r"`[^`\n]*`", "", markdown)


def shown_as_markdown(markdown: str) -> str:
    """*markdown* without its code spans, read as GitHub reads them, whatever a value holds.

    A run of backticks opens a span that the next run of the same length on the
    line closes; a run nothing closes is text. So a value that holds a backtick
    and is printed between two hand-written ones is not taken out whole: what
    follows its backtick is left here, where a test finds it.
    """
    shown: list[str] = []
    for line in markdown.split("\n"):
        runs = list(re.finditer(r"`+", line))
        kept: list[str] = []
        position = index = 0
        while index < len(runs):
            opener = runs[index]
            close = next(
                (
                    later
                    for later in range(index + 1, len(runs))
                    if len(runs[later].group()) == len(opener.group())
                ),
                None,
            )
            if close is None:
                index += 1
                continue
            kept.append(line[position : opener.start()])
            position = runs[close].end()
            index = close + 1
        kept.append(line[position:])
        shown.append("".join(kept))
    return "\n".join(shown)
