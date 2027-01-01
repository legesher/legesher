"""The pack reference data is what the installed legesher-packs holds, and nothing else.

Languages and words come from the installed package itself, never a list in
this file. A fixture package is a copy of the installed one with one thing
changed, so its layout is the layout a user installs.
"""

from __future__ import annotations

import builtins
import compileall
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import types
import unicodedata
from importlib import metadata
from pathlib import Path

import pytest
import yaml

DOCS = Path(__file__).resolve().parents[2]
REPO = DOCS.parent
SCRIPT = DOCS / "scripts" / "generate_pack_reference.py"

sys.path.insert(0, str(DOCS / "scripts"))
import generate_pack_reference as gpr  # noqa: E402

reference = gpr.reference

# Read at collection time: every test below is parametrized from the package.
INSTALLED = gpr.installed_package_root()
MANIFEST = gpr.load_manifest(INSTALLED)
CODES = sorted(MANIFEST["languages"][gpr.TARGET])
REGISTRY = gpr.load_registry()
CANONICAL = json.loads(reference.LANGUAGES_JSON.read_text(encoding="utf-8"))[
    "canonical_language"
]

#: Pack files in this repository. The generator must never read one.
TREE_PACK_DIRS = (
    REPO / "libs" / "i18n" / "language-packs",
    REPO / "libs" / "i18n" / "legesher_i18n" / "bundled_packs",
)


@pytest.fixture(scope="session")
def baseline() -> tuple[dict, dict[str, dict]]:
    """``(index, languages)`` generated from the installed package."""
    return gpr.build_reference(INSTALLED, REGISTRY)


def package_copy(dest: Path, codes: list[str] | None = None) -> Path:
    """A copy of the installed package under *dest*, importable from *dest*.

    With *codes*, only those languages and the canonical one are copied, which
    is all ``build_language`` reads. Without, the whole package and its
    distribution metadata, so ``dest`` on ``PYTHONPATH`` is an install.
    """
    root = dest / gpr.IMPORT_NAME
    if codes is None:
        shutil.copytree(INSTALLED, root, ignore=shutil.ignore_patterns("__pycache__"))
        for info in INSTALLED.parent.glob(f"{gpr.IMPORT_NAME}-*.dist-info"):
            shutil.copytree(info, dest / info.name)
        return root
    (root / gpr.TARGET).mkdir(parents=True)
    shutil.copy2(INSTALLED / "manifest.json", root / "manifest.json")
    shutil.copy2(
        INSTALLED / gpr.TARGET / "version-index.yml",
        root / gpr.TARGET / "version-index.yml",
    )
    for code in sorted({*codes, CANONICAL}):
        shutil.copytree(INSTALLED / gpr.TARGET / code, root / gpr.TARGET / code)
    return root


def edit_pack_file(path: Path, mutate) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def restamp(root: Path) -> None:
    """Write the checksums of the files under *root* into its manifest, as a build does."""
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["files"] = {
        name: "sha256:" + hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in manifest["files"]
    }
    path.write_text(json.dumps(manifest), encoding="utf-8")


def _marks(word: str) -> int:
    """Combining marks and joiners in *word*: what a careless copy loses."""
    return sum(
        unicodedata.category(char) in ("Mn", "Mc") or char in "\u200c\u200d"
        for char in word
    )


def pick_change(code: str, language: dict) -> tuple[str, str, str, str]:
    """``(section, term, old word, new word)`` for one word of *language* to change.

    The word with the most combining marks and joiners among those stated in
    the pack's first version file only, so the change is one line of one file.
    The old word is read from that file, not from *language*, so a test that
    compares the two sees a mark the generator lost. The new word is the old
    one doubled: the pack's own script, marks included.
    """
    packs_dir = reference.find_packs_dir(code, INSTALLED / gpr.TARGET)
    layers = reference.version_layers(packs_dir)
    stated_later = {
        (section, str(term))
        for _version, data in layers[1:]
        for section in reference.SECTIONS
        for term in data.get(section) or {}
    }
    stated = layers[0][1]
    words = {row["word"] for section in language["sections"] for row in section["rows"]}
    candidates = [
        (section["id"], row["term"], stated[section["id"]][row["term"]])
        for section in language["sections"]
        for row in section["rows"]
        if row["term"] in (stated.get(section["id"]) or {})
        and (section["id"], row["term"]) not in stated_later
    ]
    assert candidates, f"{code}: no word is stated in the first version file only"
    section, term, old = max(candidates, key=lambda item: _marks(item[2]))
    new = old + old
    while new in words:
        new += old
    return section, term, old, new


