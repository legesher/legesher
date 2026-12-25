"""What a legesher-packs release sends to in-your-language (CORE-3106).

``scripts/packs_release_bundle.py`` builds the bundle and
``scripts/packs_release_credits.py`` writes its credit list from the review
store. The fixture release here is built the way the run builds one: packs
copied from the tree, one word of one pack changed, the real history writer
and the real word comparison.

Languages and words are read from the tree and the registry. The pack whose
word changes is one whose own keywords carry combining marks.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "release-packs.yml"


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bundle = _load("packs_release_bundle")
credits = _load("packs_release_credits")
rp = bundle.rp

TREE = rp.PACK_TREE
TARGET = rp.TARGET
NUMBERS = rp.release_numbers(TREE)
REGISTRY = json.loads(bundle.REGISTRY.read_text(encoding="utf-8"))["languages"]
HOOK = rp.build_hook()
SHA = "a" * 40
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.MULTILINE)
MARKS = ("Mn", "Mc")


def _module(root: Path, code: str) -> Path:
    return root / TARGET / code / f"legesher_i18n_{TARGET}_{code}"


def _keywords(code: str) -> dict[str, str]:
    tier = _module(TREE, code) / "packs" / "3.10.yml"
    data = yaml.safe_load(tier.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in (data.get("keywords") or {}).items()}


def _has_mark(word: str) -> bool:
    return any(unicodedata.category(ch) in MARKS for ch in word)


def _pick(wanted, taken: set[str]) -> str:
    for code in NUMBERS:
        if code not in taken and code != "en" and wanted(code):
            taken.add(code)
            return code
    raise AssertionError("no pack in the tree fits the fixture")


_TAKEN: set[str] = set()
#: A pack whose own keywords carry combining marks: the one whose word changes.
MARKED = _pick(lambda c: any(_has_mark(w) for w in _keywords(c).values()), _TAKEN)
#: A pack whose page sits under a tag that is not its folder's name.
TAGGED = _pick(lambda c: REGISTRY[c]["bcp47"] != c, _TAKEN)
UNCHANGED = _pick(lambda c: True, _TAKEN)
RENUMBERED = _pick(lambda c: True, _TAKEN)
REMOVED = _pick(lambda c: True, _TAKEN)


def _earlier(number: str) -> str:
    x, y, z = (int(part) for part in number.split("."))
    return f"{x}.{y}.{z - 1}" if z else f"{x}.{y - 1}.999" if y else f"{x - 1}.999.999"


def _copy_pack(root: Path, code: str, *, earlier: bool = False) -> None:
    """One of the tree's packs under ``root``, with its reference page."""
    target = root / TARGET
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(TREE / TARGET / "version-index.yml", target)
    shutil.copytree(
        _module(TREE, code),
        _module(root, code),
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(TREE / TARGET / code / "REFERENCE.md", target / code)
    if earlier:
        init = _module(root, code) / "__init__.py"
        text, count = VERSION_LINE.subn(
            lambda m: f'__version__ = "{_earlier(m[1])}"',
            init.read_text(encoding="utf-8"),
        )
        assert count == 1
        init.write_text(text, encoding="utf-8")


def _change_a_word(root: Path, code: str) -> tuple[str, str, str]:
    """Lengthen one marked keyword of ``code`` by one of its own marked
    letters. Returns the term, the word before and the word after."""
    tier = _module(root, code) / "packs" / "3.10.yml"
    data = yaml.safe_load(tier.read_text(encoding="utf-8"))
    term = next(t for t in sorted(data["keywords"]) if _has_mark(data["keywords"][t]))
    old = data["keywords"][term]
    at = next(i for i, ch in enumerate(old) if unicodedata.category(ch) in MARKS)
    new = unicodedata.normalize("NFC", old + old[at - 1 : at + 1])
    assert new != old and new not in data["keywords"].values()
    data["keywords"][term] = new
    tier.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return term, unicodedata.normalize("NFC", old), new


def _plan_file(work: Path, **fields: Any) -> None:
    base = {
        "index": "pypi",
        "ref": "main",
        "sha": SHA,
        "version": "0.2.0",
        "tag": "legesher-packs-v0.2.0",
        "tag_package": True,
        "previous": "0.1.0",
        "publish_package": True,
        "dataset_version": "0.7.0",
        "dataset_tag": "language-packs-v0.7.0",
        "dataset_on_hub": "0.6.0",
        "push_dataset": True,
        "tag_dataset": True,
        "baseline": {
            "kind": rp.PACKAGE,
            "version": "0.1.0",
            "dir": str(work / "previous"),
        },
        "migration_checks": "pass",
        "notes": [],
    }
    base.update(fields)
    work.mkdir(parents=True, exist_ok=True)
    (work / "plan.json").write_text(json.dumps(base), encoding="utf-8")


@pytest.fixture(scope="module")
def release(tmp_path_factory) -> SimpleNamespace:
    """A release after 0.1.0: one changed word in the marked pack, one pack
    whose number moved with the same words, one new pack, one removed pack
    and one pack left alone. Built with the run's own writer and comparison."""
    root = tmp_path_factory.mktemp("release")
    before, now, work = root / "before", root / "tree", root / "work"
    _copy_pack(before, UNCHANGED)
    _copy_pack(before, MARKED, earlier=True)
    _copy_pack(before, RENUMBERED, earlier=True)
    _copy_pack(before, REMOVED)
    for code in (UNCHANGED, MARKED, RENUMBERED, TAGGED):
        _copy_pack(now, code)
    term, old, new = _change_a_word(now, MARKED)

    _plan_file(work)
    previous = work / "previous"
    rp.write_history(before, previous / "history", None)
    (previous / "manifest.json").write_text(
        json.dumps(
            {
                "format": HOOK.MANIFEST_FORMAT,
                "languages": {TARGET: rp.release_numbers(before)},
            }
        ),
        encoding="utf-8",
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rp, "PACK_TREE", now)
        rp.words(work)
        record = bundle.build(work, root / "bundle")
    return SimpleNamespace(
        work=work,
        tree=now,
        bundle=root / "bundle",
        record=record,
        term=term,
        old=old,
        new=new,
    )


def _note(directory: Path, version: str = "0.2.0") -> str:
    path = directory / bundle.FILES_DIR / "releases" / f"legesher-packs-{version}.md"
    return path.read_text(encoding="utf-8")


def _section(note: str, code: str) -> str:
    """The part of a note under one language's heading."""
    start = note.index(f"`{REGISTRY[code]['bcp47']}`\n")
    following = re.search(r"^##", note[start:], re.MULTILINE)
    return note[start : start + following.start()] if following else note[start:]


# -- the release note ----------------------------------------------------------


def test_the_note_lists_the_changed_word_before_and_after(release):
    entry = release.record["languages"][MARKED]
    assert entry["changes"] == [
        {
            "python": "3.10",
            "section": "keywords",
            "term": release.term,
            "before": release.old,
            "after": release.new,
        }
    ]
    assert _has_mark(release.old) and _has_mark(release.new)
    section = _section(_note(release.bundle), MARKED)
    assert (
        f"| 3.10 | keyword | `{release.term}` | `{release.old}` | `{release.new}` |"
        in section
    )
    assert (
        f"Pack release `{_earlier(NUMBERS[MARKED])}` to `{NUMBERS[MARKED]}`." in section
    )
    # Byte for byte, and composed.
    note = (
        release.bundle / bundle.FILES_DIR / "releases" / "legesher-packs-0.2.0.md"
    ).read_bytes()
    assert release.new.encode("utf-8") in note
    assert unicodedata.is_normalized("NFC", note.decode("utf-8"))


def test_each_language_is_listed_under_what_happened_to_it(release):
    note = _note(release.bundle)
    states = {c: e["words"] for c, e in release.record["languages"].items()}
    assert states == {
        MARKED: "changed",
        TAGGED: "added",
        UNCHANGED: "same",
        RENUMBERED: "same",
        REMOVED: "removed",
    }
    for heading, code in (
        ("## Words that changed", MARKED),
        ("## New languages", TAGGED),
        ("## Removed languages", REMOVED),
        ("## Release numbers that moved with the same words", RENUMBERED),
    ):
        start = note.index(heading)
        end = note.index("\n## ", start + 1)
        assert f"`{REGISTRY[code]['bcp47']}`" in note[start:end], heading
    assert REGISTRY[UNCHANGED]["name"] not in note
    for row in (
        "| Words changed | 1 |",
        "| New | 1 |",
        "| Removed | 1 |",
        "| Words unchanged | 2 |",
    ):
        assert row in note
    assert "`legesher-packs` 0.2.0" in note and "legesher-packs 0.1.0" in note
    assert "language-packs-v0.7.0" in note


def test_the_first_release_says_what_it_is_compared_with(release, tmp_path):
    record = json.loads(json.dumps(release.record))
    record.update(first_release=True, compared_with="legesher-i18n 9.9.9")
    note = bundle.render_note(record)
    assert "This is the first release of `legesher-packs`" in note
    assert "the packs inside legesher-i18n 9.9.9" in note


# -- the reference pages -------------------------------------------------------


def test_each_page_is_the_trees_bytes_under_the_languages_tag(release):
    pages = release.bundle / bundle.FILES_DIR / "reference"
    for code in (MARKED, TAGGED, UNCHANGED, RENUMBERED):
        page = pages / f"{REGISTRY[code]['bcp47']}.md"
        assert page.is_file(), f"{code}: no page at reference/{page.name}"
        assert (
            page.read_bytes()
            == (release.tree / TARGET / code / "REFERENCE.md").read_bytes()
        ), code
    assert REGISTRY[TAGGED]["bcp47"] != TAGGED
    assert not (pages / f"{TAGGED}.md").exists()
    assert not (pages / f"{REGISTRY[REMOVED]['bcp47']}.md").exists()
    assert sorted(p.name for p in pages.iterdir()) == sorted(
        f"{REGISTRY[c]['bcp47']}.md" for c in (MARKED, TAGGED, UNCHANGED, RENUMBERED)
    )
    text = (release.bundle / bundle.PULL_REQUEST).read_text(encoding="utf-8")
    assert f"`reference/{REGISTRY[REMOVED]['bcp47']}.md`" in text


def test_the_pull_request_text_says_what_it_changes(release):
    """The text is public: what changes, and nothing about how it was made."""
    removed = f"reference/{REGISTRY[REMOVED]['bcp47']}.md"
    assert (release.bundle / bundle.PULL_REQUEST).read_text(encoding="utf-8") == (
        "docs(releases): legesher-packs 0.2.0\n"
        "\n"
        "## Summary\n"
        "\n"
        "Adds the release note of `legesher-packs` 0.2.0 and brings the reference "
        "pages to the words it ships.\n"
        "\n"
        "## Changes\n"
        "\n"
        "- `releases/legesher-packs-0.2.0.md`: each changed word before and after, "
        "by language.\n"
        "- `reference/`: 4 pages at this release.\n"
        "- Deleted, because the release no longer has the language: "
        f"`{removed}`.\n"
    )


@pytest.fixture(scope="module")
def whole_tree(tmp_path_factory) -> Path:
    """The bundle of a release of the tree itself in which no word moved."""
    root = tmp_path_factory.mktemp("whole")
    work = root / "work"
    _plan_file(work)
    (work / "words.json").write_text(
        json.dumps(
            {
                "baseline": "legesher-packs 0.1.0",
                "languages": {
                    code: {"release": number, "before": number, "words": "same"}
                    for code, number in NUMBERS.items()
                },
            }
        ),
        encoding="utf-8",
    )
    bundle.build(work, root / "bundle")
    return root / "bundle"


@pytest.mark.parametrize("code", sorted(NUMBERS))
def test_the_trees_own_page_ships_for_every_pack(whole_tree, code):
    page = whole_tree / bundle.FILES_DIR / "reference" / f"{REGISTRY[code]['bcp47']}.md"
    assert page.is_file(), f"{code}: no page at reference/{page.name}"
    assert page.read_bytes() == (TREE / TARGET / code / "REFERENCE.md").read_bytes()


def test_the_trees_bundle_holds_one_page_for_each_pack_and_one_note(whole_tree):
    record = bundle.check(whole_tree)
    assert len(record["files"]) == len(NUMBERS) + 2
    note = _note(whole_tree)
    assert f"| Words unchanged | {len(NUMBERS)} |" in note
    assert "## Words that changed" not in note


# -- what a bundle may hold ----------------------------------------------------


def test_a_bundle_holds_release_notes_and_reference_pages_and_nothing_else(release):
    record = bundle.check(release.bundle)
    inside = [p for p in record["files"] if p != bundle.PULL_REQUEST]
    assert inside and all(p.startswith(f"{bundle.FILES_DIR}/") for p in inside)
    for path in inside:
        rest = path.removeprefix(f"{bundle.FILES_DIR}/")
        assert bundle.NOTE_PATH.fullmatch(rest) or bundle.PAGE_PATH.fullmatch(rest)
        assert not path.endswith((".yml", ".yaml")) and ".github" not in path


def _copy(release, tmp_path: Path) -> Path:
    copy = tmp_path / "bundle"
    shutil.copytree(release.bundle, copy)
    return copy


@pytest.mark.parametrize(
    "path",
    [
        f"in-your-language/packs/{MARKED}.yml",
        "in-your-language/.github/workflows/publish.yml",
        "in-your-language/reference/../../outside.md",
        "notes.md",
    ],
)
def test_a_file_in_your_language_does_not_take_is_refused(release, tmp_path, path):
    copy = _copy(release, tmp_path)
    record = json.loads((copy / bundle.RECORD).read_text(encoding="utf-8"))
    target = copy / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x\n", encoding="utf-8")
    # Unrecorded, it is refused by name.
    with pytest.raises(bundle.BundleRefused, match="not in the record"):
        bundle.check(copy)
    # Recorded, its shape is refused.
    record["files"][path] = hashlib.sha256(b"x\n").hexdigest()
    (copy / bundle.RECORD).write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(bundle.BundleRefused) as refused:
        bundle.check(copy)
    assert "release notes and reference pages only" in str(
        refused.value
    ) or "not in the record" in str(refused.value)


def test_a_changed_or_missing_file_is_refused_by_name(release, tmp_path):
    copy = _copy(release, tmp_path)
    page = f"{bundle.FILES_DIR}/reference/{REGISTRY[MARKED]['bcp47']}.md"
    (copy / page).write_text("another page\n", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match=re.escape(page)):
        bundle.check(copy)
    (copy / page).unlink()
    with pytest.raises(bundle.BundleRefused, match=f"{re.escape(page)}: missing"):
        bundle.check(copy)


def test_a_link_in_place_of_a_file_is_refused(release, tmp_path):
    copy = _copy(release, tmp_path)
    page = copy / bundle.FILES_DIR / "reference" / f"{REGISTRY[MARKED]['bcp47']}.md"
    kept = tmp_path / "kept.md"
    shutil.move(page, kept)
    try:
        page.symlink_to(kept)
    except OSError:
        pytest.skip("this platform does not make symbolic links")
    with pytest.raises(bundle.BundleRefused, match="a link, not a file"):
        bundle.check(copy)


def test_a_bundle_is_not_built_over_another(release, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "left-over.md").write_text("x", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="is not empty"):
        bundle.build(release.work, out)


def test_a_pack_without_its_reference_page_is_refused(release, tmp_path, monkeypatch):
    tree = tmp_path / "tree"
    shutil.copytree(release.tree, tree)
    (tree / TARGET / TAGGED / "REFERENCE.md").unlink()
    monkeypatch.setattr(rp, "PACK_TREE", tree)
    with pytest.raises(bundle.BundleRefused, match=f"{TAGGED} has no REFERENCE.md"):
        bundle.build(release.work, tmp_path / "out")


def test_a_language_outside_the_registry_is_refused(release, tmp_path, monkeypatch):
    registry = tmp_path / "languages.json"
    kept = {c: v for c, v in REGISTRY.items() if c != TAGGED}
    registry.write_text(json.dumps({"languages": kept}), encoding="utf-8")
    monkeypatch.setattr(bundle, "REGISTRY", registry)
    monkeypatch.setattr(rp, "PACK_TREE", release.tree)
    with pytest.raises(bundle.BundleRefused, match=f"{TAGGED} is in the release"):
        bundle.build(release.work, tmp_path / "out")


# -- which words count as changed ----------------------------------------------


def _history(language: str, releases: dict[str, dict]) -> Any:
    from legesher_i18n import word_history

    history = word_history.new_history(language)
    for number, tiers in releases.items():
        words = {
            tier: {s: dict(sections.get(s, {})) for s in word_history.WORD_SECTIONS}
            for tier, sections in tiers.items()
        }
        history = word_history.add_release(history, number, words)
    return word_history.WordHistory(history, "<test>")


#: Words in scripts whose letters combine, as the localizer would carry them.
SCRIPT_WORDS = {
    "Devanagari": ("यदि", "अगर्"),
    "Sinhala with a joiner": ("ශ්‍රී", "ක්‍රම"),
    "pointed Hebrew": ("אִם", "כַּאֲשֶׁר"),
    "vocalised Arabic": ("إِذَا", "لَوْ"),
    "Thai": ("ถ้า", "เมื่อ"),
    "CJK": ("如果", "假如"),
}


@pytest.mark.parametrize("script", sorted(SCRIPT_WORDS))
def test_a_changed_word_keeps_its_letters_in_every_script(script):
    old, new = (unicodedata.normalize("NFC", w) for w in SCRIPT_WORDS[script])
    history = _history(
        "xx",
        {
            "0.0.1": {"3.10": {"keywords": {"if": old}}},
            "0.0.2": {"3.10": {"keywords": {"if": new}}},
        },
    )
    found = bundle.word_changes(history, "0.0.1", "0.0.2")
    assert found["changes"] == [
        {
            "python": "3.10",
            "section": "keywords",
            "term": "if",
            "before": old,
            "after": new,
        }
    ]
    row = f"| `if` | {bundle._code(old)} | {bundle._code(new)} |"
    assert old.encode("utf-8") in row.encode("utf-8")
    assert new.encode("utf-8") in row.encode("utf-8")


def test_a_change_is_listed_once_at_its_oldest_tier():
    before = {
        "3.10": {"keywords": {"if": "ถ้า", "in": "ใน"}},
        "3.11": {"keywords": {"if": "ถ้า", "in": "ใน", "except*": "ยกเว้น*"}},
    }
    after = {
        "3.10": {"keywords": {"if": "เมื่อ", "in": "ใน"}},
        "3.11": {"keywords": {"if": "เมื่อ", "in": "ใน", "except*": "เว้นแต่*"}},
    }
    found = bundle.word_changes(
        _history("th", {"0.0.1": before, "0.0.2": after}), "0.0.1", "0.0.2"
    )
    assert [(c["python"], c["term"]) for c in found["changes"]] == [
        ("3.10", "if"),
        ("3.11", "except*"),
    ]
    assert found["tiers_added"] == found["tiers_removed"] == []


def test_a_later_tier_that_spells_a_term_another_way_is_listed_again():
    before = {
        "3.10": {"keywords": {"if": "ถ้า"}},
        "3.11": {"keywords": {"if": "ถ้า"}},
    }
    after = {
        "3.10": {"keywords": {"if": "เมื่อ"}},
        "3.11": {"keywords": {"if": "หาก"}},
    }
    found = bundle.word_changes(
        _history("th", {"0.0.1": before, "0.0.2": after}), "0.0.1", "0.0.2"
    )
    assert [(c["python"], c["before"], c["after"]) for c in found["changes"]] == [
        ("3.10", "ถ้า", "เมื่อ"),
        ("3.11", "ถ้า", "หาก"),
    ]


def test_a_new_tier_is_compared_with_the_newest_tier_before_it():
    before = {"3.10": {"keywords": {"if": "如果"}, "builtins": {"len": "长度"}}}
    after = {
        "3.10": {"keywords": {"if": "如果"}, "builtins": {"len": "长度"}},
        "3.11": {
            "keywords": {"if": "如果", "except*": "除了*"},
            "builtins": {"len": "长度"},
        },
    }
    found = bundle.word_changes(
        _history("zh", {"0.0.1": before, "0.0.2": after}), "0.0.1", "0.0.2"
    )
    assert found["tiers_added"] == ["3.11"]
    assert found["changes"] == [
        {
            "python": "3.11",
            "section": "keywords",
            "term": "except*",
            "before": None,
            "after": "除了*",
        }
    ]


def test_a_term_a_release_no_longer_has_is_listed_as_removed():
    history = _history(
        "he",
        {
            "0.0.1": {"3.10": {"builtins": {"len": "אֹרֶךְ", "abs": "מֻחְלָט"}}},
            "0.0.2": {"3.10": {"builtins": {"len": "אֹרֶךְ"}}},
        },
    )
    (change,) = bundle.word_changes(history, "0.0.1", "0.0.2")["changes"]
    assert (change["term"], change["after"]) == ("abs", None)
    record = {
        "version": "0.2.0",
        "compared_with": "legesher-packs 0.1.0",
        "first_release": False,
        "commit": SHA,
        "dataset": {"repository": rp.DATASET_REPO, "version": "0.7.0", "tag": "t"},
        "credits": None,
        "languages": {
            "he": {
                "tag": "he",
                "name": "Hebrew",
                "native": "עברית",
                "before": "0.0.1",
                "release": "0.0.2",
                "words": "changed",
                "tiers_added": [],
                "tiers_removed": [],
                "changes": [change],
            }
        },
    }
    assert "| 3.10 | builtin | `abs` | `מֻחְלָט` | removed |" in bundle.render_note(record)


def test_a_history_without_the_release_before_is_refused():
    history = _history("th", {"0.0.2": {"3.10": {"keywords": {"if": "ถ้า"}}}})
    with pytest.raises(bundle.BundleRefused, match="has no release 0.0.1"):
        bundle.word_changes(history, "0.0.1", "0.0.2")


@pytest.mark.parametrize(
    ("word", "cell"),
    [
        ("a|b", "`a\\|b`"),
        ("a`b", "``a`b``"),
        ("`a", "`` `a ``"),
    ],
)
def test_a_word_cannot_break_out_of_its_table_cell(word, cell):
    assert bundle._code(word) == cell


def test_a_word_with_a_line_break_is_refused():
    with pytest.raises(bundle.BundleRefused, match="control character"):
        bundle._code("a\nb")


# -- credits -------------------------------------------------------------------


def test_a_built_bundle_names_nobody(release):
    assert release.record["credits"] is None
    assert "Reviewed by" not in _note(release.bundle)
    assert "Reviewers are named here" not in _note(release.bundle)


#: Reviewers of the fixture's changed word. ``public`` is what the note may
#: show; a reviewer without it is counted and never named.
HANDLE = "saanvi-reviews"
NAME = unicodedata.normalize("NFC", "सान्वी क़ुरैशी")
SECRETS = (
    "no-choice-login",
    "नाम वापस लिया",
    "withdrawn-login",
    "retracted-login",
    "other-word-login",
    "unconsented-login",
    "private@example.org",
)


def _cid(n: int) -> str:
    return f"c_{n:016x}"


def _review_store(path: Path, tag: str, term: str, word: str, other: str) -> None:
    """A review store in which the changed word has six reviewers."""
    from legesher_i18n.db import schema_v2

    conn = sqlite3.connect(path)
    schema_v2.apply_schema_v2(conn)
    language = tag.split("-")[0]
    script = tag.split("-")[1] if "-" in tag else None
    conn.execute(
        "INSERT OR IGNORE INTO programming_languages(code, name) VALUES ('python', 'Python')"
    )
    conn.execute(
        "INSERT OR IGNORE INTO locales(tag, language_subtag, script_subtag, name, native_name)"
        " VALUES (?, ?, ?, 'Fixture', 'Fixture')",
        (tag, language, script),
    )
    conn.execute(
        "INSERT INTO concepts(slug, definition_en, category) VALUES ('fixture-term', 'A term.', 'keyword')"
    )
    concept = conn.execute("SELECT id FROM concepts").fetchone()[0]
    conn.execute(
        "INSERT INTO terms(concept_id, programming_language, name, category) VALUES (?, 'python', ?, 'keyword')",
        (concept, term),
    )
    chosen, rejected = "opt_" + "1" * 24, "opt_" + "2" * 24
    for uid, surface in ((chosen, word), (rejected, other)):
        conn.execute(
            "INSERT INTO options(uid, concept_id, locale, programming_language, surface_form)"
            " VALUES (?, ?, ?, 'python', ?)",
            (uid, concept, tag, surface),
        )
    people = {
        1: ("handle", HANDLE, None, 1, None),  # offered the word; named by handle
        2: ("name", None, NAME, 1, None),  # endorsed it; named by a name
        3: (None, None, None, 0, None),  # endorsed it; no recorded choice
        4: ("name", None, SECRETS[1], 1, "2026-11-01"),  # endorsed it; withdrew
        5: ("handle", SECRETS[3], None, 1, None),  # retracted the endorsement
        6: ("handle", SECRETS[4], None, 1, None),  # endorsed the other word
        7: ("handle", SECRETS[5], None, 0, None),  # a handle with no consent
    }
    for n, (preference, handle, name, consent, withdrawn) in people.items():
        conn.execute("INSERT INTO contributors(id) VALUES (?)", (_cid(n),))
        if n == 3:
            continue
        conn.execute(
            "INSERT INTO contributor_identities(contributor_id, source_key, display_name,"
            " github_handle, contact, consent_public_credit, credit_preference, withdrawn_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                _cid(n),
                SECRETS[0] if n == 2 else f"login-{n}",
                name,
                handle,
                SECRETS[6],
                consent,
                preference,
                withdrawn,
            ),
        )
    conn.execute(
        "INSERT INTO option_provenance(option_uid, source, contributor_id) VALUES (?, 'community', ?)",
        (chosen, _cid(1)),
    )
    endorsements = [
        (chosen, 1, None),
        (chosen, 2, None),
        (chosen, 3, None),
        (chosen, 4, None),
        (chosen, 5, "2026-11-02"),
        (rejected, 6, None),
        (chosen, 7, None),
    ]
    for index, (option, n, retracted) in enumerate(endorsements):
        conn.execute(
            "INSERT INTO endorsements(uid, option_uid, contributor_id, method,"
            " rung_at_endorsement, retracted_at) VALUES (?, ?, ?, 'github', 'contributor', ?)",
            (f"end_{index:024x}", option, _cid(n), retracted),
        )
    conn.commit()
    conn.close()


