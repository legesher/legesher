"""The Python 3.15 term backfill: its seed file and its run (CORE-2833).

The seed file is the record of every word chosen for the five terms Python
3.15 added. These tests hold it to the registry and the term inventory, and
run the script against an empty database to show that it writes each word as
a candidate with provenance, selects it, and changes nothing on a second run.
"""

from __future__ import annotations

import json
import sqlite3
import unicodedata

import pytest

from legesher_i18n.db import TranslationDatabase
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.schema_validator import interpreter_needed_for_identifier
from legesher_i18n.selection import is_valid_pack_value
from legesher_i18n.term_definitions import VERSION_ADDITIONS
from scripts.translate import backfill_core2833 as backfill
from tests.interpreter_gaps import needs_identifier_rules_of

MODEL, SEEDS = backfill.load_seeds(backfill.SEEDS_PATH)
LANGUAGES = sorted(get_active_language_codes())
TERMS = sorted(term for terms in VERSION_ADDITIONS["3.15"].values() for term in terms)


def _release_needed(codes) -> tuple[int, int] | None:
    """The newest CPython release any seeded word of these languages needs."""
    needed = [
        release
        for code in codes
        for row in SEEDS[code].values()
        if (release := interpreter_needed_for_identifier(row["value"])) is not None
    ]
    return max(needed, default=None)


def _marks(codes) -> list:
    """Strict xfail on an interpreter too old to read these languages' words.

    Read from the seeded words, not from a list of languages: the Sinhala
    cycle word carries a joiner only CPython 3.13 and later accept.
    """
    release = _release_needed(codes)
    return [] if release is None else [needs_identifier_rules_of(release)]


#: The whole run selects every language's words, so it needs what the most
#: demanding word needs.
RUN_MARKS = _marks(LANGUAGES)


def _database(path) -> TranslationDatabase:
    db = TranslationDatabase(db_path=str(path))
    conn = db._get_connection()
    for code in LANGUAGES:
        conn.execute(
            "INSERT OR IGNORE INTO languages (code, name, native_name) "
            "VALUES (?, ?, ?)",
            (code, code, code),
        )
    conn.commit()
    return db


def _counts(path) -> tuple[int, int, int]:
    conn = sqlite3.connect(path)
    try:
        return tuple(
            conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
            for table in ("terms", "translations", "selected_translations")
        )
    finally:
        conn.close()


def test_the_script_seeds_exactly_the_terms_the_inventory_registers():
    assert sorted(backfill.TERMS) == TERMS
    assert len(TERMS) == 5


def test_the_seed_file_covers_every_active_language_and_only_those():
    assert sorted(SEEDS) == LANGUAGES
    assert backfill.seed_problems(SEEDS) == []


def test_a_seeded_word_needs_a_newer_interpreter_than_the_floor():
    # The ledger above is live: without such a word it would mark nothing.
    assert _release_needed(["si"]) == (3, 13)
    assert _release_needed(["hi"]) is None


@pytest.mark.parametrize(
    "lang", [pytest.param(code, marks=_marks([code])) for code in LANGUAGES]
)
def test_every_seeded_word_is_publishable_and_unique_in_its_language(lang):
    rows = SEEDS[lang]
    assert sorted(rows) == TERMS
    values = [rows[term]["value"] for term in TERMS]
    for term in TERMS:
        value = rows[term]["value"]
        assert value == unicodedata.normalize("NFC", value), (term, value)
        assert is_valid_pack_value(term, value, lang), (term, value)
        assert rows[term]["confidence"] in {"high", "medium", "low"}
        assert "—" not in rows[term]["rationale"]
    folded = [unicodedata.normalize("NFKC", value).casefold() for value in values]
    assert len(set(folded)) == len(folded), values


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_lazy_import_function_keeps_its_double_underscores(lang):
    value = SEEDS[lang]["__lazy_import__"]["value"]
    assert value.startswith("__") and value.endswith("__"), value
    assert not value.startswith("___") and not value.endswith("___"), value
    assert len(value) > 4, value


def test_english_is_the_identity_mapping():
    assert {term: SEEDS["en"][term]["value"] for term in TERMS} == {
        term: term for term in TERMS
    }


def test_a_seed_file_missing_a_language_or_a_term_is_refused():
    without_language = {lang: rows for lang, rows in SEEDS.items() if lang != "si"}
    assert backfill.seed_problems(without_language) == [
        "no seed for active language(s): ['si']"
    ]
    without_term = json.loads(json.dumps(SEEDS))
    del without_term["he"]["sentinel"]
    (problem,) = backfill.seed_problems(without_term)
    assert problem.startswith("he: terms are ")
    wrong_boundaries = json.loads(json.dumps(SEEDS))
    wrong_boundaries["hi"]["lazy"]["separated"] = "x"
    (problem,) = backfill.seed_problems(wrong_boundaries)
    assert problem.startswith("hi lazy: separated form 'x' does not spell ")