def change_word(root: Path, code: str, section: str, term: str, new: str) -> None:
    packs_dir = reference.find_packs_dir(code, root / gpr.TARGET)
    first = min(packs_dir.glob("3.*.yml"), key=lambda p: reference._version_key(p.stem))

    def mutate(data: dict) -> None:
        assert term in data[section], f"{first}: no {section}.{term}"
        data[section][term] = new

    edit_pack_file(first, mutate)


def rows_of(language: dict) -> dict[str, dict]:
    return {
        f"{section['id']}.{row['term']}": row
        for section in language["sections"]
        for row in section["rows"]
    }


# --- the committed data -------------------------------------------------------


def test_committed_data_matches_the_installed_package(tmp_path, baseline):
    index, languages = baseline
    gpr.write_reference(tmp_path, index, languages)
    found = gpr.differences(tmp_path, gpr.DEFAULT_OUT)
    assert found == [], (
        f"docs/pack-reference is out of date against the installed "
        f"{gpr.DISTRIBUTION} {MANIFEST['version']}: {found}. "
        "Run `make generate-pack-reference` and commit the result."
    )


def test_the_pin_is_the_version_the_data_was_built_from():
    requirements = (DOCS / "scripts" / "requirements.txt").read_text(encoding="utf-8")
    pins = re.findall(rf"^{re.escape(gpr.DISTRIBUTION)}==(\S+)$", requirements, re.M)
    assert len(pins) == 1, (
        f"docs/scripts/requirements.txt must pin {gpr.DISTRIBUTION} exactly once "
        f"with ==, found {pins}"
    )
    committed = json.loads((gpr.DEFAULT_OUT / "index.json").read_text(encoding="utf-8"))
    assert committed["package"] == {"name": gpr.DISTRIBUTION, "version": pins[0]}
    assert metadata.version(gpr.DISTRIBUTION) == pins[0]


def test_every_language_of_the_package_has_a_file_and_an_index_row(baseline):
    index, languages = baseline
    assert sorted(languages) == CODES
    assert [entry["code"] for entry in index["languages"]] == CODES
    for entry in index["languages"]:
        assert entry["release"] == MANIFEST["languages"][gpr.TARGET][entry["code"]]


@pytest.mark.parametrize("code", CODES)
def test_a_language_file_round_trips_with_one_row_per_line(code, baseline):
    language = baseline[1][code]
    text = gpr._dump_language(language)
    assert json.loads(text) == language
    rows = sum(len(section["rows"]) for section in language["sections"])
    assert (
        sum(line.lstrip().startswith('{"term"') for line in text.splitlines()) == rows
    )


@pytest.mark.parametrize("code", CODES)
def test_a_page_covers_the_python_versions_its_pack_ships(code, baseline):
    """The versions are the package's files, never a newer one this repository knows."""
    prefix = f"{gpr.TARGET}/{code}/"
    shipped = sorted(
        (
            Path(name).stem
            for name in MANIFEST["files"]
            if name.startswith(prefix) and name.endswith(".yml")
        ),
        key=reference._version_key,
    )
    assert shipped, f"the manifest lists no version file for {code}"
    language = baseline[1][code]
    assert language["python_versions"] == shipped
    assert language["python"] == shipped[-1]


# --- Python's own names ---------------------------------------------------------

#: What this interpreter calls its built-in names, by lowercase spelling.
KNOWN = {name.lower(): name for name in dir(builtins)}


@pytest.mark.parametrize("code", CODES)
def test_the_python_column_is_what_a_reader_types(code, baseline):
    """The packs key exceptions in lowercase; Python has no ``valueerror``."""
    names = [
        row["english"]
        for section in baseline[1][code]["sections"]
        if section["id"] in ("builtins", "exceptions")
        for row in section["rows"]
    ]
    misspelled = [n for n in names if n.lower() in KNOWN and not hasattr(builtins, n)]
    assert misspelled == [], f"{code}: not Python's spelling: {misspelled}"


def test_every_exception_has_a_spelling_on_any_interpreter(baseline):
    """Including one newer than the interpreter that generates the pages."""
    rows = [
        row
        for section in baseline[1][CANONICAL]["sections"]
        if section["id"] == "exceptions"
        for row in section["rows"]
    ]
    assert rows, "the package has no exceptions"
    assert [row["term"] for row in rows if row["english"].islower()] == []
    # The names written down by hand are this Python's own, where it has them.
    for name in gpr.NEWER_NAMES:
        assert KNOWN.get(name.lower(), name) == name