@pytest.fixture
def credited(release, tmp_path) -> SimpleNamespace:
    """The fixture release's bundle with the credit list from a review store."""
    copy = _copy(release, tmp_path)
    store = tmp_path / "translations_v2.db"
    _review_store(
        store,
        REGISTRY[MARKED]["bcp47"],
        release.term,
        release.new,
        other=release.new + "x",
    )
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    listed = tmp_path / "credits.json"
    assert (
        credits.main(["--bundle", str(copy), "--db", str(store), "--out", str(listed)])
        == 0
    )
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before, "the store changed"
    record = bundle.credit(copy, listed)
    return SimpleNamespace(bundle=copy, listed=listed, record=record)


def test_a_reviewer_is_named_only_by_their_own_choice(credited):
    """One changed word, a reviewer with a public credit and one with none."""
    entry = json.loads(credited.listed.read_text(encoding="utf-8"))["languages"]
    assert entry == {
        MARKED: {
            "credited": [{"handle": HANDLE}, {"name": NAME}],
            "anonymous": 3,
        }
    }
    section = _section(_note(credited.bundle), MARKED)
    assert (
        f"Reviewed by: {NAME}, [@{HANDLE}](https://github.com/{HANDLE}) "
        "and 3 anonymous reviewers."
        in section
        or f"Reviewed by: [@{HANDLE}](https://github.com/{HANDLE}), {NAME} "
        "and 3 anonymous reviewers."
        in section
    )
    assert _note(credited.bundle).count("Reviewed by:") == 1
    assert _has_mark(NAME) and NAME.encode("utf-8") in section.encode("utf-8")


