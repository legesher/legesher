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
import shlex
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
from legesher_i18n.term_definitions import YAML_SECTION_CATEGORIES

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "release-packs.yml"
RUNBOOK = REPO / ".github" / "RELEASE_CHECKLIST.md"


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
REGISTRY = bundle._registry()
HOOK = rp.build_hook()
SHA = "a" * 40
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.MULTILINE)
MARKS = ("Mn", "Mc")


def _module(root: Path, code: str) -> Path:
    return root / TARGET / code / f"legesher_i18n_{TARGET}_{code}"


#: Every pack is read when this module loads, so by libyaml when it is there.
SAFE_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _keywords(code: str) -> dict[str, str]:
    tier = _module(TREE, code) / "packs" / "3.10.yml"
    data = yaml.load(tier.read_text(encoding="utf-8"), Loader=SAFE_LOADER) or {}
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
#: The removed pack's page is under a tag that is not its folder's name either.
REMOVED = _pick(lambda c: REGISTRY[c]["bcp47"] != c, _TAKEN)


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


def _checkout(
    root: Path, tagged: dict, now: dict, tag: str = "legesher-packs-v0.1.0"
) -> Path:
    """A small checkout: one commit with the registry languages of the release
    before, under its tag, and one with those of the tree now."""

    def git(*args: str) -> None:
        who = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", *who, *args], cwd=root, check=True)

    registry = root / bundle.REGISTRY
    registry.parent.mkdir(parents=True)
    git("init", "-q")
    for languages in (tagged, now):
        registry.write_text(json.dumps({"languages": languages}), encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "--allow-empty", "-m", "a release")
    git("tag", tag, "HEAD~1")
    return root


def _build_in(patch: pytest.MonkeyPatch, checkout: Path, tree: Path) -> None:
    """Have the scripts read a test's checkout and packs, not this repository's."""
    patch.setattr(rp, "REPO", checkout)
    patch.setattr(rp, "PACK_TREE", tree)


@pytest.fixture(scope="module")
def release(tmp_path_factory) -> SimpleNamespace:
    """A release after 0.1.0: one changed word in the marked pack, one pack
    whose number moved with the same words, one new pack, one removed pack
    and one pack left alone. Built with the run's own writer and comparison.

    A language leaves the registry with its pack: a test of the packs holds
    the two together.
    """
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
    left = {code: entry for code, entry in REGISTRY.items() if code != REMOVED}
    checkout = _checkout(root / "checkout", tagged=REGISTRY, now=left)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rp, "PACK_TREE", now)
        rp.words(work)
        _build_in(patch, checkout, now)
        record = bundle.build(work, root / "bundle")
    return SimpleNamespace(
        work=work,
        checkout=checkout,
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


def _bundle_of_the_tree(root: Path, **plan: Any) -> Path:
    """The bundle of a release of the tree itself in which no word moved."""
    work = root / "work"
    _plan_file(work, **plan)
    baseline = json.loads((work / "plan.json").read_text(encoding="utf-8"))["baseline"]
    same = {
        code: {"release": number, "before": number, "words": "same"}
        for code, number in reversed(NUMBERS.items())
    }
    report = {
        "baseline": f"{baseline['kind']} {baseline['version']}",
        "languages": same,
    }
    (work / "words.json").write_text(json.dumps(report), encoding="utf-8")
    bundle.build(work, root / "bundle")
    return root / "bundle"


@pytest.mark.parametrize("kind", [rp.I18N_PACKAGE, rp.PACKAGE])
def test_the_note_says_what_the_words_are_compared_with(tmp_path, kind):
    """The packs were inside legesher-i18n before the package's first release."""
    built = _bundle_of_the_tree(tmp_path, baseline={"kind": kind, "version": "9.9.9"})
    note = _note(built)
    first = kind == rp.I18N_PACKAGE
    assert ("This is the first release of `legesher-packs`" in note) == first
    assert ("the packs inside legesher-i18n 9.9.9" in note) == first
    assert ("Its words are compared with legesher-packs 9.9.9." in note) != first


@pytest.mark.parametrize(
    ("index", "version"), [("pypi", "0.2.0"), ("testpypi", "0.2.0.dev1")]
)
def test_every_link_of_a_note_leads_to_what_the_run_published(tmp_path, index, version):
    """A rehearsal uploads to TestPyPI and pushes no dataset revision."""
    note = _note(_bundle_of_the_tree(tmp_path, index=index, version=version), version)
    links = re.findall(r"\((https://[^)]*)\)", note)
    package = f"{rp.INDEXES[index].base}/project/legesher-packs/{version}/"
    dataset = f"{rp.HUB}/datasets/{rp.DATASET_REPO}/tree/language-packs-v0.7.0"
    assert links == ([package, dataset] if index == "pypi" else [package])
    assert "0.7.0, revision `language-packs-v0.7.0`" in note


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


def test_a_page_that_the_release_ships_is_not_listed_as_deleted(
    release, tmp_path, monkeypatch
):
    """A pack folder with a new name is a removed and a new language to the
    release, with one tag and so one page."""
    before = REGISTRY | {REMOVED: REGISTRY[TAGGED]}
    checkout = _checkout(tmp_path / "checkout", tagged=before, now=REGISTRY)
    _build_in(monkeypatch, checkout, release.tree)
    built = tmp_path / "bundle"
    bundle.build(release.work, built)
    page = f"reference/{REGISTRY[TAGGED]['bcp47']}.md"
    assert (built / bundle.FILES_DIR / page).is_file()
    assert "Deleted" not in (built / bundle.PULL_REQUEST).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def whole_tree(tmp_path_factory) -> Path:
    return _bundle_of_the_tree(tmp_path_factory.mktemp("whole"))


@pytest.mark.parametrize("code", sorted(NUMBERS))
def test_the_trees_own_page_ships_for_every_pack(whole_tree, code):
    page = whole_tree / bundle.FILES_DIR / "reference" / f"{REGISTRY[code]['bcp47']}.md"
    assert page.is_file(), f"{code}: no page at reference/{page.name}"
    assert page.read_bytes() == (TREE / TARGET / code / "REFERENCE.md").read_bytes()


def test_the_trees_bundle_holds_one_page_for_each_pack_and_one_note(whole_tree):
    record = bundle.check(whole_tree)
    assert len(record["files"]) == len(NUMBERS) + 2
    assert list(record["languages"]) == sorted(NUMBERS)
    note = _note(whole_tree)
    assert f"| Words unchanged | {len(NUMBERS)} |" in note
    headings = re.findall(r"^## (.+)$", note, re.MULTILINE)
    assert headings == ["How a word changes"], "a heading with nothing under it"


def test_a_language_that_has_one_name_is_not_named_twice():
    alike = [c for c in NUMBERS if REGISTRY[c]["name"] == REGISTRY[c]["native"]]
    assert alike
    for code in alike:
        heading = bundle._heading(bundle._language(code, REGISTRY), code)
        assert heading == f"{REGISTRY[code]['name']}, `{REGISTRY[code]['bcp47']}`"


def test_the_pull_request_text_promises_no_changed_word_when_none_changed(whole_tree):
    text = (whole_tree / bundle.PULL_REQUEST).read_text(encoding="utf-8")
    assert text.split("## Changes\n\n")[1] == (
        "- `releases/legesher-packs-0.2.0.md`: the release note. It lists no changed "
        "word.\n"
        f"- `reference/`: {len(NUMBERS)} pages at this release.\n"
    )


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
    ("path", "why"),
    [
        (f"in-your-language/packs/{MARKED}.yml", "reference pages only"),
        ("in-your-language/.github/workflows/publish.yml", "reference pages only"),
        ("in-your-language/reference/deeper/th.md", "reference pages only"),
        (
            "in-your-language/reference/../../outside.md",
            "outside.md: not in the record",
        ),
        ("reference/th.md", "reference pages only"),
        ("notes.md", "reference pages only"),
    ],
)
def test_a_file_in_your_language_does_not_take_is_refused(release, tmp_path, path, why):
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
    record["sha256"] = bundle._record_sha256(record)
    (copy / bundle.RECORD).write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match=why):
        bundle.check(copy)


def test_a_changed_or_missing_file_is_refused_by_name(release, tmp_path):
    copy = _copy(release, tmp_path)
    page = f"{bundle.FILES_DIR}/reference/{REGISTRY[MARKED]['bcp47']}.md"
    (copy / page).write_text("another page\n", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match=re.escape(page)):
        bundle.check(copy)
    (copy / page).unlink()
    with pytest.raises(bundle.BundleRefused, match=f"{re.escape(page)}: missing"):
        bundle.check(copy)


