#!/usr/bin/env python3
"""CORE-2833: select the five terms Python 3.15 added, in every pack, DB-first.

Python 3.15 added the soft keyword ``lazy``, the builtins ``frozendict``,
``sentinel`` and ``__lazy_import__``, and the exception ``ImportCycleError``.
This script gives each of them a term row and one selected word per language,
so the exporter can write every pack's ``3.15.yml``.

  * The words are in ``backfill_core2833_seeds.json``: for each language and
    term, the shipped value, the same value with its word boundaries marked
    (``separated``), a word type, a confidence and a rationale. They were
    written as a linguist would choose them, with the pack's own words in
    view, so each family reads as one: ``frozendict`` is built from the
    pack's ``frozenset`` and ``dict``, ``importcycleerror`` follows the
    pack's ``importerror`` and ``modulenotfounderror``, and
    ``__lazy_import__`` joins the pack's ``lazy`` to the word inside its
    ``__import__``.
  * Every word is recorded as a candidate row with its provenance, then
    selected, at the experimental rung. English is the identity mapping.
  * Each value keeps the surface convention of its own pack (words run
    together, joined with underscores, or inner capitals), so the seed holds
    the shipped value itself and the separated form is recorded in the
    rationale.
  * Every language is checked against the publish gate and the collision
    guard before anything is written, and a language's changed selections
    are cleared before they are set, so a revised seed that swaps two words
    never collides with its own previous state.
  * Idempotent: a second run adds nothing and selects nothing.

Usage:
    uv run python libs/i18n/scripts/translate/backfill_core2833.py [--dry-run]
        [--db PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# The sibling module, whether this file is run as a script or imported.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from backfill_common import DB_PATH, check_target_state, separated_note  # noqa: E402

from legesher_i18n.db import TranslationDatabase  # noqa: E402
from legesher_i18n.language_registry import get_active_language_codes  # noqa: E402
from legesher_i18n.term_definitions import (  # noqa: E402
    NEWEST_REGISTERED_VERSION,
    VERSION_ADDITIONS,
    classify_term,
)

SEEDS_PATH = Path(__file__).with_name("backfill_core2833_seeds.json")

PYTHON_VERSION = "3.15"
SELECTED_BY = "CORE-2833"

#: term -> (subcategory, description). The category comes from the term
#: inventory, so the row is filed where the exporter and the pipeline look.
TERMS: dict[str, tuple[str | None, str]] = {
    "lazy": (
        "soft_keyword",
        "Soft keyword for lazy imports (PEP 810): the import runs at first use",
    ),
    "frozendict": (None, "Immutable dictionary (PEP 814)"),
    "sentinel": (None, "Creates a unique named sentinel object (PEP 661)"),
    "__lazy_import__": (
        None,
        "The function behind the lazy import statement (PEP 810)",
    ),
    "importcycleerror": ("import", "Raised when an import produces a cycle"),
}

REQUIRED_FIELDS = ("value", "separated", "word_type", "confidence", "rationale")


def registered_terms() -> list[str]:
    """The terms the inventory says Python 3.15 added."""
    return sorted(
        term for terms in VERSION_ADDITIONS[PYTHON_VERSION].values() for term in terms
    )


def load_seeds(path: Path) -> tuple[str, dict[str, dict[str, dict[str, str]]]]:
    """Read the seed file: the model that wrote the words, and the words."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["model"], data["languages"]


def seed_problems(seeds: dict[str, dict[str, dict[str, str]]]) -> list[str]:
    """Every way the seed file fails to cover the languages and the terms."""
    problems: list[str] = []
    expected_languages = set(get_active_language_codes())
    missing = sorted(expected_languages - set(seeds))
    extra = sorted(set(seeds) - expected_languages)
    if missing:
        problems.append(f"no seed for active language(s): {missing}")
    if extra:
        problems.append(f"seed for language(s) the registry does not publish: {extra}")
    for lang in sorted(set(seeds) & expected_languages):
        if sorted(seeds[lang]) != sorted(TERMS):
            problems.append(f"{lang}: terms are {sorted(seeds[lang])}")
            continue
        for term, row in seeds[lang].items():
            absent = [field for field in REQUIRED_FIELDS if not row.get(field)]
            if absent:
                problems.append(f"{lang} {term}: missing {absent}")
            elif row["separated"].replace("_", "") != row["value"].replace("_", ""):
                problems.append(
                    f"{lang} {term}: separated form {row['separated']!r} does "
                    f"not spell {row['value']!r}"
                )
            elif lang == "en" and row["value"] != term:
                problems.append(f"en {term}: English is the identity mapping")
    return problems