def test_nobody_without_a_public_credit_appears_anywhere(credited):
    texts = {
        path: path.read_text(encoding="utf-8")
        for path in [credited.listed, *credited.bundle.rglob("*")]
        if path.is_file()
    }
    assert len(texts) > 4
    for path, text in texts.items():
        for secret in SECRETS:
            assert secret not in text, f"{secret} is in {path.name}"
        assert not re.search(r"\bc_[0-9a-f]{16}\b", text), f"an id is in {path.name}"


def test_no_name_stands_beside_a_word(credited):
    note = _note(credited.bundle)
    rows = [line for line in note.splitlines() if line.startswith("|")]
    assert any(
        credited.record["languages"][MARKED]["changes"][0]["term"] in r for r in rows
    )
    for row in rows:
        assert HANDLE not in row and NAME not in row
    record_text = (credited.bundle / bundle.RECORD).read_text(encoding="utf-8")
    for change in json.loads(record_text)["languages"][MARKED]["changes"]:
        assert set(change) == {"python", "section", "term", "before", "after"}


def test_the_pull_request_text_names_no_reviewer(release, credited):
    text = (credited.bundle / bundle.PULL_REQUEST).read_text(encoding="utf-8")
    assert text == (release.bundle / bundle.PULL_REQUEST).read_text(encoding="utf-8")
    assert HANDLE not in text and NAME not in text and "@" not in text
    assert text.splitlines()[0] == "docs(releases): legesher-packs 0.2.0"
    assert bundle.check(credited.bundle)["credits"] is not None