@pytest.mark.parametrize("unknown", gpr.NEWER_NAMES)
def test_a_name_with_no_known_spelling_is_refused(unknown, monkeypatch):
    """A built-in as much as an exception: neither is written in lowercase on a guess."""
    others = tuple(name for name in gpr.NEWER_NAMES if name != unknown)
    monkeypatch.setattr(gpr, "NEWER_NAMES", others)
    # An interpreter without the name. The real module stays whole: pytest runs on it.
    older = {name: None for name in dir(builtins) if name != unknown}
    monkeypatch.setattr(gpr, "builtins", types.SimpleNamespace(**older))
    with pytest.raises(gpr.PackReferenceError, match=rf"\.{unknown.lower()}\b"):
        gpr.build_reference(INSTALLED, REGISTRY)


def test_a_word_equal_to_its_own_key_is_the_name_itself(baseline):
    """``typeerror: typeerror`` says the name stays, and the engine writes TypeError."""
    kept = 0
    for code in CODES:
        layers = reference.version_layers(
            reference.find_packs_dir(code, INSTALLED / gpr.TARGET)
        )
        for key, row in rows_of(baseline[1][code]).items():
            section, term = key.split(".", 1)
            stated = [
                data[section][term]
                for _version, data in layers
                if term in (data.get(section) or {})
            ]
            if not stated:  # no word yet
                assert row["word"] is None, (code, key)
                continue
            stays = stated[-1] == term
            # Any other word is the package file's own bytes.
            assert row["word"] == (row["english"] if stays else stated[-1]), (
                code,
                key,
            )
            kept += stays and section == "exceptions"
    assert kept, "no exception of the package keeps its name"


# --- the list page's own sentences --------------------------------------------

#: The Supported Languages page in every site language, found, not listed.
LIST_PAGES = sorted(
    (DOCS / "src" / "content" / "docs").glob("**/reference/supported-languages.mdx")
)
#: The marker a page carries while its sentences say every pack has one stage.
STAGE_CLAIM = re.compile(r"\{/\* every-pack-stage: (\w+)\b")


def packs_not_at(entries: list[dict], stage: str) -> dict[str, str]:
    """``code -> status`` for every pack the list does not show at *stage*."""
    shown = {
        entry["code"]: "deprecated" if entry["deprecated"] else entry["stage"]
        for entry in entries
    }
    return {code: status for code, status in shown.items() if status != stage}


@pytest.mark.parametrize(
    "page", LIST_PAGES, ids=lambda page: page.relative_to(DOCS).as_posix()
)
def test_a_list_page_that_says_every_pack_has_one_stage_is_right(page, baseline):
    """The sentence is written by hand; the list under it is not."""
    claimed = STAGE_CLAIM.findall(page.read_text(encoding="utf-8"))
    assert len(claimed) <= 1, f"{page}: more than one every-pack-stage marker"
    for stage in claimed:
        assert stage in gpr.STAGES, f"{page}: {stage!r} is not a stage"
        moved = packs_not_at(baseline[0]["languages"], stage)
        assert moved == {}, (
            f"{page.relative_to(REPO)} says every pack is {stage}, but in the "
            f"installed {gpr.DISTRIBUTION} {MANIFEST['version']}: {moved}. Rewrite "
            "the sentences that say so, then change or remove the marker."
        )


def test_every_language_of_the_list_page_makes_the_same_stage_claim():
    assert LIST_PAGES, "no reference/supported-languages.mdx page was found"
    claims = {
        page.relative_to(DOCS).as_posix(): STAGE_CLAIM.findall(
            page.read_text(encoding="utf-8")
        )
        for page in LIST_PAGES
    }
    assert len({tuple(found) for found in claims.values()}) == 1, claims


# --- where the data is read from ---------------------------------------------

