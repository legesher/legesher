"""The review template's consistency contract (CORE-1702).

``scripts/generate_reference_docs.py`` writes one REFERENCE.md per registry
language. That file is the markdown review template (review file format 2): a
reviewer copies it, gives every row one tag in the Response column, fills
Suggested and Comments where the tag asks, and submits it. The contract below
is what makes a review interpretable later, across pack versions, Python
versions, languages and dialects:

* every version string comes from one source (the pack's ``pyproject.toml``,
  its version files, ``version-index.yml``); the hidden line, the heading and
  the language column agree;
* the Python axis is explicit: the template shows the newest Python view and
  every row states the versions its word applies to, with the earlier word
  where one exists (Sinhala ZWJ forms);
* every row carries a stable key, the key set equals English's for the same
  view, and a term a pack lacks is listed, never silently filled with English;
* values are byte-identical to the pack, RTL terms are single runs;
* nothing repo-wide is in a template, so regeneration is per pack;
* a dialect pack marks the rows it inherits from its base.
* the example program round-trips: with its pack words reversed to English it
  compiles, and none of its illustrative identifiers is a word of the pack.
* the top of the file is the reviewer's checklist (each item linked to a
  heading the file has, each term section with its row count), the tag legend
  the parser reads, and the badges, whose pack version and Python range are
  the pack's own (CORE-3137).

Expected values are derived from the YAML and the registry in this module,
independently of the generator's own loader.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import io
import json
import re
import shutil
import sqlite3
import sys
import tokenize
import unicodedata
import urllib.parse
from collections import Counter
from pathlib import Path

import pytest
import yaml

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore[import-not-found, no-redef]

from legesher_core.language_interface import create_translator_from_language_pack
from legesher_i18n.intake.review_template import parse_metadata_line
from legesher_i18n.script_policy import nfkc_delta_class
from legesher_i18n.term_definitions import (
    NEWEST_REGISTERED_VERSION,
    TERM_TYPE_YAML_SECTIONS,
    VERSION_ADDITIONS,
)

ROOT = Path(__file__).resolve().parents[2]
PACKS_DIR = ROOT / "libs" / "i18n" / "language-packs" / "python"
REGISTRY_PATH = ROOT / "libs" / "i18n" / "legesher_i18n" / "languages.json"
REGISTRY = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))["languages"]
CODES = sorted(REGISTRY)
RTL_CODES = [code for code in CODES if REGISTRY[code]["rtl"]]
VERSION_INDEX = yaml.safe_load(
    (PACKS_DIR / "version-index.yml").read_text(encoding="utf-8")
)["python_versions"]
SECTIONS = ("keywords", "builtins", "exceptions", "implicit_params")
INDEX_LISTS = {
    "keywords": "added_keywords",
    "builtins": "added_builtins",
    "exceptions": "added_exceptions",
}


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


NO_WORD = "(no word in this pack)"


def _inventory_after(release: str) -> dict[str, str]:
    """``key -> release`` for each term the term inventory registers after *release*."""
    keys: dict[str, str] = {}
    for version, by_category in VERSION_ADDITIONS.items():
        if _version_key(version) <= _version_key(release):
            continue
        for category, terms in by_category.items():
            section = TERM_TYPE_YAML_SECTIONS.get(category)
            if section in SECTIONS:
                keys.update({f"{section}.{term}": version for term in terms})
    return keys


PY_VERSIONS = sorted(VERSION_INDEX, key=_version_key)
NEWEST = PY_VERSIONS[-1]


def _generator():
    spec = importlib.util.spec_from_file_location(
        "generate_reference_docs", ROOT / "scripts" / "generate_reference_docs.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Registered before exec: the generator's dataclasses resolve their
    # string annotations through sys.modules[module.__name__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


G = _generator()


def _version_files(code: str, packs_root: Path = PACKS_DIR) -> list[Path]:
    (packs_dir,) = list((packs_root / code).glob("legesher_i18n_python_*/packs"))
    return sorted(packs_dir.glob("3.*.yml"), key=lambda p: _version_key(p.stem))


def _layers(code: str, packs_root: Path = PACKS_DIR) -> list[tuple[str, dict]]:
    """``(python version, raw YAML)`` per version file, oldest first."""
    return [
        (path.stem, yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for path in _version_files(code, packs_root)
    ]


def _merged(
    code: str, upto: str = NEWEST, packs_root: Path = PACKS_DIR
) -> dict[str, str]:
    """``section.term -> word`` as the files up to *upto* merge, later files winning."""
    words: dict[str, str] = {}
    for version, data in _layers(code, packs_root):
        if _version_key(version) > _version_key(upto):
            continue
        for section in SECTIONS:
            for term, word in (data.get(section) or {}).items():
                words[f"{section}.{term}"] = str(word)
    return words


def _newest_shown(code: str, packs_root: Path = PACKS_DIR) -> str:
    """The Python a template shows: the newest registered release, or a newer pack file."""
    newest_file = _version_files(code, packs_root)[-1].stem
    return max(NEWEST_REGISTERED_VERSION, newest_file, key=_version_key)


def _unshipped(code: str) -> dict[str, str]:
    """Rows the template lists with no word: terms of a release no English file carries yet."""
    english_newest = _version_files("en")[-1].stem
    return {
        key: release
        for key, release in _inventory_after(english_newest).items()
        if key not in _merged(code)
    }


def _pyproject(code: str, packs_root: Path = PACKS_DIR) -> dict:
    with (packs_root / code / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)["project"]


#: Cells per term row in a format 2 template: Key, English, current word,
#: Applies to, Response, Suggested, Comments.
ROW_CELLS = 7


def _rows(text: str) -> dict[str, list[str]]:
    """Key -> stripped cells of every seven-cell term row in *text*."""
    rows: dict[str, list[str]] = {}
    in_fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line.startswith("| `"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == ROW_CELLS:
            rows[cells[0].strip("`")] = cells
    return rows


@pytest.fixture(scope="module")
def english_view():
    return G.load_pack_view("en")


@pytest.fixture(scope="module")
def views(english_view):
    return {code: G.load_pack_view(code) for code in CODES}


@pytest.fixture(scope="module")
def templates(views, english_view):
    return {code: G.render_template(views[code], english_view) for code in CODES}


# --- versions -----------------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_view_takes_every_version_from_its_single_source(views, code: str) -> None:
    view = views[code]
    project = _pyproject(code)
    assert view.pack_name == project["name"]
    assert view.pack_version == project["version"]
    assert view.python == _newest_shown(code)
    assert view.python_versions == tuple(path.stem for path in _version_files(code))
    assert view.code == code
    assert view.bcp47 == REGISTRY[code]["bcp47"]


@pytest.mark.parametrize("code", CODES)
def test_hidden_line_heading_and_column_agree(templates, views, code: str) -> None:
    text = templates[code]
    view = views[code]
    meta = parse_metadata_line(text)
    assert (meta.pack, meta.pack_version, meta.python, meta.code, meta.bcp47) == (
        view.pack_name,
        view.pack_version,
        view.python,
        code,
        view.bcp47,
    )
    name, native = REGISTRY[code]["name"], REGISTRY[code]["native"]
    heading = f"# {name} ({native}) Language Pack | `{view.pack_name} v{view.pack_version}`"
    assert text.splitlines()[1] == heading
    column = f"| {name} · v{view.pack_version} · Python {view.python} |"
    assert text.count(column) == len(SECTIONS)
    # One source: the only x.y.z in the file is the pack version, written
    # `v0.0.3` wherever a person reads it; the hidden line keeps the bare value.
    assert f" pack_version={view.pack_version} " in text.splitlines()[0]
    found = re.findall(r"(?<![\w.])(v?)(\d+\.\d+\.\d+)(?![\w.])", text.split("\n", 1)[1])
    assert found and set(found) == {("v", view.pack_version)}, set(found)
    usage = text.split("## Usage", 1)[1].split("## ", 1)[0]
    assert f'"{view.python}"' in usage


@pytest.mark.parametrize("code", CODES)
def test_digest_fingerprints_this_packs_version_files(views, code: str) -> None:
    digest = hashlib.sha256()
    for path in _version_files(code):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    assert views[code].digest == digest.hexdigest()[:12]


# --- the Python axis ------------------------------------------------------------


def test_index_additions_appear_in_the_english_file_for_that_version() -> None:
    layers = dict(_layers("en"))
    for version, info in VERSION_INDEX.items():
        for section, list_name in INDEX_LISTS.items():
            for term in info.get(list_name) or []:
                assert term in (layers[version].get(section) or {}), (
                    f"version-index says {section}.{term} arrives in {version}, "
                    f"but en/{version}.yml does not set it"
                )


def _index_additions() -> list[tuple[str, str]]:
    return [
        (f"{section}.{term}", version)
        for version, info in VERSION_INDEX.items()
        for section, list_name in INDEX_LISTS.items()
        for term in info.get(list_name) or []
    ]


@pytest.mark.parametrize(("key", "version"), _index_additions())
@pytest.mark.parametrize("code", CODES)
def test_added_terms_apply_from_the_version_that_added_them(
    views, code: str, key: str, version: str
) -> None:
    row = views[code].rows_by_key[key]
    assert _version_key(row.applies_from) >= _version_key(version)
    if not row.earlier:
        assert row.applies_from == version


def _histories(
    code: str, packs_root: Path = PACKS_DIR
) -> dict[str, list[tuple[str, str]]]:
    """``key -> [(version, word), ...]`` for every distinct consecutive word along the chain."""
    histories: dict[str, list[tuple[str, str]]] = {}
    for version, data in _layers(code, packs_root):
        for section in SECTIONS:
            for term, word in (data.get(section) or {}).items():
                history = histories.setdefault(f"{section}.{term}", [])
                if not history or history[-1][1] != str(word):
                    history.append((version, str(word)))
    return histories


def _expected_earlier(
    history: list[tuple[str, str]], versions: list[str]
) -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (version, versions[versions.index(history[index + 1][0]) - 1], word)
        for index, (version, word) in enumerate(history[:-1])
    )


def _overrides() -> list[tuple[str, str, list[tuple[str, str]]]]:
    """Every (code, key, history) whose word changes along the chain."""
    return [
        (code, key, history)
        for code in CODES
        for key, history in _histories(code).items()
        if len(history) > 1
    ]


OVERRIDES = _overrides()


def test_the_shipped_overrides_are_the_ones_this_contract_is_built_on() -> None:
    # Sinhala's ZWJ rows and Japanese divmod; a new override is fine, but it
    # must be deliberate, so the set is pinned by language, not by count.
    assert {code for code, *_ in OVERRIDES} == {"si", "ja"}
    assert ("si", "keywords.True") in {(code, key) for code, key, *_ in OVERRIDES}


@pytest.mark.parametrize(("code", "key", "history"), OVERRIDES)
def test_an_overridden_word_states_every_range(
    views, templates, code, key, history
) -> None:
    row = views[code].rows_by_key[key]
    versions = list(views[code].python_versions)
    assert row.word == history[-1][1]
    assert row.applies_from == history[-1][0]
    assert row.earlier == _expected_earlier(history, versions)
    cells = _rows(templates[code])[key]
    assert cells[2] == f"`{row.word}`"
    ranges = "".join(f" ({start} to {end}: `{old}`)" for start, end, old in row.earlier)
    assert cells[3] == f"{row.applies_from}+{ranges}"


def test_sinhala_true_keeps_its_joiner_and_states_the_range(views) -> None:
    row = views["si"].rows_by_key["keywords.True"]
    assert "‍" in row.word
    assert "‍" not in row.earlier[0][2]
    assert row.earlier[0][0] == PY_VERSIONS[0]


@pytest.mark.parametrize("code", CODES)
def test_unoverridden_rows_state_a_single_open_range(
    templates, views, code: str
) -> None:
    cells = _rows(templates[code])
    for row in views[code].rows:
        if not row.earlier and row.inherited_from is None and row.word is not None:
            assert cells[row.key][3] == f"{row.applies_from}+"


def test_a_python_version_view_omits_later_terms_and_earlier_words() -> None:
    older = PY_VERSIONS[1]
    view = G.load_pack_view("si", python_version=older)
    assert view.python == older
    assert set(view.rows_by_key) == set(_merged("si", upto=older))
    assert "keywords.type" not in view.rows_by_key
    true_row = view.rows_by_key["keywords.True"]
    assert true_row.word == _merged("si", upto=older)["keywords.True"]
    assert true_row.earlier == ()
    text = G.render_template(view, G.load_pack_view("en", python_version=older))
    assert parse_metadata_line(text).python == older


# --- languages ---------------------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_key_set_equals_english_for_the_same_view(
    views, english_view, code: str
) -> None:
    keys = [row.key for row in views[code].rows]
    assert keys == [row.key for row in english_view.rows]
    assert all(key.split(".", 1)[0] in SECTIONS for key in keys)
    assert set(views[code].lacking) == set(_unshipped(code))
    assert set(keys) == set(_merged(code)) | set(_unshipped(code))


@pytest.mark.parametrize("code", CODES)
def test_values_are_byte_identical_to_the_pack(templates, code: str) -> None:
    cells = _rows(templates[code])
    expected = _merged(code)
    assert set(cells) == set(expected) | set(_unshipped(code))
    for key, word in expected.items():
        assert cells[key][2] == f"`{word}`"
        assert unicodedata.normalize("NFC", word) == word


@pytest.mark.parametrize(
    ("code", "key", "check"),
    [
        ("si", "keywords.True", lambda w: "‍" in w),
        (
            "hi",
            "keywords.class",
            lambda w: any(unicodedata.category(c) in {"Mn", "Mc"} for c in w),
        ),
        (
            "th",
            "keywords.while",
            lambda w: any(unicodedata.category(c) == "Mn" for c in w),
        ),
        ("ar", "keywords.except*", lambda w: w.endswith("*") and "؀" <= w[0] <= "ۿ"),
        (
            "he",
            "builtins.__import__",
            lambda w: w.startswith("__") and "א" <= w[2] <= "ת",
        ),
        ("zh", "keywords.class", lambda w: all("一" <= c <= "鿿" for c in w)),
    ],
)
def test_script_specific_values_survive_rendering(templates, code, key, check) -> None:
    word = _merged(code)[key]
    assert check(word), (
        f"the {code} pack no longer carries the script feature this test pins"
    )
    assert _rows(templates[code])[key][2] == f"`{word}`"


@pytest.mark.parametrize("code", RTL_CODES)
def test_rtl_term_cells_are_single_right_to_left_runs(templates, code: str) -> None:
    # A single strong-RTL run with neutrals only at the edges renders in the
    # same visual order inside a table cell as on a Python source line.
    for key, cells in _rows(templates[code]).items():
        if cells[2] == NO_WORD:
            continue
        words = [cells[2].strip("`")] + re.findall(r"`([^`]+)`", cells[3])
        for word in words:
            word = word.strip("_*")
            classes = {unicodedata.bidirectional(char) for char in word}
            assert classes <= {"R", "AL", "NSM", "ON", "BN"}, (key, word, classes)
            assert classes & {"R", "AL"}, (key, word)


def test_a_lacking_term_is_listed_not_filled_with_english(
    tmp_path: Path, english_view
) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "si", packs_root / "si")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    base = packs_root / "si" / "legesher_i18n_python_si" / "packs" / "3.10.yml"
    data = yaml.safe_load(base.read_text(encoding="utf-8"))
    del data["keywords"]["while"]
    base.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    view = G.load_pack_view("si", packs_root=packs_root)
    assert set(view.lacking) == {"keywords.while"} | set(_unshipped("si"))
    row = view.rows_by_key["keywords.while"]
    assert row.word is None
    cells = _rows(G.render_template(view, english_view))["keywords.while"]
    assert cells[2] == "(no word in this pack)"


@pytest.mark.parametrize("code", CODES)
def test_template_carries_nothing_repo_wide(templates, code: str) -> None:
    text = templates[code]
    assert not re.search(r"\b[0-9a-f]{40}\b", text)
    assert not re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    assert str(len(REGISTRY)) + " languages" not in text


def test_a_template_is_a_function_of_its_own_pack_only(
    tmp_path: Path, english_view
) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR, packs_root)
    other = packs_root / "de" / "legesher_i18n_python_de" / "packs" / "3.10.yml"
    other.write_text(
        other.read_text(encoding="utf-8").replace("wenn", "falls"), encoding="utf-8"
    )
    before = G.render_template(G.load_pack_view("si"), english_view)
    after = G.render_template(
        G.load_pack_view("si", packs_root=packs_root),
        G.load_pack_view("en", packs_root=packs_root),
    )
    assert before == after


# --- dialects --------------------------------------------------------------------


def test_a_dialect_pack_marks_the_rows_it_inherits(tmp_path: Path) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "es", packs_root / "es")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    dialect = packs_root / "es-MX" / "legesher_i18n_python_es_mx" / "packs"
    dialect.mkdir(parents=True)
    (packs_root / "es-MX" / "pyproject.toml").write_text(
        '[project]\nname = "legesher-i18n-python-es-mx"\nversion = "0.0.1"\n',
        encoding="utf-8",
    )
    (dialect / "3.10.yml").write_text(
        "language: es-MX\ntarget: python\nversion: '3.10'\nkeywords:\n  if: si_mx\n"
        "builtins:\n  print: imprimir_mx\n",
        encoding="utf-8",
    )
    registry = {
        **REGISTRY,
        "es-MX": {**REGISTRY["es"], "name": "Spanish (Mexico)", "bcp47": "es-MX"},
    }
    view = G.load_pack_view(
        "es-MX", packs_root=packs_root, registry=registry, python_version="3.10"
    )
    assert view.base == "es"
    assert view.pack_version == "0.0.1"
    assert view.python == "3.10"
    own = {row.key for row in view.rows if row.inherited_from is None}
    assert own == {"keywords.if", "builtins.print"}
    base_words = _merged("es", upto="3.10")
    for row in view.rows:
        if row.inherited_from is not None:
            assert row.inherited_from == "es"
            assert row.word == base_words[row.key]
    assert view.lacking == ()
    english = G.load_pack_view("en", packs_root=packs_root, python_version="3.10")
    text = G.render_template(view, english)
    cells = _rows(text)
    assert cells["keywords.while"][3] == "3.10+ · inherited from es"
    assert cells["keywords.if"][3] == "3.10+"
    # Rendering reads the injected registry, not the global one.
    assert f"| **ISO 639-2** | `{REGISTRY['es']['iso639_2']}` |" in text
    assert "| **BCP 47 Tag** | `es-MX` |" in text


@pytest.mark.parametrize("code", CODES)
def test_shipped_packs_inherit_nothing(views, code: str) -> None:
    assert views[code].base is None
    assert all(row.inherited_from is None for row in views[code].rows)


# --- the template as a whole -----------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_the_declarations_are_in_the_pull_request_not_the_template(
    templates, code: str
) -> None:
    """CORE-3167: the statements, relationship and credit are in the pull request block."""
    text = templates[code]
    block = pull_request_block()
    for statement in REQUIRED.values():
        assert statement not in text and f"- [ ] {statement}" in block
    for gone in ("Credit me as", "(keep one)", "GitHub username:", "## About you"):
        assert gone not in text, gone
    assert "research" not in text.casefold()
    assert "- [x]" not in text
    assert "Do not put an email address in this file. It is public." in " ".join(
        text.split()
    )


@pytest.mark.parametrize("code", CODES)
def test_sections_are_the_same_in_every_language(templates, code: str) -> None:
    headings = [line for line in templates[code].splitlines() if line.startswith("## ")]
    assert headings == [
        "## Language Details",
        "## Keywords",
        "## Built-in Functions",
        "## Exceptions",
        "## Reserved Words",
        "## Example Code",
        "## Usage",
        "## Notes for Future Updates",
    ]


def _review_file(text: str, code: str) -> str:
    """The format 2 review path, spelled out: ``reviews/<tag>/<tag>-v<pin>-<user>.md``."""
    bcp47 = REGISTRY[code]["bcp47"]
    version = parse_metadata_line(text).pack_version
    return f"`reviews/{bcp47}/{bcp47}-v{version}-<username>.md`"


#: The four steps every reviewer text uses (CORE-3167), as the template's to-do
#: list words them; step 1 carries the file name, step 2 one box per section.
STEPS = (
    "Copy your language's template and save it under the name ",
    "Answer every row.",
    "Open a pull request for that one language, with each commit signed off "
    "(`git commit -s`; on github.com, the in-your-language repository adds the "
    "sign-off for you).",
    "In the pull request description, keep the text and tick the declarations. It "
    "opens already filled in from the pull request template. If the description "
    "opens empty, the review check prints the text to paste.",
)


@pytest.mark.parametrize("code", CODES)
def test_the_template_has_one_step_list_and_no_footer(templates, code: str) -> None:
    text = templates[code]
    assert "Edit `legesher_i18n_python_" not in text
    assert "## How to submit this review" not in text
    steps = [line[len("- [ ] ") :] for line in _header(text) if line.startswith("- [ ] ")]
    assert len(steps) == len(STEPS)
    assert steps[0].startswith(STEPS[0] + _review_file(text, code)), steps[0]
    assert "where `<username>` is the account that opens the pull request" in steps[0]
    assert steps[1:] == list(STEPS[1:])
    flat = " ".join(text.split())
    # A second review of the same version edits the file; a bump starts a new
    # one, whose name carries the new version (no format 1 bump name).
    assert (
        "A second review of the same pack version updates your existing file. After a "
        "pack version bump, start a new file from the regenerated template, whose name "
        "carries the new version." in flat
    )
    assert "-<pack-version>.md" not in text and "<your-github-username>" not in text
    assert (
        "The [reviewing guide](https://github.com/legesher/in-your-language/blob/main/"
        "REVIEWING.md) has the full rules" in flat
    )
    assert "adds an option and never replaces the current one" in flat
    assert "proposes a replacement" not in flat
    assert "Required boxes" not in flat and "About you" not in flat
    assert "—" not in text


@pytest.mark.parametrize("code", CODES)
def test_the_email_warning_sits_at_the_top(templates, code: str) -> None:
    """D4: the file is public, said once, at the top of the file."""
    header = " ".join(" ".join(_header(templates[code])).split())
    warning = (
        "Do not put an email address in this file. It is public. To reach us privately, "
        "write to <contribute@legesher.com>."
    )
    assert header.count(warning) == 1
    assert " ".join(templates[code].split()).count(warning) == 1
    assert header.index(warning) < header.index("To answer a row")


@pytest.mark.parametrize("code", CODES)
def test_the_template_says_emoji_not_sign(templates, code: str) -> None:
    """The reviewer types an emoji. The legend's last row keeps its words."""
    legend_row = f"| {UNANSWERED} | not answered |"
    lines = [line for line in templates[code].splitlines() if not line.startswith(legend_row)]
    sign = re.compile(r"\bsigns?\b(?!-off)")
    assert not sign.search("\n".join(lines)), [line for line in lines if sign.search(line)]