def test_one_account_is_listed_once_and_two_people_with_one_name_twice(
    release, tmp_path
):
    """A handle in another letter case is the same account; a name is not proof."""
    store = tmp_path / "v2.db"
    tag = REGISTRY[MARKED]["bcp47"]
    _review_store(store, tag, release.term, release.new, other="x")
    conn = sqlite3.connect(store)
    option = conn.execute(
        "SELECT uid FROM options WHERE surface_form = ?", (release.new,)
    ).fetchone()[0]
    for n, handle, name, preference in (
        (8, HANDLE.upper(), None, "handle"),
        (9, None, NAME, "name"),
    ):
        conn.execute("INSERT INTO contributors(id) VALUES (?)", (_cid(n),))
        conn.execute(
            "INSERT INTO contributor_identities(contributor_id, source_key, display_name,"
            " github_handle, consent_public_credit, credit_preference)"
            " VALUES (?, ?, ?, ?, 1, ?)",
            (_cid(n), f"login-{n}", name, handle, preference),
        )
        conn.execute(
            "INSERT INTO endorsements(uid, option_uid, contributor_id, method,"
            " rung_at_endorsement) VALUES (?, ?, ?, 'github', 'contributor')",
            (f"end_{n:024x}", option, _cid(n)),
        )
    conn.commit()
    conn.close()
    conn = credits._open(store)
    try:
        entry = credits.credits_for(release.record, conn)["languages"][MARKED]
    finally:
        conn.close()
    assert entry == {
        "credited": [{"handle": HANDLE}, {"name": NAME}, {"name": NAME}],
        "anonymous": 3,
    }