_AUDIT = """
import json, os, sys
seen = []
def hook(event, args):
    if event in ("open", "os.scandir", "os.listdir") and args:
        target = args[0]
        if isinstance(target, (str, bytes, os.PathLike)):
            seen.append(os.path.realpath(os.fsdecode(target)))
sys.addaudithook(hook)
sys.path.insert(0, sys.argv[1])
import generate_pack_reference as g
root = g.installed_package_root()
manifest = g.load_manifest(root)
g.check_installed_version(manifest)
g.check_files(root, manifest)
g.build_reference(root, g.load_registry())
# What a test asks for on purpose, to show the audit reports it.
if sys.argv[2:3] == ["open"]:
    open(sys.argv[3], encoding="utf-8").close()
if sys.argv[2:3] == ["import"]:
    __import__(g.IMPORT_NAME)
imported = [
    name
    for name in sys.modules
    if name.split(".")[0] == g.IMPORT_NAME or name.startswith("legesher_i18n_python_")
]
print(json.dumps({"read": sorted(set(seen)), "imported": sorted(imported)}))
"""


def _audit(*asked: str) -> dict:
    """What one generation read and imported: ``{"read": [...], "imported": [...]}``."""
    done = subprocess.run(
        [sys.executable, "-c", _AUDIT, str(DOCS / "scripts"), *asked],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _paths_read(extra: Path | None = None) -> list[Path]:
    asked = () if extra is None else ("open", str(extra))
    return [Path(path) for path in _audit(*asked)["read"]]


def _under(path: Path, parents: tuple[Path, ...]) -> bool:
    return any(path == parent or parent in path.parents for parent in parents)


def test_generation_reads_no_pack_file_from_the_working_tree():
    read = _paths_read()
    tree = tuple(directory.resolve() for directory in TREE_PACK_DIRS)
    from_tree = [str(path) for path in read if _under(path, tree)]
    assert from_tree == [], f"read from this repository's pack tree: {from_tree}"

    # The hook saw the real reads: every pack file the package lists was opened.
    installed = INSTALLED.resolve()
    expected = {
        (installed / name).resolve()
        for name in MANIFEST["files"]
        if name.startswith(f"{gpr.TARGET}/") and name.endswith(".yml")
    }
    assert expected, "the manifest lists no pack files"
    missing = sorted(str(path) for path in expected - set(read))
    assert missing == [], f"pack files of the installed package never read: {missing}"


def test_the_read_audit_sees_a_read_of_the_working_tree():
    """The audit above can fail: a tree pack file opened on purpose is reported."""
    tree_file = next(
        TREE_PACK_DIRS[0].glob("python/*/legesher_i18n_python_*/packs/3.*.yml")
    )
    read = _paths_read(extra=tree_file)
    tree = tuple(directory.resolve() for directory in TREE_PACK_DIRS)
    assert [path for path in read if _under(path, tree)] == [tree_file.resolve()]


def test_generation_imports_nothing_from_the_package():
    """The package is data: it is found and read, and none of its code runs."""
    assert _audit()["imported"] == []


def test_the_import_audit_sees_an_import_of_the_package():
    """The audit above can fail: the package imported on purpose is reported."""
    assert _audit("import")["imported"] == [gpr.IMPORT_NAME]


# --- a fixture package with one changed word --------------------------------


@pytest.mark.parametrize("code", CODES)
def test_one_changed_word_changes_exactly_its_row(code, tmp_path, baseline):
    before = baseline[1][code]
    section, term, old, new = pick_change(code, before)
    root = package_copy(tmp_path, [code])
    change_word(root, code, section, term, new)

    after = gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)

    key = f"{section}.{term}"
    before_rows, after_rows = rows_of(before), rows_of(after)
    changed = [name for name in before_rows if before_rows[name] != after_rows[name]]
    assert changed == [key]
    assert before_rows[key]["word"] == old
    # Byte for byte: marks and joiners kept, nothing normalized or escaped.
    assert after_rows[key]["word"] == new
    assert new in gpr._dump_language(after)
    assert {k: v for k, v in after.items() if k != "sections"} == {
        k: v for k, v in before.items() if k != "sections"
    }


def test_the_changed_words_include_combining_marks_and_right_to_left(baseline):
    """The parametrized test above is not Latin only: the package's own words say so."""
    picked = {code: pick_change(code, baseline[1][code])[3] for code in CODES}
    with_marks = sorted(code for code, word in picked.items() if _marks(word))
    assert with_marks, "no language's changed word has a combining mark or joiner"
    assert any(baseline[1][code]["rtl"] for code in with_marks), (
        f"no right-to-left language among those with marks: {with_marks}"
    )