@pytest.mark.parametrize("code", CODES)
def test_the_notes_section_says_its_notes_are_not_published(templates, code: str) -> None:
    flat = " ".join(templates[code].split())
    assert (
        "They stay with your review and are not published in the language corpus." in flat
    )


def test_generator_writes_exactly_the_registry(tmp_path: Path) -> None:
    out = tmp_path / "out"
    G.main(["--out", str(out)])
    written = {path.parent.name for path in out.glob("*/REFERENCE.md")}
    assert written == set(REGISTRY)
    assert {path.name for path in out.iterdir()} == set(REGISTRY) | {
        Path(DECLARATIONS_FILE).name
    }
    assert (out / Path(DECLARATIONS_FILE).name).read_text(
        encoding="utf-8"
    ) == pull_request_block()


def test_generator_can_write_one_language(tmp_path: Path) -> None:
    out = tmp_path / "out"
    G.main(["--out", str(out), "--languages", "si,ja"])
    assert {path.parent.name for path in out.glob("*/REFERENCE.md")} == {"si", "ja"}


def test_a_word_overridden_twice_states_two_ranges(tmp_path: Path) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "si", packs_root / "si")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    middle = packs_root / "si" / "legesher_i18n_python_si" / "packs" / "3.11.yml"
    data = yaml.safe_load(middle.read_text(encoding="utf-8"))
    data.setdefault("keywords", {})["True"] = "සත්යය"
    middle.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    view = G.load_pack_view("si", packs_root=packs_root)
    history = _histories("si", packs_root)["keywords.True"]
    assert len(history) == 3
    row = view.rows_by_key["keywords.True"]
    assert row.earlier == _expected_earlier(history, list(view.python_versions))
    assert [end for _, end, _ in row.earlier] == ["3.10", "3.12"]


