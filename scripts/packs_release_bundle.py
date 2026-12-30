#!/usr/bin/env python3
"""What a legesher-packs release shows in in-your-language (CORE-3106).

Each release of ``legesher-packs`` is shown in ``legesher/in-your-language``
by one pull request. This script builds what it carries, as a bundle:

* ``in-your-language/releases/legesher-packs-<version>.md``: the release
  note, with each word changed, added or removed, before and after.
* ``in-your-language/reference/<tag>.md``: every language's reference page,
  as the tree holds it at the release commit.
* ``PULL_REQUEST.md``: the title and the text of the pull request.
* ``bundle.json``: the record of the release and of every file above.

Subcommands: ``build`` in the release run, after ``release_packs.py words``;
``credit`` adds the list ``packs_release_credits.py`` wrote; ``check`` says
whether a bundle is the one its record names. ``.github/RELEASE_CHECKLIST.md``
walks the steps.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess  # nosec B404 - its error alone; the release script runs git
import sys
import unicodedata
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_packs as rp  # noqa: E402 - the release run's own constants and plan

#: The language registry's path in the repository.
REGISTRY = "libs/i18n/legesher_i18n/languages.json"

#: The repository the bundle is for, and where its files sit in the bundle.
HOME = "legesher/in-your-language"
FILES_DIR = "in-your-language"
RECORD = "bundle.json"
PULL_REQUEST = "PULL_REQUEST.md"

BUNDLE_FORMAT = 1
CREDITS_FORMAT = 1

#: The only files the bundle carries into in-your-language.
NOTE_PATH = re.compile(r"releases/legesher-packs-[0-9A-Za-z.]+\.md")
PAGE_PATH = re.compile(r"reference/[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\.md")
TAKEN = f"{HOME} takes release notes and reference pages only"

TAG = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
#: A GitHub login: letters, digits and single hyphens, never at either end.
HANDLE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
MAX_NAME = 100
#: The joiners some scripts need inside a word (Sinhala, Persian, Indic) and
#: the stroke that stretches an Arabic letter. Alone they are not a name.
NAME_FORMAT_CHARS = frozenset({"\u200c", "\u200d", "\u0640"})
#: The space between two parts of a name; Japanese writes U+3000.
NAME_SPACES = frozenset({" ", "\u3000"})
ASCII_PUNCTUATION = re.compile(r"([!-/:-@\[-`{-~])")

SECTION_NAMES = {
    "keywords": "keyword",
    "builtins": "builtin",
    "exceptions": "exception",
    "implicit_params": "implicit parameter",
}


class BundleRefused(SystemExit):
    """The bundle cannot be built or changed. Named apart from a crash."""

    def __init__(self, message: str) -> None:
        super().__init__(f"BUNDLE REFUSED: {message}")


class NotShowable(ValueError):
    """Why a name or a handle cannot be shown. It never holds the value."""


# -- what changed --------------------------------------------------------------


def _tier_key(tier: str) -> tuple[int, ...]:
    return tuple(int(part) for part in tier.split("."))


def word_changes(history: Any, before: str, after: str) -> dict[str, Any]:
    """Each word that differs between two releases of one pack.

    ``history`` is the pack's ``WordHistory``. A change is listed once, at the
    oldest Python tier it applies to: a later tier lists a term again only
    when that tier renders it differently. A tier the release before did not
    have is compared with the newest older tier it had, which is what that
    release served for the newer Python.
    """
    for release in (before, after):
        if release not in history:
            raise BundleRefused(
                f"the word history of {history.language} has no release {release}"
            )
    old_tiers = history.tiers(before)
    new_tiers = history.tiers(after)
    changes: list[dict[str, Any]] = []
    reported: dict[tuple[str, str], tuple[str | None, str | None]] = {}
    for tier in new_tiers:
        new = history.words(after, tier)
        served = [t for t in old_tiers if _tier_key(t) <= _tier_key(tier)]
        old = history.words(before, served[-1]) if served else None
        for section in SECTION_NAMES:
            new_words: dict[str, str] = getattr(new, section)
            old_words: dict[str, str] = getattr(old, section) if old else {}
            for term in sorted(set(new_words) | set(old_words)):
                pair = (old_words.get(term), new_words.get(term))
                key = (section, term)
                if pair[0] == pair[1]:
                    reported.pop(key, None)
                    continue
                if reported.get(key) == pair:
                    continue
                reported[key] = pair
                changes.append(
                    {
                        "python": tier,
                        "section": section,
                        "term": term,
                        "before": pair[0],
                        "after": pair[1],
                    }
                )
    return {
        "tiers_added": [t for t in new_tiers if t not in old_tiers],
        "tiers_removed": [t for t in old_tiers if t not in new_tiers],
        "changes": changes,
    }


def _registry(tag: str | None = None) -> dict[str, dict[str, Any]]:
    """The registry's languages: the tree's, or those of the release ``tag``."""
    if tag is None:
        text = (rp.REPO / REGISTRY).read_text(encoding="utf-8")
    else:
        try:
            text = rp.git("show", f"{tag}:{REGISTRY}")
        except subprocess.CalledProcessError:
            raise BundleRefused(
                f"the language registry cannot be read at {tag}"
            ) from None
    return json.loads(text)["languages"]


def _language(code: str, registry: dict[str, dict[str, Any]]) -> dict[str, str]:
    info = registry[code]
    tag = str(info["bcp47"])
    if not TAG.fullmatch(tag):
        raise BundleRefused(f"{code}: {tag!r} is not a language tag")
    return {"tag": tag, "name": str(info["name"]), "native": str(info["native"])}


def release_record(work: Path) -> dict[str, Any]:
    """What this release changed, read from the run's work folder.

    in-your-language shows the Python packs, so a pack for another programming
    language is not in the record. The release note of the package names it.
    """
    from legesher_i18n.word_history import WordHistory, WordHistoryError, history_path

    plan = rp.Plan.read(work)
    report = json.loads((work / "words.json").read_text(encoding="utf-8"))
    entries = {
        code: entry
        for code, entry in report["languages"].items()
        if rp.label_target(code) == rp.TARGET
    }
    removed = {c for c, e in entries.items() if e["words"] == "removed"}
    now = _registry()
    # A language leaves the registry with its pack, so a removed one is named
    # as the release before named it.
    before = _registry(f"{rp.TAG_PREFIX}{plan.baseline['version']}") if removed else {}
    languages: dict[str, dict[str, Any]] = {}
    for code, entry in sorted(entries.items()):
        state = entry["words"]
        registry = before if code in removed else now
        if code not in registry:
            release = "the release before" if code in removed else "the release"
            raise BundleRefused(
                f"{code} is in {release} and not in its language registry"
            )
        record: dict[str, Any] = {
            **_language(code, registry),
            "before": entry["before"],
            "release": entry["release"],
            "words": state,
            "tiers_added": [],
            "tiers_removed": [],
            "changes": [],
        }
        if state == "changed":
            try:
                history = WordHistory.load(
                    history_path(work / "history", code, rp.TARGET)
                )
            except WordHistoryError as error:
                raise BundleRefused(str(error)) from None
            record.update(word_changes(history, entry["before"], entry["release"]))
        languages[code] = record
    return {
        "format": BUNDLE_FORMAT,
        "package": rp.PACKAGE,
        "version": plan.version,
        "index": plan.index,
        "compared_with": report["baseline"],
        "first_release": plan.baseline["kind"] == rp.I18N_PACKAGE,
        "commit": plan.sha,
        "dataset": {
            "repository": rp.DATASET_REPO,
            "version": plan.dataset_version,
            "tag": plan.dataset_tag,
        },
        "target": rp.TARGET,
        "languages": languages,
        "credits": None,
    }


def reference_pages(record: dict[str, Any]) -> dict[str, bytes]:
    """Each language's reference page, keyed by its path in in-your-language."""
    pages: dict[str, bytes] = {}
    for code, entry in record["languages"].items():
        if entry["words"] == "removed":
            continue
        source = rp.PACK_TREE / record["target"] / code / "REFERENCE.md"
        if not source.is_file():
            raise BundleRefused(
                f"{code} has no REFERENCE.md in the tree; regenerate the reference pages"
            )
        path = f"reference/{entry['tag']}.md"
        if path in pages:
            raise BundleRefused(f"two languages share the tag {entry['tag']}")
        pages[path] = source.read_bytes()
    return pages