@pytest.mark.parametrize(
    "path",
    [
        f"{bundle.FILES_DIR}/reference/{REGISTRY[MARKED]['bcp47']}.md",
        bundle.PULL_REQUEST,
        bundle.RECORD,
    ],
)
def test_a_link_in_place_of_a_file_is_refused(release, tmp_path, path):
    copy = _copy(release, tmp_path)
    kept = tmp_path / "kept"
    shutil.move(copy / path, kept)
    try:
        (copy / path).symlink_to(kept)
    except OSError:
        pytest.skip("this platform does not make symbolic links")
    with pytest.raises(bundle.BundleRefused, match="a link, not a file"):
        bundle.check(copy)


@pytest.mark.parametrize("to", ["a folder", "nothing"])
def test_a_link_that_is_no_file_is_refused_too(release, tmp_path, to):
    (tmp_path / "a folder").mkdir()
    copy = _copy(release, tmp_path)
    try:
        (copy / "extra").symlink_to(tmp_path / to)
    except OSError:
        pytest.skip("this platform does not make symbolic links")
    with pytest.raises(bundle.BundleRefused, match="extra: not in the record"):
        bundle.check(copy)


#: Ways a record can stop being the one its bundle was built with.
RECORD_EDITS = {
    "a word": lambda r: r["languages"][MARKED]["changes"][0].update(after="x"),
    "a credit": lambda r: r.update(credits={MARKED: _entry(anonymous=1)}),
    "the version": lambda r: r.update(version="9.9.9"),
    "a new field": lambda r: r.update(reviewed=True),
    "no languages": lambda r: r.pop("languages"),
    "files that are a list": lambda r: r.update(files=sorted(r["files"])),
    "no files": lambda r: r.pop("files"),
    "no checksum": lambda r: r.pop("sha256"),
    "another format": lambda r: r.update(format=2),
    "another package": lambda r: r.update(package="another"),
}


@pytest.mark.parametrize("edit", sorted(RECORD_EDITS))
def test_an_edited_record_is_refused(release, tmp_path, edit):
    """The note is written again from the record when credits are added."""
    copy = _copy(release, tmp_path)
    before = _note(copy)
    record = json.loads((copy / bundle.RECORD).read_text(encoding="utf-8"))
    RECORD_EDITS[edit](record)
    (copy / bundle.RECORD).write_text(json.dumps(record), encoding="utf-8")
    for use in (
        lambda: bundle.check(copy),
        lambda: bundle.credit(copy, _credits_file(tmp_path, {})),
    ):
        with pytest.raises(bundle.BundleRefused, match="is not the record of a bundle"):
            use()
    assert _note(copy) == before


@pytest.mark.parametrize("field", ["format", "package"])
def test_the_record_of_another_kind_of_bundle_is_refused(release, tmp_path, field):
    copy = _copy(release, tmp_path)
    record = json.loads((copy / bundle.RECORD).read_text(encoding="utf-8"))
    record[field] = {"format": 2, "package": "another"}[field]
    record["sha256"] = bundle._record_sha256(record)
    (copy / bundle.RECORD).write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="not a format 1 bundle of"):
        bundle.check(copy)


def test_a_record_laid_out_another_way_is_the_same_record(release, tmp_path):
    """The checksum is of what the record says, not of how the file is spaced."""
    copy = _copy(release, tmp_path)
    record = json.loads((copy / bundle.RECORD).read_text(encoding="utf-8"))
    shuffled = dict(reversed(record.items()))
    (copy / bundle.RECORD).write_text(json.dumps(shuffled), encoding="utf-8")
    assert bundle.check(copy) == record


@pytest.mark.parametrize("text", [None, "", "not json", "null", "7", '"x"', "[]", "{}"])
def test_a_file_that_is_no_record_is_refused(release, tmp_path, text):
    copy = _copy(release, tmp_path)
    (copy / bundle.RECORD).unlink()
    if text is not None:
        (copy / bundle.RECORD).write_text(text, encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="is not the record of a bundle"):
        bundle.check(copy)


def test_a_bundle_is_not_built_over_another(release, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "left-over.md").write_text("x", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="^BUNDLE REFUSED: .* is not empty"):
        bundle.build(release.work, out)


@pytest.mark.parametrize("out", ["empty", "new/bundle"])
def test_a_bundle_is_built_in_an_empty_or_a_new_folder(
    release, tmp_path, monkeypatch, out
):
    (tmp_path / "empty").mkdir()
    _build_in(monkeypatch, release.checkout, release.tree)
    assert bundle.build(release.work, tmp_path / out) == release.record


@pytest.mark.parametrize("out", ["file", "file/bundle"])
def test_a_bundle_is_not_built_where_no_folder_can_be(release, tmp_path, out):
    (tmp_path / "file").write_text("x", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="is not a folder"):
        bundle.build(release.work, tmp_path / out)


def test_a_pack_without_its_reference_page_is_refused(release, tmp_path, monkeypatch):
    tree = tmp_path / "tree"
    shutil.copytree(release.tree, tree)
    (tree / TARGET / TAGGED / "REFERENCE.md").unlink()
    _build_in(monkeypatch, release.checkout, tree)
    with pytest.raises(bundle.BundleRefused, match=f"{TAGGED} has no REFERENCE.md"):
        bundle.build(release.work, tmp_path / "out")


def _refuses_the_registry(release, tmp_path, monkeypatch, why, **registry: Any) -> None:
    """The build refuses a checkout with this registry, and writes nothing."""
    out = tmp_path / "out"
    whole = {"tagged": REGISTRY, "now": REGISTRY}
    checkout = _checkout(tmp_path / "checkout", **whole | registry)
    _build_in(monkeypatch, checkout, release.tree)
    with pytest.raises(bundle.BundleRefused, match=why):
        bundle.build(release.work, out)
    assert not list(out.iterdir())


def test_a_language_outside_the_registry_is_refused(release, tmp_path, monkeypatch):
    kept = {c: v for c, v in REGISTRY.items() if c != TAGGED}
    why = f"{TAGGED} is in the release and not in its language registry"
    _refuses_the_registry(release, tmp_path, monkeypatch, why, now=kept)


def test_a_pack_for_another_programming_language_is_left_out(
    release, tmp_path, monkeypatch
):
    """in-your-language shows the Python packs. A pack for another programming
    language is named ``<target>/<language>`` in the word report."""
    work = tmp_path / "work"
    shutil.copytree(release.work, work)
    report = json.loads((work / "words.json").read_text(encoding="utf-8"))
    for code, words in ((MARKED, "changed"), (TAGGED, "added"), (REMOVED, "removed")):
        report["languages"][f"lambda-calculus/{code}"] = {
            "release": None if words == "removed" else "0.0.2",
            "before": None if words == "added" else "0.0.1",
            "words": words,
        }
    (work / "words.json").write_text(json.dumps(report), encoding="utf-8")
    _build_in(monkeypatch, release.checkout, release.tree)
    assert bundle.build(work, tmp_path / "out") == release.record


def test_a_removed_language_that_the_release_before_does_not_name_is_refused(
    release, tmp_path, monkeypatch
):
    """Its page is under the tag that release gave it, which nothing else holds."""
    kept = {c: v for c, v in REGISTRY.items() if c != REMOVED}
    why = f"{REMOVED} is in the release before and not in its language registry"
    _refuses_the_registry(release, tmp_path, monkeypatch, why, tagged=kept)


def test_a_release_before_without_its_tag_is_refused(release, tmp_path, monkeypatch):
    why = "the language registry cannot be read at legesher-packs-v0.1.0"
    another = "legesher-packs-v0.0.9"
    _refuses_the_registry(release, tmp_path, monkeypatch, why, tag=another)


@pytest.mark.parametrize("tag", ["", "../th", "th/x", "th\n", "-th", "th-", "th TH"])
def test_a_tag_that_is_not_one_file_name_is_refused(
    release, tmp_path, monkeypatch, tag
):
    """The tag is a file name, a heading and a link."""
    languages = {**REGISTRY, MARKED: {**REGISTRY[MARKED], "bcp47": tag}}
    why = f"{MARKED}: {re.escape(repr(tag))} is not a language tag"
    _refuses_the_registry(release, tmp_path, monkeypatch, why, now=languages)


def test_two_languages_with_one_tag_are_refused(release, tmp_path, monkeypatch):
    tag = REGISTRY[TAGGED]["bcp47"]
    languages = {**REGISTRY, MARKED: {**REGISTRY[MARKED], "bcp47": tag}}
    why = f"two languages share the tag {tag}"
    _refuses_the_registry(release, tmp_path, monkeypatch, why, now=languages)