def test_a_word_set_before_its_term_arrives_is_refused(tmp_path: Path) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "si", packs_root / "si")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    base = packs_root / "si" / "legesher_i18n_python_si" / "packs" / "3.10.yml"
    data = yaml.safe_load(base.read_text(encoding="utf-8"))
    data["keywords"]["type"] = (
        "වර්ගය"  # the keyword arrives in 3.12 per version-index.yml
    )
    base.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"keywords\.type"):
        G.load_pack_view("si", packs_root=packs_root)


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("es-MX", "es"),  # a region variant inherits from its base language
        (
            "pa-Arab",
            None,
        ),  # a script variant does not: the base is written in another script
        ("zh-Hans", None),  # no registry language has the bare tag
        ("fil", None),
    ],
)
def test_only_region_dialects_acquire_a_base(tag: str, expected: str | None) -> None:
    registry = {**REGISTRY, "pa": {**REGISTRY["hi"], "name": "Punjabi", "bcp47": "pa"}}
    assert G._base_code(tag, registry) == expected


# --- the example program -------------------------------------------------------------

#: True where ``tokenize`` spells NAME as ``\w+`` (CPython < 3.12), which
#: excludes marks and format characters (libs/core/tests/interpreter_gaps.py,
#: gap 1). The engine's return hop cannot match a pack word that fragments.
PURE_PYTHON_TOKENIZER = sys.version_info < (3, 12)


