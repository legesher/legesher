#!/usr/bin/env python3
"""The credit list of one legesher-packs release, from the review store (CORE-3106).

A release note in ``legesher/in-your-language`` credits the reviewers whose
evidence led to a changed word. Who they are is in the review store (the v2
translations database), which is private and never in a release run. So this
script runs on a maintainer's machine, after the run, against a working copy
of that database. It reads the bundle the run built
(``packs_release_bundle.py build``) for the words that changed, and writes
the credit list that ``packs_release_bundle.py credit`` adds to it.

Who counts as a reviewer of a changed word: every contributor who offered the
new word (a ``community`` provenance row on its option) or endorsed it (an
endorsement that was not retracted). The option is the one in the language's
locale, or a locale it falls back to, whose word is the new rendering under
the repository's text comparison.

What the list holds, for each language with a changed word:

* ``credited``: the reviewers who chose to be credited by their GitHub handle
  or by a name, as ``{"handle": ...}`` or ``{"name": ...}``. A reviewer who
  withdrew, or whose choice is anonymous, is never here.
* ``anonymous``: how many other reviewers there were.

It holds no contributor id and ties no name to a word. It still names people,
so it is written outside the repository and is not committed.

A language that is new in the release gets no entry: the bundle lists no
single word for it.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import unicodedata
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import packs_release_bundle as bundle_script  # noqa: E402
import release_packs as rp  # noqa: E402

REQUIRED_TABLES = (
    "terms",
    "options",
    "option_provenance",
    "endorsements",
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
            f"{path} is not a file; copy the review store from the data repository"
        )
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
    except sqlite3.DatabaseError as error:
        conn.close()
        raise CreditsRefused(f"{path} is not a database ({error})") from None
    missing = sorted(set(REQUIRED_TABLES) - tables)
    if missing:
        conn.close()
        raise CreditsRefused(
            f"{path} is not the review store: it has no {', '.join(missing)}"
        )
    return conn


def _compare_key(text: str) -> str:
    from legesher_core.text_identity import compare_key

    return compare_key(text)


def reviewers_of(
    conn: sqlite3.Connection, target: str, tag: str, term: str, word: str
) -> set[str]:
    """The contributor ids behind ``word`` as the rendering of ``term``."""
    options = conn.execute(
        """
        SELECT DISTINCT o.uid, o.surface_form
        FROM options o
        JOIN terms t ON t.concept_id = o.concept_id
        WHERE t.programming_language = :target
          AND t.name = :term
          AND o.pl_scope IN ('*', :target)
          AND o.withdrawn_at IS NULL
          AND o.locale IN (
              SELECT resolved_tag FROM locale_fallback WHERE request_tag = :tag
          )
        """,
        {"target": target, "term": term, "tag": tag},
    ).fetchall()
    wanted = _compare_key(word)
    found: set[str] = set()
    for uid, surface_form in options:
        if _compare_key(surface_form) != wanted:
            continue
        found.update(
            row[0]
            for row in conn.execute(
                """
                SELECT contributor_id FROM option_provenance
                WHERE option_uid = :uid AND source = 'community'
                  AND contributor_id IS NOT NULL
                UNION
                SELECT contributor_id FROM endorsements
                WHERE option_uid = :uid AND retracted_at IS NULL
                """,
                {"uid": uid},
            )
        )
    return found


def public_credit(conn: sqlite3.Connection, contributor: str) -> dict[str, str] | None:
    """How a contributor chose to be named, or None when they are not named."""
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
    if preference == "handle" and handle:
        return {"handle": str(handle)}
    if preference == "name" and name:
        return {"name": unicodedata.normalize("NFC", str(name))}
    return None


def credits_for(record: dict[str, Any], conn: sqlite3.Connection) -> dict[str, Any]:
    """The credit list for the release a bundle record describes."""
    languages: dict[str, dict[str, Any]] = {}
    for code, entry in sorted(record["languages"].items()):
        if entry["words"] != "changed":
            continue
        reviewers: set[str] = set()
        for change in entry["changes"]:
            if change["after"] is None:
                continue
            reviewers |= reviewers_of(
                conn, record["target"], entry["tag"], change["term"], change["after"]
            )
        if not reviewers:
            continue
        credited: list[dict[str, str]] = []
        anonymous = 0
        for contributor in sorted(reviewers):
            person = public_credit(conn, contributor)
            if person is None:
                anonymous += 1
            elif person not in credited:
                credited.append(person)
        languages[code] = {"credited": credited, "anonymous": anonymous}
    return {
        "format": bundle_script.CREDITS_FORMAT,
        "package": rp.PACKAGE,
        "version": record["version"],
        "languages": languages,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--bundle", type=Path, required=True, help="the built bundle")
    parser.add_argument("--db", type=Path, required=True, help="the v2 database")
    parser.add_argument("--out", type=Path, required=True, help="the credit list")
    args = parser.parse_args(argv)

    out = args.out.resolve()
    if out.is_relative_to(rp.REPO):
        raise CreditsRefused(
            f"{args.out} is inside the repository; the credit list names people and "
            "is not committed, so write it somewhere else"
        )
    record = bundle_script.check(args.bundle)
    conn = _open(args.db)
    try:
        credits = credits_for(record, conn)
    finally:
        conn.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(credits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    named = sum(len(e["credited"]) for e in credits["languages"].values())
    anonymous = sum(e["anonymous"] for e in credits["languages"].values())
    print(
        f"{rp.PACKAGE} {credits['version']}: {len(credits['languages'])} languages "
        f"with reviewers; {named} named, {anonymous} anonymous"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
