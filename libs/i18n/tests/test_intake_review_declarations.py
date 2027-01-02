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
    outside_code_spans,
    pull_request,
    reference_text,
    review_db,
    review_path_for,
    shown_as_markdown,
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


REFUSED_LINES = {
    "less-than": ("<!-- Thank you for reviewing, प्रिया. -->", "a less-than sign"),
    "footnote": ("Thank you for reviewing, प्रिया.[^1]", "a footnote marker"),
}


@pytest.mark.parametrize(("line", "named"), REFUSED_LINES.values(), ids=REFUSED_LINES)
def test_a_description_with_a_refused_character_fails_the_check(
    line: str, named: str
) -> None:
    """The check names the character and its line; it reads and prints nothing else."""
    body = line + "\n\n" + description(relationship=None, credit=None)
    report = gate(answer(ML), description=body, description_editor=PR_AUTHOR)
    assert not report.passed
    (finding,) = [f for f in report.findings if f.severity == "fail"]
    assert finding.check == "declarations"
    assert named in finding.detail and "on line 1." in finding.detail
    # Nothing was read: no note about the choices left open, no block to paste.
    assert not any(
        "relationship" in f.detail or "credit" in f.detail
        for f in report.findings
        if f.severity == "note"
    )
    assert report.paste is None
    for shown in (report.to_markdown(), json.dumps(report.to_dict())):
        assert "Thank you" not in shown and "प्रिया" not in shown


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


@pytest.mark.parametrize(("line", "named"), REFUSED_LINES.values(), ids=REFUSED_LINES)
def test_the_import_refuses_a_description_with_a_refused_character(
    conn: sqlite3.Connection, line: str, named: str
) -> None:
    """Every box is ticked, and the import still reads none of them."""
    with pytest.raises(ReviewFileRefused) as refused:
        parse(answer(ML), conn, description() + "\n" + line + "\n")
    (problem,) = refused.value.problems
    assert named in problem and "is not read" in problem
    assert "Thank you" not in problem and "प्रिया" not in problem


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


def merged_review(tmp_path: Path, relative: str | None = None) -> tuple[Path, dict]:
    root = tmp_path / "in-your-language"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / "reference" / f"{bcp47('ml')}.md").write_text(ML, encoding="utf-8")
    git(root, "add", "reference")
    git(root, "commit", "-q", "-m", "templates")
    base = git(root, "rev-parse", "HEAD")
    relative = relative or review_path_for(ML, "ml")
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


def run_import(
    tmp_path: Path, review: Path, payload: dict, database: Path, *extra: str
):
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
            *extra,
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


# --- review of #119: edits after the merge, unknown editors, one language (F2, F3, F4) ---


def test_a_description_edited_after_the_merge_is_refused_until_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["lastEditedAt"] = (
        "2026-10-30T09:00:00Z"  # the merge was 2026-10-29T09:00:00Z
    )
    payload["editor"] = {"login": PR_AUTHOR}
    database = review_db(tmp_path / "review.db", CODES)
    refused = run_import(tmp_path, review, payload, database)
    assert refused.exit_code == 1, refused.output
    assert "edited after the merge" in refused.output
    assert "--accept-description-edited-after-merge" in refused.output
    assert stored(database) == []
    accepted = run_import(
        tmp_path, review, payload, database, "--accept-description-edited-after-merge"
    )
    assert accepted.exit_code == 0, accepted.output
    connection = sqlite3.connect(database)
    try:
        (report,) = connection.execute(
            "SELECT verification_report FROM review_sessions"
        ).fetchone()
    finally:
        connection.close()
    assert "edited after the merge" in report and "read it" in report