def test_a_word_stored_in_another_case_or_form_is_the_same_word(release, tmp_path):
    store = tmp_path / "v2.db"
    _review_store(store, "tr", "if", "ＥĞER", other="x")
    conn = credits._open(store)
    try:
        assert credits.reviewers_of(conn, "python", "tr", "if", "eğer") == {
            _cid(n) for n in (1, 2, 3, 4, 7)
        }
        assert credits.reviewers_of(conn, "python", "tr", "if", "eger") == set()
        assert credits.reviewers_of(conn, "python", "de", "if", "eğer") == set()
    finally:
        conn.close()


def test_a_word_offered_in_the_parent_locale_counts_for_the_language(tmp_path):
    store = tmp_path / "v2.db"
    _review_store(store, "zh", "if", "如果", other="假如")
    conn = sqlite3.connect(store)
    conn.execute(
        "INSERT INTO locales(tag, parent_tag, language_subtag, script_subtag, name, native_name)"
        " VALUES ('zh-Hans', 'zh', 'zh', 'Hans', 'Fixture', 'Fixture')"
    )
    conn.commit()
    conn.close()
    conn = credits._open(store)
    try:
        assert len(credits.reviewers_of(conn, "python", "zh-Hans", "if", "如果")) == 5
    finally:
        conn.close()