def _example_source(text: str) -> str:
    """The Python program inside the first ```python fence of *text*.

    *text* is a rendered template (the fence under its Example Code heading is
    taken) or the fenced block ``generate_example_code`` returns.
    """
    if "\n## Example Code\n" in text:
        text = text.split("\n## Example Code\n", 1)[1].split("\n## ", 1)[0]
    match = re.search(r"```python\n(.*?)\n```", text, re.DOTALL)
    assert match is not None, "no ```python fence in the example"
    return match.group(1)


def _example_identifier_keys() -> list[str]:
    """The EXAMPLE_TEXT keys whose values the example program uses as names.

    Read off the English program: every name it binds or reads that is an
    English EXAMPLE_TEXT value is an identifier key. The other keys are the
    docstring, the comments and the message strings, which no pack word can
    break.
    """
    english = G.load_pack_view("en")
    tree = ast.parse(_example_source(G.render_template(english, english)))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
    keys = [key for key, value in G.EXAMPLE_TEXT["en"].items() if value in names]
    assert keys, "the English example binds none of its EXAMPLE_TEXT values"
    return keys


EXAMPLE_IDENTIFIER_KEYS = _example_identifier_keys()


def _reverse_translate(source: str, code: str, python: str) -> str:
    """*source*, written in *code*'s words, back in canonical English.

    The same construction ``libs/i18n/scripts/validate_showcase_examples.py``
    uses for the preview showcase: the pack's English-to-local translator,
    reversed. The view's Python version is passed so the words reversed are
    the ones the template shows, not the running interpreter's.
    """
    en_to_local = create_translator_from_language_pack(
        "python", code, programming_language_version=python
    )
    return en_to_local.reverse().translate_code(source, code, "en")


#: True where ZWNJ, ZWJ and U+30FB are identifier characters (Unicode 15.1,
#: CPython 3.13+); libs/core/tests/interpreter_gaps.py, gap 2.
IDENTIFIER_RULES_ARE_UNICODE_15_1 = tuple(
    int(part) for part in unicodedata.unidata_version.split(".")
) >= (15, 1)

#: The characters Unicode 15.1 added to XID_Continue that the packs use.
UNICODE_15_1_CONTINUE_ADDITIONS = "\u200c\u200d\u30fb"


def _identifier_under_unicode_15_1(word: str) -> bool:
    """Whether *word* is an identifier once ZWNJ, ZWJ and U+30FB may continue one."""
    if not word or word[0] in UNICODE_15_1_CONTINUE_ADDITIONS:
        return False
    stand_in = {ord(ch): "_" for ch in UNICODE_15_1_CONTINUE_ADDITIONS}
    return word.translate(stand_in).isidentifier()


def _not_identifiers_here(code: str) -> list[str]:
    """Gap-2 words of *code*'s newest view and example identifiers, on this interpreter.

    Empty when this interpreter's Unicode tables are 15.1 or later (CPython
    3.13+). Before 15.1 it mirrors the strict ledger in
    libs/core/tests/interpreter_gaps.py (gap 2): it lists the words and example
    identifiers that ``str.isidentifier()`` refuses here but that become
    identifiers once ZWNJ, ZWJ and U+30FB are identifier characters (the
    Sinhala conjuncts spelled with ZWJ, the Japanese ``divmod`` with the
    katakana middle dot). If anything else is not an identifier, it returns
    an empty list, so the test fails instead of expecting a failure. English
    terms that are not identifiers themselves (``except*``) are left out.
    """
    if IDENTIFIER_RULES_ARE_UNICODE_15_1:
        return []
    english = _merged("en")
    words = [word for key, word in _merged(code).items() if english[key].isidentifier()]
    names = [G.EXAMPLE_TEXT[code][key] for key in EXAMPLE_IDENTIFIER_KEYS]
    refused = [word for word in words + names if not word.isidentifier()]
    if not all(_identifier_under_unicode_15_1(word) for word in refused):
        return []
    return refused


def _error_tokens(source: str) -> Counter[str]:
    """Multiset of ERRORTOKEN strings the running ``tokenize`` emits."""
    try:
        return Counter(
            token.string
            for token in tokenize.generate_tokens(io.StringIO(source).readline)
            if token.type == tokenize.ERRORTOKEN
        )
    except tokenize.TokenError:
        return Counter()


def _fragmenting_pack_words(code: str, native: str) -> list[str]:
    """Fragments of the pack words in *native* the running tokenizer cannot read whole.

    The same program rendered with English keywords, builtins and exceptions
    but the same identifiers is the baseline, so an identifier that fragments
    appears in both renderings and cancels out; what remains came from a pack
    word. Empty with the C tokenizer (CPython 3.12+).
    """
    if not PURE_PYTHON_TOKENIZER:
        return []
    english_words = _example_source(G.generate_example_code(code, {}, {}, {}))
    return sorted((_error_tokens(native) - _error_tokens(english_words)).elements())