# -- credits -------------------------------------------------------------------


def _checked_name(name: Any) -> str:
    """A display name as the note shows it: composed, with no space around it."""
    from legesher_core.unicode_guard import scan_text

    if not isinstance(name, str):
        raise NotShowable("a name is text")
    text = unicodedata.normalize("NFC", name).strip()
    if not text or len(text) > MAX_NAME:
        raise NotShowable(f"a name is 1 to {MAX_NAME} characters")
    for ch in text:
        category = unicodedata.category(ch)
        if category in ("Cc", "Cs", "Co", "Cn", "Zl", "Zp") or (
            category == "Zs" and ch not in NAME_SPACES
        ):
            raise NotShowable(
                "a name holds no control character and no space but U+0020 and U+3000 "
                f"(found U+{ord(ch):04X})"
            )
    issues = scan_text(text, allowed_format_chars=NAME_FORMAT_CHARS)
    if issues:
        raise NotShowable(
            "a name holds no invisible or direction-changing character "
            f"(found {issues[0].codepoint})"
        )
    if not any(ch.isalnum() for ch in text if ch not in NAME_FORMAT_CHARS):
        raise NotShowable("a name holds at least one letter or number")
    if "@" in text or "://" in text:
        raise NotShowable("a name is not a handle, an address or a link")
    return text