def test_a_word_that_differs_by_python_version_keeps_every_form(baseline):
    """Each form is the package file's own bytes, zero-width joiners included."""
    checked = 0
    joined = 0
    for code in CODES:
        layers = dict(
            reference.version_layers(
                reference.find_packs_dir(code, INSTALLED / gpr.TARGET)
            )
        )
        for key, row in rows_of(baseline[1][code]).items():
            if "earlier" not in row:
                continue
            section, term = key.split(".", 1)
            assert row["word"] == layers[row["from"]][section][term], (code, key)
            for first, _last, word in row["earlier"]:
                assert word == layers[first][section][term], (code, key, first)
                assert word != row["word"]
            checked += 1
            joined += "\u200d" in row["word"]
    assert checked, "no word of the package differs by Python version"
    assert joined, "no such word carries a zero-width joiner"


def test_a_term_the_pack_has_no_word_for_keeps_its_row(tmp_path, baseline):
    """The page says there is no word yet; the term is not left out of the table."""
    index, languages = baseline
    code = next(code for code in CODES if code != CANONICAL)
    section, term, *_ = pick_change(code, languages[code])
    root = package_copy(tmp_path, [code])
    first = min(
        reference.find_packs_dir(code, root / gpr.TARGET).glob("3.*.yml"),
        key=lambda p: reference._version_key(p.stem),
    )
    edit_pack_file(first, lambda data: data[section].pop(term))

    after = gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)

    assert list(rows_of(after)) == list(rows_of(languages[code]))
    assert rows_of(after)[f"{section}.{term}"]["word"] is None
    before = next(entry for entry in index["languages"] if entry["code"] == code)
    counted = {**before["terms"], section: before["terms"][section] - 1}
    assert gpr.index_entry(after)["terms"] == counted


def _marked_rtl_language(baseline) -> str:
    """A right-to-left language whose changed word carries combining marks."""
    for code in CODES:
        language = baseline[1][code]
        if language["rtl"] and _marks(pick_change(code, language)[3]):
            return code
    raise AssertionError(
        "the package has no right-to-left language with combining marks"
    )


@pytest.fixture
def changed_install(tmp_path, baseline):
    """A whole install with one changed word: ``(directory to put on PYTHONPATH, code, ...)``."""
    code = _marked_rtl_language(baseline)
    section, term, old, new = pick_change(code, baseline[1][code])
    site = tmp_path / "site"
    root = package_copy(site)
    change_word(root, code, section, term, new)
    restamp(root)
    return site, code, section, term, old, new


def _run_generator(site: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(site)}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env
    )


def test_the_generator_reads_whichever_package_is_installed(changed_install, tmp_path):
    site, code, section, term, _, new = changed_install
    out = tmp_path / "out"
    done = _run_generator(site, "--out", str(out))
    assert done.returncode == 0, done.stderr
    language = json.loads(
        (out / "languages" / f"{code}.json").read_text(encoding="utf-8")
    )
    assert rows_of(language)[f"{section}.{term}"]["word"] == new


def test_check_fails_and_names_the_language_whose_word_changed(changed_install):
    site, code, *_ = changed_install
    done = _run_generator(site, "--check")
    assert done.returncode == 1
    differing = re.findall(r"^  (\w[\w ]*: \S+)$", done.stderr, re.M)
    assert differing == [f"differs: languages/{code}.json"], done.stderr


def test_check_passes_against_the_installed_package():
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr


# --- the page ---------------------------------------------------------------

ASTRO = Path("node_modules") / "astro" / "bin" / "astro.mjs"


def _link_or_copy(source: str, target: str) -> None:
    try:
        os.link(source, target)
    except OSError:  # another file system, or one without hard links
        shutil.copy2(source, target)


