"""The messages review templates against the packs they are generated from (CORE-3232).

``scripts/generate_messages_review_docs.py`` writes one MESSAGES.md beside
each pack that carries error messages. A reviewer copies it, answers every
message and submits it, so the file must say exactly what the pack ships:

* a template exists for exactly the packs that carry a listed message, and
  each committed file is byte for byte what the generator writes today;
* every message entry of every version file of the pack is listed exactly
  once, with the English wording it translates beside it, unless that wording
  has no words of its own;
* the hidden first line, the heading, the checklist and the column header
  agree with the pack's ``pyproject.toml``, its version files and the
  registry;
* everything around the message rows is held to the same sources: the key of
  the names in braces (descriptions, examples and counts), the punctuation
  table, the legend, the order of the sections and every ``Applies to`` cell;
* a right-to-left language has every sentence in that language wrapped and
  every answer cell prefilled, and a left-to-right language carries no
  direction markup;
* no template carries a hidden direction character, and the generator
  refuses a pack sentence that does;
* the generator never writes a template with rows missing: a pack with an
  unusable sentence, or version files that disagree about one, fails the run
  by name, and a pack that stops carrying messages loses its template.

Expected values are derived from the YAML, the English catalog file, the
review text file and the registry in this module, independently of the
generator's own loader and view. "The committed file is what the generator
writes" proves only that the two agree: a defect in the generator survives it
as soon as the files are regenerated, so each part of the file also has an
expectation worked out here. The rendering rules themselves are tested in
``libs/i18n/tests/test_messages_review_template.py``.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import pytest
import yaml

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

from legesher_i18n.intake.messages_template import (
    RTL_EMPTY,
    parse_metadata_line,
    read_sentence_cell,
)
from legesher_i18n.intake.review_parser import RESPONSES, UNANSWERED
from legesher_i18n.intake.review_template import (
    parse_metadata_line as parse_words_metadata_line,
)
from legesher_i18n.language_registry import (
    LANGUAGE_METADATA,
    get_active_language_codes,
    get_rtl_language_codes,
)
from legesher_i18n.pack_messages import FORBIDDEN_BIDI, message_fingerprint

ROOT = Path(__file__).resolve().parents[2]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
SEED = (
    ROOT / "libs" / "i18n" / "legesher_i18n" / "db" / "seeds" / "cpython_messages.json"
)
CODES = sorted(get_active_language_codes())
RTL_CODES = set(get_rtl_language_codes())
PLACEHOLDER = re.compile(r"\{\w+\}")


def _load_generator():
    name = "generate_messages_review_docs"
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


GENERATOR = _load_generator()


#: The committed packs' version files, read once. A copy made by a test is
#: read every time, because the test edits it between reads.
_COMMITTED_FILES: dict[str, list[tuple[str, dict]]] = {}


def _version_files(code: str, packs_root: Path = PACKS_DIR) -> list[tuple[str, dict]]:
    if packs_root == PACKS_DIR and code in _COMMITTED_FILES:
        return _COMMITTED_FILES[code]
    (packs,) = (packs_root / code).glob("legesher_i18n_python_*/packs")
    files = sorted(
        packs.glob("3.*.yml"), key=lambda path: tuple(map(int, path.stem.split(".")))
    )
    loaded = [
        (path.stem, yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for path in files
    ]
    if packs_root == PACKS_DIR:
        _COMMITTED_FILES[code] = loaded
    return loaded


def _entries(code: str) -> list[tuple[str, str, dict]]:
    """Every message entry of every version file: ``(file, key, entry)``."""
    found = []
    for stem, data in _version_files(code):
        for key, entry in ((data.get("messages") or {}).get("cpython") or {}).items():
            found.append((stem, key, entry))
    return found


#: English wordings by key and fingerprint, straight from the catalog file.
ENGLISH_BY_SRC = {
    (template["key"], message_fingerprint(template["template_en"])): template
    for template in json.loads(SEED.read_text(encoding="utf-8"))["templates"]
}
WITH_MESSAGES = [code for code in CODES if _entries(code)]


def _has_words(template_en: str) -> bool:
    return any(
        unicodedata.category(ch).startswith("L")
        for ch in PLACEHOLDER.sub("", template_en)
    )


def _committed(code: str) -> str:
    return (PACKS_DIR / code / GENERATOR.FILE_NAME).read_text(encoding="utf-8")


def _rows(text: str) -> list[list[str]]:
    """The cells of every message row: the rows whose first cell is a key in backticks."""
    rows = []
    for line in text.split("\n## ", 1)[1].splitlines():
        if not re.match(r"\| `[A-Za-z][A-Za-z0-9_]*\.", line):
            continue
        rows.append([cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]])
    return rows


def _message_rows(text: str) -> list[list[str]]:
    """The message rows only: the tables after the guidance sections."""
    return [row for row in _rows(text) if len(row) == 7]


def test_the_registry_drives_the_test():
    assert len(WITH_MESSAGES) > 1
    assert "ar" in RTL_CODES and RTL_CODES <= set(CODES)


def test_templates_exist_for_exactly_the_packs_that_carry_messages():
    committed = sorted(
        path.parent.name for path in PACKS_DIR.glob(f"*/{GENERATOR.FILE_NAME}")
    )
    assert committed == WITH_MESSAGES


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_committed_template_is_what_the_generator_writes(code):
    view = GENERATOR.load_messages_view(code)
    fresh = GENERATOR.render_messages_template(view)
    assert _committed(code) == fresh, (
        f"{code}/MESSAGES.md is stale; run scripts/generate_messages_review_docs.py"
    )
    assert not view.lacking, f"{code} carries no usable sentence for: {view.lacking}"


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_pack_message_is_listed_once_beside_its_english(code):
    rows = _message_rows(_committed(code))
    shown = [
        (row[0].strip("`"), read_sentence_cell(row[1]), read_sentence_cell(row[2]))
        for row in rows
    ]
    assert len(shown) == len(set(shown)), f"{code}: a message row is repeated"

    expected = []
    for stem, key, entry in _entries(code):
        english = ENGLISH_BY_SRC.get((key, entry["src"]))
        assert english is not None, (
            f"{code} {stem}.yml {key}: src {entry['src']} is no English wording of that key"
        )
        if _has_words(english["template_en"]):
            expected.append((key, english["template_en"], entry["text"]))
    assert sorted(shown) == sorted(expected), (
        f"{code}: listed and shipped differ: {sorted(set(shown) ^ set(expected))[:3]}"
    )
    for row in rows:
        assert row[4] == UNANSWERED, (
            f"{code} {row[0]}: Response does not start unanswered"
        )
        assert row[6] == "", f"{code} {row[0]}: Comments does not start empty"


#: Table placement, straight from the review text file: prefix to (position, title).
REVIEW_TEXT = json.loads(
    (SEED.parents[2] / "intake" / "messages_review.json").read_text(encoding="utf-8")
)
TABLE_OF = {
    prefix: (position, group["title"])
    for position, group in enumerate(REVIEW_TEXT["groups"])
    for prefix in group["prefixes"]
}
LAST_TABLE = (len(REVIEW_TEXT["groups"]), REVIEW_TEXT["other_group"])
SEED_ORDER = [
    template["key"]
    for template in json.loads(SEED.read_text(encoding="utf-8"))["templates"]
]


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_message_sits_in_the_table_its_key_names(code):
    """Tables in the review text's order, each key under its own heading, catalog order within."""
    heading = None
    placed: list[tuple[int, str, str]] = []
    for line in _committed(code).splitlines():
        if line.startswith("## "):
            heading = line[3:]
        elif re.match(r"\| `[A-Za-z][A-Za-z0-9_]*\.", line) and line.count("|") > 6:
            key = line.split("`")[1]
            position, title = TABLE_OF.get(key.split(".", 1)[0], LAST_TABLE)
            assert heading == title, (
                f"{code} {key}: listed under {heading!r}, not {title!r}"
            )
            placed.append((position, title, key))
    assert len({title for _, title, _ in placed}) > 2
    assert [position for position, _, _ in placed] == sorted(
        position for position, _, _ in placed
    ), f"{code}: tables are out of order"
    keys = [(position, SEED_ORDER.index(key)) for position, _, key in placed]
    assert keys == sorted(keys), f"{code}: rows are out of catalog order"


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_versions_and_names_come_from_the_pack_and_the_registry(code):
    text = _committed(code)
    with (PACKS_DIR / code / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)["project"]
    info = LANGUAGE_METADATA[code]
    meta = parse_metadata_line(text)
    assert (meta.pack, meta.pack_version) == (project["name"], project["version"])
    assert (meta.code, meta.bcp47) == (code, info["bcp47"])
    stems = [stem for stem, _ in _version_files(code)]
    words = parse_words_metadata_line(
        (PACKS_DIR / code / "REFERENCE.md").read_text(encoding="utf-8")
    )
    assert meta.python == words.python, (
        f"{code}: python={meta.python} on the first line, but the pack's words "
        f"template shows {words.python}"
    )
    assert _numbers(meta.python) >= _numbers(stems[-1]), (
        f"{code}: python={meta.python} is older than the pack's newest version "
        f"file, {stems[-1]}.yml"
    )
    lines = text.splitlines()
    release = f"`{project['name']} v{project['version']}`"
    assert lines[1] == f"# {info['name']} ({info['native']}) error messages | {release}"
    assert (
        f"`reviews/{info['bcp47']}/{info['bcp47']}-messages-v{project['version']}"
        "-<your-github-username>.md`"
    ) in text
    count = len(_message_rows(text))
    assert f"- [ ] Answer every message ({count} messages)." in text
    header = f"| Key | English | {info['name']} · v{project['version']} | Applies to |"
    tables = [line for line in lines if line.startswith("| Key | English |")]
    assert tables and all(line.startswith(header) for line in tables)


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_direction_markup_follows_the_registry(code):
    text = _committed(code)
    rows = _message_rows(text)
    if code in RTL_CODES:
        assert "## Right to left" in text, f"{code}: no Right to left section"
        for row in rows:
            assert row[2].startswith('<div dir="rtl">') and row[2].endswith("</div>"), (
                f"{code} {row[0]}: the sentence is not wrapped to read right to "
                f"left: {row[2][:40]!r}"
            )
            assert row[5] == RTL_EMPTY, (
                f"{code} {row[0]}: the answer cell does not start as an empty "
                f"right-to-left pair: {row[5]!r}"
            )
            assert "dir=" not in row[1], (
                f"{code} {row[0]}: the English sentence carries direction markup"
            )
        lines = text.splitlines()
        separators = [
            lines[index + 1]
            for index, line in enumerate(lines)
            if line.startswith("| Key | English |")
        ]
        assert separators and set(separators) == {
            "| --- | --- | ---: | --- | :---: | ---: | --- |"
        }
    else:
        marked = [
            (number, line[:60])
            for number, line in enumerate(text.splitlines(), 1)
            if "dir=" in line
        ]
        assert not marked, (
            f"{code}: direction markup in a left-to-right file, line "
            f"{marked[0][0] if marked else 0}: {marked[0][1] if marked else ''}"
        )
        assert "## Right to left" not in text, (
            f"{code}: a Right to left section in a left-to-right file"
        )
        for row in rows:
            assert row[5] == "", (
                f"{code} {row[0]}: the answer cell does not start empty: {row[5]!r}"
            )


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_no_template_carries_a_hidden_direction_character(code):
    found = sorted(
        {f"U+{ord(ch):04X}" for ch in _committed(code) if ord(ch) in FORBIDDEN_BIDI}
    )
    assert not found, f"{code}/MESSAGES.md carries {found}"


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_sentences_are_stored_as_the_pack_stores_them(code):
    """NFC, as stored: the template never re-normalizes a sentence."""
    for row in _message_rows(_committed(code)):
        sentence = read_sentence_cell(row[2])
        assert sentence == unicodedata.normalize("NFC", sentence), row[0]


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_table_row_has_its_tables_cell_count(code):
    """A pipe that is not escaped would split a cell: every table keeps one width."""
    widths: dict[str, set[int]] = {}
    heading, header = "", None
    for line in _committed(code).splitlines():
        if line.startswith("## "):
            heading = line[3:]
        if not line.startswith("|"):
            header = None
            continue
        cells = len(re.split(r"(?<!\\)\|", line)) - 2
        header = header or cells
        assert cells == header, f"{code} {heading}: {line}"
        widths.setdefault(heading, set()).add(cells)
    assert widths["The names in braces"] == {4}
    assert widths["Punctuation"] == {3}
    assert widths["How to answer"] == {4}
    tables = {title for _, title in [*TABLE_OF.values(), LAST_TABLE]} & set(widths)
    assert tables and all(widths[title] == {7} for title in tables)