@pytest.mark.parametrize("code", CODES)
def test_example_code_round_trips_and_compiles(
    request: pytest.FixtureRequest, templates, views, code: str
) -> None:
    source = _example_source(templates[code])
    unspellable = _not_identifiers_here(code)
    if unspellable:
        request.applymarker(
            pytest.mark.xfail(
                strict=True,
                reason=(
                    f"{code}: {unspellable} are identifiers only from Unicode 15.1 "
                    f"(CPython 3.13) and this interpreter's tables "
                    f"({unicodedata.unidata_version}) reject them, so the view "
                    "neither loads nor compiles here "
                    "(libs/core/tests/interpreter_gaps.py, gap 2)"
                ),
            )
        )
    else:
        fragments = _fragmenting_pack_words(code, source)
        if fragments:
            shown = ", ".join(f"U+{ord(ch):04X}" for ch in dict.fromkeys(fragments))
            pytest.skip(
                f"pure-Python tokenize (CPython {sys.version_info.major}."
                f"{sys.version_info.minor}) spells NAME as \\w+ and reads {shown} as "
                "ERRORTOKEN fragments, so the return hop never matches the pack "
                "words they belong to and whether the example compiles is not "
                "predicted; pinned strictly by libs/core/tests "
                "(interpreter_gaps.py, gap 1; CORE-2192)"
            )
    canonical = _reverse_translate(source, code, views[code].python)
    try:
        compile(canonical, f"<{code} REFERENCE.md example>", "exec")
    except SyntaxError as exc:
        line = canonical.splitlines()[exc.lineno - 1] if exc.lineno else ""
        pytest.fail(
            f"{code}: the example does not compile once its pack words are "
            f"English again: line {exc.lineno}: {exc.msg}\n    {line.strip()}"
        )


@pytest.mark.parametrize("code", CODES)
def test_example_identifiers_never_collide_with_pack_words(code: str) -> None:
    # Python compares names after NFKC (PEP 3131), so a spelling that is
    # NFKC-equal to a pack word shadows it as surely as the same bytes do.
    owners: dict[str, list[str]] = {}
    for key, history in _histories(code).items():
        for _version, word in history:
            owners.setdefault(unicodedata.normalize("NFKC", word), []).append(key)
    text = G.EXAMPLE_TEXT[code]
    problems = [
        f"EXAMPLE_TEXT[{code!r}][{key!r}] = {text[key]!r} is this pack's word for "
        + ", ".join(owners[unicodedata.normalize("NFKC", text[key])])
        for key in EXAMPLE_IDENTIFIER_KEYS
        if unicodedata.normalize("NFKC", text[key]) in owners
    ]
    assert not problems, "\n".join(problems)


def test_example_identifiers_are_nfkc_fixed_points() -> None:
    # The hi and bn style guides (and python.yml) require identifiers to be
    # NFKC fixed points, so the name in the template is the name Python binds.
    # The one allowance is the pack gate's own: Thai SARA AM (U+0E33), whose
    # decomposition CPython folds to the same identifier ("sara-am-only" in
    # legesher_i18n.script_policy). Any other instability is a failure.
    unstable = []
    for code in CODES:
        for key in EXAMPLE_IDENTIFIER_KEYS:
            word = G.EXAMPLE_TEXT[code][key]
            delta = nfkc_delta_class(word)
            if delta is not None and delta != "sara-am-only":
                unstable.append(
                    f"EXAMPLE_TEXT[{code!r}][{key!r}] = {word!r} is NFKC-unstable "
                    f"({delta})"
                )
    assert not unstable, "\n".join(unstable)


HOOK_PATHS = [
    "libs/i18n/language-packs/python/si/legesher_i18n_python_si/packs/3.13.yml",
    "libs/i18n/language-packs/python/si/pyproject.toml",
    "libs/i18n/language-packs/python/version-index.yml",
    "libs/i18n/legesher_i18n/languages.json",
    "libs/i18n/legesher_i18n/intake/review_template.py",
    "libs/i18n/legesher_i18n/intake/review_parser.py",
    "libs/i18n/legesher_i18n/intake/review_declarations.py",
    "libs/i18n/legesher_i18n/term_definitions.py",
    "scripts/generate_reference_docs.py",
]


@pytest.mark.parametrize("path", HOOK_PATHS)
def test_regenerate_hook_fires_on_every_template_input(path: str) -> None:
    config = yaml.safe_load(
        (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    )
    hooks = [
        hook
        for repo in config["repos"]
        for hook in repo["hooks"]
        if hook.get("id") == "regenerate-reference-docs"
    ]
    assert len(hooks) == 1
    assert re.search(hooks[0]["files"], path), (
        f"{path} does not trigger the regenerate hook"
    )


from legesher_i18n.db.schema_v2 import apply_schema_v2  # noqa: E402
from legesher_i18n.intake.review_declarations import (  # noqa: E402
    REQUIRED,
    TEMPLATE_FILE as DECLARATIONS_FILE,
    pull_request_block,
)
from legesher_i18n.intake.review_parser import (  # noqa: E402
    DESCRIPTOR_MEANINGS,
    FLAG_HASHTAG_MEANINGS,
    DESCRIPTORS,
    RESPONSES,
    UNANSWERED,
    PullRequest,
    ReviewFileRefused,
    parse_review_file,
    read_review_file,
)


# --- the top of the template: badges, checklist, tag legend (CORE-3137) --------------

_BADGE_RE = re.compile(
    r"^!\[(?P<alt>[^\]]*)\]\((?P<url>https://img\.shields\.io/badge/[^)\s]+)\)$"
)


def _shield(url: str) -> tuple[str, str]:
    """``(label, message)`` of a static shields.io badge, decoded without the generator.

    shields.io splits the path on single ``-``, reads ``--`` as a dash, ``_``
    as a space and ``__`` as an underscore.
    """
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    assert path.startswith("/badge/"), url
    parts = path[len("/badge/") :].replace("--", "\0").split("-")
    assert len(parts) == 3, url
    label, message = (
        part.replace("\0", "-").replace("__", "\1").replace("_", " ").replace("\1", "_")
        for part in parts[:2]
    )
    return label, message


def _header(text: str) -> list[str]:
    """The lines between the title and the first section heading."""
    lines = text.splitlines()
    end = next(index for index, line in enumerate(lines) if line.startswith("## "))
    return lines[2:end]


def _badges(text: str) -> list[tuple[str, str, str]]:
    found = [_BADGE_RE.match(line) for line in _header(text)]
    return [(m["alt"], *_shield(m["url"])) for m in found if m is not None]


def _python_range(code: str, packs_root: Path = PACKS_DIR) -> str:
    """The pack's oldest version file to the Python the template shows, hyphenated."""
    first = _version_files(code, packs_root)[0].stem
    last = _newest_shown(code, packs_root)
    return first if first == last else f"{first}-{last}"


@pytest.mark.parametrize("code", CODES)
def test_badges_carry_the_pack_its_python_range_script_and_status(
    templates, code: str
) -> None:
    project = _pyproject(code)
    python = _python_range(code)
    status = REGISTRY[code].get("status", "experimental").capitalize()
    version = f"v{project['version']}"
    assert _badges(templates[code]) == [
        (f"{project['name']} {version}", project["name"], version),
        (f"Python {python}", "Python", python),
        (f"Script: {G.LANGUAGE_SCRIPTS[code]}", "Script", G.LANGUAGE_SCRIPTS[code]),
        (f"Status: {status}", "Status", status),
    ]
    # The newest registered release ends the range even with no file for it.
    assert python.endswith(f"-{NEWEST_REGISTERED_VERSION}") or _version_key(
        _version_files(code)[-1].stem
    ) > _version_key(NEWEST_REGISTERED_VERSION)


def test_the_python_badge_follows_a_new_version_file(
    tmp_path: Path, english_view
) -> None:
    """A pack that gains a version file past the inventory shows it with no generator change.

    The newest file is copied under the minor after both the pack's newest
    file and the newest registered release, so nothing names a release by
    hand: the range must end wherever the files end.
    """
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "ml", packs_root / "ml")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    newest = _version_files("ml", packs_root)[-1]
    major, minor = _newest_shown("ml", packs_root).split(".")
    following = f"{major}.{int(minor) + 1}"
    (newest.parent / f"{following}.yml").write_text(
        f"language: ml\ntarget: python\nversion: '{following}'\nextends: {newest.name}\n",
        encoding="utf-8",
    )
    view = G.load_pack_view("ml", packs_root=packs_root)
    text = G.render_template(view, english_view)
    first = _version_files("ml", packs_root)[0].stem
    assert (f"Python {first}-{following}", "Python", f"{first}-{following}") in (
        _badges(text)
    )


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("legesher-i18n-python-es-mx", "legesher--i18n--python--es--mx"),
        ("snake_case word", "snake__case_word"),
        ("Japanese (Kanji, Hiragana)", "Japanese_%28Kanji%2C_Hiragana%29"),
        ("3.10-3.15", "3.10--3.15"),
    ],
)
def test_badge_text_is_escaped_the_way_shields_reads_it(text: str, label: str) -> None:
    assert G.shield_part(text) == label
    url = f"https://img.shields.io/badge/{G.shield_part(text)}-1.0-blue"
    assert _shield(url) == (text, "1.0")