def test_a_changed_word_shows_on_the_built_page(changed_install, tmp_path):
    """A site build with the fixture package installed shows the changed word on its page."""
    node = shutil.which("node")
    if node is None or not (DOCS / ASTRO).exists():
        message = "the site build needs node and docs/node_modules: run `pnpm install` in docs/"
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)
    site, code, section, term, old, new = changed_install

    # Build in a copy, so this never touches the working tree's own build
    # output. The generator finds libs/ and scripts/ beside docs/, as it does
    # in the repository. The dependencies are hard links with their own
    # relative links kept: the build needs them inside the project it builds.
    repo = tmp_path / "repo"
    shutil.copytree(
        DOCS,
        repo / "docs",
        ignore=shutil.ignore_patterns(
            "node_modules", "dist", ".astro", ".vercel", "test-results", "__pycache__"
        ),
    )
    shutil.copytree(
        DOCS / "node_modules",
        repo / "docs" / "node_modules",
        symlinks=True,
        copy_function=_link_or_copy,
    )
    (repo / "libs").symlink_to(REPO / "libs")
    (repo / "scripts").symlink_to(REPO / "scripts")
    # No committed data in the copy: the build must generate it from the install.
    shutil.rmtree(repo / "docs" / "pack-reference")

    env = {
        **os.environ,
        "LEGESHER_GENERATE_PACK_REFERENCE": "1",
        "LEGESHER_PYTHON": sys.executable,
        "PYTHONPATH": str(site),
        # What pnpm's own command shim sets: where the build's native modules live.
        "NODE_PATH": str(repo / "docs" / "node_modules" / ".pnpm" / "node_modules"),
    }
    done = subprocess.run(
        [node, str(ASTRO), "build"],
        cwd=repo / "docs",
        capture_output=True,
        text=True,
        env=env,
    )
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]

    slug = f"{gpr.TARGET}-{code}"
    for locale in ("", "ar/"):
        page = (
            repo
            / "docs"
            / "dist"
            / locale
            / "reference"
            / "language-packs"
            / slug
            / "index.html"
        )
        html = page.read_text(encoding="utf-8")
        row = re.search(
            rf'<tr[^>]*data-term="{re.escape(section)}\.{re.escape(term)}".*?</tr>',
            html,
            re.S,
        )
        assert row, f"{page}: no row for {section}.{term}"
        cell = re.search(r"<td[^>]*data-word[^>]*>(.*?)</td>", row.group(0), re.S)
        assert cell, f"{page}: the row has no word cell"
        shown = re.sub(r"<[^>]+>", "", cell.group(1)).strip()
        assert shown == new, f"{page}: {section}.{term} shows {shown!r}, not {new!r}"
        assert shown != old


# --- refusals -----------------------------------------------------------------


def test_a_language_the_registry_does_not_know_is_refused_by_name():
    unknown = CODES[-1]
    registry = {code: entry for code, entry in REGISTRY.items() if code != unknown}
    with pytest.raises(gpr.PackReferenceError, match=rf"\b{unknown}\b"):
        gpr.build_reference(INSTALLED, registry)


@pytest.mark.parametrize("code", [CODES[0], CODES[-1]])
def test_a_release_number_the_pack_does_not_state_is_refused(code, tmp_path):
    root = package_copy(tmp_path, [code])
    manifest = json.loads(json.dumps(MANIFEST))
    stated = manifest["languages"][gpr.TARGET][code]
    manifest["languages"][gpr.TARGET][code] = "99.0.0"
    with pytest.raises(
        gpr.PackReferenceError, match=rf"{code}: .*99\.0\.0.*{re.escape(stated)}"
    ):
        gpr.build_language(code, root=root, manifest=manifest, registry=REGISTRY)


def _set_stage(root: Path, code: str, stage: str | None, files: slice) -> list[str]:
    """State *stage* in those version files, or no stage where it is None."""
    packs_dir = reference.find_packs_dir(code, root / gpr.TARGET)
    paths = sorted(
        packs_dir.glob("3.*.yml"), key=lambda p: reference._version_key(p.stem)
    )[files]

    def state(data: dict) -> None:
        stated = data.setdefault("metadata", {})
        stated.pop("review_status", None)
        if stage is not None:
            stated["review_status"] = stage

    for path in paths:
        edit_pack_file(path, state)
    return [path.name for path in paths]


@pytest.mark.parametrize(
    "files", [slice(None), slice(0, 1)], ids=["every file", "the first file only"]
)
@pytest.mark.parametrize("stage", gpr.STAGES)
def test_the_stage_is_the_one_the_pack_files_state(stage, files, tmp_path):
    """A promotion is stated in the pack's first version file; later ones may repeat it."""
    code = CODES[0]
    root = package_copy(tmp_path, [code])
    _set_stage(root, code, None, slice(None))
    _set_stage(root, code, stage, files)
    language = gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)
    assert language["stage"] == stage


def test_a_pack_with_no_stated_stage_has_the_schema_default(baseline):
    stated = [
        code
        for code in CODES
        for _version, data in reference.version_layers(
            reference.find_packs_dir(code, INSTALLED / gpr.TARGET)
        )
        if "review_status" in (data.get("metadata") or {})
    ]
    unstated = [code for code in CODES if code not in stated]
    for code in unstated:
        assert baseline[1][code]["stage"] == gpr.DEFAULT_STAGE


