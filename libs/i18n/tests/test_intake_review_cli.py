"""``import-review-file`` and ``check-review-files`` (CORE-2508).

The files sit in a throwaway in-your-language git checkout (``reference/<tag>.md``
on ``main``, review files committed the way merges land them), because both
commands read from git: the import at the commit a pull request merged, the
check against the base ref's templates.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from legesher_i18n.cli import cli
from legesher_i18n.intake import commands
from legesher_i18n.intake.commands import _reply_steps
from legesher_i18n.intake.pipeline import ImportResult
from legesher_i18n.intake.review_parser import ReviewFileRefused
from legesher_i18n.intake.review_template import MAX_LINE
from tests.review_fixtures import (
    CODES,
    PACKS_DIR,
    PR_URL,
    current_word,
    fill,
    pull_request,
    review_db,
    review_path,
    pinned,
    shown_as_markdown,
    template_text,
)

SI = template_text("si")
#: The release and the Python file the Sinhala template is pinned to today.
SI_VERSION = pinned("si", "pack_version")
SI_PYTHON = pinned("si", "python")
GOOD = {"keywords.and": ("", "✓"), "keywords.if": ("`හොත්`", "නම් also means names")}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def commit(repo: Path, files: dict[str, str], message: str) -> str:
    for relative, text in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(repo, "add", relative)
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "in-your-language"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    commit(root, {"reference/si.md": SI}, "templates")
    return root


@pytest.fixture()
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("LEGESHER_CONTRIBUTOR_SALT", "review-cli-test-salt")
    return review_db(tmp_path / "review.db", CODES)


def merge(
    repo: Path, text: str, tmp_path: Path, url: str = PR_URL
) -> tuple[Path, Path]:
    """Land *text* as a merged pull request; return the review path and the PR payload file."""
    base = git(repo, "rev-parse", "HEAD")
    sha = commit(repo, {review_path("si"): text}, f"merge {url}")
    payload = pull_request(
        url=url, merge_commit=sha, base=base, files=[review_path("si")]
    )
    pr = tmp_path / f"pr-{url.rsplit('/', 1)[1]}.json"
    pr.write_text(json.dumps(payload), encoding="utf-8")
    return repo / review_path("si"), pr


def import_args(review: Path, pr: Path, db: Path, *extra: str) -> list[str]:
    return [
        "import-review-file",
        str(review),
        "--pull-request",
        str(pr),
        "--packs-root",
        str(PACKS_DIR),
        "--db",
        str(db),
        *extra,
    ]


def endorsed(db: Path) -> set[str]:
    conn = sqlite3.connect(db)
    try:
        return {
            s
            for (s,) in conn.execute(
                "SELECT o.surface_form FROM endorsements e JOIN options o ON o.uid = e.option_uid"
            )
        }
    finally:
        conn.close()


def test_a_merged_review_imports_and_reimport_is_a_duplicate(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    review, pr = merge(repo, fill(SI, GOOD), tmp_path)
    first = runner.invoke(cli, import_args(review, pr, db))
    assert first.exit_code == 0, first.output
    assert "status:  accepted" in first.output
    again = runner.invoke(cli, import_args(review, pr, db))
    assert again.exit_code == 0, again.output
    assert "status:  duplicate" in again.output
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM review_sessions").fetchone()[0] == 1
    conn.close()


def test_the_import_reads_what_the_pull_request_merged_not_the_checkout(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    review, first_pr = merge(repo, fill(SI, GOOD), tmp_path)
    # A second review pull request by the same reviewer updates the same file.
    later = fill(SI, {"keywords.or": ("", "✓")})
    merge(
        repo,
        later,
        tmp_path,
        url="https://github.com/legesher/in-your-language/pull/401",
    )
    result = runner.invoke(cli, import_args(review, first_pr, db))
    assert result.exit_code == 0, result.output
    assert "හොත්" in endorsed(db)  # the first PR's suggestion, not the later file


def test_an_unmerged_pull_request_is_refused(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD), tmp_path)
    pr = tmp_path / "open.json"
    pr.write_text(json.dumps(pull_request(merged=False, files=[review_path("si")])))
    result = runner.invoke(cli, import_args(review, pr, db))
    assert result.exit_code != 0
    assert "Merging is the acceptance" in result.output


def test_before_merge_reads_the_head_commit_and_never_replies_or_syncs(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    base = git(repo, "rev-parse", "HEAD")
    head = commit(repo, {review_path("si"): fill(SI, GOOD)}, "open PR head")
    pr = tmp_path / "open.json"
    pr.write_text(
        json.dumps(
            pull_request(merged=False, head=head, base=base, files=[review_path("si")])
        )
    )
    review = repo / review_path("si")
    dry = runner.invoke(cli, import_args(review, pr, db, "--before-merge"))
    assert dry.exit_code == 0, dry.output
    for flag in ("--sync", "--reply"):
        refused = runner.invoke(
            cli, import_args(review, pr, db, "--before-merge", flag)
        )
        assert refused.exit_code != 0
        assert "dry run" in refused.output


def test_before_merge_refuses_a_fingerprinted_database(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO build_meta(key, value) VALUES ('salt_fingerprint', 'abc')"
    )
    conn.commit()
    conn.close()
    review, pr = merge(repo, fill(SI, GOOD), tmp_path)
    result = runner.invoke(cli, import_args(review, pr, db, "--before-merge"))
    assert result.exit_code != 0
    assert "salt_fingerprint" in result.output


def test_a_refused_file_imports_nothing_and_names_the_row(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    text = fill(SI, GOOD).replace(
        "| `keywords.or` | `or` |", "| `keywords.or` | `OR` |", 1
    )
    review, pr = merge(repo, text, tmp_path)
    result = runner.invoke(cli, import_args(review, pr, db))
    assert result.exit_code != 0
    assert "keywords.or" in result.output and "nothing imported" in result.output
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM review_sessions").fetchone()[0] == 0
    conn.close()


@pytest.mark.parametrize("files", [[], ["reviews/si/si-someone-else.md"]])
def test_a_file_the_pull_request_did_not_list_is_refused(
    files: list[str], runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD), tmp_path)
    sha = git(repo, "rev-parse", "HEAD")
    pr = tmp_path / "pr.json"
    pr.write_text(json.dumps(pull_request(merge_commit=sha, base=sha, files=files)))
    result = runner.invoke(cli, import_args(review, pr, db))
    assert result.exit_code != 0
    assert "is not one of the files" in result.output


def test_a_symlinked_review_file_is_refused(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    review, pr = merge(repo, fill(SI, GOOD), tmp_path)
    link = repo / "reviews" / "si" / "link.md"
    link.symlink_to(review)
    result = runner.invoke(cli, import_args(link, pr, db))
    assert result.exit_code != 0
    assert "symlink" in result.output


def gate(runner: CliRunner, review: Path, *extra: str):
    return runner.invoke(
        cli,
        [
            "check-review-files",
            str(review),
            "--author",
            "native-reviewer",
            "--base-ref",
            "main",
            *extra,
        ],
    )


def test_the_gate_writes_a_report_and_passes_a_clean_file(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD), tmp_path)
    report = tmp_path / "gate.md"
    result = gate(runner, review, "--report", str(report))
    assert result.exit_code == 0, result.output
    assert "**Passes.**" in report.read_text(encoding="utf-8")


def test_the_gate_fails_and_names_the_row(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, {"builtins.print": ("`list`", "short")}), tmp_path)
    result = gate(runner, review)
    assert result.exit_code == 1
    assert "`builtins.print`" in result.output


def test_the_gate_reads_the_template_from_the_base_not_the_pull_request(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    git(repo, "checkout", "-q", "-b", "pr")
    forged = SI.replace(f"pack_version={SI_VERSION}", "pack_version=9.9.9", 1)
    commit(repo, {"reference/si.md": forged, review_path("si"): fill(forged)}, "forged")
    result = gate(runner, repo / review_path("si"))
    assert result.exit_code == 1
    assert "9.9.9" in result.output


def test_the_gate_reads_a_review_pinned_before_a_version_bump(
    runner: CliRunner, tmp_path: Path
) -> None:
    root = tmp_path / "bumped"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    older = SI.replace(f"pack_version={SI_VERSION}", "pack_version=0.0.2", 1)
    commit(root, {"reference/si.md": older}, "0.0.2 template")
    commit(root, {"reference/si.md": SI}, "current template")
    review = root / "reviews" / "si" / "si-native-reviewer-0.0.2.md"
    review.parent.mkdir(parents=True)
    review.write_text(fill(older, GOOD), encoding="utf-8")
    result = gate(runner, review)
    assert result.exit_code == 0, result.output


def test_the_gate_refuses_a_file_kind_it_has_no_checker_for(
    runner: CliRunner, repo: Path
) -> None:
    bundle = repo / "reviews" / "si" / "bundle.json"
    bundle.parent.mkdir(parents=True, exist_ok=True)
    bundle.write_text("{}", encoding="utf-8")
    result = runner.invoke(cli, ["check-review-files", str(bundle), "--author", "x"])
    assert result.exit_code == 1
    assert "no checker" in result.output


def test_a_pull_request_reply_comments_and_labels_but_never_closes() -> None:
    result = ImportResult(session_uid="ses_" + "0" * 24, status="accepted", report={})
    steps = [what for _, what in _reply_steps(result, PR_URL)]
    assert steps == ["comment", "label"]
    argv = [argv for argv, _ in _reply_steps(result, PR_URL)]
    assert argv[0][:3] == ["gh", "pr", "comment"]


@pytest.mark.parametrize("url", [PR_URL + "\n", PR_URL + "/files", "-" + PR_URL])
def test_a_pull_request_url_is_matched_whole(url: str) -> None:
    from legesher_i18n.intake.commands import validated_pull_request_url

    with pytest.raises(ValueError):
        validated_pull_request_url(url)


# --- second review pass ---------------------------------------------------------------


@pytest.mark.parametrize("tag", ["../README", "s?", "si*"])
def test_a_hostile_tag_is_a_failing_report_and_never_reaches_git(
    tag: str, runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    hostile = fill(SI).replace("bcp47=si ", f"bcp47={tag} ", 1)
    bad = repo / "reviews" / "si" / "si-hostile.md"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text(hostile, encoding="utf-8")
    good, _ = merge(repo, fill(SI, GOOD), tmp_path)
    report = tmp_path / "gate.md"
    result = gate(runner, bad, str(good), "--report", str(report))
    assert result.exit_code == 1, result.output
    text = report.read_text(encoding="utf-8")
    assert "disagrees with the registry" in text
    assert "**Passes.**" in text  # the clean file in the same run still got its report


def test_a_ref_that_looks_like_an_option_is_refused(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD), tmp_path)
    result = runner.invoke(
        cli,
        [
            "check-review-files",
            str(review),
            "--author",
            "native-reviewer",
            "--base-ref",
            "--output=/tmp/x",
        ],
    )
    assert result.exit_code == 1
    assert "is not a git ref" in result.output


def test_a_rebase_merged_pull_request_cannot_supply_its_own_template(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    base = git(repo, "rev-parse", "HEAD")
    current = "`" + SI.split("| `keywords.if` | `if` | `", 1)[1].split("`", 1)[0] + "`"
    forged = SI.replace(
        f"| `keywords.if` | `if` | {current} |",
        "| `keywords.if` | `if` | `forged` |",
        1,
    )
    # Two commits replayed onto main by a rebase merge: the template edit, then the review.
    commit(repo, {"reference/si.md": forged}, "PR commit 1")
    merged = commit(repo, {review_path("si"): fill(forged, GOOD)}, "PR commit 2")
    pr = tmp_path / "rebased.json"
    pr.write_text(
        json.dumps(
            pull_request(
                merge_commit=merged,
                base=base,
                files=[review_path("si"), "reference/si.md"],
            )
        )
    )
    result = runner.invoke(cli, import_args(repo / review_path("si"), pr, db))
    assert result.exit_code != 0
    assert "keywords.if" in result.output and "current word" in result.output


def test_a_review_that_is_not_utf8_is_refused(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    path = repo / review_path("si")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(fill(SI, GOOD).encode("utf-8") + b"\xff\xfe")
    git(repo, "add", review_path("si"))
    git(repo, "commit", "-q", "-m", "bad bytes")
    sha = git(repo, "rev-parse", "HEAD")
    pr = tmp_path / "pr.json"
    pr.write_text(
        json.dumps(pull_request(merge_commit=sha, base=sha, files=[review_path("si")]))
    )
    result = runner.invoke(cli, import_args(path, pr, db))
    assert result.exit_code != 0
    assert "not UTF-8" in result.output


# --- third review pass ----------------------------------------------------------------


def test_an_older_same_pin_template_of_another_shape_is_skipped_not_fatal(
    runner: CliRunner, tmp_path: Path
) -> None:
    root = tmp_path / "reshaped"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    # An older template with the same metadata line and one box fewer: the
    # digest covers the pack's words, not the template's wording.
    research_box = next(line for line in SI.split("\n") if "research datasets" in line)
    older = SI.replace(research_box + "\n", "", 1)
    commit(root, {"reference/si.md": older}, "older wording")
    commit(root, {"reference/si.md": SI}, "current wording")
    unticked = root / "reviews" / "si" / "si-native-reviewer.md"
    unticked.parent.mkdir(parents=True)
    unticked.write_text(fill(SI, GOOD, ticked=range(4)), encoding="utf-8")
    clean = root / "reviews" / "si" / f"si-native-reviewer-{SI_VERSION}.md"
    clean.write_text(fill(SI, GOOD), encoding="utf-8")
    report = tmp_path / "gate.md"
    result = gate(runner, unticked, str(clean), "--report", str(report))
    assert result.exit_code == 1, result.output
    text = report.read_text(encoding="utf-8")
    assert "CONTRIBUTOR_PRIVACY.md" in text  # the unticked file got its own report
    assert "**Passes.**" in text  # and the run went on to the next file


def test_a_file_whose_check_raises_is_a_failing_report_and_the_run_continues(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD), tmp_path)
    # The directory name carries a mention and an image link the report must
    # not render; it keeps to characters every file system accepts.
    link = repo / "reviews" / "si" / "x@legesher ![p](https" / "si-link.md"
    link.parent.mkdir(parents=True)
    link.symlink_to(review)
    report = tmp_path / "gate.md"
    result = gate(runner, link, str(review), "--report", str(report))
    assert result.exit_code == 1, result.output
    text = report.read_text(encoding="utf-8")
    assert "is a symlink" in text and "**Passes.**" in text
    for line in text.splitlines():
        stripped = re.sub(r"(`+).*?\1", "", line)
        assert "@legesher" not in stripped and "![p]" not in stripped, line


# --- a hostile file, through the commands (CORE-3137) ------------------------------


def test_the_gate_refuses_a_file_with_a_line_too_long_to_read(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    review, _ = merge(repo, fill(SI, GOOD, notes="x" * (MAX_LINE + 1)), tmp_path)
    result = gate(runner, review)
    assert result.exit_code == 1
    assert f"is longer than {MAX_LINE} characters, so the file was not read" in (
        result.output
    )
    assert "xxxxxxxx" not in result.output


def test_the_gate_refuses_a_first_line_too_long_to_read(
    runner: CliRunner, repo: Path, tmp_path: Path
) -> None:
    first, rest = fill(SI, GOOD).split("\n", 1)
    long = first.replace(" -->", " " * MAX_LINE + " -->")
    review, _ = merge(repo, long + "\n" + rest, tmp_path)
    result = gate(runner, review)
    assert result.exit_code == 1
    assert f"line 1: the first line is longer than {MAX_LINE} characters" in (
        result.output
    )


@pytest.mark.parametrize(
    "char", ["\x1b", "\x9b", "\u202e", "\u2066"], ids=lambda char: f"U+{ord(char):04X}"
)
def test_neither_command_prints_a_control_or_direction_character(
    char: str, runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    """What a reviewer typed reaches a CI log and a maintainer's terminal."""
    name = f"U+{ord(char):04X}"
    text = fill(SI, GOOD, username=f"native{char}[2Jreviewer")
    review, pr = merge(repo, text, tmp_path)
    checked = gate(runner, review)
    assert checked.exit_code == 1
    assert char not in checked.output and f"`native{name}[2Jreviewer`" in checked.output
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code != 0 and "nothing imported" in imported.output
    assert char not in imported.output
    assert f"`native{name}[2Jreviewer`" in imported.output