def test_the_packs_that_spell_with_joiners_are_listed_in_full():
    """ZWJ and ZWNJ are letters' glue, not direction characters: they stay."""
    joined = {
        code: sorted(
            {
                entry["text"]
                for _, _, entry in _entries(code)
                if {"\u200c", "\u200d"} & set(entry["text"])
            }
        )
        for code in WITH_MESSAGES
    }
    joined = {code: texts for code, texts in joined.items() if texts}
    assert len(joined) > 1, (
        "packs are expected to carry sentences spelled with a joiner"
    )
    for code, texts in joined.items():
        shown = {read_sentence_cell(row[2]) for row in _message_rows(_committed(code))}
        assert set(texts) <= shown, code
        assert not GENERATOR.load_messages_view(code).lacking


# ---------------------------------------------------------------------------
# Around the message rows: worked out here from the seed, the pack and the
# review text, never from the generator's view
# ---------------------------------------------------------------------------

SEED_TEMPLATES = json.loads(SEED.read_text(encoding="utf-8"))["templates"]
SEED_VERSION_ADDED = json.loads(SEED.read_text(encoding="utf-8")).get("version_added")


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _added(template: dict) -> str:
    return str(template.get("version_added", SEED_VERSION_ADDED))


def _listed(code: str) -> list[dict]:
    """The wordings *code* ships a sentence for, in the order a file lists them.

    From the seed and the pack's version files alone: a wording with words of
    its own whose fingerprint an entry of the pack carries, ordered by table
    and then by the catalog.
    """
    shipped = {(key, entry["src"]): entry["text"] for _, key, entry in _entries(code)}
    listed = []
    for index, template in enumerate(SEED_TEMPLATES):
        fingerprint = message_fingerprint(template["template_en"])
        if not _has_words(template["template_en"]):
            continue
        if (template["key"], fingerprint) not in shipped:
            continue
        position, _ = TABLE_OF.get(template["key"].split(".", 1)[0], LAST_TABLE)
        listed.append(
            {
                "order": (position, index),
                "key": template["key"],
                "english": template["template_en"],
                "text": shipped[(template["key"], fingerprint)],
                "placeholders": template.get("placeholders", []),
            }
        )
    return sorted(listed, key=lambda row: row["order"])