@pytest.mark.parametrize("damage", ["no file", "another file"])
def test_a_pack_without_its_word_history_is_refused(
    release, tmp_path, monkeypatch, damage
):
    from legesher_i18n.word_history import history_path

    work = tmp_path / "work"
    shutil.copytree(release.work, work)
    history = history_path(work / "history", MARKED, TARGET)
    history.unlink() if damage == "no file" else history.write_text("{}")
    _build_in(monkeypatch, release.checkout, release.tree)
    with pytest.raises(bundle.BundleRefused, match=re.escape(history.name)):
        bundle.build(work, tmp_path / "out")


def test_a_file_that_in_your_language_does_not_take_is_never_written(release, tmp_path):
    version = {**release.record, "version": "../../outside"}
    for record, pages in (
        (version, {}),
        (release.record, {"reference/../outside.md": b"x"}),
        (release.record, {"packs/th.yml": b"x"}),
    ):
        with pytest.raises(bundle.BundleRefused, match="reference pages only"):
            bundle._write(tmp_path / "out", record, pages)
    assert not (tmp_path / "out").exists()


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


def test_a_tier_older_than_any_the_pack_had_is_all_new():
    words = {"keywords": {"if": "ถ้า"}}
    history = _history("th", {"0.0.1": {"3.11": words}, "0.0.2": {"3.10": words}})
    (change,) = bundle.word_changes(history, "0.0.1", "0.0.2")["changes"]
    assert (change["python"], change["before"], change["after"]) == (
        "3.10",
        None,
        "ถ้า",
    )


def test_a_term_of_two_kinds_is_listed_for_each():
    """``type`` is a keyword and a builtin."""
    before, after = (
        {"3.12": {kind: {"type": word} for kind in ("keywords", "builtins")}}
        for word in ("ชนิด", "ประเภท")
    )
    history = _history("th", {"0.0.1": before, "0.0.2": after})
    found = bundle.word_changes(history, "0.0.1", "0.0.2")["changes"]
    assert [(c["section"], c["term"]) for c in found] == [
        ("keywords", "type"),
        ("builtins", "type"),
    ]


def test_the_words_of_one_kind_are_listed_by_term():
    terms = ["while", "in", "or", "if", "del", "as", "is", "not"]
    before = {"3.10": {"keywords": dict.fromkeys(terms, "ก่อน")}}
    after = {"3.10": {"keywords": dict.fromkeys(terms, "หลัง")}}
    history = _history("th", {"0.0.1": before, "0.0.2": after})
    found = bundle.word_changes(history, "0.0.1", "0.0.2")["changes"]
    assert [c["term"] for c in found] == sorted(terms)


def test_a_change_that_one_tier_undoes_is_listed_again_after_it():
    """3.11 has the word of the release before, so 3.12 changes it anew."""
    before = {tier: {"keywords": {"if": "ถ้า"}} for tier in ("3.10", "3.11", "3.12")}
    after = {**before, "3.10": {"keywords": {"if": "เมื่อ"}}}
    after["3.12"] = after["3.10"]
    found = bundle.word_changes(
        _history("th", {"0.0.1": before, "0.0.2": after}), "0.0.1", "0.0.2"
    )
    assert [(c["python"], c["after"]) for c in found["changes"]] == [
        ("3.10", "เมื่อ"),
        ("3.12", "เมื่อ"),
    ]


def test_python_versions_are_compared_as_numbers():
    """As text, 3.9 would come after 3.10 and the word would read as new."""
    before = {"3.9": {"keywords": {"if": "ถ้า"}}}
    after = {**before, "3.10": {"keywords": {"if": "เมื่อ"}}}
    (change,) = bundle.word_changes(
        _history("th", {"0.0.1": before, "0.0.2": after}), "0.0.1", "0.0.2"
    )["changes"]
    assert (change["python"], change["before"]) == ("3.10", "ถ้า")


def _note_of(code: str, before: dict[str, dict], after: dict[str, dict]) -> str:
    """The note of a release that took one language from one set of words, by
    tier, to another."""
    history = _history(code, {"0.0.1": before, "0.0.2": after})
    language = {
        **bundle._language(code, REGISTRY),
        "before": "0.0.1",
        "release": "0.0.2",
        "words": "changed",
        **bundle.word_changes(history, "0.0.1", "0.0.2"),
    }
    record = {
        "version": "0.2.0",
        "index": "pypi",
        "compared_with": "legesher-packs 0.1.0",
        "first_release": False,
        "commit": SHA,
        "dataset": {"repository": rp.DATASET_REPO, "version": "0.7.0", "tag": "t"},
        "languages": {code: language},
        "credits": None,
    }
    return bundle.render_note(record)


def test_the_note_marks_a_new_and_a_removed_term():
    note = _note_of(
        "he",
        {"3.10": {"builtins": {"len": "אֹרֶךְ", "abs": "מֻחְלָט"}}},
        {"3.10": {"builtins": {"len": "אֹרֶךְ", "sum": "סְכוּם"}}},
    )
    assert "| 3.10 | builtin | `abs` | `מֻחְלָט` | removed |" in note
    assert "| 3.10 | builtin | `sum` | new | `סְכוּם` |" in note
    assert "covers Python" not in note


def test_the_note_says_which_python_versions_a_pack_gained_and_lost():
    words = {"keywords": {"if": "ถ้า"}}
    note = _note_of(
        "th", {"3.10": words, "3.11": words}, {"3.11": words, "3.12": words}
    )
    said = "Now also covers Python 3.12.\n\nNo longer covers Python 3.10."
    assert f"\n\n{said}\n\n" in note
    assert "| Python | Kind |" not in note, "a table with no row"


@pytest.mark.parametrize("numbers", [("0.0.1", "0.0.2"), ("0.0.2", "0.0.1")])
def test_a_history_without_one_of_the_two_releases_is_refused(numbers):
    history = _history("th", {"0.0.2": {"3.10": {"keywords": {"if": "ถ้า"}}}})
    with pytest.raises(bundle.BundleRefused, match="has no release 0.0.1"):
        bundle.word_changes(history, *numbers)


@pytest.mark.parametrize(
    ("word", "cell"),
    [
        ("a|b", "`a\\|b`"),
        ("a`b", "``a`b``"),
        ("`a", "`` `a ``"),
        ("a`", "`` a` ``"),
    ],
)
def test_a_word_cannot_break_out_of_its_table_cell(word, cell):
    assert bundle._code(word) == cell


@pytest.mark.parametrize("ch", ["\n", "\x00", "\u2028", "\u2029"])
def test_a_word_that_would_break_its_line_is_refused(ch):
    with pytest.raises(bundle.BundleRefused, match="control character"):
        bundle._code(f"a{ch}b")


# -- credits -------------------------------------------------------------------


def test_a_built_bundle_names_nobody(release):
    assert release.record["credits"] is None
    assert "Reviewed by" not in _note(release.bundle)
    assert "Reviewers are named here" not in _note(release.bundle)


#: Reviewers of the fixture's changed word who chose to be named.
HANDLE = "saanvi-reviews"
ACCOUNT = f"[@{HANDLE}](https://github.com/{HANDLE})"
NAME = unicodedata.normalize("NFC", "सान्वी क़ुरैशी")
#: What the store holds about people and nothing written from it may show.
SECRETS = {
    "account of a reviewer named by a name": "no-choice-login",
    "contact": "private@example.org",
    "name whose credit was withdrawn": "नाम वापस लिया",
    "handle without consent": "unconsented-login",
    "handle behind a retracted endorsement": "retracted-login",
    "handle behind another word": "other-word-login",
}