def test_version_files_that_disagree_on_the_stage_are_refused(tmp_path):
    """Whatever the first language's own stage is in the release under test."""
    code = CODES[0]
    base, other = gpr.STAGES[0], gpr.STAGES[1]
    root = package_copy(tmp_path, [code])
    first = _set_stage(root, code, base, slice(None))[0]
    last = _set_stage(root, code, other, slice(-1, None))[0]
    with pytest.raises(gpr.PackReferenceError) as refused:
        gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)
    assert f"{first}: {base}" in str(refused.value)
    assert f"{last}: {other}" in str(refused.value)


def test_a_stage_the_first_version_file_does_not_state_is_refused(tmp_path):
    """The pack's README reads the first file, so the pages would say another stage.

    The message names the file that has to state it, as one that states none.
    """
    code = CODES[0]
    other = next(stage for stage in gpr.STAGES if stage != gpr.DEFAULT_STAGE)
    root = package_copy(tmp_path, [code])
    first = _set_stage(root, code, None, slice(None))[0]
    last = _set_stage(root, code, other, slice(-1, None))[0]
    with pytest.raises(gpr.PackReferenceError) as refused:
        gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)
    assert f"{first}: none" in str(refused.value)
    assert f"{last}: {other}" in str(refused.value)


def test_the_stage_claim_check_names_a_pack_that_moved_up(tmp_path):
    """The check on the list page's sentence can fail: a pack at another stage is named."""
    code = next(c for c in CODES if REGISTRY[c].get("status") != "deprecated")
    other = next(stage for stage in gpr.STAGES if stage != gpr.DEFAULT_STAGE)
    root = package_copy(tmp_path, [code])
    _set_stage(root, code, other, slice(None))
    language = gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)
    assert packs_not_at([gpr.index_entry(language)], gpr.DEFAULT_STAGE) == {code: other}


def test_the_stage_claim_check_names_a_deprecated_pack():
    """The list shows it as deprecated, whatever stage it had reached."""
    code = CODES[0]
    registry = {**REGISTRY, code: {**REGISTRY[code], "status": "deprecated"}}
    entry = gpr.index_entry(
        gpr.build_language(code, root=INSTALLED, manifest=MANIFEST, registry=registry)
    )
    assert packs_not_at([entry], entry["stage"]) == {code: "deprecated"}


def test_a_stage_the_schema_does_not_have_is_refused(tmp_path):
    code = CODES[0]
    root = package_copy(tmp_path, [code])
    _set_stage(root, code, "certified", slice(None))
    with pytest.raises(gpr.PackReferenceError, match="certified"):
        gpr.build_language(code, root=root, manifest=MANIFEST, registry=REGISTRY)


def test_a_pack_the_registry_marks_deprecated_is_flagged():
    code = CODES[0]
    registry = {**REGISTRY, code: {**REGISTRY[code], "status": "deprecated"}}
    language = gpr.build_language(
        code, root=INSTALLED, manifest=MANIFEST, registry=registry
    )
    assert language["deprecated"] is True
    assert language["stage"] in gpr.STAGES


def test_a_package_without_its_version_index_is_refused(tmp_path):
    """Refused by name, never read from this repository's pack tree in its place."""
    root = package_copy(tmp_path, [CANONICAL])
    (root / gpr.TARGET / "version-index.yml").unlink()
    with pytest.raises(gpr.PackReferenceError, match=r"version-index\.yml"):
        gpr.build_language(CANONICAL, root=root, manifest=MANIFEST, registry=REGISTRY)


def test_an_interpreter_without_the_package_is_refused(monkeypatch):
    monkeypatch.setattr(gpr, "IMPORT_NAME", "legesher_packs_not_installed_here")
    with pytest.raises(gpr.PackReferenceError, match="is not installed") as refused:
        gpr.installed_package_root()
    assert sys.executable in str(refused.value)


def test_a_source_checkout_is_not_an_installed_package(tmp_path):
    (tmp_path / "__init__.py").write_text("", encoding="utf-8")
    with pytest.raises(gpr.PackReferenceError, match="manifest.json"):
        gpr.load_manifest(tmp_path)