def test_the_review_store_is_opened_so_that_nothing_can_write_it(tmp_path):
    store = tmp_path / "v2.db"
    _review_store(store, "th", "if", "ถ้า", other="หาก")
    conn = credits._open(store)
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM endorsements")
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("CREATE TABLE left_behind(x)")
    finally:
        conn.close()


def test_the_credit_list_is_never_written_inside_the_repository(release, tmp_path):
    store = tmp_path / "v2.db"
    _review_store(store, "th", "if", "ถ้า", other="หาก")
    inside = REPO / "scripts" / "credits-probe.json"
    with pytest.raises(credits.CreditsRefused, match="inside the repository"):
        credits.main(
            ["--bundle", str(release.bundle), "--db", str(store), "--out", str(inside)]
        )
    assert not inside.exists()


def test_a_file_that_is_not_the_review_store_is_refused(release, tmp_path):
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    text = tmp_path / "notes.db"
    text.write_text("not a database, and long enough to have a header" * 4)
    for path, why in (
        (empty, "is not the review store"),
        (text, "is not a database"),
        (tmp_path / "absent.db", "is not a file"),
    ):
        with pytest.raises(credits.CreditsRefused, match=why):
            credits.main(
                [
                    "--bundle",
                    str(release.bundle),
                    "--db",
                    str(path),
                    "--out",
                    str(tmp_path / "credits.json"),
                ]
            )