def _anchor(title: str) -> str:
    """GitHub's heading fragment: lower case, punctuation dropped, spaces to dashes."""
    return re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")


@pytest.mark.parametrize("code", CODES)
def test_the_checklist_opens_the_file_and_links_every_step(
    templates, code: str
) -> None:
    text = templates[code]
    header = _header(text)
    boxes = [line for line in header if line.lstrip().startswith("- [ ] ")]
    # The first thing after the title and badges is one lead-in paragraph,
    # then the list itself.
    prose = [line for line in header if line and not _BADGE_RE.match(line)]
    lead = prose[: prose.index(boxes[0])]
    name, project = REGISTRY[code]["name"], _pyproject(code)
    assert " ".join(lead) == (
        f"Write Python code in {name}. This file lists the {name} words Legesher "
        "understands for Python's programming language (keywords, built-in "
        "functions, exceptions and reserved words). To review the terminology "
        f"shipped in the latest release `{project['name']} v{project['version']}`, "
        "please continue."
    )
    assert header.index(lead[-1]) + 2 == header.index(boxes[0])
    anchors = {
        _anchor(line[3:]) for line in text.splitlines() if line.startswith("## ")
    }
    for box in boxes:
        for fragment in re.findall(r"\]\(#([^)]+)\)", box):
            assert fragment in anchors, (box, fragment)
    assert f"save it under the name {_review_file(text, code)} in the" in boxes[0]
    for box in boxes:
        assert "#about-you" not in box and "#before-you-submit" not in box, box
        assert "Credit me as" not in box and "Required boxes" not in box, box
    assert "git commit -s" in boxes[-2] and "pull request" in boxes[-2]
    assert "keep the text and tick the declarations" in boxes[-1]


@pytest.mark.parametrize("code", CODES)
def test_the_checklist_counts_the_rows_of_every_term_section(
    templates, code: str
) -> None:
    text = templates[code]
    header = _header(text)
    step = header.index("- [ ] Answer every row.")
    boxes = [line for line in header[step + 1 :] if line.startswith("  - [ ] [")]
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    tables = {
        part.split("\n", 1)[0]: len(_rows(part)) for part in sections if _rows(part)
    }
    assert len(tables) == len(SECTIONS)
    assert [
        (match["title"], int(match["count"]))
        for box in boxes
        if (match := re.search(r"\[(?P<title>[^\]]+)\]\(#[^)]+\) \((?P<count>\d+) rows\)", box))
    ] == list(tables.items())


@pytest.mark.parametrize("code", CODES)
def test_every_row_ships_unanswered_and_the_legend_lists_the_parsers_tags(
    templates, code: str
) -> None:
    text = templates[code]
    assert parse_metadata_line(text).format == 2
    rows = _rows(text)
    assert rows and {cells[4] for cells in rows.values()} == {UNANSWERED}
    assert {(cells[5], cells[6]) for cells in rows.values()} == {("", "")}
    for line in text.splitlines():
        if line.startswith("| Key |"):
            assert line.endswith("| Applies to | Response | Suggested | Comments |")
    header = _header(text)
    start = header.index("| Tag | Name | It means | Also fill in |")
    end = next(i for i in range(start, len(header)) if not header[i].startswith("| "))
    legend = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in header[start:end]
    ]
    assert legend[0] == ["Tag", "Name", "It means", "Also fill in"]
    assert [(row[0], row[1]) for row in legend[2:]] == [
        (sign, tag) for tag, sign in RESPONSES.items()
    ] + [(UNANSWERED, "not answered")]
    intro = " ".join(" ".join(_header(text)).split())
    assert "Type the emoji only. Every row needs one." in intro
    assert "word alone" not in intro and "sign alone" not in intro
    # The legend's last column is enforced, and the check says so.
    assert (
        f"The review check fails while any row still shows {UNANSWERED}, and while a row "
        "lacks what its tag's `Also fill in` column asks for." in intro
    )
    # A flag with no reason hashtag (CORE-3137) is a wrong meaning.
    assert (
        f"A {RESPONSES['flag']} row with none of these is recorded as a wrong meaning."
        in intro
    )
    assert "Describe a word with hashtags in `Comments`:" in intro
    assert (
        "A hashtag describes the word in `Suggested` when the row has one, and otherwise "
        "the word already in the pack." in intro
    )
    assert (
        f"On a {RESPONSES['flag']} row, hashtags always describe the word already in the "
        "pack, even when `Suggested` has a word." in intro
    )
    assert "#register" not in text
    assert (
        "Comments and suggestions are welcome on every row, whatever the tag. They help "
        "us bring each term into the language pack." in intro
    )
    # The pack's column is named as its header shows it (CORE-3137 review: F9).
    (header,) = {line for line in text.splitlines() if line.startswith("| Key |")}
    column = header.strip("|").split("|")[2].strip()
    assert column.startswith(REGISTRY[code]["name"] + " · v")
    assert (
        f"Leave the first line of this file and the `Key`, `English`, `{column}` and "
        "`Applies to` columns as they are: the review check reads them. They show which "
        "version of the language pack you are comparing against." in intro
    )
    # The rule sits beside the legend, above the guidance.
    assert intro.index("Leave the first line of this file") < intro.index(
        "`Suggested` is open on every row"
    )
    assert "adds an option and never replaces the current one" in intro
    assert "shortest word" in intro and "`elif`" in intro
    assert "—" not in text and not re.search(r"\b\d+ days?\b", text)


@pytest.mark.parametrize("code", CODES)
def test_the_hashtag_table_lists_every_descriptor_with_its_meaning(
    templates, code: str
) -> None:
    lines = templates[code].splitlines()
    start = lines.index("| Hashtag | What it says about the word |")
    assert lines[start + 1] == "| --- | --- |"
    # The descriptors, then the hashtags that only give a flag its reason (#harmful).
    meanings = {**DESCRIPTOR_MEANINGS, **FLAG_HASHTAG_MEANINGS}
    rows = lines[start + 2 : start + 2 + len(meanings)]
    assert rows == [f"| `#{name}` | {meaning} |" for name, meaning in meanings.items()]
    assert rows[-1].startswith("| `#harmful` |")
    assert not lines[start + 2 + len(meanings)].startswith("| ")
    flat = " ".join(templates[code].split())
    assert (
        "They also give the flag its reason: `#formal` or `#informal` for the wrong "
        "register, `#transliteration` for a transliteration, `#harmful` for a harmful "
        "word." in flat
    )


# --- the template read back by the review parser (CORE-2508, CORE-3137) ----------------
#
# The parser keys on what the generator writes: the hidden line, the six boxes
# under "Before you submit", the seven columns and the row keys. These tests
# render templates the shipped packs cannot produce today (a dialect, a lacking
# term) and read them back, so the parser's decisions on those rows are pinned to
# the generator's real output. Format 1 rows are pinned in libs/i18n/tests.

SECTION_CATEGORY = {
    "keywords": "keyword",
    "builtins": "builtin_func",
    "exceptions": "exception",
    "implicit_params": "implicit_param",
}