def test_a_build_from_a_checkout_is_not_a_release(tmp_path):
    """The repository's own environment holds ``legesher-packs`` built from
    the tree, with a manifest, the pinned version and every file. Only a
    release names the dataset revision it was published with."""
    assert MANIFEST["dataset_revision"], "the pinned release names its revision"
    for unreleased in (None, ""):
        (tmp_path / "manifest.json").write_text(
            json.dumps({**MANIFEST, "dataset_revision": unreleased}), encoding="utf-8"
        )
        with pytest.raises(gpr.PackReferenceError, match="built from a checkout"):
            gpr.load_manifest(tmp_path)
    without = {k: v for k, v in MANIFEST.items() if k != "dataset_revision"}
    (tmp_path / "manifest.json").write_text(json.dumps(without), encoding="utf-8")
    with pytest.raises(gpr.PackReferenceError, match="built from a checkout"):
        gpr.load_manifest(tmp_path)


@pytest.mark.parametrize(
    ("changed", "named"),
    [
        ({"package": "another-package"}, "'another-package'"),
        ({"languages": {}}, repr(gpr.TARGET)),
        ({"format": MANIFEST["format"] + 1}, f"format {MANIFEST['format'] + 1}"),
    ],
    ids=["another package's", "no languages for Python", "a format it does not know"],
)
def test_a_manifest_of_something_else_is_refused(changed, named, tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(MANIFEST), encoding="utf-8")
    assert gpr.load_manifest(tmp_path) == MANIFEST
    path.write_text(json.dumps({**MANIFEST, **changed}), encoding="utf-8")
    with pytest.raises(gpr.PackReferenceError, match=re.escape(named)):
        gpr.load_manifest(tmp_path)


def test_a_manifest_that_names_another_version_is_refused():
    gpr.check_installed_version(MANIFEST)
    with pytest.raises(gpr.PackReferenceError, match=r"99\.0\.0"):
        gpr.check_installed_version({**MANIFEST, "version": "99.0.0"})


def _edit(path: Path) -> None:
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")


def _add_beside(path: Path) -> None:
    shutil.copy2(path, path.with_name("3.99.yml"))


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (_edit, "{name}: not the file the package was built with"),
        (Path.unlink, "{name}: missing"),
        (_add_beside, "{beside}: not in the manifest"),
    ],
    ids=["a file edited since", "a file removed", "a file added"],
)
def test_a_package_that_is_not_what_its_manifest_lists_is_refused(
    change, said, tmp_path
):
    """The pages say what one release holds, so every pack file must be that release's."""
    root = package_copy(tmp_path / "site")
    gpr.check_files(root, MANIFEST)
    packs_dir = reference.find_packs_dir(CODES[-1], root / gpr.TARGET)
    path = max(packs_dir.glob("3.*.yml"), key=lambda p: reference._version_key(p.stem))
    change(path)

    done = _run_generator(tmp_path / "site", "--check")

    assert done.returncode == 1
    said = said.format(
        name=path.relative_to(root).as_posix(),
        beside=path.with_name("3.99.yml").relative_to(root).as_posix(),
    )
    assert done.stderr.startswith("ERROR: ") and said in done.stderr, done.stderr
    assert "Traceback" not in done.stderr


def test_the_files_python_compiles_are_not_the_packages(tmp_path):
    """An installer or an import writes them beside the package's own."""
    root = package_copy(tmp_path)
    compileall.compile_dir(root, quiet=1)
    assert list(root.rglob("*.pyc")), "nothing was compiled"
    gpr.check_files(root, MANIFEST)


def test_a_language_the_manifest_does_not_list_is_refused(tmp_path):
    """Never left out of the list without a word."""
    root = package_copy(tmp_path / "site")
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    dropped = CODES[-1]
    del manifest["languages"][gpr.TARGET][dropped]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    done = _run_generator(tmp_path / "site", "--check")
    assert done.returncode == 1
    assert re.search(rf"^ERROR: .*\b{dropped}\b", done.stderr, re.M), done.stderr


def test_a_language_the_package_no_longer_has_loses_its_file(tmp_path, baseline):
    index, languages = baseline
    gpr.write_reference(tmp_path, index, languages)
    gone = CODES[-1]
    kept = {code: data for code, data in languages.items() if code != gone}
    gpr.write_reference(tmp_path, index, kept)
    left = {path.stem for path in (tmp_path / "languages").iterdir()}
    assert left == set(kept)


def test_a_package_with_no_distribution_metadata_is_refused(monkeypatch):
    """The files alone, copied onto the path, have no version to check them against."""

    def missing(name: str) -> str:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(gpr.metadata, "version", missing)
    with pytest.raises(gpr.PackReferenceError, match="no installed distribution"):
        gpr.check_installed_version(MANIFEST)
