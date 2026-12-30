#!/usr/bin/env python3
"""The reviewer credits of one legesher-packs release (CORE-3106).

Runs after the release run, on its bundle and a working copy of the v2
database. For each language with a changed word it lists who reviewed the new
word: ``credited``, the reviewers who chose to be named by their handle or by
a name, and ``anonymous``, a count of the others.
``packs_release_bundle.py credit`` adds the list to the release note.

A reviewer of a word is a contributor who offered it or endorsed it, and has
not taken that back, in the language's locale or one it falls back to. The
list is by language and does not say who reviewed which word; where one word
changed, a reader can tell. It names people, so it is written outside every
git checkout and never committed. A language that is new in the release gets
no entry.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import packs_release_bundle as bundle_script  # noqa: E402
import release_packs as rp  # noqa: E402

#: The tables and views this script reads.
REQUIRED = (
    "locales",
    "locale_fallback",
    "terms",
    "options",
    "option_provenance",
    "option_screenings",
    "option_screening_status",
    "option_withheld",
    "endorsements",
    "review_rungs",
    "contributors",
    "contributor_identities",
)


class CreditsRefused(SystemExit):
    """The credit list cannot be written. Named apart from a crash."""

    def __init__(self, message: str) -> None:
        super().__init__(f"CREDITS REFUSED: {message}")


def _open(path: Path) -> sqlite3.Connection:
    """The review store, opened read-only."""
    if not path.is_file():
        raise CreditsRefused(
            f"{path} is not a file; libs/i18n/CLAUDE.md says where the v2 database is"
        )
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        held = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            )
        }
    except sqlite3.DatabaseError as error:
        conn.close()
        raise CreditsRefused(f"{path} is not a database ({error})") from None
    missing = sorted(set(REQUIRED) - held)
    if missing:
        conn.close()
        raise CreditsRefused(
            f"{path} is not the review store: it has no {', '.join(missing)}"
        )
    return conn


def _compare_key(text: str) -> str:
    from legesher_core.text_identity import compare_key

    return compare_key(text)


def _composed(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _concept(
    conn: sqlite3.Connection, target: str, change: dict[str, Any]
) -> int | None:
    """The concept whose word a release changed.

    One name can be two words: Python's ``type`` is a keyword and a builtin,
    and the section says which. If one section ever holds two, packs carry
    the primary one.
    """
    from legesher_i18n.term_definitions import YAML_SECTION_CATEGORIES

    kinds = YAML_SECTION_CATEGORIES[change["section"]]
    named = conn.execute(
        """
        SELECT concept_id, category
        FROM terms
        WHERE programming_language = ? AND name = ?
        ORDER BY export_role = 'primary' DESC
        """,
        (target, change["term"]),
    )
    return next((concept for concept, kind in named if kind in kinds), None)


def reviewers_of(
    conn: sqlite3.Connection, target: str, tag: str, change: dict[str, Any]
) -> set[str]:
    """The contributor ids behind the new word of ``change``.

    The store reads two spellings that differ in letter case or Unicode form
    as one word. When that difference is what the release changed, only the
    new spelling counts.

    A spelling that moderation withholds has no reviewer. An offer stays on
    record when its author retracts, so a retraction counts against it;
    someone who endorses the word again is a reviewer again. A signal from a
    rung that the store gives no weight is not a review.
    """
    word, before = change["after"], change["before"]
    options = conn.execute(
        """
        SELECT o.uid, o.surface_form
        FROM options o
        WHERE o.concept_id = :concept
          AND o.pl_scope IN ('*', :target)
          AND o.withdrawn_at IS NULL
          AND o.uid NOT IN (SELECT option_uid FROM option_withheld)
          AND o.locale IN (
              SELECT resolved_tag FROM locale_fallback WHERE request_tag = :tag
          )
        """,
        {"concept": _concept(conn, target, change), "target": target, "tag": tag},
    ).fetchall()
    key = _compare_key
    if before is not None and key(before) == key(word):
        key = _composed
    people: defaultdict[str, set[str]] = defaultdict(set)
    for uid, surface_form in options:
        if key(surface_form) != key(word):
            continue
        for contributor, did in conn.execute(
            """
            SELECT p.contributor_id, 'offered'
            FROM option_provenance p
            JOIN contributors c ON c.id = p.contributor_id
            JOIN review_rungs r ON r.rung = c.current_rung
            WHERE p.option_uid = :uid AND p.source = 'community' AND r.weight > 0
            UNION
            SELECT e.contributor_id,
                   CASE WHEN e.retracted_at IS NOT NULL THEN 'retracted'
                        WHEN r.weight > 0 THEN 'endorsed'
                        ELSE 'signalled' END
            FROM endorsements e
            JOIN review_rungs r ON r.rung = e.rung_at_endorsement
            WHERE e.option_uid = :uid
            """,
            {"uid": uid},
        ):
            people[did].add(contributor)
    return people["endorsed"] | (people["offered"] - people["retracted"])


def public_credit(conn: sqlite3.Connection, contributor: str) -> dict[str, str] | None:
    """How a contributor chose to be named, or None when they are not named.

    The handle or the name is the one on file, not checked for showing.
    """
    row = conn.execute(
        """
        SELECT credit_preference, github_handle, display_name
        FROM contributor_identities
        WHERE contributor_id = ?
          AND withdrawn_at IS NULL
          AND consent_public_credit = 1
        """,
        (contributor,),
    ).fetchone()
    if row is None:
        return None
    preference, handle, name = row
    if preference == "handle":
        return {"handle": handle}
    if preference == "name":
        return {"name": name}
    return None


def credits_for(record: dict[str, Any], conn: sqlite3.Connection) -> dict[str, Any]:
    """The credit list for the release a bundle record describes.

    A name or handle that a page cannot show is printed here as a reason
    beside the contributor's id, and its owner is counted.
    """
    languages: dict[str, dict[str, Any]] = {}
    for code, entry in record["languages"].items():
        reviewers: set[str] = set()
        for change in entry["changes"]:
            if change["after"] is None:
                continue
            reviewers |= reviewers_of(conn, record["target"], entry["tag"], change)
        if not reviewers:
            continue
        credited: list[dict[str, str]] = []
        anonymous = 0
        for contributor in sorted(reviewers):
            person = public_credit(conn, contributor)
            if person is not None:
                try:
                    person = bundle_script.checked_person(person)
                except bundle_script.NotShowable as reason:
                    print(f"{code}: {contributor} is counted, not named: {reason}")
                    person = None
            if person is None:
                anonymous += 1
            elif not bundle_script.is_listed(person, credited):
                credited.append(person)
        languages[code] = {"credited": credited, "anonymous": anonymous}
    return {
        "format": bundle_script.CREDITS_FORMAT,
        "package": rp.PACKAGE,
        "version": record["version"],
        "languages": languages,
    }


def _in_a_checkout(path: Path) -> bool:
    """Whether a file at ``path`` could be committed, to this repository or to
    another. Folders are compared as files, not by the letters of the path."""
    return any(
        (folder / ".git").exists() or (folder.exists() and folder.samefile(rp.REPO))
        for folder in path.resolve().parents
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--bundle", type=Path, required=True, help="the built bundle")
    parser.add_argument("--db", type=Path, required=True, help="the v2 database")
    parser.add_argument("--out", type=Path, required=True, help="the credit list")
    args = parser.parse_args(argv)

    if _in_a_checkout(args.out):
        raise CreditsRefused(
            f"{args.out} is inside a git checkout; the credit list names people and "
            "is never committed, so write it somewhere else"
        )
    record = bundle_script.check(args.bundle)
    conn = _open(args.db)
    try:
        credits = credits_for(record, conn)
    finally:
        conn.close()
    text = json.dumps(credits, ensure_ascii=False, indent=2) + "\n"
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    except OSError as error:
        raise CreditsRefused(
            f"{args.out} cannot be written ({error.strerror})"
        ) from None
    listed = credits["languages"]
    changed = [c for c, e in record["languages"].items() if e["words"] == "changed"]
    missing = ", ".join(code for code in changed if code not in listed)
    print(
        f"{rp.PACKAGE} {credits['version']}: {len(listed)} of {len(changed)} changed "
        f"languages have a reviewer on record{missing and f' (none for {missing})'}; "
        f"{sum(len(entry['credited']) for entry in listed.values())} named, "
        f"{sum(entry['anonymous'] for entry in listed.values())} counted"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