def _credits_file(tmp_path: Path, languages: Any, **fields: Any) -> Path:
    data = {
        "format": 1,
        "package": "legesher-packs",
        "version": "0.2.0",
        "languages": languages,
    }
    data.update(fields)
    path = tmp_path / "credits.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def _entry(**fields: Any) -> dict[str, Any]:
    return {"credited": [], "anonymous": 0, **fields}


@pytest.mark.parametrize(
    ("languages", "fields", "why"),
    [
        ({UNCHANGED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({RENUMBERED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({REMOVED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({"qqq": _entry(anonymous=1)}, {}, "has no changed word"),
        ({MARKED: _entry()}, {"version": "0.1.0"}, "the bundle is 0.2.0"),
        ({MARKED: _entry()}, {"package": "another"}, "not a format 1 credit list"),
        ({MARKED: _entry()}, {"format": 2}, "not a format 1 credit list"),
        ({MARKED: _entry()}, {"notes": "x"}, "holds exactly format"),
        ({MARKED: _entry(words={"if": ["a"]})}, {}, "exactly credited and anonymous"),
        ({MARKED: {"credited": []}}, {}, "exactly credited and anonymous"),
        ({MARKED: _entry(anonymous=-1)}, {}, "anonymous is a count"),
        ({MARKED: _entry(anonymous=True)}, {}, "anonymous is a count"),
        ({MARKED: _entry(anonymous=1.5)}, {}, "anonymous is a count"),
        ({MARKED: _entry(credited="x")}, {}, "credited is a list"),
        ({MARKED: _entry(credited=["x"])}, {}, "one of handle or name"),
        (
            {MARKED: _entry(credited=[{"handle": "a", "name": "b"}])},
            {},
            "one of handle or name",
        ),
        ({MARKED: _entry(credited=[{"email": "a"}])}, {}, "one of handle or name"),
        ({MARKED: _entry(credited=[{"handle": "a--b"}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"handle": "-ab"}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"handle": "a/b"}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"handle": "@ab"}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"handle": "ab\n"}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"handle": "a" * 40}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"name": ""}])}, {}, "1 to 100 characters"),
        ({MARKED: _entry(credited=[{"name": " สมชาย"}])}, {}, "1 to 100 characters"),
        ({MARKED: _entry(credited=[{"name": "ก" * 101}])}, {}, "1 to 100 characters"),
        ({MARKED: _entry(credited=[{"name": 7}])}, {}, "a name is text"),
        ({MARKED: _entry(credited=[{"name": "สม\nชาย"}])}, {}, "no control character"),
        ({MARKED: _entry(credited=[{"name": "สม\u00a0ชาย"}])}, {}, "no space but"),
        (
            {MARKED: _entry(credited=[{"name": "สม\u2028ชาย"}])},
            {},
            "no control character",
        ),
        (
            {MARKED: _entry(credited=[{"name": "สม\u202eชาย"}])},
            {},
            "direction-changing",
        ),
        ({MARKED: _entry(credited=[{"name": "สม\u200bชาย"}])}, {}, "invisible"),
        (
            {MARKED: _entry(credited=[{"name": "สม\u2066ชาย"}])},
            {},
            "direction-changing",
        ),
        ({MARKED: _entry(credited=[{"name": "สมชาย@บ้าน"}])}, {}, "not a handle"),
        ({MARKED: _entry(credited=[{"name": "https://x.example"}])}, {}, "or a link"),
    ],
)
def test_a_credit_list_that_says_more_than_it_may_is_refused(
    release, tmp_path, languages, fields, why
):
    copy = _copy(release, tmp_path)
    before = _note(copy)
    with pytest.raises(bundle.BundleRefused, match=re.escape(why)):
        bundle.credit(copy, _credits_file(tmp_path, languages, **fields))
    assert _note(copy) == before and bundle.check(copy)["credits"] is None


#: Names in scripts whose letters combine, each as a person might give it.
SCRIPT_NAMES = {
    "Devanagari": "सान्वी क़ुरैशी",
    "Sinhala with a joiner": "ශ්‍රීමා පෙරේරා",
    "pointed Hebrew": "שָׂרָה כֹּהֵן",
    "vocalised Arabic": "فَاطِمَة الزَّهْرَاء",
    "Thai": "สมหญิง ใจดี",
    "CJK": "王小明",
    "Persian with a non-joiner": "می‌خواهم نویسنده",
}


@pytest.mark.parametrize("script", sorted(SCRIPT_NAMES))
def test_a_name_keeps_its_letters_in_every_script(release, tmp_path, script):
    name = SCRIPT_NAMES[script]
    decomposed = unicodedata.normalize("NFD", name)
    copy = _copy(release, tmp_path)
    bundle.credit(
        copy,
        _credits_file(tmp_path, {MARKED: _entry(credited=[{"name": decomposed}])}),
    )
    composed = unicodedata.normalize("NFC", name)
    line = next(
        line for line in _note(copy).splitlines() if line.startswith("Reviewed by:")
    )
    assert line == f"Reviewed by: {composed}."
    assert composed.encode("utf-8") in line.encode("utf-8")


def test_a_name_cannot_write_markup(release, tmp_path):
    copy = _copy(release, tmp_path)
    name = "A_B*C [x](y) <b> `c` | #1"
    bundle.credit(
        copy, _credits_file(tmp_path, {MARKED: _entry(credited=[{"name": name}])})
    )
    line = next(
        line for line in _note(copy).splitlines() if line.startswith("Reviewed by:")
    )
    assert line == r"Reviewed by: A\_B\*C \[x\]\(y\) \<b\> \`c\` \| \#1."