def _tag(name: str) -> str:
    """A Response answer as a reviewer types it: the sign alone."""
    return RESPONSES[name]


def _filled(
    template: str, rows: dict[str, tuple[str, str, str]], user: str = "reviewer"
) -> str:
    """Tick every box, name *user*, answer *rows* (key -> Response, Suggested, Comments).

    Every other row is endorsed; a row with no word is answered unsure.
    """
    text = template.replace("`<your-github-username>`", f"`{user}`", 1).replace(
        "- [ ]", "- [x]"
    )
    tail = f"| {UNANSWERED} | | |"
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if not line.startswith("| `") or not line.endswith(tail):
            continue
        key = line.split("`", 2)[1]
        if key in rows:
            cells = rows[key]
        elif "| (no word in this pack) |" in line:
            cells = (_tag("unsure"), "", "no word yet")
        else:
            cells = (_tag("endorse"), "", "")
        lines[index] = f"{line[: -len(tail)]}| {' | '.join(cells)} |"
    return "\n".join(lines)


def _concept_db(tmp_path: Path, tag: str, template: str) -> sqlite3.Connection:
    """Python, the locale *tag*, and one concept per template row (``section-term``)."""
    conn = sqlite3.connect(tmp_path / "contract.db")
    apply_schema_v2(conn)
    conn.execute(
        "INSERT INTO programming_languages(code, name, status) VALUES ('python', 'Python', 'shipping')"
    )
    language, _, region = tag.partition("-")
    conn.execute(
        "INSERT INTO locales(tag, language_subtag, region_subtag, name, native_name,"
        " direction, in_registry) VALUES (?, ?, ?, ?, ?, 'ltr', 1)",
        (tag, language, region or None, tag, tag),
    )
    named: set[str] = set()
    for key in _rows(template):
        section, term = key.split(".", 1)
        cursor = conn.execute(
            "INSERT INTO concepts(slug, definition_en, category) VALUES (?, ?, ?)",
            (f"{section}-{term}".lower(), term, SECTION_CATEGORY[section]),
        )
        conn.execute(
            "INSERT INTO terms(concept_id, programming_language, name, category,"
            " export_role) VALUES (?, 'python', ?, ?, ?)",
            (
                cursor.lastrowid,
                term,
                SECTION_CATEGORY[section],
                "secondary" if term in named else "primary",
            ),
        )
        named.add(term)
    return conn


def _dialect_template(tmp_path: Path) -> str:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "es", packs_root / "es")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    dialect = packs_root / "es-MX" / "legesher_i18n_python_es_mx" / "packs"
    dialect.mkdir(parents=True)
    (packs_root / "es-MX" / "pyproject.toml").write_text(
        '[project]\nname = "legesher-i18n-python-es-mx"\nversion = "0.0.1"\n', encoding="utf-8"
    )
    (dialect / "3.10.yml").write_text(
        "language: es-MX\ntarget: python\nversion: '3.10'\nkeywords:\n  if: si_mx\n",
        encoding="utf-8",
    )
    registry = {**REGISTRY, "es-MX": {**REGISTRY["es"], "name": "Spanish (Mexico)", "bcp47": "es-MX"}}
    view = G.load_pack_view(
        "es-MX", packs_root=packs_root, registry=registry, python_version="3.10"
    )
    english = G.load_pack_view("en", packs_root=packs_root, python_version="3.10")
    return G.render_template(view, english)


def _described() -> str:
    """A pull request description: the generated block, every Required box ticked."""
    text = pull_request_block()
    for statement in REQUIRED.values():
        text = text.replace(f"- [ ] {statement}", f"- [x] {statement}", 1)
    return text.replace("- [ ] native speaker", "- [x] native speaker", 1).replace(
        "- [ ] anonymous", "- [x] anonymous", 1
    )


def _dialect_bundle(tmp_path: Path, template: str, text: str):
    conn = _concept_db(tmp_path, "es-MX", template)
    return parse_review_file(
        text,
        template_text=template,
        path=f"reviews/es-MX/es-MX-v{parse_metadata_line(template).pack_version}-reviewer.md",
        pull_request=PullRequest(
            "https://github.com/legesher/in-your-language/pull/9",
            9,
            "reviewer",
            description=_described(),
            description_editor="reviewer",
        ),
        conn=conn,
    )


def test_a_verdict_on_an_inherited_dialect_row_is_evidence_for_the_dialect(
    tmp_path: Path,
) -> None:
    template = _dialect_template(tmp_path)
    base_word = _merged("es", upto="3.10")["keywords.while"]
    text = _filled(
        template,
        {
            "keywords.while": (_tag("endorse"), "", ""),
            "keywords.for": (_tag("prefer another"), "`pa_cada`", "regional"),
        },
    )
    review = read_review_file(text, template)
    inherited = {row.key: row.inherited_from for row in review.answered}
    assert (inherited["keywords.while"], inherited["keywords.for"]) == ("es", "es")
    assert inherited["keywords.if"] is None
    assert any(
        "`keywords.while` is inherited from es" in note and "es-MX" in note
        for note in review.notes
    )

    parsed = _dialect_bundle(tmp_path, template, text)
    assert parsed.bundle["locale"] == "es-MX"
    surfaces = {
        r["concept"]: [e["surface_form"] for e in r["endorsements"]]
        for r in parsed.bundle["responses"]
    }
    assert surfaces["keywords-while"] == [base_word]
    assert surfaces["keywords-for"] == ["pa_cada"]


def test_a_flag_on_an_inherited_row_the_dialect_has_not_met_is_commentary(
    tmp_path: Path,
) -> None:
    """The base word is no option for the dialect yet, and a flag never mints one."""
    template = _dialect_template(tmp_path)
    text = _filled(template, {"keywords.while": (_tag("flag"), "", "reads as a threat in MX")})
    parsed = _dialect_bundle(tmp_path, template, text)
    (response,) = [r for r in parsed.bundle["responses"] if r["concept"] == "keywords-while"]
    assert response["flags"] == [] and response["endorsements"] == []
    assert response["commentary"] == [
        {"topic": "general", "body": "flag: reads as a threat in MX"}
    ]
    assert any("`keywords.while`: flagged" in note for note in parsed.notes)


def _lacking_template(tmp_path: Path, english_view) -> str:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "si", packs_root / "si")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    base = packs_root / "si" / "legesher_i18n_python_si" / "packs" / "3.10.yml"
    data = yaml.safe_load(base.read_text(encoding="utf-8"))
    del data["keywords"]["while"]
    base.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return G.render_template(G.load_pack_view("si", packs_root=packs_root), english_view)


def test_the_lacking_note_says_how_to_answer_a_row_with_no_word(
    tmp_path: Path, english_view
) -> None:
    template = _lacking_template(tmp_path, english_view)
    note = " ".join(
        template.split("Terms this pack has no word", 1)[1].split("\n\n", 1)[0].split()
    )
    assert "`keywords.while`" in note
    assert f"{RESPONSES['prefer another']} (prefer another)" in note
    assert f"{RESPONSES['unsure']} (unsure)" in note


# --- the newest registered release (CORE-3137) ----------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_terms_of_a_release_no_file_carries_are_rows_with_no_word(
    templates, views, code: str
) -> None:
    unshipped = _unshipped(code)
    cells = _rows(templates[code])
    for key, release in unshipped.items():
        assert cells[key][2] == NO_WORD, key
        assert cells[key][3] == f"{release}+", key
        assert cells[key][1] == f"`{key.split('.', 1)[1]}`", key
    newest_file = _version_files(code)[-1].stem
    paragraph = " ".join(templates[code].split("The words shown are", 1)[1].split("\n\n")[0].split())
    if views[code].python != newest_file:
        assert unshipped, "a view past the pack's files must list the terms it adds"
        assert (
            f"what Python {views[code].python} reads from this pack: the words of its "
            f"newest version file, Python {newest_file}. The pack has no file for "
            f"Python {views[code].python} yet." in paragraph
        )
    else:
        assert f"from its {newest_file} version file" in paragraph