@pytest.mark.parametrize(
    "char", ["\x1b", "\x9b", "\u202e", "\u2066"], ids=lambda char: f"U+{ord(char):04X}"
)
def test_the_import_itself_prints_no_control_or_direction_character(
    char: str,
    runner: CliRunner,
    repo: Path,
    db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever a problem holds: the refusal does not count on each message to be inert."""
    name = f"U+{ord(char):04X}"

    def refuse(*args: object, **kwargs: object) -> None:
        raise ReviewFileRefused([f"a problem that holds {char} as it came"])

    monkeypatch.setattr(commands, "parse_review_file", refuse)
    review, pr = merge(repo, fill(SI, GOOD), tmp_path)
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code != 0 and "nothing imported" in imported.output
    assert char not in imported.output
    assert f"a problem that holds {name} as it came" in imported.output


@pytest.mark.parametrize(
    "char", ["\x1b", "\x9b", "\u202e", "\u2066"], ids=lambda char: f"U+{ord(char):04X}"
)
def test_an_accepted_import_prints_no_control_or_direction_character(
    char: str,
    runner: CliRunner,
    repo: Path,
    db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever a note holds: the stages printed do not count on each note to be inert."""
    name = f"U+{ord(char):04X}"
    parse = commands.parse_review_file

    def with_a_note(*args: object, **kwargs: object):
        parsed = parse(*args, **kwargs)
        note = f"a note that holds {char} as it came"
        return dataclasses.replace(parsed, notes=[*parsed.notes, note])

    monkeypatch.setattr(commands, "parse_review_file", with_a_note)
    monkeypatch.setattr(
        ImportResult, "reply_text", lambda self: f"a reply that holds {char} as it came"
    )
    review, pr = merge(repo, fill(SI, GOOD), tmp_path)
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code == 0 and "status:  accepted" in imported.output
    assert char not in imported.output
    assert f"a note that holds {name} as it came" in imported.output
    assert f"a reply that holds {name} as it came" in imported.output


# --- what a line is, for both commands (CORE-3137) ---------------------------------
#
# The import reads a commit. The check reads the same bytes when the file on
# disk is that commit's checkout, and the file on disk when it was edited since.
# A file is one review to both, whatever ends its lines.

LINE_ENDS = {
    "line-feed": "\n",
    "carriage-return-line-feed": "\r\n",
    "carriage-return": "\r",
}


def merge_bytes(repo: Path, text: str, tmp_path: Path) -> tuple[Path, Path]:
    """:func:`merge`, with the file written byte for byte and git told to keep it so."""
    if not (repo / ".gitattributes").exists():
        (repo / ".gitattributes").write_text("* -text\n", encoding="utf-8")
        git(repo, "add", ".gitattributes")
        git(repo, "commit", "-q", "-m", "keep line endings")
    base = git(repo, "rev-parse", "HEAD")
    review = repo / review_path("si")
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_bytes(text.encode("utf-8"))
    git(repo, "add", review_path("si"))
    git(repo, "commit", "-q", "-m", "merge")
    payload = pull_request(
        merge_commit=git(repo, "rev-parse", "HEAD"),
        base=base,
        files=[review_path("si")],
    )
    pr = tmp_path / "pr.json"
    pr.write_text(json.dumps(payload), encoding="utf-8")
    assert git(repo, "cat-file", "-s", f"HEAD:{review_path('si')}") == str(
        len(text.encode("utf-8"))
    )
    return review, pr


def texts_read(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """The review text each command hands the reader, as it hands it."""
    seen: dict[str, str] = {}
    check, parse = commands.gate_review_file, commands.parse_review_file

    def checked(text: str, **kwargs: object):
        seen["check"] = text
        return check(text, **kwargs)

    def parsed(text: str, **kwargs: object):
        seen["import"] = text
        return parse(text, **kwargs)

    monkeypatch.setattr(commands, "gate_review_file", checked)
    monkeypatch.setattr(commands, "parse_review_file", parsed)
    return seen


@pytest.mark.parametrize("end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_both_commands_read_a_review_the_same_whatever_ends_its_lines(
    end: str,
    runner: CliRunner,
    repo: Path,
    db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = texts_read(monkeypatch)
    text = fill(SI, GOOD).replace("\n", end)
    review, pr = merge_bytes(repo, text, tmp_path)
    checked = gate(runner, review)
    assert checked.exit_code == 0, checked.output
    assert "1 endorsement, 1 suggestion" in checked.output
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code == 0, imported.output
    assert "status:  accepted" in imported.output
    assert seen == {"check": text, "import": text}
    assert current_word(SI, "keywords.and") in endorsed(db)


def test_both_commands_are_handed_the_same_text_when_line_endings_are_mixed(
    runner: CliRunner,
    repo: Path,
    db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = texts_read(monkeypatch)
    lines = fill(SI, GOOD).split("\n")
    text = "".join(
        line + ("\n", "\r\n", "\r")[number % 3] for number, line in enumerate(lines)
    )
    review, pr = merge_bytes(repo, text, tmp_path)
    assert gate(runner, review).exit_code == 0
    assert runner.invoke(cli, import_args(review, pr, db)).exit_code == 0
    assert seen == {"check": text, "import": text}


#: Attributes a branch can set beside its review, each of which makes git write
#: another file into a checkout than the one it committed.
REWRITTEN_ON_CHECKOUT = {
    "line-endings": "* text eol=crlf\n",
    "keyword": "*.md ident\n",
    "encoding": "*.md text working-tree-encoding=UTF-16LE\n",
}


@pytest.mark.parametrize(
    "attributes", REWRITTEN_ON_CHECKOUT.values(), ids=REWRITTEN_ON_CHECKOUT
)
def test_both_commands_read_the_commit_when_a_checkout_rewrites_the_file(
    attributes: str,
    runner: CliRunner,
    repo: Path,
    db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file in the checkout is not the file committed; both commands read the commit."""
    seen = texts_read(monkeypatch)
    text = fill(SI, {**GOOD, "keywords.if": ("`හොත්`", "$Id$ නම් also means names")})
    base = git(repo, "rev-parse", "HEAD")
    commit(repo, {review_path("si"): text}, "the review")
    head = commit(repo, {"reviews/.gitattributes": attributes}, "attributes")
    checkout = tmp_path / "checkout"
    git(tmp_path, "clone", "-q", str(repo), str(checkout))
    review = checkout / review_path("si")
    assert review.read_bytes() != text.encode("utf-8")
    assert git(checkout, "status", "--porcelain") == ""
    pr = tmp_path / "pr.json"
    payload = pull_request(
        merge_commit=head,
        base=base,
        files=[review_path("si"), "reviews/.gitattributes"],
    )
    pr.write_text(json.dumps(payload), encoding="utf-8")
    checked = gate(runner, review)
    assert checked.exit_code == 0, checked.output
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code == 0, imported.output
    assert seen == {"check": text, "import": text}
    assert commands._review_format(review) == 1


def test_the_check_reads_the_file_on_disk_once_it_is_edited_past_its_commit(
    runner: CliRunner, repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A draft has no commit yet: what is on disk is all there is to check."""
    seen = texts_read(monkeypatch)
    review, _ = merge_bytes(repo, fill(SI, GOOD), tmp_path)
    edited = fill(SI, {"keywords.and": ("", "✓")})
    review.write_bytes(edited.encode("utf-8"))
    checked = gate(runner, review)
    assert checked.exit_code == 0, checked.output
    assert "1 endorsement, 0 suggestions" in checked.output
    assert seen == {"check": edited}


@pytest.mark.parametrize("review_end", LINE_ENDS.values(), ids=LINE_ENDS)
@pytest.mark.parametrize("template_end", LINE_ENDS.values(), ids=LINE_ENDS)
def test_a_review_finds_the_template_it_was_copied_from_whatever_ends_their_lines(
    template_end: str, review_end: str, runner: CliRunner, tmp_path: Path
) -> None:
    """The template is matched by its first line, and two versions are in the history."""
    root = tmp_path / "bumped"
    (root / "reference").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    older = SI.replace(f"pack_version={SI_VERSION}", "pack_version=0.0.2", 1)
    for template, message in ((older, "0.0.2 template"), (SI, "current template")):
        (root / "reference" / "si.md").write_bytes(
            template.replace("\n", template_end).encode()
        )
        git(root, "add", ".gitattributes", "reference/si.md")
        git(root, "commit", "-q", "-m", message)
    review = root / "reviews" / "si" / "si-native-reviewer-0.0.2.md"
    review.parent.mkdir(parents=True)
    review.write_bytes(fill(older, GOOD).replace("\n", review_end).encode())
    result = gate(runner, review)
    assert result.exit_code == 0, result.output
    assert "legesher-i18n-python-si@0.0.2+py" in result.output


def test_a_row_one_command_could_read_and_the_other_not_is_read_by_neither(
    runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    """A lone carriage return ends a line for both, so a fence it opens hides a row from both.

    The row suggests a live Python name, which the check refuses where it
    reads it. Read by the import alone, it would be recorded unchecked.
    """
    lines = fill(SI, {"keywords.and": ("", "✓")}).split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("| `keywords.if` |"))
    head = next(i for i in range(at, 0, -1) if lines[i].startswith("| Key |"))
    end = next(i for i in range(at, len(lines)) if not lines[i].startswith("|"))
    cells = lines[at].split(" | ")
    assert len(cells) == 5 and lines[at].endswith("| | |")
    suggests = " | ".join([*cells[:4], "`list` | a reason |"])
    endorses = " | ".join([*cells[:4], "| ✓ |"])
    # In the open, the check reads the row and refuses the word.
    in_the_open = "\n".join([*lines[:at], suggests, *lines[at + 1 :]])
    review, _ = merge_bytes(repo, in_the_open, tmp_path)
    refused = gate(runner, review)
    assert refused.exit_code == 1 and "live Python name" in refused.output
    hidden = "\n".join(
        [
            *lines[:at],
            *lines[at + 1 : end],
            "| x |\r```",
            suggests,
            "| x |\r```",
            "zzz\r" + lines[head] + "\r" + lines[head + 1] + "\r" + endorses,
            *lines[end:],
        ]
    )
    review, pr = merge_bytes(repo, hidden, tmp_path)
    checked = gate(runner, review)
    assert checked.exit_code == 0, checked.output
    imported = runner.invoke(cli, import_args(review, pr, db))
    assert imported.exit_code == 0, imported.output
    conn = sqlite3.connect(db)
    try:
        words = {word for (word,) in conn.execute("SELECT surface_form FROM options")}
    finally:
        conn.close()
    assert "list" not in words
    assert current_word(SI, "keywords.if") in endorsed(db)


# --- a path the pull request chose, in what the commands print (CORE-3137) --------

#: A folder name GitHub would render outside a code span: a mention and an
#: image. Its backtick ends a code span written by hand around it.
PLANTED_FOLDER = "x`y @legesher-probe ![p](https:"
#: The same with no backtick, which nothing else on its line can pair with: a
#: message that prints it with no code span at all cannot hide it.
PLANTED_FOLDERS = {
    "with-a-backtick": PLANTED_FOLDER,
    "without-a-backtick": "xy @legesher-probe ![p](https:",
}


@pytest.mark.parametrize("folder", PLANTED_FOLDERS.values(), ids=PLANTED_FOLDERS)
def test_what_stops_the_check_reading_a_file_is_reported_inert(
    folder: str, runner: CliRunner, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The detail names the folder git could not read, and the pull request chose it."""
    # Wherever the temporary folder is, git looks no higher than it for a checkout.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    review = tmp_path / "not-a-checkout" / folder / "si-native-reviewer.md"
    review.parent.mkdir(parents=True)
    review.write_text(fill(SI, GOOD), encoding="utf-8")
    result = gate(runner, review)
    assert result.exit_code == 1, result.output
    assert "git rev-parse --show-toplevel failed in" in result.output
    assert "legesher-probe" in result.output
    assert "legesher-probe" not in shown_as_markdown(result.output)


@pytest.mark.parametrize(
    "name, said",
    [
        ("si-x.@legesher-probe", "no checker for a `.@legesher-probe` file"),
        ("si-x.`y@legesher-probe", "no checker for a ``.`y@legesher-probe`` file"),
        ("si-x", "no checker for this kind of file"),
    ],
)
def test_a_file_the_check_has_no_checker_for_is_named_inert(
    name: str, said: str, runner: CliRunner, repo: Path
) -> None:
    other = repo / "reviews" / "si" / name
    other.parent.mkdir(parents=True)
    other.write_text("x\n", encoding="utf-8")
    result = gate(runner, other)
    assert result.exit_code == 1 and f"{said} in this runner" in result.output
    assert "legesher-probe" not in shown_as_markdown(result.output)


#: What the import refuses before it reads the rows, by what is wrong:
#: ``(the file's bytes, whether the pull request lists it, what is said)``.
def refused_files() -> dict[str, tuple[bytes, bool, str]]:
    good = fill(SI, GOOD)
    first, rest = good.split("\n", 1)
    return {
        "a-file-the-pull-request-did-not-change": (
            good.encode("utf-8"),
            False,
            " is not one of the files pull request",
        ),
        "bytes-that-are-not-utf-8": (b"\xff\xfe", True, " at "),
        "no-metadata-line": (b"# a review\n", True, " line 1: the first line is not"),
        "a-code-the-registry-does-not-have": (
            (first.replace(" code=si ", " code=zz ") + "\n" + rest).encode("utf-8"),
            True,
            ": ",
        ),
        "a-version-the-pack-never-had": (
            (
                first.replace(f" pack_version={SI_VERSION} ", " pack_version=99.0.0 ")
                + "\n"
                + rest
            ).encode("utf-8"),
            True,
            ": the pin is not one this importer knows",
        ),
        "a-review-in-the-wrong-place": (
            good.encode("utf-8"),
            True,
            " refused, nothing imported",
        ),
    }


REFUSED_FILES = refused_files()


@pytest.mark.parametrize("what", REFUSED_FILES)
def test_the_import_names_the_path_it_refuses_inert(
    what: str, runner: CliRunner, repo: Path, db: Path, tmp_path: Path
) -> None:
    content, listed, said = REFUSED_FILES[what]
    relative = f"reviews/si/{PLANTED_FOLDER}/si-native-reviewer.md"
    base = git(repo, "rev-parse", "HEAD")
    review = repo / relative
    review.parent.mkdir(parents=True)
    review.write_bytes(content)
    git(repo, "add", relative)
    git(repo, "commit", "-q", "-m", "merge")
    payload = pull_request(
        merge_commit=git(repo, "rev-parse", "HEAD"),
        base=base,
        files=[relative] if listed else [],
    )
    pr = tmp_path / "pr.json"
    pr.write_text(json.dumps(payload), encoding="utf-8")
    result = runner.invoke(cli, import_args(review, pr, db))
    assert result.exit_code != 0
    assert f"``{relative}``{said}" in result.output
    assert "legesher-probe" not in shown_as_markdown(result.output)