def checked_person(person: Any) -> dict[str, str]:
    """A handle or a name as the note shows it, or ``NotShowable``."""
    if not isinstance(person, dict) or len(person) != 1:
        raise NotShowable("one of handle or name")
    ((kind, value),) = person.items()
    if kind == "name":
        return {"name": _checked_name(value)}
    if kind != "handle":
        raise NotShowable("one of handle or name")
    if not isinstance(value, str) or not HANDLE.fullmatch(value):
        raise NotShowable("not a GitHub handle")
    return {"handle": value}


def is_listed(person: dict[str, str], credited: list[dict[str, str]]) -> bool:
    """Whether a GitHub account is on the list already.

    GitHub reads a handle the same in any letter case. Two people can have
    the same name, so a name is never taken for one already listed.
    """
    handle = person.get("handle")
    return handle is not None and any(
        handle.lower() == other.get("handle", "").lower() for other in credited
    )


def read_credits(path: Path, record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The credit list for this release, checked before a name is printed.

    The file is written by ``packs_release_credits.py``. It lists, for a
    language whose words changed, who chose to be named and how many others
    reviewed.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BundleRefused(f"{path}: not a credit list ({error})") from None
    if not isinstance(data, dict) or set(data) != {
        "format",
        "package",
        "version",
        "languages",
    }:
        raise BundleRefused(
            f"{path}: a credit list holds exactly format, package, version and languages"
        )
    if data["format"] != CREDITS_FORMAT or data["package"] != rp.PACKAGE:
        raise BundleRefused(
            f"{path}: not a format {CREDITS_FORMAT} credit list of {rp.PACKAGE}"
        )
    if data["version"] != record["version"]:
        raise BundleRefused(
            f"{path}: credits {data['version']!r}, and the bundle is {record['version']}"
        )
    if not isinstance(data["languages"], dict):
        raise BundleRefused(f"{path}: languages is an object")
    credits: dict[str, dict[str, Any]] = {}
    for code, entry in data["languages"].items():
        language = record["languages"].get(code)
        if language is None or language["words"] != "changed":
            raise BundleRefused(
                f"{path}: {code} has no changed word in this release, so nobody is "
                "credited for it"
            )
        if not isinstance(entry, dict) or set(entry) != {"credited", "anonymous"}:
            raise BundleRefused(f"{path}: {code} holds exactly credited and anonymous")
        anonymous = entry["anonymous"]
        if (
            isinstance(anonymous, bool)
            or not isinstance(anonymous, int)
            or anonymous < 0
        ):
            raise BundleRefused(f"{path}: {code}.anonymous is a count")
        if not isinstance(entry["credited"], list):
            raise BundleRefused(f"{path}: {code}.credited is a list")
        credited: list[dict[str, str]] = []
        for index, person in enumerate(entry["credited"]):
            try:
                shown = checked_person(person)
            except NotShowable as reason:
                raise BundleRefused(
                    f"{path}: {code}.credited[{index}]: {reason}"
                ) from None
            if not is_listed(shown, credited):
                credited.append(shown)
        credited.sort(
            key=lambda p: unicodedata.normalize(
                "NFKC", next(iter(p.values()))
            ).casefold()
        )
        credits[code] = {"credited": credited, "anonymous": anonymous}
    return credits


# -- the text ------------------------------------------------------------------


def _code(text: str) -> str:
    """``text`` as a code span that is safe inside a table cell."""
    if any(unicodedata.category(ch) in ("Cc", "Zl", "Zp") for ch in text):
        raise BundleRefused(f"{text!r} holds a control character and is not a word")
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}".replace("|", "\\|")


