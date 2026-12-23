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
  agree with the pack's ``pyproject.toml`` and the registry;
* a right-to-left language has every sentence in that language wrapped and
  every answer cell prefilled, and a left-to-right language carries no
  direction markup;
* no template carries a hidden direction character, and the generator
  refuses a pack sentence that does;
* the generator never writes a template with rows missing: a pack with an
  unusable sentence, or version files that disagree about one, fails the run
  by name, and a pack that stops carrying messages loses its template.

Expected values are derived from the YAML, the English catalog file and the
registry in this module, independently of the generator's own loader. The
rendering rules themselves are tested in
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
from legesher_i18n.intake.review_parser import UNANSWERED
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


def _version_files(code: str, packs_root: Path = PACKS_DIR) -> list[tuple[str, dict]]:
    (packs,) = (packs_root / code).glob("legesher_i18n_python_*/packs")
    files = sorted(
        packs.glob("3.*.yml"), key=lambda path: tuple(map(int, path.stem.split(".")))
    )
    return [
        (path.stem, yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for path in files
    ]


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
    assert meta.python == GENERATOR.load_messages_view(code).python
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
        assert "## Right to left" in text
        for row in rows:
            assert row[2].startswith('<div dir="rtl">') and row[2].endswith("</div>"), (
                row[0]
            )
            assert row[5] == RTL_EMPTY, row[0]
            assert "dir=" not in row[1], row[0]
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
        assert "dir=" not in text and "## Right to left" not in text
        assert all(row[5] == "" for row in rows)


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


def _pack_copy(tmp_path: Path, code: str) -> Path:
    root = tmp_path / "packs"
    shutil.copytree(
        PACKS_DIR / code,
        root / code,
        ignore=shutil.ignore_patterns("__pycache__", "*.md"),
    )
    return root


@pytest.mark.parametrize(
    "code", sorted(RTL_CODES & set(WITH_MESSAGES))[:1] + ["hi", "th", "zh"]
)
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
    subset = [code for code in ("en", "ar", "fr", "hi") if code in CODES]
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
    if "en" in subset and "en" not in WITH_MESSAGES:
        assert "No messages to list (1): en" in out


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
