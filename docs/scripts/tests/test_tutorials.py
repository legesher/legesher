"""The tutorials under docs/tutorials/: each program is what its pack ships, and each has a page."""

import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
DOCS = SCRIPTS.parent
TUTORIALS = DOCS / "tutorials"
PAGES = DOCS / "src" / "content" / "docs"

sys.path.insert(0, str(SCRIPTS))
from generate_snippets import load_packs  # noqa: E402
from tutorials import (  # noqa: E402
    TutorialError,
    load_tutorial,
    load_tutorials,
    tutorial_payload,
)

SLUGS = sorted(p.name for p in TUTORIALS.iterdir() if p.is_dir())


@pytest.fixture(scope="module")
def bundles():
    return load_packs()


def refused(slug: str, file: str):
    return pytest.raises(
        TutorialError, match=rf"^tutorials/{re.escape(slug)}/{re.escape(file)}: "
    )


def copy_tutorial(tmp_path: Path, slug: str = "recipe-book-arabic") -> Path:
    target = tmp_path / slug
    shutil.copytree(TUTORIALS / slug, target)
    return target


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is not in {path}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_there_are_tutorials():
    assert SLUGS, "docs/tutorials/ has no tutorials"
    assert [t.slug for t in load_tutorials(TUTORIALS)] == SLUGS


@pytest.mark.parametrize("slug", SLUGS)
def test_the_program_is_what_its_pack_ships(slug, bundles):
    tutorial = load_tutorial(TUTORIALS / slug)
    payload = tutorial_payload(tutorial, bundles)
    assert payload["program"]["code"] == tutorial.program
    assert payload["english"]["code"] == tutorial.english
    # Every word the pack gives is coloured, and its English is a real Python word.
    assert payload["words"], f"{slug} uses no word of its pack"
    coloured = {t for t, c in payload["program"]["spans"] if c != "plain"}
    for word in payload["words"]:
        assert word["native"] in coloured
        assert (
            word["native"]
            == bundles[tutorial.lang][
                {
                    "keyword": "keywords",
                    "builtin": "builtins",
                    "exception": "exceptions_pascal",
                    "reserved": "reserved",
                }[word["kind"]]
            ][word["english"]]
        )
    # The author's names are spelled as the program spells them, in NFC.
    for name in payload["names"]:
        assert name in tutorial.program and name == unicodedata.normalize("NFC", name)


@pytest.mark.parametrize("slug", SLUGS)
def test_every_tutorial_has_a_page_and_a_sidebar_entry(slug):
    page = PAGES / "tutorials" / f"{slug}.mdx"
    assert page.is_file(), f"tutorials/{slug} has no page at {page.relative_to(DOCS)}"
    text = page.read_text(encoding="utf-8")
    for part in ("program", "output"):
        assert f'<TutorialCode slug="{slug}" show="{part}"' in text, (
            f"{page.name} does not show the {part}"
        )
    config = (DOCS / "astro.config.mjs").read_text(encoding="utf-8")
    assert f"slug: 'tutorials/{slug}'" in config, (
        f"tutorials/{slug} is not in the sidebar"
    )


def test_every_page_names_a_tutorial_and_a_part_that_exist():
    texts = {slug: {p.stem for p in (TUTORIALS / slug).glob("*.txt")} for slug in SLUGS}
    uses = []
    for page in PAGES.rglob("*.mdx"):
        for slug, show in re.findall(
            r'<Tutorial(?:Code|Words) slug="([^"]+)" show="([^"]+)"',
            page.read_text(encoding="utf-8"),
        ):
            uses.append((page.relative_to(PAGES), slug, show))
    assert uses
    for page, slug, show in uses:
        assert slug in texts, f"{page} names tutorial {slug!r}, which does not exist"
        assert show in {"program", "english", "pack", "names"} | texts[slug], (
            f"{page} shows {show!r} of {slug}"
        )