def _person(person: dict[str, str]) -> str:
    if "handle" in person:
        handle = person["handle"]
        return f"[@{handle}](https://github.com/{handle})"
    return ASCII_PUNCTUATION.sub(r"\\\1", person["name"])


def _count(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def credit_line(entry: dict[str, Any] | None) -> str | None:
    """A language's "Reviewed by" line, or None when nobody reviewed."""
    if not entry:
        return None
    parts = [_person(person) for person in entry["credited"]]
    if entry["anonymous"]:
        parts.append(
            _count(entry["anonymous"], "anonymous reviewer", "anonymous reviewers")
        )
    if not parts:
        return None
    listed = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
    return f"Reviewed by: {listed}."


def _heading(entry: dict[str, Any], code: str) -> str:
    name = entry["name"]
    if entry["native"] not in (name, code):
        name += f" ({entry['native']})"
    return f"{name}, `{entry['tag']}`"


def _page_link(entry: dict[str, Any]) -> str:
    return f"[Reference page](../reference/{entry['tag']}.md)"


def render_note(record: dict[str, Any]) -> str:
    """The release note, as in-your-language shows it."""
    version = record["version"]
    dataset = record["dataset"]
    languages: dict[str, dict[str, Any]] = record["languages"]
    credits: dict[str, dict[str, Any]] = record["credits"] or {}
    by_state: dict[str, list[str]] = {
        state: [c for c, e in languages.items() if e["words"] == state]
        for state in ("changed", "added", "removed", "same")
    }
    renumbered = [
        code
        for code in by_state["same"]
        if languages[code]["before"] != languages[code]["release"]
    ]
    compared = (
        f"This is the first release of `{rp.PACKAGE}`. Its words are compared with "
        f"the packs inside {record['compared_with']}, which carried them before."
        if record["first_release"]
        else f"Its words are compared with {record['compared_with']}."
    )
    index = rp.INDEXES[record["index"]]
    revision = f"`{dataset['repository']}`"
    if index.name == "pypi":  # a rehearsal pushes no revision to link to
        revision = (
            f"[{revision}]({rp.HUB}/datasets/{dataset['repository']}"
            f"/tree/{dataset['tag']})"
        )
    lines = [
        f"# Language packs release {version}",
        "",
        f"`{rp.PACKAGE}` {version} carries every language's words for Legesher. "
        f"{compared}",
        "",
        f"- Package: [`{rp.PACKAGE}` {version}]({index.base}/project/{rp.PACKAGE}/{version}/)",
        f"- Dataset: {revision} {dataset['version']}, revision `{dataset['tag']}`",
        f"- Built from commit `{record['commit'][:12]}` of `legesher/legesher`",
        "",
        "| Languages | Count |",
        "| --- | --- |",
        f"| Words changed | {len(by_state['changed'])} |",
        f"| New | {len(by_state['added'])} |",
        f"| Removed | {len(by_state['removed'])} |",
        f"| Words unchanged | {len(by_state['same'])} |",
    ]

    if by_state["changed"]:
        lines += [
            "",
            "## Words that changed",
            "",
            "A change is listed once, at the oldest Python version it applies to.",
        ]
    for code in by_state["changed"]:
        entry = languages[code]
        lines += [
            "",
            f"### {_heading(entry, code)}",
            "",
            f"Pack release `{entry['before']}` to `{entry['release']}`. {_page_link(entry)}.",
        ]
        if entry["tiers_added"]:
            lines += ["", f"Now also covers Python {', '.join(entry['tiers_added'])}."]
        if entry["tiers_removed"]:
            lines += [
                "",
                f"No longer covers Python {', '.join(entry['tiers_removed'])}.",
            ]
        if entry["changes"]:
            lines += [
                "",
                "| Python | Kind | Term | Before | After |",
                "| --- | --- | --- | --- | --- |",
            ]
        for change in entry["changes"]:
            before = _code(change["before"]) if change["before"] is not None else "new"
            after = _code(change["after"]) if change["after"] is not None else "removed"
            lines.append(
                f"| {change['python']} | {SECTION_NAMES[change['section']]} | "
                f"{_code(change['term'])} | {before} | {after} |"
            )
        reviewed = credit_line(credits.get(code))
        if reviewed:
            lines += ["", reviewed]

    if by_state["added"]:
        lines += ["", "## New languages"]
    for code in by_state["added"]:
        entry = languages[code]
        lines += [
            "",
            f"### {_heading(entry, code)}",
            "",
            f"Pack release `{entry['release']}`. {_page_link(entry)}.",
        ]

    if by_state["removed"]:
        lines += ["", "## Removed languages", ""]
        lines += [
            f"- {_heading(languages[code], code)}: last pack release "
            f"`{languages[code]['before']}`"
            for code in by_state["removed"]
        ]

    if renumbered:
        lines += [
            "",
            "## Release numbers that moved with the same words",
            "",
            "These packs changed something other than a word, such as an error "
            "message or a note.",
            "",
        ]
        lines += [
            f"- {_heading(languages[code], code)}: `{languages[code]['before']}` to "
            f"`{languages[code]['release']}`"
            for code in renumbered
        ]

    lines += [
        "",
        "## How a word changes",
        "",
        "Words change through review. Copy your language's page from `reference/` "
        "to `reviews/`, mark what you would change, and open a pull request. The "
        "[reviewing guide](../REVIEWING.md) walks through each step.",
    ]
    if any(credit_line(entry) for entry in credits.values()):
        lines += [
            "",
            "Reviewers are named here only when they chose to be credited by their "
            "handle or by a name. Everyone else is counted. "
            "[Your contributions and your data](../CONTRIBUTOR_PRIVACY.md#credit) "
            "says how to change that choice.",
        ]
    return "\n".join(lines) + "\n"


def render_pull_request(record: dict[str, Any], pages: dict[str, bytes]) -> str:
    """The pull request's title on the first line, then its text."""
    version = record["version"]
    left = (
        f"reference/{entry['tag']}.md"
        for entry in record["languages"].values()
        if entry["words"] == "removed"
    )
    # A pack folder with a new name is a removed and a new language here, with
    # one page, which stays.
    removed = [f"`{page}`" for page in left if page not in pages]
    holds = (
        "each changed word before and after, by language."
        if any(entry["changes"] for entry in record["languages"].values())
        else "the release note. It lists no changed word."
    )
    lines = [
        f"docs(releases): {rp.PACKAGE} {version}",
        "",
        "## Summary",
        "",
        f"Adds the release note of `{rp.PACKAGE}` {version} and brings the reference "
        "pages to the words it ships.",
        "",
        "## Changes",
        "",
        f"- `releases/{rp.PACKAGE}-{version}.md`: {holds}",
        f"- `reference/`: {_count(len(pages), 'page', 'pages')} at this release.",
    ]
    if removed:
        lines.append(
            f"- Deleted, because the release no longer has the language: {', '.join(removed)}."
        )
    return "\n".join(lines) + "\n"


# -- the bundle ----------------------------------------------------------------


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_sha256(record: dict[str, Any]) -> str:
    """The checksum of what a record says, its own checksum left out."""
    said = {key: value for key, value in record.items() if key != "sha256"}
    return _sha256(json.dumps(said, sort_keys=True).encode("utf-8"))


def _is_taken(path: str) -> bool:
    """Whether a bundle may hold a file at ``path``."""
    inside = path.removeprefix(f"{FILES_DIR}/")
    return path == PULL_REQUEST or (
        inside != path
        and bool(NOTE_PATH.fullmatch(inside) or PAGE_PATH.fullmatch(inside))
    )


def _write(
    out: Path, record: dict[str, Any], pages: dict[str, bytes]
) -> dict[str, Any]:
    note = f"releases/{rp.PACKAGE}-{record['version']}.md"
    files: dict[str, bytes] = {
        f"{FILES_DIR}/{note}": render_note(record).encode("utf-8"),
        PULL_REQUEST: render_pull_request(record, pages).encode("utf-8"),
        **{f"{FILES_DIR}/{path}": data for path, data in pages.items()},
    }
    for path in files:
        if not _is_taken(path):
            raise BundleRefused(f"{path}: {TAKEN}")
    record = {**record, "files": {p: _sha256(d) for p, d in files.items()}}
    record["sha256"] = _record_sha256(record)
    for path, data in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (out / RECORD).write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return record


def build(work: Path, out: Path) -> dict[str, Any]:
    """Build the bundle of the release the run's work folder describes."""
    try:
        out.mkdir(parents=True, exist_ok=True)
        left_over = any(out.iterdir())
    except OSError as error:
        raise BundleRefused(
            f"{out} is not a folder to build in ({error.strerror})"
        ) from None
    if left_over:
        raise BundleRefused(f"{out} is not empty")
    record = release_record(work)
    return _write(out, record, reference_pages(record))


def check(bundle: Path) -> dict[str, Any]:
    """The record of a bundle whose files are the ones it names, and no others."""
    try:
        if (bundle / RECORD).is_symlink():
            raise ValueError("a link, not a file")
        record = json.loads((bundle / RECORD).read_text(encoding="utf-8"))
        if record["format"] != BUNDLE_FORMAT or record["package"] != rp.PACKAGE:
            raise ValueError(f"not a format {BUNDLE_FORMAT} bundle of {rp.PACKAGE}")
        if record["sha256"] != _record_sha256(record):
            raise ValueError("it changed after the bundle was built")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise BundleRefused(
            f"{bundle}: {RECORD} is not the record of a bundle ({error})"
        ) from None
    files: dict[str, str] = record["files"]
    found = {
        path.relative_to(bundle).as_posix()
        for path in bundle.rglob("*")
        if path.is_file() or path.is_symlink()
    } - {RECORD}
    problems = [f"{p}: not in the record" for p in sorted(found - set(files))]
    problems += [f"{p}: missing" for p in sorted(set(files) - found)]
    for path in sorted(found & set(files)):
        target = bundle / path
        if target.is_symlink():
            problems.append(f"{path}: a link, not a file")
        elif _sha256(target.read_bytes()) != files[path]:
            problems.append(f"{path}: not the file the record names")
        if not _is_taken(path):
            problems.append(f"{path}: {TAKEN}")
    if problems:
        raise BundleRefused(
            f"{bundle} is not the bundle its record names:\n  " + "\n  ".join(problems)
        )
    return record


def credit(bundle: Path, credits_file: Path) -> dict[str, Any]:
    """Add a credit list to a built bundle and write its note again."""
    record = check(bundle)
    record["credits"] = read_credits(credits_file, record)
    pages = {
        path.removeprefix(f"{FILES_DIR}/"): (bundle / path).read_bytes()
        for path in record.pop("files")
        if path.startswith(f"{FILES_DIR}/reference/")
    }
    return _write(bundle, record, pages)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--work", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("credit")
    c.add_argument("--bundle", type=Path, required=True)
    c.add_argument("--credits", type=Path, required=True)
    sub.add_parser("check").add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "build":
        record = build(args.work, args.out)
    elif args.command == "credit":
        record = credit(args.bundle, args.credits)
    else:
        record = check(args.bundle)
    states = [entry["words"] for entry in record["languages"].values()]
    print(
        f"{rp.PACKAGE} {record['version']} for {HOME}: {len(record['files'])} files; "
        f"{states.count('changed')} changed, {states.count('added')} new, "
        f"{states.count('removed')} removed, {states.count('same')} unchanged; "
        f"credits {'not added' if record['credits'] is None else 'added'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