def test_the_refusal_of_an_edit_after_the_merge_names_the_path_inside_a_code_span(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The path is the pull request's; a folder name can hold what GitHub would render."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    relative = "reviews/ml/x`y @legesher-probe ![p](https:/ml-native-reviewer.md"
    review, payload = merged_review(tmp_path, relative)
    payload["lastEditedAt"] = "2026-10-30T09:00:00Z"
    payload["editor"] = {"login": PR_AUTHOR}
    refused = run_import(
        tmp_path, review, payload, review_db(tmp_path / "review.db", CODES)
    )
    assert refused.exit_code == 1, refused.output
    assert f"``{relative}``: the pull request description was edited after" in (
        refused.output
    )
    assert "legesher-probe" not in shown_as_markdown(refused.output)


@pytest.mark.parametrize(
    "login",
    ["x`y@legesher-probe![p](https:", "xy@legesher-probe![p](https:"],
    ids=["with-a-backtick", "without-a-backtick"],
)
def test_the_refusal_of_an_edit_after_the_merge_names_its_editor_inside_a_code_span(
    login: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pull request file made by hand can name any editor."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["lastEditedAt"] = "2026-10-30T09:00:00Z"
    payload["editor"] = {"login": login}
    refused = run_import(
        tmp_path, review, payload, review_db(tmp_path / "review.db", CODES)
    )
    assert refused.exit_code == 1, refused.output
    assert "was edited after the merge (last edited" in refused.output
    assert "legesher-probe" in refused.output
    assert "legesher-probe" not in shown_as_markdown(refused.output)


def test_a_description_edited_before_the_merge_needs_no_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["lastEditedAt"] = "2026-10-28T10:00:00Z"
    payload["editor"] = {"login": PR_AUTHOR}
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 0, result.output


def test_a_dry_run_before_the_merge_reads_the_description_as_it_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An open pull request has no merge time to compare an edit with."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload.update(state="OPEN", mergedAt=None, mergeCommit=None)
    payload["lastEditedAt"] = "2026-10-30T09:00:00Z"
    payload["editor"] = {"login": PR_AUTHOR}
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database, "--before-merge")
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    "field, value",
    [("lastEditedAt", "yesterday"), ("mergedAt", None)],
    ids=["edited", "merged"],
)
def test_an_unreadable_time_is_refused_with_a_message(
    field: str, value, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["lastEditedAt"] = "2026-10-30T09:00:00Z"
    payload["editor"] = {"login": PR_AUTHOR}
    payload[field] = value
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), result.exception
    assert field in result.output, result.output
    assert stored(database) == []


@pytest.mark.parametrize("editor", [None, {}], ids=["null", "no-login"])
def test_an_edited_description_with_no_named_editor_is_refused(
    editor, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub names no editor when the account that last edited is gone."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["lastEditedAt"] = "2026-10-28T10:00:00Z"
    payload["editor"] = editor
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 1 and "last editor is unknown" in result.output, (
        result.output
    )
    assert stored(database) == []


@pytest.mark.parametrize(
    "editor", ["x", 7, {"login": 7}], ids=["string", "number", "number-login"]
)
def test_a_malformed_editor_is_refused_with_a_message(
    editor, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    review, payload = merged_review(tmp_path)
    payload["editor"] = editor
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, review, payload, database)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), result.exception
    assert "editor" in result.output


def test_the_check_refuses_an_empty_editor_for_an_edited_description() -> None:
    report = gate(answer(ML), description=description(), description_editor="")
    (finding,) = [f for f in report.findings if f.severity == "fail"]
    assert "last editor is unknown" in finding.detail


def two_language_repo(tmp_path: Path) -> tuple[Path, list[str], str, str]:
    root = tmp_path / "in-your-language"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    for code in ("ml", "si"):
        (root / "reference" / f"{bcp47(code)}.md").write_text(
            reference_text(code), encoding="utf-8"
        )
    git(root, "add", "reference")
    git(root, "commit", "-q", "-m", "templates")
    base = git(root, "rev-parse", "HEAD")
    paths = []
    for code in ("ml", "si"):
        template = reference_text(code)
        relative = review_path_for(template, code)
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(answer(template), encoding="utf-8")
        paths.append(relative)
    git(root, "add", "reviews")
    git(root, "commit", "-q", "-m", "two languages")
    return root, paths, base, git(root, "rev-parse", "HEAD")


def check(tmp_path: Path, files: list[Path], base: str, body: str):
    description_file = tmp_path / "description.md"
    description_file.write_text(body, encoding="utf-8")
    report_md, report_json = tmp_path / "report.md", tmp_path / "report.json"
    result = CliRunner().invoke(
        cli,
        [
            "check-review-files",
            *map(str, files),
            "--author",
            PR_AUTHOR,
            "--base-ref",
            base,
            "--report",
            str(report_md),
            "--json-report",
            str(report_json),
            "--description-file",
            str(description_file),
            "--description-editor",
            PR_AUTHOR,
        ],
    )
    return (
        result,
        report_md.read_text(encoding="utf-8"),
        json.loads(report_json.read_text(encoding="utf-8")),
    )


def test_the_check_refuses_two_languages_in_one_pull_request(tmp_path: Path) -> None:
    root, paths, base, _ = two_language_repo(tmp_path)
    result, _, reports = check(tmp_path, [root / p for p in paths], base, description())
    assert result.exit_code == 1
    for entry in reports:
        details = [f["detail"] for f in entry["findings"] if f["severity"] == "fail"]
        assert any("one language" in d and "ml" in d and "si" in d for d in details), (
            details
        )


