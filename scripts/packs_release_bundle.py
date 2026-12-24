#!/usr/bin/env python3
"""What a legesher-packs release sends to in-your-language (CORE-3106).

Language contributors take part in ``legesher/in-your-language``. That
repository holds no pack files and publishes nothing, so each release of
``legesher-packs`` is shown there by one pull request. This script builds
what that pull request carries, as a bundle:

* ``in-your-language/releases/legesher-packs-<version>.md``: the release
  note. For each language whose words changed, its release number before and
  after, and each word changed, added or removed with the old and the new
  rendering.
* ``in-your-language/reference/<tag>.md``: the generated reference page of
  every language, byte for byte as the tree holds it at the release commit.
* ``PULL_REQUEST.md``: the title and the text of the pull request.
* ``bundle.json``: the record. What changed, as data, and the checksum of
  every file above.

Nothing here pushes anywhere. The release run saves the bundle as a build
artifact, and a maintainer opens the pull request from it
(``.github/RELEASE_CHECKLIST.md``).

Subcommands:

* ``build``: in the release run, after ``release_packs.py words``. Reads the
  plan, the word comparison and the word history from the run's work folder,
  and the reference pages from the tree. It names nobody: the review store is
  not in the run.
* ``credit``: where the review store is. Adds the credit list that
  ``packs_release_credits.py`` wrote to a built bundle.
* ``check``: a bundle holds only release notes and reference pages, and each
  file is the one its record names.

Credit follows the contributor notice (``CONTRIBUTOR_PRIVACY.md``). A language
gets one "Reviewed by" line. It names only reviewers who chose to be credited
by their handle or by a name; every other reviewer is counted. No name is
written beside a word.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import release_packs as rp  # noqa: E402 - the release run's own constants and plan

REGISTRY = rp.REPO / "libs" / "i18n" / "legesher_i18n" / "languages.json"

#: The repository the bundle is for, and where its files sit in the bundle.
HOME = "legesher/in-your-language"
FILES_DIR = "in-your-language"
RECORD = "bundle.json"
PULL_REQUEST = "PULL_REQUEST.md"

BUNDLE_FORMAT = 1
CREDITS_FORMAT = 1

#: The only shapes a bundle file may have. in-your-language receives no pack
#: file and no workflow.
NOTE_PATH = re.compile(r"releases/legesher-packs-[0-9A-Za-z.]+\.md")
PAGE_PATH = re.compile(r"reference/[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\.md")

TAG = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
#: A GitHub login: letters, digits and single hyphens, never at either end.
HANDLE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
MAX_NAME = 100
#: Joiners that some scripts need inside a word (Sinhala, Persian, Indic).
NAME_FORMAT_CHARS = frozenset({"\u200c", "\u200d"})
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


def _registry() -> dict[str, dict[str, Any]]:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["languages"]


def _language(code: str, registry: dict[str, dict[str, Any]]) -> dict[str, str]:
    info = registry.get(code)
    if info is None:
        return {"tag": code, "name": code, "native": code}
    tag = str(info["bcp47"])
    if not TAG.fullmatch(tag):
        raise BundleRefused(f"{code}: {tag!r} is not a language tag")
    return {"tag": tag, "name": str(info["name"]), "native": str(info["native"])}


def release_record(work: Path) -> dict[str, Any]:
    """What this release changed, read from the run's work folder."""
    from legesher_i18n.word_history import WordHistory, WordHistoryError, history_path

    plan = rp.Plan.read(work)
    report = json.loads((work / "words.json").read_text(encoding="utf-8"))
    registry = _registry()
    languages: dict[str, dict[str, Any]] = {}
    for code, entry in sorted(report["languages"].items()):
        state = entry["words"]
        if state != "removed" and code not in registry:
            raise BundleRefused(
                f"{code} is in the release and not in the language registry"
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


def _checked_name(name: Any, where: str) -> str:
    """A display name fit to print, or a refusal that says why."""
    from legesher_core.unicode_guard import scan_text

    if not isinstance(name, str):
        raise BundleRefused(f"{where}: a name is text")
    text = unicodedata.normalize("NFC", name)
    if not text or text != text.strip() or len(text) > MAX_NAME:
        raise BundleRefused(
            f"{where}: a name is 1 to {MAX_NAME} characters with no space at either end"
        )
    for ch in text:
        category = unicodedata.category(ch)
        if category in ("Cc", "Cs", "Co", "Cn", "Zl", "Zp") or (
            category == "Zs" and ch != " "
        ):
            raise BundleRefused(
                f"{where}: a name holds no control character and no space but U+0020 "
                f"(found U+{ord(ch):04X})"
            )
    issues = scan_text(text, allowed_format_chars=NAME_FORMAT_CHARS)
    if issues:
        raise BundleRefused(
            f"{where}: a name holds no invisible or direction-changing character "
            f"(found {issues[0].codepoint})"
        )
    if "@" in text or "://" in text:
        raise BundleRefused(f"{where}: a name is not a handle, an address or a link")
    return text


def read_credits(path: Path, record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The credit list for this release, checked before a name is printed.

    The file is written by ``packs_release_credits.py`` from the review store.
    It lists, for a language, who chose to be named and how many others
    reviewed. It may only speak of a language whose words changed or that is
    new in this release.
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
    for code, entry in sorted(data["languages"].items()):
        language = record["languages"].get(code)
        if language is None or language["words"] not in ("changed", "added"):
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
            where = f"{path}: {code}.credited[{index}]"
            if not isinstance(person, dict) or len(person) != 1:
                raise BundleRefused(f"{where}: one of handle or name")
            ((kind, value),) = person.items()
            if kind == "handle":
                if not isinstance(value, str) or not HANDLE.fullmatch(value):
                    raise BundleRefused(f"{where}: {value!r} is not a GitHub handle")
                person = {"handle": value}
            elif kind == "name":
                person = {"name": _checked_name(value, where)}
            else:
                raise BundleRefused(f"{where}: one of handle or name")
            if person not in credited:
                credited.append(person)
        credited.sort(
            key=lambda p: (
                unicodedata.normalize("NFKC", next(iter(p.values()))).casefold(),
                next(iter(p)),
            )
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
    lines = [
        f"# Language packs release {version}",
        "",
        f"`{rp.PACKAGE}` {version} carries every language's words for Legesher. "
        f"{compared}",
        "",
        f"- Package: [`{rp.PACKAGE}` {version}](https://pypi.org/project/{rp.PACKAGE}/{version}/)",
        f"- Dataset: [`{dataset['repository']}`]({rp.HUB}/datasets/{dataset['repository']}"
        f"/tree/{dataset['tag']}) {dataset['version']}, revision `{dataset['tag']}`",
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
        reviewed = credit_line(credits.get(code))
        if reviewed:
            lines += ["", reviewed]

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
    if record["credits"] is not None:
        lines += [
            "",
            "Reviewers are named here only when they chose to be credited by their "
            "handle or by a name. Everyone else is counted. "
            "[Your contributions and your data](../CONTRIBUTOR_PRIVACY.md#credit) "
            "says how to change that choice.",
        ]
    return "\n".join(lines) + "\n"


def render_pull_request(record: dict[str, Any], pages: int) -> str:
    """The pull request's title on the first line, then its text."""
    version = record["version"]
    credits = record["credits"]
    if credits is None:
        credit = (
            "Not added. Before this pull request is opened, write the credit list "
            "with `scripts/packs_release_credits.py` and add it with "
            "`scripts/packs_release_bundle.py credit`."
        )
    else:
        named = sum(len(entry["credited"]) for entry in credits.values())
        anonymous = sum(entry["anonymous"] for entry in credits.values())
        credit = (
            f"Added from the review store: {_count(named, 'reviewer', 'reviewers')} "
            f"named by their own choice, {anonymous} counted without a name."
        )
    removed = [
        f"`reference/{entry['tag']}.md`"
        for entry in record["languages"].values()
        if entry["words"] == "removed"
    ]
    lines = [
        f"docs(releases): {rp.PACKAGE} {version}",
        "",
        "## What this adds",
        "",
        f"- `releases/{rp.PACKAGE}-{version}.md`: what changed in this release, "
        "language by language, with each changed word before and after.",
        f"- `reference/`: the {pages} reference pages as they stand at this release.",
    ]
    if removed:
        lines.append(
            f"- To delete by hand, for a language this release removed: {', '.join(removed)}."
        )
    lines += [
        "",
        "## Reviewer credits",
        "",
        credit,
        "",
        "## What this does not add",
        "",
        "No pack file and no workflow. The packs are built and published from "
        "`legesher/legesher`.",
    ]
    return "\n".join(lines) + "\n"


# -- the bundle ----------------------------------------------------------------


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(
    out: Path, record: dict[str, Any], pages: dict[str, bytes]
) -> dict[str, Any]:
    note = f"releases/{rp.PACKAGE}-{record['version']}.md"
    if not NOTE_PATH.fullmatch(note):
        raise BundleRefused(f"{record['version']!r} does not name a release note file")
    files: dict[str, bytes] = {
        f"{FILES_DIR}/{note}": render_note(record).encode("utf-8"),
        PULL_REQUEST: render_pull_request(record, len(pages)).encode("utf-8"),
    }
    for path, data in pages.items():
        if not PAGE_PATH.fullmatch(path):
            raise BundleRefused(f"{path} is not a reference page path")
        files[f"{FILES_DIR}/{path}"] = data
    record = {**record, "files": {p: _sha256(d) for p, d in sorted(files.items())}}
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
    if out.exists() and any(out.iterdir()):
        raise BundleRefused(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    record = release_record(work)
    return _write(out, record, reference_pages(record))


def check(bundle: Path) -> dict[str, Any]:
    """The record of a bundle whose files are the ones it names, and no others."""
    try:
        record = json.loads((bundle / RECORD).read_text(encoding="utf-8"))
        files: dict[str, str] = record["files"]
        if record["format"] != BUNDLE_FORMAT or record["package"] != rp.PACKAGE:
            raise ValueError(f"not a format {BUNDLE_FORMAT} bundle of {rp.PACKAGE}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise BundleRefused(f"{bundle} holds no bundle record ({error})") from None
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
        if path == PULL_REQUEST:
            continue
        inside = path.removeprefix(f"{FILES_DIR}/")
        if inside == path or not (
            NOTE_PATH.fullmatch(inside) or PAGE_PATH.fullmatch(inside)
        ):
            problems.append(
                f"{path}: {HOME} takes release notes and reference pages only"
            )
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
