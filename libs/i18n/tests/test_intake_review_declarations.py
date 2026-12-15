"""A format 2 review's declarations come from its pull request description (CORE-3167).

The check reads the description and its last editor (the workflow passes
both; the command makes no network call). The import fetches them with the
pull request, applies the same rules, and keeps its own copy of the
description with the session, in a table nothing exports. A format 1 file
keeps its declarations in the file, and no description is read for it.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher_i18n.cli import cli
from legesher_i18n.db.schema_v2 import contributor_id
from legesher_i18n.intake import commands
from legesher_i18n.intake.pipeline import BundleImporter, PullRequestDescription
from legesher_i18n.intake.review_declarations import (
    REQUIRED,
    RELATIONSHIPS,
    pull_request_block,
)
from legesher_i18n.intake.review_gate import gate_review_file
from legesher_i18n.intake.review_parser import (
    REVIEW_LANE,
    PullRequest,
    ReviewFileRefused,
    parse_review_file,
)
from legesher_i18n.intake.review_template import (
    known_pack_versions,
    known_python_versions,
)
from tests.review_fixtures import (
    CODES,
    COMBINING_CODES,
    PACKS_DIR,
    PR_AUTHOR,
    PR_URL,
    REGISTRY,
    answer,
    bcp47,
    description,
    fill,
    format_1_snapshot,
    pull_request,
    reference_text,
    review_db,
    review_path_for,
)

SALT = "review-declarations-salt"
ML = reference_text("ml")


def gate(text: str, template: str = ML, code: str = "ml", **kwargs):
    return gate_review_file(
        text,
        template_text=template,
        path=review_path_for(template, code),
        author=PR_AUTHOR,
        known_versions=known_pack_versions(PACKS_DIR / code, use_git=False)
        | {template.split("pack_version=", 1)[1].split()[0]},
        python_versions=known_python_versions(PACKS_DIR / code)
        | {template.split("python=", 1)[1].split()[0]},
        registry_entry=REGISTRY[code],
        **kwargs,
    )


def pr(body: str | None, editor: str | None = PR_AUTHOR) -> PullRequest:
    return PullRequest(
        url=PR_URL,
        number=400,
        author=PR_AUTHOR,
        created_at="2026-12-14T09:00:00Z",
        description=body,
        description_editor=editor,
    )


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    return review_db(tmp_path / "review.db", CODES)


@pytest.fixture()
def conn(db: Path):
    connection = sqlite3.connect(db)
    yield connection
    connection.close()


def parse(text: str, conn: sqlite3.Connection, body: str | None, **kwargs):
    return parse_review_file(
        text,
        template_text=ML,
        path=review_path_for(ML, "ml"),
        pull_request=pr(body, **kwargs),
        conn=conn,
    )


# --- the template ------------------------------------------------------------------------


@pytest.mark.parametrize("code", CODES)
def test_no_template_carries_the_declarations(code: str) -> None:
    text = reference_text(code)
    for gone in (
        "## About you",
        "## Before you submit",
        "GitHub username:",
        "(keep one)",
        "Credit me as",
        "#about-you",
        "#before-you-submit",
        *REQUIRED.values(),
    ):
        assert gone not in text, gone
    assert "research" not in text.casefold()
    flat = " ".join(text.split())
    assert "Do not put an email address in this file. It is public." in flat
    assert (
        "In the pull request description, keep the text and tick the declarations."
        in flat
    )


# --- the check -----------------------------------------------------------------------------


def test_a_format_2_file_without_its_description_fails() -> None:
    report = gate(answer(ML))
    assert not report.passed
    (finding,) = [f for f in report.findings if f.severity == "fail"]
    assert (
        finding.check == "declarations" and "description was not read" in finding.detail
    )


def test_a_description_last_saved_by_someone_else_fails() -> None:
    report = gate(
        answer(ML), description=description(), description_editor="a-maintainer"
    )
    (finding,) = [f for f in report.findings if f.severity == "fail"]
    assert "a-maintainer" in finding.detail and PR_AUTHOR in finding.detail


def test_a_missing_block_fails_and_prints_the_block_to_paste() -> None:
    report = gate(
        answer(ML),
        description="Adds the Malayalam review.",
        description_editor=PR_AUTHOR,
    )
    assert not report.passed
    assert report.paste == pull_request_block()
    assert report.to_dict()["paste"] == pull_request_block()
    markdown = report.to_markdown()
    assert f"~~~markdown\n{pull_request_block()}~~~\n" in markdown


def test_a_passing_report_carries_no_block() -> None:
    report = gate(answer(ML), description=description(), description_editor=PR_AUTHOR)
    assert report.passed, report.to_markdown()
    assert report.paste is None and "paste" not in report.to_dict()


@pytest.mark.parametrize("field", sorted(REQUIRED))
def test_each_unticked_required_box_fails_the_check(field: str) -> None:
    body = description(required=set(REQUIRED) - {field})
    report = gate(answer(ML), description=body, description_editor=PR_AUTHOR)
    (finding,) = [f for f in report.findings if f.severity == "fail"]
    assert REQUIRED[field] in finding.detail


def test_relationship_and_credit_left_open_are_notes_and_pass() -> None:
    body = description(relationship=None, credit=None)
    report = gate(answer(ML), description=body, description_editor=PR_AUTHOR)
    assert report.passed
    notes = [f.detail for f in report.findings if f.severity == "note"]
    assert any("relationship" in n for n in notes) and any("credit" in n for n in notes)


def test_a_format_1_file_ignores_any_description() -> None:
    template = format_1_snapshot("si")
    text = fill(template, {"keywords.and": ("", "✓")})
    report = gate(
        text, template, "si", description="", description_editor="someone-else"
    )
    assert report.passed, report.to_markdown()
    assert not any(f.check == "declarations" for f in report.findings)


def test_the_command_takes_the_description_and_its_editor_together(
    tmp_path: Path,
) -> None:
    body = tmp_path / "description.md"
    body.write_text(description(), encoding="utf-8")
    review = tmp_path / "x.md"
    review.write_text(answer(ML), encoding="utf-8")
    result = CliRunner().invoke(
        cli,
        [
            "check-review-files",
            str(review),
            "--author",
            PR_AUTHOR,
            "--description-file",
            str(body),
        ],
    )
    assert result.exit_code == 2 and "go together" in result.output


# --- the parse ----------------------------------------------------------------------------


def test_a_format_2_bundle_takes_its_declarations_from_the_description(
    conn: sqlite3.Connection,
) -> None:
    body = description(relationship="fluent", credit="my GitHub handle")
    parsed = parse(answer(ML), conn, body)
    bundle = parsed.bundle
    assert bundle["attestations"] == {
        "native_or_fluent": True,
        "original_work": True,
        "license_grant": "Apache-2.0",
        "coc_agreed": True,
        "dco": True,
    }
    assert bundle["contributor"]["consent"] == {
        "consent_version": "1.0",
        "credit_preference": "handle",
    }
    assert parsed.review.relationship == RELATIONSHIPS.index("fluent")


def test_a_format_1_bundle_still_carries_its_research_answer(
    conn: sqlite3.Connection,
) -> None:
    template = format_1_snapshot("ml")
    text = fill(template, {"keywords.and": ("", "✓")}, ticked=range(5))
    parsed = parse_review_file(
        text,
        template_text=template,
        path=review_path_for(template, "ml"),
        pull_request=pr(None),
        conn=conn,
    )
    assert parsed.bundle["attestations"]["research_use"] is False
    assert parsed.declarations is None


@pytest.mark.parametrize("code", COMBINING_CODES)
def test_a_typed_credit_name_reaches_the_bundle_byte_for_byte(
    code: str, conn: sqlite3.Connection
) -> None:
    name = REGISTRY[code]["native"]
    parsed = parse(answer(ML), conn, description(name=name))
    assert parsed.bundle["contributor"]["consent"]["credit_text"] == name


def test_a_refused_description_refuses_the_file(conn: sqlite3.Connection) -> None:
    with pytest.raises(ReviewFileRefused) as refused:
        parse(answer(ML), conn, description(), editor="a-maintainer")
    assert any("a-maintainer" in p for p in refused.value.problems)
    with pytest.raises(ReviewFileRefused) as refused:
        parse(answer(ML), conn, None)
    assert any("description was not read" in p for p in refused.value.problems)


def test_a_1_2_bundle_with_a_research_answer_is_returned(
    db: Path, conn: sqlite3.Connection
) -> None:
    bundle = parse(answer(ML), conn, description()).bundle
    bundle["attestations"]["research_use"] = True
    result = importer(db).import_bundle(bundle)
    assert result.status == "returned"
    (stage,) = result.report["stages"]
    assert stage["stage"] == "schema" and "$.attestations" in stage["details"][0]
    del bundle["attestations"]["research_use"]
    assert importer(db).import_bundle(bundle).status == "accepted"


# --- the stored copy -------------------------------------------------------------------------


def stored(db: Path) -> list[tuple]:
    connection = sqlite3.connect(db)
    try:
        return connection.execute(
            "SELECT session_uid, pull_request_url, pr_description, pr_description_sha256,"
            " edited_by, edited_at FROM session_declarations"
        ).fetchall()
    finally:
        connection.close()


def importer(db: Path) -> BundleImporter:
    return BundleImporter(db, salt=SALT, **REVIEW_LANE)


def copy(
    body: str, edited_at: str | None = "2026-12-14T09:30:00Z"
) -> PullRequestDescription:
    return PullRequestDescription(
        text=body, pull_request_url=PR_URL, edited_at=edited_at
    )


@pytest.mark.parametrize("code", COMBINING_CODES)
def test_the_import_keeps_its_own_copy_and_no_login(
    code: str, db: Path, conn: sqlite3.Connection
) -> None:
    body = description(name=REGISTRY[code]["native"]).replace("\n", "\r\n")
    parsed = parse(answer(ML), conn, body)
    result = importer(db).import_bundle(parsed.bundle, description=copy(body))
    assert result.status == "accepted", result.report
    ((session, url, text, sha, editor, edited_at),) = stored(db)
    assert (session, url, text) == (result.session_uid, PR_URL, body)
    assert sha == hashlib.sha256(body.encode("utf-8")).hexdigest()
    assert editor == contributor_id(PR_AUTHOR, salt=SALT)
    assert edited_at == "2026-12-14T09:30:00Z"
    connection = sqlite3.connect(db)
    try:
        values = repr(
            connection.execute("SELECT * FROM session_declarations").fetchall()
        )
    finally:
        connection.close()
    assert PR_AUTHOR not in values.replace(PR_URL, "")


def test_the_same_import_again_is_a_duplicate_with_one_copy(
    db: Path, conn: sqlite3.Connection
) -> None:
    body = description()
    bundle = parse(answer(ML), conn, body).bundle
    assert (
        importer(db).import_bundle(bundle, description=copy(body)).status == "accepted"
    )
    again = importer(db).import_bundle(bundle, description=copy(body))
    assert again.status == "duplicate"
    assert len(stored(db)) == 1


def test_a_description_edited_outside_its_boxes_is_a_duplicate_with_a_warning(
    db: Path, conn: sqlite3.Connection
) -> None:
    body = description()
    bundle = parse(answer(ML), conn, body).bundle
    assert (
        importer(db).import_bundle(bundle, description=copy(body)).status == "accepted"
    )
    edited = body + "\nThanks for the review tooling.\n"
    assert parse(answer(ML), conn, edited).bundle == bundle
    again = importer(db).import_bundle(bundle, description=copy(edited))
    assert again.status == "duplicate"
    assert "has changed since this session was imported" in json.dumps(again.report)
    ((_, _, text, *_),) = stored(db)
    assert text == body


def test_a_description_whose_declarations_changed_is_refused(
    db: Path, conn: sqlite3.Connection
) -> None:
    body = description()
    first = importer(db).import_bundle(
        parse(answer(ML), conn, body).bundle, description=copy(body)
    )
    assert first.status == "accepted"
    changed = description(credit="my GitHub handle")
    bundle = parse(answer(ML), conn, changed).bundle
    with pytest.raises(ValueError, match="imported already") as refused:
        importer(db).import_bundle(bundle, description=copy(changed))
    assert "description has changed since" in str(refused.value)
    assert [row[0] for row in stored(db)] == [first.session_uid]


def test_the_stored_text_can_be_erased_and_nothing_else_changes(
    db: Path, conn: sqlite3.Connection
) -> None:
    body = description(name="Ana")
    result = importer(db).import_bundle(
        parse(answer(ML), conn, body).bundle, description=copy(body)
    )
    connection = sqlite3.connect(db)
    try:
        connection.execute(
            "UPDATE session_declarations SET pr_description = NULL WHERE session_uid = ?",
            (result.session_uid,),
        )
        connection.commit()
        for statement in (
            "UPDATE session_declarations SET pr_description = 'x'",
            "UPDATE session_declarations SET edited_at = 'x'",
            "UPDATE session_declarations SET pull_request_url = 'x'",
            "DELETE FROM session_declarations",
        ):
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                connection.execute(statement)
        with pytest.raises(sqlite3.IntegrityError, match="someone other"):
            connection.execute(
                "INSERT INTO session_declarations(session_uid, pull_request_url,"
                " pr_description_sha256, edited_by) VALUES (?, ?, ?, ?)",
                (
                    result.session_uid,
                    PR_URL,
                    "0" * 64,
                    contributor_id("other", salt=SALT),
                ),
            )
    finally:
        connection.close()
    ((_, _, text, sha, *_),) = stored(db)
    assert text is None and sha == hashlib.sha256(body.encode("utf-8")).hexdigest()


def test_the_stored_copy_is_never_exported() -> None:
    """The table is never read by the export, and its text and URL may never be written."""
    from scripts.export_corpus import FORBIDDEN_COLUMNS, NEVER_EXPORT

    assert "session_declarations" in NEVER_EXPORT
    assert {"pr_description", "pull_request_url"} <= FORBIDDEN_COLUMNS


def test_a_format_1_import_stores_no_description(
    db: Path, conn: sqlite3.Connection
) -> None:
    template = format_1_snapshot("ml")
    text = fill(template, {"keywords.and": ("", "✓")})
    parsed = parse_review_file(
        text,
        template_text=template,
        path=review_path_for(template, "ml"),
        pull_request=pr(None),
        conn=conn,
    )
    assert importer(db).import_bundle(parsed.bundle).status == "accepted"
    assert stored(db) == []


# --- the import command ----------------------------------------------------------------------


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def merged_review(tmp_path: Path) -> tuple[Path, dict]:
    root = tmp_path / "in-your-language"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / "reference" / f"{bcp47('ml')}.md").write_text(ML, encoding="utf-8")
    git(root, "add", "reference")
    git(root, "commit", "-q", "-m", "templates")
    base = git(root, "rev-parse", "HEAD")
    relative = review_path_for(ML, "ml")
    review = root / relative
    review.parent.mkdir(parents=True)
    review.write_text(answer(ML), encoding="utf-8")
    git(root, "add", relative)
    git(root, "commit", "-q", "-m", "merge")
    merged = git(root, "rev-parse", "HEAD")
    payload = pull_request(
        merge_commit=merged, head=merged, base=base, files=[relative]
    )
    return review, payload


def run_import(tmp_path: Path, review: Path, payload: dict, database: Path):
    file = tmp_path / "pr.json"
    file.write_text(json.dumps(payload), encoding="utf-8")
    return CliRunner().invoke(
        cli,
        [
            "import-review-file",
            str(review),
            "--pull-request",
            str(file),
            "--db",
            str(database),
        ],
    )


def test_the_import_command_stores_the_description_it_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 0, result.output
    ((_, url, text, _, editor, edited_at),) = stored(database)
    assert (url, text, edited_at) == (PR_URL, payload["body"], payload["createdAt"])
    assert editor == contributor_id(PR_AUTHOR, salt=SALT)


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"editor": {"login": "a-maintainer"}}, "a-maintainer"),
        ({"body": "Adds the review."}, "none of the declarations"),
        ({"body": None}, "description was not read"),
    ],
)
def test_the_import_command_refuses_a_description_it_cannot_take(
    change: dict, said: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, {**payload, **change}, database)
    assert result.exit_code == 1 and said in result.output, result.output
    assert stored(database) == []


@pytest.mark.parametrize("key", ["body", "editor", "lastEditedAt"])
def test_a_pull_request_file_without_the_description_fields_is_refused(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    del payload[key]
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 1 and key in result.output, result.output


def test_the_description_is_fetched_with_its_last_editor_in_one_query(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[list[str]] = []

    def fake(argv, **kwargs):
        seen.append(argv)
        reply = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "body": "text",
                        "editor": {"login": "x"},
                        "lastEditedAt": "2026-12-15T00:00:00Z",
                    }
                }
            }
        }
        return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(reply), stderr="")

    monkeypatch.setattr(commands.subprocess, "run", fake)
    fields = commands._pull_request_description(PR_URL)
    assert fields == {
        "body": "text",
        "editor": {"login": "x"},
        "lastEditedAt": "2026-12-15T00:00:00Z",
    }
    ((argv),) = seen
    assert argv[:3] == ["gh", "api", "graphql"]
    assert (
        "owner=legesher" in argv
        and "name=in-your-language" in argv
        and "number=400" in argv
    )
    assert any("body editor { login } lastEditedAt" in part for part in argv)