def _newest_keys() -> dict[str, str]:
    """``key -> release`` for the terms the newest registered release added."""
    before = max(
        (v for v in VERSION_ADDITIONS if _version_key(v) < _version_key(NEWEST_REGISTERED_VERSION)),
        key=_version_key,
    )
    return _inventory_after(before)


def _without_newest_release(tmp_path: Path, codes: list[str]) -> Path:
    """A pack tree as it stands before the newest registered release ships its files.

    The packs are copied without their file for that release, and the copied
    version index without its entry, so the generator has only the term
    inventory to learn the release from.
    """
    release = NEWEST_REGISTERED_VERSION
    packs_root = tmp_path / "packs"
    for code in codes:
        shutil.copytree(PACKS_DIR / code, packs_root / code)
        for path in (packs_root / code).glob(f"legesher_i18n_python_*/packs/{release}.yml"):
            path.unlink()
    index = yaml.safe_load((PACKS_DIR / "version-index.yml").read_text(encoding="utf-8"))
    index["python_versions"].pop(release, None)
    (packs_root / "version-index.yml").write_text(
        yaml.safe_dump(index, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return packs_root


def test_a_release_no_pack_ships_yet_is_rows_with_no_word(tmp_path: Path) -> None:
    """The path a future Python release takes before its pack files exist.

    Devanagari, so the words around the empty rows carry combining marks.
    """
    release = NEWEST_REGISTERED_VERSION
    packs_root = _without_newest_release(tmp_path, ["hi", "en"])
    view = G.load_pack_view("hi", packs_root=packs_root)
    english = G.load_pack_view("en", packs_root=packs_root)
    assert view.python == release
    assert set(view.lacking) == set(_newest_keys())
    text = G.render_template(view, english)
    cells = _rows(text)
    for key, added in _newest_keys().items():
        assert cells[key][1] == f"`{key.split('.', 1)[1]}`"
        assert cells[key][2] == NO_WORD and cells[key][3] == f"{added}+", key
    flat = " ".join(text.split())
    newest_file = _version_files("hi", packs_root)[-1].stem
    assert (
        f"what Python {release} reads from this pack: the words of its newest version "
        f"file, Python {newest_file}. The pack has no file for Python {release} yet."
        in flat
    )
    assert "Terms this pack has no word for yet" in flat
    first = _version_files("hi", packs_root)[0].stem
    assert (f"Python {first}-{release}", "Python", f"{first}-{release}") in _badges(text)
    # The parser takes those rows: a first word, or unsure with a reason.
    keys = list(_newest_keys())
    rows = {key: (_tag("unsure"), "", "not taught yet") for key in keys}
    rows[keys[0]] = (_tag("prefer another"), "`\u0906\u0932\u0938\u0940`", "the usual word")
    review = read_review_file(_filled(text, rows), text)
    answered = {row.key: row.verdict for row in review.answered}
    assert answered[keys[0]] == "prefer"
    assert all(answered[key] == "unsure" for key in keys[1:])


@pytest.mark.parametrize("code", CODES)
def test_a_pack_with_a_file_for_the_newest_release_shows_its_words(
    templates, code: str
) -> None:
    release = NEWEST_REGISTERED_VERSION
    files = [path.stem for path in _version_files(code)]
    if release not in files:
        pytest.skip(f"{code} has no {release} file yet; the no-word path covers it")
    cells = _rows(templates[code])
    merged = _merged(code, upto=release)
    for key, added in _newest_keys().items():
        assert cells[key][2] == f"`{merged[key]}`", key
        assert cells[key][3].startswith(f"{added}+"), key
    flat = " ".join(templates[code].split())
    assert f"from its {release} version file" in flat
    assert f"Python {release} yet" not in flat


def test_an_older_python_view_still_names_every_file_and_the_full_range() -> None:
    view = G.load_pack_view("hi", python_version=PY_VERSIONS[1])
    text = G.render_template(view, G.load_pack_view("en", python_version=PY_VERSIONS[1]))
    files = [path.stem for path in _version_files("hi")]
    paragraph = " ".join(text.split("The words shown are", 1)[1].split("\n\n")[0].split())
    others = [v for v in files if v != PY_VERSIONS[1]]
    assert f"It also covers Python {others[0]} to {others[-1]}." in paragraph
    assert (f"Python {files[0]}-{files[-1]}", "Python", f"{files[0]}-{files[-1]}") in (
        _badges(text)
    )


def test_a_dialect_at_the_default_view_marks_inherited_and_unshipped_rows(
    tmp_path: Path,
) -> None:
    packs_root = tmp_path / "packs"
    shutil.copytree(PACKS_DIR / "es", packs_root / "es")
    shutil.copytree(PACKS_DIR / "en", packs_root / "en")
    dialect = packs_root / "es-MX" / "legesher_i18n_python_es_mx" / "packs"
    dialect.mkdir(parents=True)
    (packs_root / "es-MX" / "pyproject.toml").write_text(
        '[project]\nname = "legesher-i18n-python-es-mx"\nversion = "0.0.1"\n',
        encoding="utf-8",
    )
    (dialect / "3.10.yml").write_text(
        "language: es-MX\ntarget: python\nversion: '3.10'\nkeywords:\n  if: si_mx\n",
        encoding="utf-8",
    )
    registry = {
        **REGISTRY,
        "es-MX": {**REGISTRY["es"], "name": "Spanish (Mexico)", "bcp47": "es-MX"},
    }
    view = G.load_pack_view("es-MX", packs_root=packs_root, registry=registry)
    assert view.python == _newest_shown("es")
    text = G.render_template(view, G.load_pack_view("en", packs_root=packs_root))
    cells = _rows(text)
    assert cells["keywords.if"][2] == "`si_mx`"
    assert cells["keywords.while"][3].endswith(" · inherited from es")
    for key, release in _unshipped("es").items():
        assert cells[key][2] == NO_WORD and cells[key][3] == f"{release}+"
    assert parse_metadata_line(text).python == view.python


@pytest.mark.parametrize("response", ["endorse", "endorse + note", "flag"])
def test_endorse_or_flag_on_a_no_word_row_is_refused_by_key(
    tmp_path: Path, english_view, response: str
) -> None:
    template = _lacking_template(tmp_path, english_view)
    text = _filled(template, {"keywords.while": (_tag(response), "", "a reason")})
    with pytest.raises(ReviewFileRefused) as caught:
        read_review_file(text, template)
    problems = "\n".join(caught.value.problems)
    assert "`keywords.while`" in problems and "no word for this term yet" in problems


def test_prefer_another_on_a_no_word_row_proposes_the_first_word(
    tmp_path: Path, english_view
) -> None:
    template = _lacking_template(tmp_path, english_view)
    text = _filled(
        template,
        {"keywords.while": (_tag("prefer another"), "`අතරතුර`", "the usual word for while")},
    )
    row = {r.key: r for r in read_review_file(text, template).answered}["keywords.while"]
    assert (row.current, row.verdict, row.response, row.suggested) == (
        None, "prefer", "prefer another", "අතරතුර",
    )


def test_prefer_another_on_a_no_word_row_needs_the_word(
    tmp_path: Path, english_view
) -> None:
    template = _lacking_template(tmp_path, english_view)
    text = _filled(template, {"keywords.while": (_tag("prefer another"), "", "")})
    with pytest.raises(ReviewFileRefused) as caught:
        read_review_file(text, template)
    assert "`keywords.while`" in "\n".join(caught.value.problems)


def test_unsure_on_a_no_word_row_is_a_pass_with_its_reason(
    tmp_path: Path, english_view
) -> None:
    template = _lacking_template(tmp_path, english_view)
    text = _filled(template, {"keywords.while": (_tag("unsure"), "", "two words compete here")})
    row = {r.key: r for r in read_review_file(text, template).answered}["keywords.while"]
    assert (row.current, row.verdict, row.comment) == (None, "unsure", "two words compete here")