@pytest.mark.parametrize(
    ("entry", "line"),
    [
        (_entry(), None),
        (_entry(anonymous=1), "Reviewed by: 1 anonymous reviewer."),
        (_entry(anonymous=2), "Reviewed by: 2 anonymous reviewers."),
        (
            _entry(credited=[{"handle": "b-b"}, {"handle": "a-a"}, {"handle": "B-b"}]),
            "Reviewed by: [@a-a](https://github.com/a-a) and "
            "[@b-b](https://github.com/b-b).",
        ),
        (
            _entry(credited=[{"name": "सान्वी"}, {"name": "सान्वी"}], anonymous=1),
            "Reviewed by: सान्वी, सान्वी and 1 anonymous reviewer.",
        ),
    ],
)
def test_the_reviewed_by_line_counts_and_orders(release, tmp_path, entry, line):
    copy = _copy(release, tmp_path)
    bundle.credit(copy, _credits_file(tmp_path, {MARKED: entry}))
    found = [x for x in _note(copy).splitlines() if x.startswith("Reviewed by:")]
    assert found == ([line] if line else [])
    explained = "Reviewers are named here only when they chose" in _note(copy)
    assert explained == bool(line)


def test_a_new_language_may_carry_a_credit(release, tmp_path):
    copy = _copy(release, tmp_path)
    bundle.credit(copy, _credits_file(tmp_path, {TAGGED: _entry(anonymous=4)}))
    assert "Reviewed by: 4 anonymous reviewers." in _section(_note(copy), TAGGED)


# -- the workflow --------------------------------------------------------------


@pytest.fixture(scope="module")
def workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps(job: dict) -> list[str]:
    return [
        step.get("run", "") + str(step.get("uses", "")) + str(step.get("with", ""))
        for step in job["steps"]
    ]


def test_the_plan_builds_the_bundle_after_the_words_and_saves_it(workflow):
    order = _steps(workflow["jobs"]["plan"])
    position = {
        key: next((i for i, s in enumerate(order) if key in s), None)
        for key in (
            "release_packs.py words",
            "release_packs.py check-build",
            "packs_release_bundle.py build",
            "legesher-packs-in-your-language",
        )
    }
    absent = [key for key, at in position.items() if at is None]
    assert not absent, f"the plan job has no step for {absent}"
    assert list(position.values()) == sorted(position.values()), position
    upload = workflow["jobs"]["plan"]["steps"][
        position["legesher-packs-in-your-language"]
    ]
    assert "actions/upload-artifact@" in upload["uses"]
    assert upload["with"]["path"].rstrip("/").endswith("in-your-language-bundle")
    assert upload["with"]["if-no-files-found"] == "error"
    build = workflow["jobs"]["plan"]["steps"][position["packs_release_bundle.py build"]]
    assert "in-your-language-bundle" in build["run"] and "env" not in build


def test_no_job_can_write_to_in_your_language(workflow):
    """The bundle is saved, and the pull request is opened by hand."""
    plan = workflow["jobs"]["plan"]
    assert "environment" not in plan and "permissions" not in plan
    assert "secrets." not in yaml.safe_dump(plan)
    for name, job in workflow["jobs"].items():
        if name == "plan":
            continue
        text = yaml.safe_dump(job)
        assert "in-your-language" not in text, name
        assert "packs_release_bundle" not in text, name
        assert "packs_release_credits" not in text, name
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "packs_release_credits" not in text
    assert not re.search(r"gh pr create|repository:\s*legesher/in-your-language", text)


# -- the monorepo's own signals ------------------------------------------------

PACKS = sorted(NUMBERS)
HAND_EDIT = re.compile(
    r"\bfork\b|\bedit(?:ing)?\s+(?:the\s+|this\s+|these\s+|a\s+)?(?:pack|ya?ml)\b"
    r"|\b(?:change|modify|update)\s+(?:the\s+|this\s+|these\s+)?(?:pack\s+|ya?ml\s+)files?\b",
    re.IGNORECASE,
)


@pytest.mark.parametrize("code", PACKS)
def test_a_pack_readme_sends_language_contributors_to_in_your_language(code):
    text = (TREE / TARGET / code / "README.md").read_text(encoding="utf-8")
    assert "https://github.com/legesher/in-your-language" in text, code
    assert "generated" in text, code
    found = HAND_EDIT.search(text)
    assert not found, f"{code}/README.md tells a reader to {found[0]!r}"


def _generated(paths: list[str]) -> dict[str, str]:
    out = subprocess.run(
        ["git", "check-attr", "-z", "linguist-generated", "--stdin"],
        cwd=REPO,
        input="\0".join(paths) + "\0",
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    return dict(zip(out[0::3], out[2::3], strict=False))


@pytest.mark.parametrize("code", PACKS)
def test_the_generated_pack_files_are_marked_as_generated(code):
    folder = TREE.relative_to(REPO) / TARGET / code
    module = folder / f"legesher_i18n_{TARGET}_{code}"
    tiers = sorted(p.name for p in (REPO / module / "packs").glob("*.yml"))
    assert tiers
    generated = [f"{module.as_posix()}/packs/{t}" for t in tiers] + [
        f"{folder.as_posix()}/REFERENCE.md"
    ]
    kept_by_hand = [
        f"{folder.as_posix()}/README.md",
        f"{folder.as_posix()}/CHANGELOG.md",
    ]
    marks = _generated(generated + kept_by_hand)
    for path in generated:
        assert marks[path] == "set", f"{path} is not marked linguist-generated"
    for path in kept_by_hand:
        assert marks[path] == "unspecified", f"{path} is marked linguist-generated"