def test_a_word_the_pack_does_not_ship_is_refused(tmp_path, bundles):
    # The pack's print carries its vowel marks; without them it is not the pack's word.
    d = copy_tutorial(tmp_path)
    marked = 'طَبْع(f"{الطبق}'
    line = next(
        n
        for n, text in enumerate(
            (d / "program.py").read_text(encoding="utf-8").splitlines(), 1
        )
        if marked in text
    )
    edit(d / "program.py", marked, 'طبع(f"{الطبق}')
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert f"line {line} " in str(caught.value) and "طبع" in str(caught.value)


def test_a_name_that_is_a_pack_word_is_refused(tmp_path, bundles):
    # قائمة is the Arabic pack's word for list: Legesher would translate the name.
    d = copy_tutorial(tmp_path)
    for file in ("program.py", "english.py"):
        edit(d / file, "الوصفات", "قائمة")
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "'list'" in str(caught.value)


def test_a_name_that_is_an_english_builtin_is_refused(tmp_path, bundles):
    d = copy_tutorial(tmp_path, "shopping-list-spanish")
    for file in ("program.py", "english.py"):
        edit(d / file, "presupuesto", "copyright")
    with refused(d.name, "program.py"):
        tutorial_payload(load_tutorial(d), bundles)


def test_a_tutorial_in_a_language_without_a_pack_is_refused(tmp_path, bundles):
    d = copy_tutorial(tmp_path)
    edit(d / "tutorial.yml", "lang: ar", "lang: xx")
    with refused(d.name, "tutorial.yml"):
        tutorial_payload(load_tutorial(d), bundles)


@pytest.mark.parametrize(
    ("file", "damage"),
    [
        ("program.py", lambda b: b.replace(b"\n", b"\r\n")),
        ("output.txt", lambda b: b.rstrip(b"\n")),
        (
            "program.py",
            lambda b: unicodedata.normalize("NFD", b.decode("utf-8")).encode("utf-8"),
        ),
        ("english.py", lambda b: b + b"def (:\n"),
    ],
    ids=["windows-line-endings", "no-final-newline", "not-nfc", "english-not-python"],
)
def test_a_damaged_file_is_refused(tmp_path, file, damage):
    d = copy_tutorial(tmp_path)
    path = d / file
    path.write_bytes(damage(path.read_bytes()))
    with refused(d.name, file):
        load_tutorial(d)


def test_a_missing_output_is_refused(tmp_path):
    d = copy_tutorial(tmp_path)
    (d / "output.txt").unlink()
    with refused(d.name, "output.txt"):
        load_tutorial(d)


def test_an_unknown_key_in_tutorial_yml_is_refused(tmp_path):
    d = copy_tutorial(tmp_path)
    with (d / "tutorial.yml").open("a", encoding="utf-8") as f:
        f.write("python: '3.12'\n")
    with refused(d.name, "tutorial.yml"):
        load_tutorial(d)


def test_a_directory_name_that_is_not_an_address_is_refused(tmp_path):
    d = tmp_path / "Recipe_Book"
    shutil.copytree(TUTORIALS / "recipe-book-arabic", d)
    with refused(d.name, "tutorial.yml"):
        load_tutorial(d)


def test_the_generator_writes_each_tutorial(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "generate_snippets.py"),
            "--snippets",
            str(DOCS / "snippets"),
            "--out",
            str(tmp_path),
        ],
        check=True,
    )
    written = sorted(p.stem for p in (tmp_path / "tutorials").glob("*.json"))
    assert written == SLUGS
    arabic = json.loads(
        (tmp_path / "tutorials" / "recipe-book-arabic.json").read_text(encoding="utf-8")
    )
    assert arabic["rtl"] is True and arabic["file"] == "وصفات.py"
    assert {"native": "طَبْع", "english": "print", "kind": "builtin"} in arabic["words"]
    assert "المكوّن" in arabic["names"]


def test_a_broken_tutorial_stops_the_generator(tmp_path):
    tutorials = tmp_path / "tutorials"
    d = copy_tutorial(tutorials)
    edit(d / "program.py", "المُرتب(", "مرتب(")
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS / "generate_snippets.py"),
            "--snippets",
            str(DOCS / "snippets"),
            "--out",
            str(tmp_path / "out"),
            "--tutorials",
            str(tutorials),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "tutorials/recipe-book-arabic/program.py" in proc.stderr