def collision_problems(
    db: TranslationDatabase, lang: str, wanted: dict[tuple[str, str], str]
) -> list[str]:
    """Values already selected for a different term in this language."""
    names = {name for _, name in wanted}
    taken = {
        row["translation"]: row["term_name"]
        for row in db.get_all_selected(language_code=lang)
        if row["programming_language"] == "python" and row["term_name"] not in names
    }
    return [
        f"collision: {value!r} is already selected for {taken[value]!r}"
        for value in wanted.values()
        if value in taken
    ]


def term_row_problems(db: TranslationDatabase, categories: dict[str, str]) -> list[str]:
    """Term rows that already exist under another category than the inventory's."""
    stored: dict[str, set[str]] = {}
    for row in db.get_terms(programming_language="python"):
        if row["name"] in categories:
            stored.setdefault(row["name"], set()).add(row["category"])
    return [
        f"term row {term!r} is filed under {sorted(found)}, the inventory "
        f"says {categories[term]!r}"
        for term, found in sorted(stored.items())
        if found != {categories[term]}
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--seeds", type=Path, default=SEEDS_PATH)
    args = parser.parse_args(argv)

    if not args.db.exists():
        print(
            f"no database at {args.db}; copy it in from the data home first",
            file=sys.stderr,
        )
        return 2
    if sorted(TERMS) != registered_terms():
        print(
            f"the term inventory registers {registered_terms()} for "
            f"{PYTHON_VERSION}, this script seeds {sorted(TERMS)}",
            file=sys.stderr,
        )
        return 1

    model, seeds = load_seeds(args.seeds)
    categories = {
        term: classify_term(term, python_version=NEWEST_REGISTERED_VERSION)
        for term in TERMS
    }
    db = TranslationDatabase(db_path=str(args.db))

    # Everything is checked for every language before the first write.
    problems = seed_problems(seeds) + term_row_problems(db, categories)
    if not problems:
        for lang in sorted(seeds):
            wanted = {
                (categories[term], term): row["value"]
                for term, row in seeds[lang].items()
            }
            found = check_target_state(lang, wanted) + collision_problems(
                db, lang, wanted
            )
            problems += [f"{lang}: {problem}" for problem in found]
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1

    term_ids: dict[str, int] = {}
    created = 0
    for term, (subcategory, description) in TERMS.items():
        existing = db.get_term_by_name(term, "python", category=categories[term])
        if existing is not None:
            term_ids[term] = existing["id"]
            continue
        created += 1
        if args.dry_run:
            continue
        term_ids[term] = db.get_or_create_term(
            term, "python", category=categories[term], subcategory=subcategory
        )
        conn = db._get_connection()
        conn.execute(
            "UPDATE terms SET version_added = ?, description = ? WHERE id = ?",
            (PYTHON_VERSION, description, term_ids[term]),
        )
        conn.commit()

    added = selected = unchanged = 0
    for lang in sorted(seeds):
        changed: list[tuple[str, str, str]] = []
        for term in TERMS:
            row = seeds[lang][term]
            value = row["value"]
            rationale = row["rationale"] + separated_note(row["separated"])
            term_id = term_ids.get(term)
            pool = (
                set()
                if term_id is None
                else {r["translation"] for r in db.get_translations(term_id, lang)}
            )
            current = None if term_id is None else db.get_selected(term_id, lang)
            if value not in pool:
                added += 1
                if not args.dry_run:
                    db.add_translation(
                        term_id=term_id,
                        language_code=lang,
                        translation=value,
                        source="yaml_pack" if lang == "en" else "claude_agent",
                        model_version=None if lang == "en" else model,
                        word_type=row["word_type"],
                        confidence=row["confidence"],
                        model_rationale=rationale,
                        created_by=SELECTED_BY,
                    )
            if current is not None and current["translation"] == value:
                unchanged += 1
                continue
            selected += 1
            if not args.dry_run:
                if current is not None:
                    db.remove_selected(term_id, lang)
                changed.append((term, value, rationale))
        # Set only after every changed selection of the language is cleared.
        for term, value, rationale in changed:
            db.set_selected(
                term_id=term_ids[term],
                language_code=lang,
                translation=value,
                selected_by=SELECTED_BY,
                selection_reason=rationale,
            )

    mode = "dry run, nothing written" if args.dry_run else "written"
    print(
        f"{len(seeds)} languages, {len(TERMS)} terms: {created} term rows "
        f"created, {added} candidate rows added, {selected} selections set, "
        f"{unchanged} already selected ({mode})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