class _Store:
    """A review store that a test fills one word and one person at a time."""

    def __init__(self, path: Path, tag: str, term: str = "if") -> None:
        from legesher_i18n.db import schema_v2

        self.conn, self.tag, self.rows = sqlite3.connect(path), tag, 0
        schema_v2.apply_schema_v2(self.conn)
        self.locale(tag)
        self.concept = self.term(term)

    def __enter__(self) -> _Store:
        return self

    def __exit__(self, *_: object) -> None:
        self.conn.commit()
        self.conn.close()

    def _add(self, table: str, **row: Any) -> int:
        self.rows += 1
        names, marks = ", ".join(row), ", ".join("?" for _ in row)
        done = self.conn.execute(
            f"INSERT INTO {table}({names}) VALUES ({marks})", tuple(row.values())
        )
        return int(done.lastrowid or 0)

    def _language(self, code: str) -> str:
        self.conn.execute(
            "INSERT OR IGNORE INTO programming_languages(code, name) VALUES (?, ?)",
            (code, code),
        )
        return code

    def locale(self, tag: str, parent: str | None = None) -> str:
        language, _, script = tag.partition("-")
        self._add(
            "locales",
            tag=tag,
            parent_tag=parent,
            language_subtag=language,
            script_subtag=script or None,
            name="Fixture",
            native_name="Fixture",
        )
        return tag

    def term(
        self,
        name: str,
        *,
        target: str = TARGET,
        role: str = "primary",
        kind: str = "keyword",
    ) -> int:
        """A concept of its own with one term. Returns the concept."""
        concept = self._add(
            "concepts",
            slug=f"fixture-{self.rows}",
            definition_en="A term.",
            category=kind,
        )
        self._add(
            "terms",
            concept_id=concept,
            programming_language=self._language(target),
            name=name,
            category=kind,
            export_role=role,
        )
        return concept

    def word(
        self,
        surface: str,
        *,
        concept: int | None = None,
        locale: str | None = None,
        target: str | None = TARGET,
        withdrawn: str | None = None,
    ) -> str:
        uid = f"opt_{self.rows:024x}"
        self._add(
            "options",
            uid=uid,
            concept_id=concept or self.concept,
            locale=locale or self.tag,
            programming_language=self._language(target) if target else None,
            surface_form=surface,
            withdrawn_at=withdrawn,
        )
        return uid

    def person(
        self,
        choice: str | None = "anonymous",
        *,
        rung: str = "contributor",
        **identity: Any,
    ) -> str:
        """A contributor. With no ``choice`` the store holds only their id."""
        uid = f"c_{self.rows:016x}"
        self._add("contributors", id=uid, current_rung=rung)
        if choice:
            row = {"consent_public_credit": 1, "contact": SECRETS["contact"]}
            self._add(
                "contributor_identities",
                contributor_id=uid,
                credit_preference=choice,
                **row | identity,
            )
        return uid

    def offer(self, word: str, person: str | None, source: str = "community") -> None:
        self._add(
            "option_provenance",
            option_uid=word,
            source=source,
            source_detail="fixture",
            contributor_id=person,
        )

    def endorse(
        self,
        word: str,
        person: str,
        *,
        rung: str = "contributor",
        retracted: bool = False,
    ) -> None:
        self._add(
            "endorsements",
            uid=f"end_{self.rows:024x}",
            option_uid=word,
            contributor_id=person,
            method="github",
            rung_at_endorsement=rung,
            retracted_at="2026-11-02" if retracted else None,
        )

    def screen(self, word: str, verdict: str) -> None:
        self._add(
            "option_screenings",
            option_uid=word,
            verdict=verdict,
            screened_by="fixture",
            screen_version="1",
        )


def _review_store(path: Path, tag: str, term: str, word: str) -> None:
    """A review store in which the changed word has five reviewers, two of
    whom chose to be named."""
    with _Store(path, tag, term) as store:
        chosen = store.word(word)
        offered = store.person("handle", github_handle=HANDLE)
        store.offer(chosen, offered)
        for person in (
            offered,
            store.person(
                "name",
                display_name=f" {unicodedata.normalize('NFD', NAME)} ",
                source_key=SECRETS["account of a reviewer named by a name"],
            ),
            store.person(None),
            store.person(
                "name",
                display_name=SECRETS["name whose credit was withdrawn"],
                withdrawn_at="2026-11-01",
            ),
            store.person(
                "handle",
                github_handle=SECRETS["handle without consent"],
                consent_public_credit=0,
            ),
        ):
            store.endorse(chosen, person)
        store.endorse(
            chosen,
            store.person(
                "handle",
                github_handle=SECRETS["handle behind a retracted endorsement"],
            ),
            retracted=True,
        )
        store.endorse(
            store.word(word + "x"),
            store.person("handle", github_handle=SECRETS["handle behind another word"]),
        )


def _reviewers(
    path: Path,
    word: str,
    before: str | None = None,
    *,
    tag: str = "th",
    section: str = "keywords",
    term: str = "if",
) -> set[str]:
    """The contributors ``reviewers_of`` finds behind a term's new word."""
    change = {"section": section, "term": term, "before": before, "after": word}
    conn = credits._open(path)
    try:
        return credits.reviewers_of(conn, TARGET, tag, change)
    finally:
        conn.close()


def _change(term: str, before: str | None, after: str | None) -> dict[str, Any]:
    """One changed keyword, as a bundle's record lists it."""
    return {
        "python": "3.10",
        "section": "keywords",
        "term": term,
        "before": before,
        "after": after,
    }


def _record(languages: dict[str, tuple[str, list[dict]]]) -> dict[str, Any]:
    """A bundle's record of the changes in some languages, each with its tag."""
    return {
        "version": "0.2.0",
        "target": TARGET,
        "languages": {
            code: {"tag": tag, "words": "changed", "changes": changes}
            for code, (tag, changes) in languages.items()
        },
    }


def _languages(path: Path, record: dict[str, Any]) -> dict[str, Any]:
    """The credits of a release, by language, from the store at ``path``."""
    conn = credits._open(path)
    try:
        return credits.credits_for(record, conn)["languages"]
    finally:
        conn.close()


def _schema(query: str, *values: Any) -> list[tuple]:
    """Rows that the review store's schema itself holds."""
    from legesher_i18n.db import schema_v2

    conn = sqlite3.connect(":memory:")
    try:
        schema_v2.apply_schema_v2(conn)
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def _allowed(table: str, column: str) -> list[str]:
    """The values the schema's CHECK allows in a column."""
    ((sql,),) = _schema("SELECT sql FROM sqlite_master WHERE name = ?", table)
    found = re.search(rf"CHECK \({column} IN\s*\(([^)]*)\)", sql)
    assert found, f"{table}.{column} has no list of values"
    return re.findall(r"'(\w+)'", found[1])


def _list_credits(built: Path, store: Path, out: Path) -> dict[str, Any]:
    """Run the credits script. Returns what it listed, by language."""
    options = ["--bundle", str(built), "--db", str(store), "--out", str(out)]
    assert credits.main(options) == 0
    return json.loads(out.read_text(encoding="utf-8"))["languages"]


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
    )
    held = store.read_bytes()
    for what, secret in SECRETS.items():
        assert secret.encode("utf-8") in held, f"the store does not hold the {what}"
    listed = tmp_path / "credits.json"
    _list_credits(copy, store, listed)
    assert store.read_bytes() == held, "the store changed"
    record = bundle.credit(copy, listed)
    return SimpleNamespace(bundle=copy, listed=listed, record=record)


def test_a_reviewer_is_named_only_by_their_own_choice(credited):
    """One changed word, a reviewer with a public credit and one with none."""
    listed = credited.listed.read_text(encoding="utf-8")
    assert NAME in listed, "a person edits the list, and has to find the name in it"
    assert json.loads(listed)["languages"] == {
        MARKED: {
            "credited": [{"handle": HANDLE}, {"name": NAME}],
            "anonymous": 3,
        }
    }
    section = _section(_note(credited.bundle), MARKED)
    assert f"Reviewed by: {ACCOUNT}, {NAME} and 3 anonymous reviewers." in section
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
        for what, secret in SECRETS.items():
            assert secret not in text, f"the {what} is in {path.name}"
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


def test_a_second_credit_list_replaces_the_first(credited):
    """So that whoever reads the names can still leave one out."""
    listed = json.loads(credited.listed.read_text(encoding="utf-8"))
    assert listed["languages"][MARKED] == {
        "credited": [{"handle": HANDLE}, {"name": NAME}],
        "anonymous": 3,
    }
    listed["languages"][MARKED] = {"credited": [{"handle": HANDLE}], "anonymous": 4}
    credited.listed.write_text(json.dumps(listed), encoding="utf-8")
    bundle.credit(credited.bundle, credited.listed)
    assert f"Reviewed by: {ACCOUNT} and 4 anonymous reviewers." in _note(
        credited.bundle
    )
    assert bundle.check(credited.bundle)["credits"] == listed["languages"]
    for path in credited.bundle.rglob("*"):
        assert path.is_dir() or NAME.encode("utf-8") not in path.read_bytes(), path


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
    with _Store(store, REGISTRY[MARKED]["bcp47"], release.term) as filled:
        word = filled.word(release.new)
        for choice, identity in (
            ("handle", {"github_handle": HANDLE}),
            ("handle", {"github_handle": HANDLE.upper()}),
            ("name", {"display_name": NAME}),
            ("name", {"display_name": NAME}),
        ):
            filled.endorse(word, filled.person(choice, **identity))
    assert _languages(store, release.record) == {
        MARKED: {
            "credited": [{"handle": HANDLE}, {"name": NAME}, {"name": NAME}],
            "anonymous": 0,
        }
    }