@pytest.mark.parametrize("_", [pytest.param(None, marks=RUN_MARKS)])
def test_the_run_writes_every_word_once_and_a_second_run_writes_nothing(
    _, tmp_path, capsys
):
    path = tmp_path / "translations.db"
    _database(path).close()
    expected = len(LANGUAGES) * len(TERMS)

    assert backfill.main(["--db", str(path), "--dry-run"]) == 0
    assert _counts(path) == (0, 0, 0)
    assert "dry run, nothing written" in capsys.readouterr().out

    assert backfill.main(["--db", str(path)]) == 0
    assert _counts(path) == (len(TERMS), expected, expected)
    first = capsys.readouterr().out
    assert f"{len(TERMS)} term rows created, {expected} candidate rows added" in first
    assert f"{expected} selections set, 0 already selected (written)" in first

    assert backfill.main(["--db", str(path)]) == 0
    assert _counts(path) == (len(TERMS), expected, expected)
    second = capsys.readouterr().out
    assert "0 term rows created, 0 candidate rows added, 0 selections set" in second
    assert f"{expected} already selected" in second


@pytest.mark.parametrize("_", [pytest.param(None, marks=RUN_MARKS)])
def test_a_revised_seed_that_swaps_two_words_is_applied_whole(_, tmp_path, monkeypatch):
    """Selections are cleared before they are set, so a swap inside one
    language never trips the collision guard against its own earlier state."""
    path = tmp_path / "translations.db"
    _database(path).close()
    assert backfill.main(["--db", str(path)]) == 0

    revised = json.loads(json.dumps(SEEDS))
    hebrew = revised["he"]
    hebrew["frozendict"], hebrew["sentinel"] = hebrew["sentinel"], hebrew["frozendict"]
    seeds = tmp_path / "seeds.json"
    seeds.write_text(
        json.dumps({"model": MODEL, "languages": revised}, ensure_ascii=False),
        encoding="utf-8",
    )
    assert backfill.main(["--db", str(path), "--seeds", str(seeds)]) == 0

    conn = sqlite3.connect(path)
    try:
        selected = dict(
            conn.execute(
                "SELECT t.name, s.translation FROM selected_translations s "
                "JOIN terms t ON t.id = s.term_id WHERE s.language_code = 'he'"
            ).fetchall()
        )
        total = conn.execute("SELECT COUNT(*) FROM selected_translations").fetchone()
    finally:
        conn.close()
    assert selected["frozendict"] == SEEDS["he"]["sentinel"]["value"]
    assert selected["sentinel"] == SEEDS["he"]["frozendict"]["value"]
    assert total == (len(LANGUAGES) * len(TERMS),)


def test_a_term_row_filed_under_another_category_stops_the_run(tmp_path, capsys):
    path = tmp_path / "translations.db"
    db = _database(path)
    db.get_or_create_term("frozendict", "python", category="builtin_func")
    db.close()
    before = _counts(path)

    assert backfill.main(["--db", str(path)]) == 1
    assert _counts(path) == before
    assert "term row 'frozendict' is filed under ['builtin_func']" in (
        capsys.readouterr().err
    )


@pytest.mark.parametrize("_", [pytest.param(None, marks=RUN_MARKS)])
def test_the_run_records_where_each_word_came_from(_, tmp_path):
    path = tmp_path / "translations.db"
    _database(path).close()
    assert backfill.main(["--db", str(path)]) == 0

    conn = sqlite3.connect(path)
    try:
        terms = conn.execute(
            "SELECT name, category, subcategory, version_added FROM terms "
            "WHERE programming_language = 'python' ORDER BY name"
        ).fetchall()
        sources = conn.execute(
            "SELECT language_code = 'en', source, model_version, created_by, "
            "COUNT(*) FROM translations GROUP BY 1, 2, 3, 4 ORDER BY 1"
        ).fetchall()
        selected_by = conn.execute(
            "SELECT DISTINCT selected_by FROM selected_translations"
        ).fetchall()
        devanagari = conn.execute(
            "SELECT s.translation FROM selected_translations s JOIN terms t "
            "ON t.id = s.term_id WHERE s.language_code = 'hi' AND t.name = 'lazy'"
        ).fetchone()
    finally:
        conn.close()

    assert terms == [
        ("__lazy_import__", "builtin_func", None, "3.15"),
        ("frozendict", "builtin_type", None, "3.15"),
        ("importcycleerror", "exception", "import", "3.15"),
        ("lazy", "keyword", "soft_keyword", "3.15"),
        ("sentinel", "builtin_type", None, "3.15"),
    ]
    others = (len(LANGUAGES) - 1) * len(TERMS)
    assert sources == [
        (0, "claude_agent", MODEL, "CORE-2833", others),
        (1, "yaml_pack", None, "CORE-2833", len(TERMS)),
    ]
    assert selected_by == [("CORE-2833",)]
    # Stored byte for byte: a combining-mark script, not a Latin stand-in.
    assert devanagari == (SEEDS["hi"]["lazy"]["value"],)


def test_a_word_another_term_already_holds_stops_the_run_before_any_write(
    tmp_path, capsys
):
    path = tmp_path / "translations.db"
    db = _database(path)
    taken = SEEDS["ar"]["sentinel"]["value"]
    term_id = db.get_or_create_term("object", "python", category="builtin_type")
    db.add_translation(
        term_id=term_id, language_code="ar", translation=taken, source="test"
    )
    db.set_selected(term_id=term_id, language_code="ar", translation=taken)
    db.close()
    before = _counts(path)

    assert backfill.main(["--db", str(path)]) == 1
    assert _counts(path) == before
    assert f"ar: collision: {taken!r} is already selected for 'object'" in (
        capsys.readouterr().err
    )