@pytest.mark.parametrize("folder", ["@everyone", "![x](x.png)"])
def test_a_language_folder_is_named_inside_a_code_span(
    folder: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The folder is part of a path the pull request chose."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    root, paths, base, _ = two_language_repo(tmp_path)
    planted = f"reviews/{folder}/{Path(paths[1]).name}"
    (root / planted).parent.mkdir(parents=True)
    (root / planted).write_text(
        (root / paths[1]).read_text(encoding="utf-8"), encoding="utf-8"
    )
    git(root, "add", "reviews")
    git(root, "commit", "-q", "-m", "a third folder")
    merged = git(root, "rev-parse", "HEAD")
    result, markdown, _ = check(
        tmp_path, [root / paths[0], root / planted], base, description()
    )
    assert result.exit_code == 1
    assert f"more than one language (`{folder}`, `ml`)" in markdown
    assert folder not in outside_code_spans(markdown)
    payload = pull_request(
        merge_commit=merged, head=merged, base=base, files=[paths[0], planted]
    )
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, root / paths[0], payload, database)
    assert result.exit_code == 1, result.output
    assert f"more than one language (`{folder}`, `ml`)" in result.output
    assert stored(database) == []


def test_the_paste_block_is_printed_once_per_pull_request(tmp_path: Path) -> None:
    root, paths, base, _ = two_language_repo(tmp_path)
    _, markdown, reports = check(
        tmp_path, [root / p for p in paths], base, "Adds my reviews."
    )
    assert markdown.count("Paste this into the pull request description") == 1
    assert sum("paste" in entry for entry in reports) == 1


def test_the_import_refuses_two_languages_in_one_pull_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    root, paths, base, merged = two_language_repo(tmp_path)
    payload = pull_request(merge_commit=merged, head=merged, base=base, files=paths)
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, root / paths[0], payload, database)
    assert result.exit_code == 1 and "one language" in result.output, result.output
    assert stored(database) == []


def test_a_review_the_pull_request_deletes_names_no_second_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GitHub lists a deleted file as changed; it declares nothing, as the check agrees."""
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", SALT)
    root, (ml, si), _, _ = two_language_repo(tmp_path)
    review = (root / ml).read_text(encoding="utf-8")
    git(root, "rm", "-q", ml)
    git(root, "commit", "-q", "-m", "the Sinhala review alone")
    base = git(root, "rev-parse", "HEAD")
    # The pull request adds the Malayalam review and deletes the Sinhala one.
    (root / ml).parent.mkdir(parents=True, exist_ok=True)
    (root / ml).write_text(review, encoding="utf-8")
    git(root, "add", ml)
    git(root, "rm", "-q", si)
    git(root, "commit", "-q", "-m", "a Malayalam review")
    merged = git(root, "rev-parse", "HEAD")
    payload = pull_request(merge_commit=merged, head=merged, base=base, files=[ml, si])
    database = review_db(tmp_path / "review.db", CODES)
    result = run_import(tmp_path, root / ml, payload, database)
    assert result.exit_code == 0, result.output
    assert len(stored(database)) == 1


# --- review of #119: the pipeline's own guards (F9) -----------------------------------


def test_a_withdrawn_replay_stores_no_text(db: Path, conn: sqlite3.Connection) -> None:
    """History replayed for a withdrawn contributor keeps the digest only."""
    body = description(name="Ana")
    bundle = parse(answer(ML), conn, body).bundle
    cid = contributor_id(PR_AUTHOR, salt=SALT)
    connection = sqlite3.connect(db)
    connection.execute(
        "INSERT INTO contributors(id, current_rung) VALUES (?, 'contributor')", (cid,)
    )
    connection.execute(
        "INSERT INTO contributor_identities(contributor_id, withdrawn_at)"
        " VALUES (?, '2026-12-30')",
        (cid,),
    )
    connection.commit()
    connection.close()
    result = importer(db).import_bundle(bundle, description=copy(body))
    assert result.status == "accepted" and result.withdrawn_replay, result.report
    ((_, _, text, sha, *_),) = stored(db)
    assert text is None and sha == hashlib.sha256(body.encode("utf-8")).hexdigest()


def test_an_earlier_import_counts_only_for_its_own_language(
    db: Path, conn: sqlite3.Connection
) -> None:
    """The same pull request URL for another language is not an earlier import of it."""
    body = description()
    ml = parse(answer(ML), conn, body).bundle
    assert importer(db).import_bundle(ml, description=copy(body)).status == "accepted"
    si_template = reference_text("si")
    si = parse_review_file(
        answer(si_template),
        template_text=si_template,
        path=review_path_for(si_template, "si"),
        pull_request=pr(description(credit="my GitHub handle")),
        conn=conn,
    ).bundle
    result = importer(db).import_bundle(
        si, description=copy(description(credit="my GitHub handle"))
    )
    assert result.status == "accepted"
    assert len(stored(db)) == 2


# --- review of #119: the moderation runbook documents the declarations (F6) -------------


def test_the_moderation_runbook_documents_the_declarations() -> None:
    runbook = (
        Path(__file__).resolve().parents[1] / "docs" / "intake-moderation-runbook.md"
    ).read_text(encoding="utf-8")
    for needed in (
        "--description-file",
        "--description-editor",
        "--accept-description-edited-after-merge",
        "lastEditedAt",
        "editor { login }",
        "body",
    ):
        assert needed in runbook, needed