@pytest.mark.parametrize(
    "choice", _allowed("contributor_identities", "credit_preference")
)
def test_a_reviewer_is_shown_the_way_they_chose(release, tmp_path, choice):
    """The store holds a name, a handle and a consent for each of them."""
    store = tmp_path / "v2.db"
    with _Store(store, REGISTRY[MARKED]["bcp47"], release.term) as filled:
        person = filled.person(choice, github_handle=HANDLE, display_name=NAME)
        filled.endorse(filled.word(release.new), person)
    shown = {"handle": HANDLE, "name": NAME}
    named = [{choice: shown[choice]}] if choice in shown else []
    assert _languages(store, release.record) == {
        MARKED: {"credited": named, "anonymous": 1 - len(named)}
    }


def test_a_language_counts_each_reviewer_of_its_new_words_once(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "tr") as store:
        both, first, second, old_case, dropped = (store.person() for _ in range(5))
        loop, delete = store.term("while"), store.term("del")
        condition, new_case = store.word("eğer"), store.word("döngü", concept=loop)
        for word, person in (
            (condition, both),
            (condition, first),
            (new_case, both),
            (new_case, second),
            (store.word("Döngü", concept=loop), old_case),
            (store.word("sil", concept=delete), dropped),
        ):
            store.endorse(word, person)
    changes = [
        _change("if", "şayet", "eğer"),
        _change("while", "Döngü", "döngü"),
        _change("del", "sil", None),
    ]
    unreviewed = [_change("if", "şayet", "hani")]
    record = _record({"tr": ("tr", changes), "xx": ("tr", unreviewed)})
    assert _languages(path, record) == {"tr": {"credited": [], "anonymous": 3}}


def test_the_reviewers_of_a_language_are_listed_in_one_order(tmp_path):
    """Python gives a set of texts another order in every run."""
    path, handles = tmp_path / "v2.db", [f"reviewer-{n}" for n in range(9)]
    with _Store(path, "tr") as store:
        word = store.word("eğer")
        for handle in handles:
            store.endorse(word, store.person("handle", github_handle=handle))
    record = _record({"tr": ("tr", [_change("if", "şayet", "eğer")])})
    listed = _languages(path, record)["tr"]["credited"]
    assert [person["handle"] for person in listed] == handles


@pytest.mark.parametrize("code", [c for c in NUMBERS if REGISTRY[c]["bcp47"] != c])
def test_reviewers_are_looked_up_under_the_languages_tag(tmp_path, code):
    """The store files a language under its tag, not under its pack's name."""
    path, word, tag = tmp_path / "v2.db", _keywords(code)["if"], REGISTRY[code]["bcp47"]
    with _Store(path, tag) as store:
        store.endorse(store.word(word), store.person())
    record = _record({code: (tag, [_change("if", f"{word}x", word)])})
    assert _languages(path, record) == {code: {"credited": [], "anonymous": 1}}


def test_a_reviewer_who_took_the_word_back_is_not_its_reviewer(tmp_path):
    """The importer records an offer with an endorsement by the same person.
    The offer stays on record when that endorsement is retracted."""
    path = tmp_path / "v2.db"
    with _Store(path, "tr") as store:
        word, other_form = store.word("eğer"), store.word("EĞER")
        offered, took_back, returned, moved = (store.person() for _ in range(4))
        for person in (offered, took_back, returned, moved):
            store.offer(word, person)
        for person in (took_back, returned, moved):
            store.endorse(word, person, retracted=True)
        store.endorse(word, returned)
        store.endorse(other_form, moved)
    assert _reviewers(path, "eğer", tag="tr") == {offered, returned, moved}


@pytest.mark.parametrize("source", _allowed("option_provenance", "source"))
def test_only_an_offer_from_the_community_has_a_reviewer(tmp_path, source):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        word, person = store.word("ถ้า"), store.person()
        store.offer(word, person, source)
        store.offer(word, None, source)
    assert _reviewers(path, "ถ้า") == ({person} if source == "community" else set())


@pytest.mark.parametrize(
    ("rung", "weight"), _schema("SELECT rung, weight FROM review_rungs")
)
def test_a_signal_the_store_gives_no_weight_is_not_a_review(tmp_path, rung, weight):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        word = store.word("ถ้า")
        endorsed, offered, left = (store.person(rung=rung) for _ in range(3))
        store.endorse(word, endorsed, rung=rung)
        store.offer(word, offered)
        store.offer(word, left)
        store.endorse(word, left, rung=rung, retracted=True)
    assert _reviewers(path, "ถ้า") == ({endorsed, offered} if weight else set())