def _section(text: str, heading: str) -> list[str]:
    """The lines of one ``## heading`` section."""
    assert f"\n## {heading}\n" in text, f"no section {heading!r}"
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].splitlines()


def _table(text: str, heading: str) -> list[list[str]]:
    """The body rows of the first table in a section, as cells."""
    lines = [line for line in _section(text, heading) if line.startswith("|")]
    return [
        [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
        for line in lines[2:]
    ]


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_key_of_names_matches_the_catalog_and_the_review_text(code):
    """Each name in braces: its description, its seed examples, how many messages use it."""
    overrides = REVIEW_TEXT["placeholders_by_message"]
    general = REVIEW_TEXT["placeholders"]
    order: list[str] = []
    slots: dict[tuple[str, str | None], dict] = {}
    for row in _listed(code):
        for placeholder in row["placeholders"]:
            name = placeholder["name"]
            only_in = row["key"] if name in overrides.get(row["key"], {}) else None
            if name not in order:
                order.append(name)
            slot = slots.setdefault((name, only_in), {"examples": [], "messages": 0})
            slot["messages"] += 1
            example = str(placeholder.get("example", ""))
            assert ", " not in example, f"seed example {example!r} of {{{name}}}"
            if example and example not in slot["examples"]:
                slot["examples"].append(example)
    expected = []
    for (name, only_in), slot in sorted(
        slots.items(), key=lambda item: (order.index(item[0][0]), item[0][1] is None)
    ):
        if only_in is not None:
            text = overrides[only_in][name]
            meaning = f"In `{only_in}`: {text[0].lower()}{text[1:]}"
        elif any(other == name and key is not None for other, key in slots):
            meaning = f"Everywhere else: {general[name][0].lower()}{general[name][1:]}"
        else:
            meaning = general[name]
        expected.append(
            (name, only_in, meaning, slot["examples"][:3], slot["messages"])
        )

    shown = _table(_committed(code), "The names in braces")
    want = [
        f"{{{name}}}" + (f" in {only_in}" if only_in else "")
        for name, only_in, *_ in expected
    ]
    have = []
    for cells in shown:
        special = re.match(r"In `([^`]+)`: ", cells[1])
        have.append(cells[0].strip("`") + (f" in {special[1]}" if special else ""))
    assert have == want, (
        f"{code}: the key of names lacks a row for "
        f"{[row for row in want if row not in have]}, has a row the catalog does not "
        f"give for {[row for row in have if row not in want]}, or lists them in another "
        f"order: shown {have}, expected {want}"
    )
    for cells, (name, only_in, meaning, examples, messages) in zip(
        shown, expected, strict=True
    ):
        where = f"{code} {{{name}}}" + (f" in {only_in}" if only_in else "")
        assert cells[1] == meaning, f"{where}: described as {cells[1]!r}"
        found = [read_sentence_cell(part) for part in cells[2].split(", ")]
        assert found == examples, (
            f"{where}: examples shown {found}, the catalog's are {examples}"
        )
        assert cells[3] == str(messages), (
            f"{where}: {cells[3]} messages shown, {messages} messages use it"
        )
    assert any(cells[1].startswith("In `") for cells in shown) == any(
        key is not None for _, key in slots
    )


def _sentence_marks(text: str) -> set[str]:
    """The punctuation of *text* that belongs to the sentence, not to code.

    Worked out here a second time, another way round than the module: every
    name in braces becomes a plain letter first, so a mark that is code is one
    in quotes (``':'``), a run of dots (``print(...)``) or a dot stuck to the
    letter after it (``self.name``).
    """
    flat = PLACEHOLDER.sub("x", text)
    flat = re.sub(r"'[,;?.:]'|\"[,;?.:]\"", "", flat)
    flat = re.sub(r"\.{2,}", "", flat)
    flat = re.sub(r"\.(?=[^\W]|_)", "", flat)
    return {ch for ch in flat if unicodedata.category(ch).startswith("P")}


#: The marks an English message can use as sentence punctuation, with the name
#: the table gives each.
ENGLISH_MARKS = {
    ",": "Comma",
    ";": "Semicolon",
    "?": "Question mark",
    ".": "Full stop",
    ":": "Colon",
}


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_punctuation_table_shows_only_marks_the_packs_sentences_use(code):
    listed = _listed(code)
    english = set().union(*(_sentence_marks(row["english"]) for row in listed))
    local = set().union(*(_sentence_marks(row["text"]) for row in listed))
    shown = _table(_committed(code), "Punctuation")
    marks = {read_sentence_cell(cells[1]): cells for cells in shown}
    assert [(cells[0], read_sentence_cell(cells[1])) for cells in shown] == [
        (name, mark) for mark, name in ENGLISH_MARKS.items() if mark in english
    ], f"{code}: one row per mark the English messages use"
    every = set()
    for mark, cells in marks.items():
        where = f"{code} {cells[0]} ({mark})"
        if cells[2] == "none":
            used = set()
        else:
            used = {read_sentence_cell(part) for part in cells[2].split(" ")}
            assert all(len(one) == 1 for one in used), f"{where}: {cells[2]!r}"
        missing = sorted(used - local)
        assert not missing, (
            f"{where}: shows {missing}, which no {code} sentence uses as punctuation"
        )
        every |= used
        if not used:
            assert mark not in local or any(
                mark in read_sentence_cell(other[2])
                for other in shown
                if other is not cells
            ), f"{where}: shows none, but the {code} sentences use {mark!r}"
    # A mark of the pack's own script that does one of these jobs is shown somewhere.
    assert every, f"{code}: the table shows no mark at all"


def test_the_punctuation_tables_are_not_all_english():
    """The test above would pass on tables that only repeat the English marks."""
    own, none = set(), set()
    for code in WITH_MESSAGES:
        for cells in _table(_committed(code), "Punctuation"):
            if cells[2] == "none":
                none.add(code)
            elif any(
                ord(read_sentence_cell(part)) > 127 for part in cells[2].split(" ")
            ):
                own.add(code)
    assert len(own) > 5, f"packs showing a mark of their own script: {sorted(own)}"
    assert none, "no pack shows a mark it does not use as none"


#: The legend as approved for a sentence: what each sign means and what else
#: to fill in. The signs and their names are the parser's.
LEGEND_TEXT = {
    "endorse": (
        "I would show a learner this sentence as it is.",
        "`Comments`: optional",
    ),
    "endorse + note": ("I would show it, with a limit.", "`Comments`: the limit"),
    "prefer another": (
        "I would show a different sentence.",
        "`Your translation`: that sentence",
    ),
    "flag": (
        "Wrong meaning, misleading, harmful or wrong register.",
        "`Comments`: why",
    ),
    "unsure": ("I don't know this one well enough.", "`Comments`: why"),
}


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_legend_gives_each_sign_its_own_meaning(code):
    assert list(LEGEND_TEXT) == list(RESPONSES)
    shown = _table(_committed(code), "How to answer")
    expected = [
        [sign, name, *LEGEND_TEXT[name]] for name, sign in RESPONSES.items()
    ] + [
        [
            UNANSWERED,
            "not answered",
            "Not answered yet. Every message starts this way.",
            "Replace it with one sign",
        ]
    ]
    assert [cells[:2] for cells in shown] == [cells[:2] for cells in expected], (
        f"{code}: the signs and their names"
    )
    for cells, wanted in zip(shown, expected, strict=True):
        assert cells[2] == wanted[2], (
            f"{code} {cells[0]} {cells[1]}: said to mean {cells[2]!r}"
        )
        assert cells[3] == wanted[3], (
            f"{code} {cells[0]} {cells[1]}: also fill in reads {cells[3]!r}"
        )


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_the_sections_come_in_one_order(code):
    """Guidance first, the right-to-left note last of it, then the tables."""
    headings = [
        line[3:] for line in _committed(code).splitlines() if line.startswith("## ")
    ]
    tables = []
    for row in _listed(code):
        _, title = TABLE_OF.get(row["key"].split(".", 1)[0], LAST_TABLE)
        if title not in tables:
            tables.append(title)
    expected = ["The names in braces", "Punctuation", "How to answer"]
    if code in RTL_CODES:
        expected.append("Right to left")
    expected += tables
    moved = next(
        (
            f"section {position + 1} is {have!r} where {want!r} belongs"
            for position, (have, want) in enumerate(zip(headings, expected))
            if have != want
        ),
        f"{len(headings)} sections where {len(expected)} belong",
    )
    assert headings == expected, f"{code}: {moved}; the sections are {headings}"
    assert len(tables) > 2


def _versions_a_label_names(label: str, known: list[str]) -> set[str]:
    assert label.startswith("Python "), label
    body = label[len("Python ") :]
    if body.endswith(" only"):
        return {body[: -len(" only")]}
    named: set[str] = set()
    for piece in body.split(", "):
        if piece.endswith("+"):
            named |= {v for v in known if _numbers(v) >= _numbers(piece[:-1])}
        elif " to " in piece:
            first, last = (_numbers(part) for part in piece.split(" to "))
            named |= {v for v in known if first <= _numbers(v) <= last}
        else:
            named.add(piece)
    return named


def _printed_at(key: str, version: tuple[int, ...]) -> dict | None:
    """The seed wording of *key* a Python *version* prints, by the catalog's rule."""
    best = None
    for template in SEED_TEMPLATES:
        if template["key"] != key or template.get("matcher") is None:
            continue
        if _numbers(_added(template)) > version:
            continue
        removed = template.get("version_removed")
        if removed and _numbers(removed) <= version:
            continue
        if best is None or _numbers(_added(template)) > _numbers(_added(best)):
            best = template
    return best


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_every_applies_to_cell_follows_the_catalog(code):
    """Each label against the seed: the pack's Python versions that print the wording."""
    stems = [stem for stem, _ in _version_files(code)]
    rows = _message_rows(_committed(code))
    assert rows
    for row in rows:
        key, english, label = row[0].strip("`"), read_sentence_cell(row[1]), row[3]
        where = f"{code} {key} ({english!r})"
        printed = {
            stem
            for stem in stems
            if (wording := _printed_at(key, _numbers(stem))) is not None
            and wording["template_en"] == english
        }
        assert printed, f"{where}: listed, but no version file's Python prints it"
        assert _versions_a_label_names(label, stems) == printed, (
            f"{where}: labelled {label!r}, printed by Python {sorted(printed, key=_numbers)}"
        )
        later = {
            bound
            for template in SEED_TEMPLATES
            if template["key"] == key
            for bound in (_added(template), template.get("version_removed"))
            if bound and _numbers(bound) > _numbers(stems[-1])
        }
        still = all(
            (wording := _printed_at(key, _numbers(bound))) is not None
            and wording["template_en"] == english
            for bound in later
        )
        assert label.endswith("+") == (stems[-1] in printed and still), (
            f"{where}: labelled {label!r}"
        )


def test_some_applies_to_cell_is_not_the_plain_one():
    """The test above would pass on a catalog where every wording never ends."""
    labels = {
        row[3] for code in WITH_MESSAGES for row in _message_rows(_committed(code))
    }
    assert any(label.endswith(" only") or " to " in label for label in labels), labels
    assert len(labels) > 2, labels


def _pack_copy(tmp_path: Path, code: str) -> Path:
    root = tmp_path / "packs"
    shutil.copytree(
        PACKS_DIR / code,
        root / code,
        ignore=shutil.ignore_patterns("__pycache__", "*.md"),
    )
    return root


@pytest.mark.parametrize("code", WITH_MESSAGES)
def test_a_changed_pack_sentence_changes_the_template_and_its_digest(tmp_path, code):
    """Regeneration is per pack and reads the pack: an edit there shows in the file."""
    root = _pack_copy(tmp_path, code)
    before = GENERATOR.load_messages_view(code, packs_root=root)
    (packs,) = (root / code).glob("legesher_i18n_python_*/packs")
    path = packs / "3.10.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    key = "NameError.not_defined"
    original = data["messages"]["cpython"][key]["text"]
    # A character Markdown acts on, appended to a real sentence in the pack's own script.
    data["messages"]["cpython"][key]["text"] = original + " *"
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    after = GENERATOR.load_messages_view(code, packs_root=root)
    assert after.digest != before.digest
    rendered = GENERATOR.render_messages_template(after)
    row = next(row for row in _message_rows(rendered) if row[0] == f"`{key}`")
    assert "`" in row[2]
    assert read_sentence_cell(row[2]) == original + " *"
    # Every other row is untouched.
    unchanged = [r for r in _message_rows(rendered) if r[0] != f"`{key}`"]
    assert unchanged == [
        r
        for r in _message_rows(GENERATOR.render_messages_template(before))
        if r[0] != f"`{key}`"
    ]


def test_out_writes_one_file_per_pack_with_messages_and_none_for_english(
    tmp_path, capsys
):
    # Every registry language, so the packs without messages are in the run too.
    subset = CODES
    assert set(subset) - set(WITH_MESSAGES), "a pack without messages is expected"
    GENERATOR.main(["--out", str(tmp_path), "--languages", ",".join(subset)])
    written = sorted(
        path.parent.name for path in tmp_path.glob(f"*/{GENERATOR.FILE_NAME}")
    )
    assert written == sorted(code for code in subset if code in WITH_MESSAGES)
    for code in written:
        assert (tmp_path / code / GENERATOR.FILE_NAME).read_text(
            encoding="utf-8"
        ) == _committed(code)
    out = capsys.readouterr().out
    assert f"Generated {len(written)} MESSAGES.md files" in out
    without = sorted(set(subset) - set(WITH_MESSAGES))
    assert f"No messages to list ({len(without)}): {', '.join(without)}" in out


def test_the_regenerate_hook_watches_everything_a_template_is_made_from():
    config = yaml.safe_load(
        (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    )
    (hook,) = [
        hook
        for repo in config["repos"]
        for hook in repo["hooks"]
        if hook["id"] == "regenerate-messages-review-docs"
    ]
    package = "libs/i18n/legesher_i18n"
    inputs = [
        "scripts/generate_messages_review_docs.py",
        "scripts/generate_reference_docs.py",
        f"{package}/intake/messages_template.py",
        f"{package}/intake/messages_review.json",
        f"{package}/intake/review_template.py",
        f"{package}/intake/review_parser.py",
        f"{package}/pack_messages.py",
        f"{package}/languages.json",
        str(SEED.relative_to(ROOT)),
        str((PACKS_DIR / "ar" / "pyproject.toml").relative_to(ROOT)),
        str(
            next(
                (PACKS_DIR / "ar").glob("legesher_i18n_python_*/packs/3.10.yml")
            ).relative_to(ROOT)
        ),
    ]
    for path in inputs:
        assert (ROOT / path).is_file(), path
        assert re.search(hook["files"], path), f"the hook does not watch {path}"
    assert not re.search(hook["files"], f"{PACKS_DIR.relative_to(ROOT)}/ar/MESSAGES.md")


def test_an_unknown_language_is_refused_by_name(tmp_path):
    with pytest.raises(SystemExit, match="zz-nope"):
        GENERATOR.main(["--out", str(tmp_path), "--languages", "zz-nope"])


# ---------------------------------------------------------------------------
# What the generator refuses to write
# ---------------------------------------------------------------------------


def _packs_copy(tmp_path: Path, *codes: str) -> Path:
    """Some packs with their committed templates, for the generator to run on in place."""
    root = tmp_path / "packs"
    for code in codes:
        shutil.copytree(
            PACKS_DIR / code, root / code, ignore=shutil.ignore_patterns("__pycache__")
        )
    return root


def _edit_version_file(root: Path, code: str, stem: str, change) -> None:
    (packs,) = (root / code).glob("legesher_i18n_python_*/packs")
    path = packs / f"{stem}.yml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    change(data)
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def _run(monkeypatch, capsys, root: Path, *arguments: str) -> tuple[int, str]:
    """Run the generator on the packs under *root*: ``(exit code, what it printed)``."""
    monkeypatch.setattr(GENERATOR, "PACKS_DIR", root)
    capsys.readouterr()
    try:
        GENERATOR.main(list(arguments))
    except SystemExit as stop:
        return int(stop.code or 0), capsys.readouterr().out
    return 0, capsys.readouterr().out


KEY = "NameError.not_defined"


@pytest.mark.parametrize("codepoint", sorted(FORBIDDEN_BIDI))
@pytest.mark.parametrize("code", ["ar", "hi"])
def test_a_hidden_direction_character_in_a_pack_fails_the_run_by_name(
    tmp_path, monkeypatch, capsys, code, codepoint
):
    root = _packs_copy(tmp_path, code, "fr")

    def hide(data):
        entry = data["messages"]["cpython"][KEY]
        middle = entry["text"].index("{")
        entry["text"] = entry["text"][:middle] + chr(codepoint) + entry["text"][middle:]

    _edit_version_file(root, code, "3.10", hide)
    status, out = _run(monkeypatch, capsys, root, "--languages", f"{code},fr")
    assert status == 1
    named = next(line for line in out.splitlines() if KEY in line)
    project = tomllib.loads(
        (root / code / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert named.startswith(f"  {code} ({project['project']['name']}): ")
    assert f"U+{codepoint:04X}" in named and "3.10.yml" in named
    assert not [ch for ch in out if ord(ch) in FORBIDDEN_BIDI]
    # Nothing is written for that pack; the other pack of the run is.
    assert (root / code / GENERATOR.FILE_NAME).read_text(
        encoding="utf-8"
    ) == _committed(code)
    assert "Generated 1 MESSAGES.md files" in out and "  fr: " in out
    out_dir = tmp_path / "out"
    status, _ = _run(
        monkeypatch, capsys, root, "--out", str(out_dir), "--languages", code
    )
    assert status == 1 and not (out_dir / code / GENERATOR.FILE_NAME).exists()


def test_a_pack_missing_one_sentence_fails_and_keeps_its_file(
    tmp_path, monkeypatch, capsys
):
    root = _packs_copy(tmp_path, "fr", "hi")
    _edit_version_file(
        root, "fr", "3.10", lambda data: data["messages"]["cpython"].pop(KEY)
    )
    status, out = _run(monkeypatch, capsys, root, "--languages", "fr,hi")
    assert status == 1
    named = next(line for line in out.splitlines() if KEY in line)
    assert named.startswith("  fr (") and "the pack has no entry" in named
    assert (root / "fr" / GENERATOR.FILE_NAME).read_text(
        encoding="utf-8"
    ) == _committed("fr")
    assert "Generated 1 MESSAGES.md files" in out and "  hi: " in out


@pytest.mark.parametrize(
    ("case", "named"),
    [
        ("another sentence in a later file", ["3.12.yml", "3.10.yml"]),
        (
            "the sentence only in a later file",
            ["first appears in 3.12.yml", "3.10.yml"],
        ),
    ],
)
def test_version_files_that_disagree_fail_the_run_by_name(
    tmp_path, monkeypatch, capsys, case, named
):
    root = _packs_copy(tmp_path, "th")
    moved: dict = {}

    def take(data):
        entry = data["messages"]["cpython"][KEY]
        moved.update(entry)
        if case.startswith("the sentence only"):
            del data["messages"]["cpython"][KEY]

    def put(data):
        text = moved["text"] + ("" if case.startswith("the sentence only") else " ครับ")
        data.setdefault("messages", {}).setdefault("cpython", {})[KEY] = {
            **moved,
            "text": text,
        }

    _edit_version_file(root, "th", "3.10", take)
    _edit_version_file(root, "th", "3.12", put)
    status, out = _run(monkeypatch, capsys, root, "--languages", "th")
    assert status == 1
    line = next(line for line in out.splitlines() if KEY in line)
    assert line.startswith("  th (")
    for part in named:
        assert part in line, (part, line)
    assert (root / "th" / GENERATOR.FILE_NAME).read_text(
        encoding="utf-8"
    ) == _committed("th")


def test_a_pack_that_stops_carrying_messages_loses_its_template(
    tmp_path, monkeypatch, capsys
):
    root = _packs_copy(tmp_path, "fr", "hi")
    for stem, data in _version_files("fr", root):
        if "messages" in data:
            _edit_version_file(root, "fr", stem, lambda data: data.pop("messages"))
    stale = root / "fr" / GENERATOR.FILE_NAME
    assert stale.is_file()
    status, out = _run(monkeypatch, capsys, root, "--languages", "fr,hi")
    assert status == 0, out
    assert not stale.exists()
    assert "No messages to list (1): fr" in out
    assert f"fr/{GENERATOR.FILE_NAME}" in out.split("Removed", 1)[1]
    assert (root / "hi" / GENERATOR.FILE_NAME).read_text(
        encoding="utf-8"
    ) == _committed("hi")
    # A second run has nothing left to do.
    status, out = _run(monkeypatch, capsys, root, "--languages", "fr,hi")
    assert status == 0 and "Removed" not in out


def test_a_wording_no_version_file_serves_is_noted_without_failing(
    tmp_path, monkeypatch, capsys
):
    """A pack that stops at an older Python is not owed the newer wordings yet."""
    code = "th"
    stems = [stem for stem, _ in _version_files(code)]
    later = sorted(
        {
            (template["key"], _added(template))
            for template in SEED_TEMPLATES
            if _has_words(template["template_en"])
            and _numbers(_added(template)) > _numbers(stems[0])
        }
    )
    assert later, (
        "the catalog is expected to carry a wording newer than the oldest file"
    )
    root = _packs_copy(tmp_path, code)
    (packs,) = (root / code).glob("legesher_i18n_python_*/packs")
    for stem in stems[1:]:
        (packs / f"{stem}.yml").unlink()
    status, out = _run(monkeypatch, capsys, root, "--languages", code)
    assert status == 0, out
    assert "Not listed" in out, (
        f"{code}: the run does not say which wordings no version file serves:\n{out}"
    )
    note = out.split("Not listed", 1)[1]
    for key, added in later:
        assert f"  {code}: {key} (Python {added})" in note, (
            f"{code} {key} (Python {added}) is missing from the note:\n{note}"
        )
    assert "Errors" not in out
    written = (root / code / GENERATOR.FILE_NAME).read_text(encoding="utf-8")
    shown = {
        (row[0].strip("`"), read_sentence_cell(row[1]))
        for row in _message_rows(written)
    }
    for template in SEED_TEMPLATES:
        if _numbers(_added(template)) > _numbers(stems[0]):
            assert (template["key"], template["template_en"]) not in shown
    # Today's packs have a version file for every Python the catalog starts a wording at.
    monkeypatch.setattr(GENERATOR, "PACKS_DIR", PACKS_DIR)
    for other in WITH_MESSAGES:
        assert not GENERATOR.load_messages_view(other).unserved, other