def test_a_retraction_counts_whatever_its_weight(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        word, person = store.word("ถ้า"), store.person()
        store.offer(word, person)
        store.endorse(word, person, rung="anonymous", retracted=True)
    assert _reviewers(path, "ถ้า") == set()


def test_the_reviewers_of_another_word_for_the_term_do_not_count(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        word, another = store.word("ถ้า"), store.word("หาก")
        offered, endorsed = store.person(), store.person()
        store.offer(word, offered)
        store.endorse(word, endorsed)
        store.offer(another, store.person())
        store.endorse(another, store.person())
    assert _reviewers(path, "ถ้า") == {offered, endorsed}


#: For each section of a pack, the kinds of term that the store files under it.
KINDS = {section: YAML_SECTION_CATEGORIES[section] for section in bundle.SECTION_NAMES}

#: The changed word's spelling in places that are not the changed word.
ELSEWHERE = {
    "a withdrawn word": lambda s: s.word("ถ้า", withdrawn="2026-11-01"),
    "another programming language's word": lambda s: s.word("ถ้า", target="js"),
    "another term": lambda s: s.word("ถ้า", concept=s.term("in")),
    "another locale": lambda s: s.word("ถ้า", locale=s.locale("lo")),
}


@pytest.mark.parametrize("where", sorted(ELSEWHERE))
def test_the_same_spelling_elsewhere_credits_nobody(tmp_path, where):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        store.endorse(ELSEWHERE[where](store), store.person())
    assert _reviewers(path, "ถ้า") == set()


@pytest.mark.parametrize(
    ("section", "kind"),
    [(section, kind) for section in KINDS for kind in KINDS[section]],
)
def test_a_term_of_every_kind_has_reviewers(tmp_path, section, kind):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        person = store.person()
        store.endorse(store.word("คำ", concept=store.term("x", kind=kind)), person)
    for asked in KINDS:
        found = _reviewers(path, "คำ", section=asked, term="x")
        assert found == ({person} if asked == section else set()), asked


@pytest.mark.parametrize("primary", ["keywords", "builtins"])
def test_a_name_in_two_sections_is_two_words(tmp_path, primary):
    """Python's ``type`` is a keyword and a builtin, and a pack can word them
    apart. The store holds both under the name and calls one of them primary."""
    path, people = tmp_path / "v2.db", {}
    with _Store(path, "th") as store:
        for section in ("keywords", "builtins"):
            role = "primary" if section == primary else "secondary"
            concept = store.term("type", role=role, kind=KINDS[section][0])
            people[section] = store.person()
            store.endorse(store.word("ชนิด", concept=concept), people[section])
    for section, person in people.items():
        assert _reviewers(path, "ชนิด", section=section, term="type") == {person}


#: Terms that share a keyword's name and are not the one that packs carry.
NAMESAKES = {
    "a second meaning of it": {"role": "secondary"},
    "another programming language's": {"target": "js"},
}


@pytest.mark.parametrize("order", ["stored first", "stored last"])
@pytest.mark.parametrize("which", sorted(NAMESAKES))
def test_a_namesake_of_the_term_does_not_count(tmp_path, which, order):
    path, people = tmp_path / "v2.db", {}
    terms = [("namesake", NAMESAKES[which]), ("term", {})]
    with _Store(path, "th") as store:
        for name, kind in terms if order == "stored first" else reversed(terms):
            word = store.word("คำ", concept=store.term("x", **kind), target=None)
            people[name] = store.person()
            store.endorse(word, people[name])
    assert _reviewers(path, "คำ", term="x") == {people["term"]}


@pytest.mark.parametrize("verdict", _allowed("option_screenings", "verdict"))
def test_a_word_that_moderation_withholds_has_no_reviewer(tmp_path, verdict):
    """The last verdict counts. A word with none came before moderation did."""
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        word, person = store.word("ถ้า"), store.person()
        store.offer(word, person)
        store.endorse(word, person)
        store.screen(word, "held" if verdict == "cleared" else "cleared")
        store.screen(word, verdict)
    assert _reviewers(path, "ถ้า") == ({person} if verdict == "cleared" else set())


def test_a_word_offered_for_every_programming_language_counts(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        person = store.person()
        store.endorse(store.word("ถ้า", target=None), person)
    assert _reviewers(path, "ถ้า") == {person}


#: For each pack in a script with two letter cases, one of its keywords.
CASED = {
    code: word
    for code in NUMBERS
    for word in sorted(_keywords(code).values())[:1]
    if word.swapcase() != word and credits._compare_key(word.swapcase()) == word
}


@pytest.mark.parametrize("code", sorted(CASED))
def test_a_change_of_letter_case_credits_the_new_spelling_only(tmp_path, code):
    """The store reads both spellings as one word, and the release changed
    from one to the other."""
    new, tag = CASED[code], REGISTRY[code]["bcp47"]
    old = unicodedata.normalize("NFC", new.swapcase())
    path = tmp_path / "v2.db"
    with _Store(path, tag) as store:
        for_old, for_new = store.person(), store.person()
        store.endorse(store.word(old), for_old)
        store.endorse(store.word(unicodedata.normalize("NFD", new)), for_new)
    assert _reviewers(path, new, old, tag=tag) == {for_new}
    # After any other word, both spellings are the word that is new.
    assert _reviewers(path, new, old + "x", tag=tag) == {for_old, for_new}


def test_a_word_stored_in_another_case_or_form_is_the_same_word(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "tr") as store:
        person = store.person()
        store.endorse(store.word("ＥĞER"), person)
    assert _reviewers(path, "eğer", tag="tr") == {person}
    assert _reviewers(path, "eger", tag="tr") == set()


def test_a_word_offered_in_the_parent_locale_counts_for_the_language(tmp_path):
    path = tmp_path / "v2.db"
    with _Store(path, "zh") as store:
        store.locale("zh-Hans", parent="zh")
        person = store.person()
        store.endorse(store.word("如果"), person)
    assert _reviewers(path, "如果", tag="zh-Hans") == {person}
    assert _reviewers(path, "如果", tag="zh-Hant") == set()


def test_the_review_store_is_opened_so_that_nothing_can_write_it(tmp_path):
    store = tmp_path / "v2.db"
    _review_store(store, "th", "if", "ถ้า")
    conn = credits._open(store)
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("DELETE FROM endorsements")
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("CREATE TABLE left_behind(x)")
    finally:
        conn.close()


def _refuses_to_write(release, tmp_path: Path, out: Path, why: str) -> None:
    store = tmp_path / "v2.db"
    _review_store(store, "th", "if", "ถ้า")
    with pytest.raises(credits.CreditsRefused, match=f"^CREDITS REFUSED: .*{why}"):
        _list_credits(release.bundle, store, out)


def test_the_credit_list_is_never_written_inside_the_repository(release, tmp_path):
    inside = REPO / "scripts" / "credits-probe.json"
    try:
        _refuses_to_write(release, tmp_path, inside, "inside a git checkout")
        assert not inside.exists()
    finally:
        inside.unlink(missing_ok=True)


@pytest.mark.parametrize("kind", ["clone", "worktree"])
def test_the_credit_list_is_never_written_inside_another_checkout(
    release, tmp_path, kind
):
    """The bundle's files go to a checkout of in-your-language next."""
    checkout = tmp_path / "in-your-language"
    checkout.mkdir()
    git = checkout / ".git"
    git.mkdir() if kind == "clone" else git.write_text("gitdir: elsewhere\n")
    out = checkout / "releases" / "credits.json"
    _refuses_to_write(release, tmp_path, out, "inside a git checkout")
    assert not out.parent.exists()


@pytest.mark.parametrize("way", ["a relative path", "a link"])
def test_a_checkout_is_known_whatever_way_its_path_is_given(
    release, tmp_path, monkeypatch, way
):
    folder = tmp_path / "in-your-language" / "reviews"
    folder.mkdir(parents=True)
    (folder.parent / ".git").mkdir()
    out = Path("credits.json")
    if way == "a link":
        out = tmp_path / "link" / "credits.json"
        try:
            out.parent.symlink_to(folder)
        except OSError:
            pytest.skip("this platform does not make symbolic links")
    monkeypatch.chdir(folder)
    _refuses_to_write(release, tmp_path, out, "inside a git checkout")
    assert not list(folder.iterdir())


@pytest.mark.parametrize("name", ["Legesher", "lEGESHER"])
def test_the_repository_is_known_without_git_and_in_another_letter_case(
    release, tmp_path, monkeypatch, name
):
    """A source archive has no ``.git``, and some file systems read a path the
    same in any letter case."""
    (tmp_path / "Legesher").mkdir()
    if not (tmp_path / name).exists():
        pytest.skip("this file system tells letter cases apart")
    monkeypatch.setattr(rp, "REPO", tmp_path / "Legesher")
    out = tmp_path / name / "out" / "credits.json"
    _refuses_to_write(release, tmp_path, out, "inside a git checkout")
    assert not out.parent.exists()


@pytest.mark.parametrize("out", ["folder", "file/credits.json"])
def test_a_place_that_takes_no_file_is_refused(release, tmp_path, out):
    (tmp_path / "folder").mkdir()
    (tmp_path / "file").write_text("x", encoding="utf-8")
    _refuses_to_write(release, tmp_path, tmp_path / out, "cannot be written")


def test_the_screen_says_how_many_changed_languages_have_a_reviewer(
    release, tmp_path, capsys
):
    """A store that is behind the release lists nobody, which is not silent."""
    tag = REGISTRY[MARKED]["bcp47"]
    behind, current = tmp_path / "behind.db", tmp_path / "current.db"
    with _Store(behind, tag, release.term):
        pass
    _review_store(current, tag, release.term, release.new)
    # The folder does not have to be there.
    listed = _list_credits(release.bundle, behind, tmp_path / "new" / "one" / "a.json")
    assert listed == {}
    assert capsys.readouterr().out == (
        "legesher-packs 0.2.0: 0 of 1 changed languages have a reviewer on record "
        f"(none for {MARKED}); 0 named, 0 counted\n"
    )
    _list_credits(release.bundle, current, tmp_path / "b.json")
    assert capsys.readouterr().out == (
        "legesher-packs 0.2.0: 1 of 1 changed languages have a reviewer on record; "
        "2 named, 3 counted\n"
    )


def test_the_paths_may_be_relative_as_the_runbook_writes_them(
    release, tmp_path, monkeypatch
):
    tag = REGISTRY[MARKED]["bcp47"]
    _review_store(tmp_path / "v2.db", tag, release.term, release.new)
    monkeypatch.chdir(tmp_path)
    listed = _list_credits(release.bundle, Path("v2.db"), Path("credits.json"))
    assert set(listed) == {MARKED}


def test_nobody_is_listed_for_a_bundle_that_is_not_whole(release, tmp_path):
    store, out = tmp_path / "v2.db", tmp_path / "credits.json"
    _review_store(store, REGISTRY[MARKED]["bcp47"], release.term, release.new)
    copy = _copy(release, tmp_path)
    (copy / bundle.PULL_REQUEST).write_text("another text\n", encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match="not the bundle its record names"):
        _list_credits(copy, store, out)
    assert not out.exists()


def test_the_script_reads_nothing_that_it_does_not_require(release, tmp_path):
    """So a store that lacks something it reads is refused by name, not by a
    crash halfway."""
    path = tmp_path / "v2.db"
    _review_store(path, REGISTRY[MARKED]["bcp47"], release.term, release.new)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = OFF")
    for kind, name in conn.execute(
        "SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view')"
        " AND name NOT LIKE 'sqlite_%'"
    ).fetchall():
        if name not in credits.REQUIRED:
            conn.execute(f"DROP {kind} {name}")
    conn.commit()
    conn.close()
    conn = credits._open(path)
    try:
        assert set(credits.credits_for(release.record, conn)["languages"]) == {MARKED}
    finally:
        conn.close()


@pytest.mark.parametrize("name", credits.REQUIRED)
def test_a_store_without_a_table_the_script_reads_is_refused(tmp_path, name):
    path = tmp_path / "v2.db"
    with _Store(path, "th") as store:
        ((kind,),) = store.conn.execute(
            "SELECT type FROM sqlite_master WHERE name = ?", (name,)
        ).fetchall()
        store.conn.commit()
        store.conn.execute("PRAGMA foreign_keys = OFF")
        store.conn.execute(f"DROP {kind} {name}")
    with pytest.raises(credits.CreditsRefused, match=f"it has no {name}"):
        credits._open(path)


def test_a_file_that_is_not_the_review_store_is_refused(release, tmp_path):
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    text = tmp_path / "notes.db"
    text.write_text("not a database, and long enough to have a header" * 4)
    for path, why in (
        (
            empty,
            f"is not the review store: it has no {', '.join(sorted(credits.REQUIRED))}",
        ),
        (text, "is not a database"),
        (tmp_path / "absent.db", "is not a file"),
    ):
        with pytest.raises(credits.CreditsRefused, match=why):
            _list_credits(release.bundle, path, tmp_path / "credits.json")


def _credits_file(tmp_path: Path, languages: Any, **fields: Any) -> Path:
    data = {
        "format": 1,
        "package": "legesher-packs",
        "version": "0.2.0",
        "languages": languages,
    }
    data.update(fields)
    path = tmp_path / "credits.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _entry(**fields: Any) -> dict[str, Any]:
    return {"credited": [], "anonymous": 0, **fields}


@pytest.mark.parametrize(
    ("languages", "fields", "why"),
    [
        ({UNCHANGED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({RENUMBERED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({REMOVED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({TAGGED: _entry(anonymous=1)}, {}, "has no changed word"),
        ({"qqq": _entry(anonymous=1)}, {}, "has no changed word"),
        ([], {}, "languages is an object"),
        ({MARKED: _entry()}, {"version": "0.1.0"}, "the bundle is 0.2.0"),
        ({MARKED: _entry()}, {"package": "another"}, "not a format 1 credit list"),
        ({MARKED: _entry()}, {"format": 2}, "not a format 1 credit list"),
        ({MARKED: _entry()}, {"notes": "x"}, "holds exactly format"),
        ({MARKED: _entry(words={"if": ["a"]})}, {}, "exactly credited and anonymous"),
        ({MARKED: {"credited": []}}, {}, "exactly credited and anonymous"),
        ({MARKED: ["credited", "anonymous"]}, {}, "exactly credited and anonymous"),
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
        ({MARKED: _entry(credited=[{"name": 7}])}, {}, "a name is text"),
        ({MARKED: _entry(credited=[{"handle": 7}])}, {}, "not a GitHub handle"),
        ({MARKED: _entry(credited=[{"name": "สม\ud800"}])}, {}, "no control character"),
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


@pytest.mark.parametrize("text", [None, "", "not json", "null", "[]", "{}"])
def test_a_file_that_is_no_credit_list_is_refused(release, tmp_path, text):
    path = tmp_path / "credits.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    with pytest.raises(bundle.BundleRefused, match=r"(not|:) a credit list"):
        bundle.credit(_copy(release, tmp_path), path)


#: What someone may have typed as their name or handle that a page cannot
#: show, and the reason given for it.
NOT_SHOWABLE = {
    "nothing": ("name", "", "1 to 100 characters"),
    "spaces alone": ("name", " \u3000\t", "1 to 100 characters"),
    "more than a line": ("name", "ก" * 101, "1 to 100 characters"),
    "joiners alone": ("name", "\u200d\u200c", "at least one letter or number"),
    "marks alone": ("name", "\u0e31\u0301", "at least one letter or number"),
    "a blank pattern": ("name", "\u2800", "at least one letter or number"),
    "a stretched line": ("name", "\u0640\u0640", "at least one letter or number"),
    "a line break": ("name", "สม\nชาย", "no control character"),
    "a line separator": ("name", "สม\u2028ชาย", "no control character"),
    "a paragraph separator": ("name", "สม\u2029ชาย", "no control character"),
    "a private character": ("name", "สม\ue000", "no control character"),
    "an unassigned character": ("name", "สม\u0378", "no control character"),
    "a no-break space": ("name", "สม\u00a0ชาย", "no space but"),
    "a zero-width space": ("name", "สม\u200bชาย", "invisible"),
    "a direction override": ("name", "สม\u202eชาย", "direction-changing"),
    "a direction isolate": ("name", "สม\u2066ชาย", "direction-changing"),
    "an address": ("name", "สมชาย@example.org", "not a handle, an address"),
    "a link": ("name", "https://example.org", "or a link"),
    "a handle with two hyphens": ("handle", "a--b", "not a GitHub handle"),
    "a handle with a hyphen first": ("handle", "-ab", "not a GitHub handle"),
    "a handle with a hyphen last": ("handle", "ab-", "not a GitHub handle"),
    "a handle with a slash": ("handle", "a/b", "not a GitHub handle"),
    "a handle with its sign": ("handle", "@ab", "not a GitHub handle"),
    "a handle with a line break": ("handle", "ab\n", "not a GitHub handle"),
    "a handle of 40 letters": ("handle", "a" * 40, "not a GitHub handle"),
}


@pytest.mark.parametrize("what", sorted(NOT_SHOWABLE))
def test_a_list_with_a_name_that_cannot_be_shown_is_refused(release, tmp_path, what):
    kind, value, reason = NOT_SHOWABLE[what]
    copy = _copy(release, tmp_path)
    before = _note(copy)
    listed = _credits_file(tmp_path, {MARKED: _entry(credited=[{kind: value}])})
    with pytest.raises(bundle.BundleRefused, match=re.escape(reason)) as refused:
        bundle.credit(copy, listed)
    assert f"{MARKED}.credited[0]" in str(refused.value)
    assert _note(copy) == before


@pytest.mark.parametrize("what", sorted(NOT_SHOWABLE))
def test_one_name_that_cannot_be_shown_leaves_the_others_named(
    release, tmp_path, capsys, what
):
    """That person is counted, and the screen says why without the name."""
    kind, value, reason = NOT_SHOWABLE[what]
    column = {"handle": "github_handle", "name": "display_name"}[kind]
    store = tmp_path / "v2.db"
    with _Store(store, REGISTRY[MARKED]["bcp47"], release.term) as filled:
        word = filled.word(release.new)
        odd = filled.person(kind, **{column: value})
        filled.endorse(word, odd)
        filled.endorse(word, filled.person("name", display_name=NAME))
    copy, out = _copy(release, tmp_path), tmp_path / "credits.json"
    assert _list_credits(copy, store, out) == {
        MARKED: {"credited": [{"name": NAME}], "anonymous": 1}
    }
    screen = "".join(capsys.readouterr())
    (line,) = [line for line in screen.splitlines() if odd in line]
    assert MARKED in line and reason in line
    assert not value.strip() or value.strip() not in screen
    bundle.credit(copy, out)
    assert f"Reviewed by: {NAME} and 1 anonymous reviewer." in _note(copy)


#: Names in scripts whose letters combine, each as a person might give it.
SCRIPT_NAMES = {
    "Devanagari": "सान्वी क़ुरैशी",
    "Sinhala with a joiner": "ශ්‍රීමා පෙරේරා",
    "pointed Hebrew": "שָׂרָה כֹּהֵן",
    "vocalised Arabic": "فَاطِمَة الزَّهْرَاء",
    "Arabic with a stretched letter": "مُحَمَّـد العَلِيّ",
    "Thai": "สมหญิง ใจดี",
    "CJK": "王小明",
    "Japanese with its own space": "山田\u3000太郎",
    "Persian with a non-joiner": "می‌خواهم نویسنده",
}


@pytest.mark.parametrize("script", sorted(SCRIPT_NAMES))
def test_a_name_keeps_its_letters_in_every_script(release, tmp_path, script):
    """It is composed, and loses only the spaces typed around it."""
    composed = unicodedata.normalize("NFC", SCRIPT_NAMES[script])
    typed = f"\u3000{unicodedata.normalize('NFD', composed)} "
    copy = _copy(release, tmp_path)
    listed = _credits_file(tmp_path, {MARKED: _entry(credited=[{"name": typed}])})
    bundle.credit(copy, listed)
    line = next(
        line for line in _note(copy).splitlines() if line.startswith("Reviewed by:")
    )
    assert line.encode("utf-8") == f"Reviewed by: {composed}.".encode()


@pytest.mark.parametrize(
    "person", [{"name": "ก" * bundle.MAX_NAME}, {"handle": "a" * 39}, {"handle": "a"}]
)
def test_a_name_and_a_handle_may_be_as_long_as_the_limit(person):
    assert bundle.checked_person(person) == person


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
            _entry(credited=[{"handle": "B-b"}, {"handle": "a-a"}, {"handle": "b-b"}]),
            "Reviewed by: [@a-a](https://github.com/a-a) and "
            "[@B-b](https://github.com/B-b).",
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


def test_the_whole_note_word_for_word(release, tmp_path):
    """The text is public, so this is every line of it, for a release in which
    each kind of thing happened to one language."""
    copy = _copy(release, tmp_path)
    reviewed = _entry(credited=[{"handle": HANDLE}, {"name": NAME}], anonymous=1)
    bundle.credit(copy, _credits_file(tmp_path, {MARKED: reviewed}))

    def heading(code: str) -> str:
        language = REGISTRY[code]
        own = (
            f" ({language['native']})" if language["native"] != language["name"] else ""
        )
        return f"{language['name']}{own}, `{language['bcp47']}`"

    def page(code: str) -> str:
        return f"[Reference page](../reference/{REGISTRY[code]['bcp47']}.md)"

    was = {code: _earlier(NUMBERS[code]) for code in (MARKED, RENUMBERED)}
    hub = "https://huggingface.co/datasets/legesher/language-packs"
    assert (
        _note(copy)
        == f"""\
# Language packs release 0.2.0

`legesher-packs` 0.2.0 carries every language's words for Legesher. Its words are \
compared with legesher-packs 0.1.0.

- Package: [`legesher-packs` 0.2.0](https://pypi.org/project/legesher-packs/0.2.0/)
- Dataset: [`legesher/language-packs`]({hub}/tree/language-packs-v0.7.0) 0.7.0, \
revision `language-packs-v0.7.0`
- Built from commit `aaaaaaaaaaaa` of `legesher/legesher`

| Languages | Count |
| --- | --- |
| Words changed | 1 |
| New | 1 |
| Removed | 1 |
| Words unchanged | 2 |

## Words that changed

A change is listed once, at the oldest Python version it applies to.

### {heading(MARKED)}

Pack release `{was[MARKED]}` to `{NUMBERS[MARKED]}`. {page(MARKED)}.

| Python | Kind | Term | Before | After |
| --- | --- | --- | --- | --- |
| 3.10 | keyword | `{release.term}` | `{release.old}` | `{release.new}` |

Reviewed by: {ACCOUNT}, {NAME} and 1 anonymous reviewer.

## New languages

### {heading(TAGGED)}

Pack release `{NUMBERS[TAGGED]}`. {page(TAGGED)}.

## Removed languages

- {heading(REMOVED)}: last pack release `{NUMBERS[REMOVED]}`

## Release numbers that moved with the same words

These packs changed something other than a word, such as an error message or a note.

- {heading(RENUMBERED)}: `{was[RENUMBERED]}` to `{NUMBERS[RENUMBERED]}`

## How a word changes

Words change through review. Copy your language's page from `reference/` to \
`reviews/`, mark what you would change, and open a pull request. The \
[reviewing guide](../REVIEWING.md) walks through each step.

Reviewers are named here only when they chose to be credited by their handle or by a \
name. Everyone else is counted. \
[Your contributions and your data](../CONTRIBUTOR_PRIVACY.md#credit) says how to \
change that choice.
"""
    )


# -- the workflow --------------------------------------------------------------


@pytest.fixture(scope="module")
def workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _step(job: dict, text: str) -> dict:
    """The one step of a job that runs, or is given, ``text``."""
    found = [s for s in job["steps"] if text in f"{s.get('run')} {s.get('with')}"]
    assert len(found) == 1, f"{len(found)} steps hold {text!r}"
    return found[0]


def _option(step: dict, flag: str) -> str:
    words = shlex.split(step["run"])
    return words[words.index(flag) + 1]


def test_only_a_run_that_publishes_the_package_saves_a_bundle(workflow):
    """A later run of the same version, which moves the dataset or finishes the
    first one, compares the release with itself: its note would list no word."""
    plan, publish = workflow["jobs"]["plan"], workflow["jobs"]["publish"]
    build = _step(plan, "packs_release_bundle.py build")
    upload = _step(plan, "legesher-packs-in-your-language")
    # Nothing else decides whether a step runs, or lets it fail unseen.
    assert set(build) == {"name", "if", "run"}
    assert set(upload) == {"name", "if", "uses", "with"}
    assert _step(plan, "release_packs.py plan")["id"] == "plan"
    assert publish["if"] == "needs.plan.outputs.publish_package == 'true'"
    assert build["if"] == upload["if"] == "steps.plan.outputs.publish_package == 'true'"


def test_the_bundle_is_built_from_the_words_and_saved_from_where_it_was_built(
    workflow,
):
    plan = workflow["jobs"]["plan"]
    words, checked, build, upload = (
        _step(plan, text)
        for text in (
            "release_packs.py words",
            "release_packs.py check-build",
            "packs_release_bundle.py build",
            "legesher-packs-in-your-language",
        )
    )
    order = [plan["steps"].index(step) for step in (words, checked, build, upload)]
    assert order == sorted(order)
    assert _option(build, "--work") == _option(words, "--work")
    folder = _option(build, "--out").replace("$RUNNER_TEMP", "${{ runner.temp }}")
    assert upload["uses"].startswith("actions/upload-artifact@")
    assert upload["with"] == {
        "name": "legesher-packs-in-your-language",
        "path": f"{folder}/",
        "if-no-files-found": "error",
        "retention-days": 90,
    }


def _run_as_written(command: str, places: dict[str, Path]) -> None:
    """Run a command of either script with each place in it filled in."""
    for place, path in places.items():
        command = command.replace(place, str(path))
    words = shlex.split(command)
    at = next(i for i, word in enumerate(words) if word.startswith("scripts/"))
    script = {"packs_release_bundle": bundle, "packs_release_credits": credits}
    assert script[Path(words[at]).stem].main(words[at + 1 :]) == 0


def test_the_runs_own_command_builds_the_bundle_that_it_saves(
    release, workflow, tmp_path, monkeypatch, capsys
):
    shutil.copytree(release.work, tmp_path / "release")
    _build_in(monkeypatch, release.checkout, release.tree)
    plan = workflow["jobs"]["plan"]
    build = _step(plan, "packs_release_bundle.py build")
    _run_as_written(build["run"], {"$RUNNER_TEMP": tmp_path})
    assert capsys.readouterr().out == (
        "legesher-packs 0.2.0 for legesher/in-your-language: 6 files; 1 changed, "
        "1 new, 1 removed, 2 unchanged; credits not added\n"
    )
    saved = _step(plan, "legesher-packs-in-your-language")["with"]["path"]
    built = Path(saved.replace("${{ runner.temp }}", str(tmp_path)))
    assert bundle.check(built) == release.record


def test_the_runbooks_own_commands_credit_the_bundle(
    release, workflow, tmp_path, capsys
):
    """Each command of the section, in its order, on a bundle as downloaded."""
    text = RUNBOOK.read_text(encoding="utf-8")
    section = text.split("\n### The in-your-language pull request\n")[1].split(
        "\n### "
    )[0]
    blocks = "".join(re.findall(r"```bash\n(.*?)```", section, re.DOTALL))
    download, *commands = re.sub(r"\\\n\s*", "", blocks).strip().splitlines()
    saved = _step(workflow["jobs"]["plan"], "legesher-packs-in-your-language")["with"]
    assert f" -n {saved['name']} " in download
    store = tmp_path / "v2.db"
    _review_store(store, REGISTRY[MARKED]["bcp47"], release.term, release.new)
    places = {
        "<bundle>": _copy(release, tmp_path),
        "libs/i18n/build/translations_v2.db": store,
        "<a folder outside any git checkout>": tmp_path,
        "<the same folder>": tmp_path,
    }
    for command in commands:
        _run_as_written(command, places)
    said = [line.rpartition("; ")[2] for line in capsys.readouterr().out.splitlines()]
    assert said == ["credits not added", "2 named, 3 counted", "credits added"]
    assert "Reviewed by: " in _note(places["<bundle>"])


def test_no_job_can_write_to_in_your_language(workflow):
    """The bundle is saved, and the pull request is opened by hand. That the
    plan job holds no secret is in test_release_packs.py."""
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
    # The release token is for this repository unless its step names another.
    (minted,) = [
        step["with"]
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if "create-github-app-token" in step.get("uses", "")
    ]
    assert set(minted) == {"app-id", "private-key", "permission-contents"}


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


@pytest.fixture(scope="module")
def marks() -> dict[str, str]:
    """Each file git tracks in the packs' folders, and its generated mark."""

    def git(*args: str, given: str | None = None) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=REPO,
            input=given,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    folder = (TREE / TARGET).relative_to(REPO).as_posix()
    tracked = git("ls-files", "-z", folder)
    out = git("check-attr", "-z", "linguist-generated", "--stdin", given=tracked)
    fields = out.split("\0")
    return dict(zip(fields[0::3], fields[2::3], strict=False))


@pytest.mark.parametrize("code", PACKS)
def test_the_files_made_from_the_database_are_marked_and_no_others(marks, code):
    folder = f"{(TREE / TARGET / code).relative_to(REPO).as_posix()}/"
    own = {p.removeprefix(folder): m for p, m in marks.items() if p.startswith(folder)}
    module = f"legesher_i18n_{TARGET}_{code}"
    made = {
        f"{module}/packs/{t.name}" for t in (_module(TREE, code) / "packs").iterdir()
    }
    made.add("REFERENCE.md")
    assert len(made) > 1 and made < set(own)
    assert {path for path, mark in own.items() if mark == "set"} == made
