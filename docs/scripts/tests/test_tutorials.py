"""The tutorials under docs/tutorials/: each program is what Legesher writes, prints what its page shows, and has a page."""

import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parents[1]
DOCS = SCRIPTS.parent
TUTORIALS = DOCS / "tutorials"
PAGES = DOCS / "src" / "content" / "docs"
GENERATED = DOCS / "generated" / "tutorials"

sys.path.insert(0, str(SCRIPTS))
import tutorials  # noqa: E402
from generate_snippets import PACK_VERSION_DEFAULT, load_packs  # noqa: E402
from tutorials import (  # noqa: E402
    TutorialError,
    load_tutorial,
    load_tutorials,
    tutorial_payload,
)

SLUGS = sorted(p.name for p in TUTORIALS.iterdir() if p.is_dir())
TABLE_OF_KIND = {
    "keyword": "keywords",
    "builtin": "builtins",
    "exception": "exceptions_pascal",
    "reserved": "reserved",
}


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


def run_english(tutorial) -> str:
    """What english.py prints, with each answer typed after its prompt as a terminal shows it."""
    out = io.StringIO()
    answers = iter(tutorial.answers)

    def typed(prompt=""):
        answer = next(answers)
        out.write(f"{prompt}{answer}\n")
        return answer

    code = compile(tutorial.english, tutorial.english_file_name, "exec")
    with contextlib.redirect_stdout(out):
        exec(code, {"__name__": "__main__", "input": typed})
    return out.getvalue().rstrip("\n") + "\n"


def test_there_are_tutorials():
    assert SLUGS, "docs/tutorials/ has no tutorials"
    assert [t.slug for t in load_tutorials(TUTORIALS)] == SLUGS


@pytest.mark.parametrize("slug", SLUGS)
def test_the_program_is_what_legesher_writes(slug, bundles):
    tutorial = load_tutorial(TUTORIALS / slug)
    payload = tutorial_payload(tutorial, bundles)
    assert payload["program"]["code"] == tutorial.program
    assert "".join(t for t, _ in payload["program"]["spans"]) == tutorial.program
    assert payload["english"]["code"] == tutorial.english
    # Every word the pack gives is colored, and its English is a real Python word.
    assert payload["words"], f"{slug} uses no word of its pack"
    colored = {t for t, c in payload["program"]["spans"] if c != "plain"}
    for word in payload["words"]:
        assert word["native"] in colored
        table = bundles[tutorial.lang][TABLE_OF_KIND[word["kind"]]]
        assert word["native"] == table[word["english"]]
    # The author's names are spelled as the program spells them, in NFC.
    for name in payload["names"]:
        assert name in tutorial.program and name == unicodedata.normalize("NFC", name)


@pytest.mark.parametrize("slug", SLUGS)
def test_the_english_version_prints_the_output(slug):
    tutorial = load_tutorial(TUTORIALS / slug)
    assert run_english(tutorial) == tutorial.texts["output"]


@pytest.mark.parametrize(
    "slug", [s for s in SLUGS if load_tutorial(TUTORIALS / s).mistake]
)
def test_the_mistake_matches_its_transcript(slug, bundles):
    tutorial = load_tutorial(TUTORIALS / slug)
    find, replace = tutorial.mistake
    changed = tutorial.program.replace(find, replace)
    lines = changed.splitlines()
    shown = tutorial.texts["mistake"].splitlines()
    at = next(i for i, line in enumerate(shown) if '".../' in line)
    # The traceback names the changed program's line and quotes it.
    numbers = re.findall(r"\d+", re.sub(r'"[^"]*"', "", shown[at]))
    assert len(numbers) == 1, shown[at]
    assert shown[at + 1].strip() == lines[int(numbers[0]) - 1].strip()
    # What prints before the traceback is the start of the program's output.
    printed = shown[: at - 1]
    assert printed == tutorial.texts["output"].splitlines()[: len(printed)]
    # The last line starts with the pack's word for the error the changed program raises.
    english = tutorials._engine(tutorial.lang, PACK_VERSION_DEFAULT).reverse()
    code = compile(english.translate_code(changed), tutorial.english_file_name, "exec")
    with pytest.raises(Exception) as raised, contextlib.redirect_stdout(io.StringIO()):
        exec(code, {"__name__": "__main__"})
    word = bundles[tutorial.lang]["exceptions_pascal"][type(raised.value).__name__]
    assert shown[-1].startswith(f"{word}:"), (shown[-1], word)


@pytest.mark.parametrize("slug", SLUGS)
def test_the_committed_artifact_is_current(slug, bundles):
    payload = tutorial_payload(load_tutorial(TUTORIALS / slug), bundles)
    committed = (GENERATED / f"{slug}.json").read_text(encoding="utf-8")
    assert committed == json.dumps(payload, ensure_ascii=False) + "\n", (
        f"docs/generated/tutorials/{slug}.json is stale; run `pnpm generate:snippets`"
    )


@pytest.mark.parametrize("slug", SLUGS)
def test_every_tutorial_has_a_page_and_a_sidebar_entry(slug):
    page = PAGES / "tutorials" / f"{slug}.mdx"
    assert page.is_file(), f"tutorials/{slug} has no page at {page.relative_to(DOCS)}"
    shows = {show for s, show in tutorial_tags(page) if s == slug}
    for part in ("program", "output"):
        assert part in shows, f"{page.name} does not show the {part}"
    config = (DOCS / "astro.config.mjs").read_text(encoding="utf-8")
    assert f"slug: 'tutorials/{slug}'" in config, (
        f"tutorials/{slug} is not in the sidebar"
    )


def tutorial_tags(page: Path) -> list[tuple[str, str]]:
    """(slug, show) of every TutorialCode and TutorialWords tag on a page, attributes in any order."""
    tags = re.findall(
        r"<Tutorial(?:Code|Words)\b([^>]*)>", page.read_text(encoding="utf-8")
    )
    found = []
    for attrs in tags:
        values = dict(re.findall(r'(\w+)="([^"]*)"', attrs))
        found.append((values.get("slug", ""), values.get("show", "")))
    return found


def test_every_page_names_a_tutorial_and_a_part_that_exist():
    texts = {slug: {p.stem for p in (TUTORIALS / slug).glob("*.txt")} for slug in SLUGS}
    uses = [
        (page.relative_to(PAGES), slug, show)
        for page in PAGES.rglob("*.mdx")
        for slug, show in tutorial_tags(page)
    ]
    assert uses
    for page, slug, show in uses:
        assert slug in texts, f"{page} names tutorial {slug!r}, which does not exist"
        allowed = {"program", "english", "pack", "names"} | texts[slug]
        assert show in allowed, f"{page} shows {show!r} of {slug}"


def test_a_word_the_pack_does_not_ship_is_refused(tmp_path, bundles):
    # The pack's print carries its vowel marks; without them it is not the pack's word.
    d = copy_tutorial(tmp_path)
    marked = 'طَبْع(f"{الطبق}'
    program = (d / "program.py").read_text(encoding="utf-8").splitlines()
    line = next(n for n, text in enumerate(program, 1) if marked in text)
    edit(d / "program.py", marked, 'طبع(f"{الطبق}')
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert f"line {line} " in str(caught.value) and "طبع" in str(caught.value)


def test_legesher_must_read_the_program_back_as_the_english_version(
    monkeypatch, bundles
):
    # An engine that writes the program but reads it back differently.
    real = tutorials._engine("ar", PACK_VERSION_DEFAULT)

    class Reader:
        def translate_code(self, code):
            return real.reverse().translate_code(code).replace("round(", "abs(")

    class Engine:
        def translate_code(self, *args, **kwargs):
            return real.translate_code(*args, **kwargs)

        def reverse(self):
            return Reader()

    monkeypatch.setattr(tutorials, "_engine", lambda lang, version: Engine())
    d = TUTORIALS / "recipe-book-arabic"
    with refused(d.name, "english.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "not what Legesher reads program.py as" in str(caught.value)


def test_the_engine_uses_the_pack_version_of_the_docs(monkeypatch, bundles):
    versions = []
    real = tutorials.TokenTranslator.from_language_pack

    def recording(lang, python_version):
        versions.append(python_version)
        return real(lang, python_version=python_version)

    monkeypatch.setattr(tutorials.TokenTranslator, "from_language_pack", recording)
    tutorials._engine.cache_clear()
    try:
        tutorial_payload(load_tutorial(TUTORIALS / "timetable-chinese"), bundles)
    finally:
        tutorials._engine.cache_clear()
    assert versions == [PACK_VERSION_DEFAULT]


def test_the_highlighter_and_legesher_must_agree(tmp_path, bundles):
    # Legesher keeps a name after a dot as written (`.format`); the docs'
    # highlighter would show the pack's word for the builtin, which fails to run.
    d = copy_tutorial(tmp_path)
    edit(d / "english.py", "    print()\n", '    print("{} kg".format(3))\n')
    edit(d / "program.py", "    طَبْع()\n", '    طَبْع("{} kg".format(3))\n')
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "highlighter and Legesher disagree" in str(caught.value)
    # Written in the highlighter's spelling instead, Legesher refuses it.
    edit(d / "program.py", '"{} kg".format(3)', '"{} kg".التنسيق(3)')
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "not what Legesher writes" in str(caught.value)


def test_a_name_that_is_a_pack_word_is_refused(tmp_path, bundles):
    # قائمة is the Arabic pack's word for list: Legesher would translate the name.
    d = copy_tutorial(tmp_path)
    for file in ("program.py", "english.py"):
        edit(d / file, "الوصفات", "قائمة")
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "'list'" in str(caught.value)


def test_a_name_spelled_like_a_pack_word_in_another_case_is_refused(tmp_path, bundles):
    # Legesher compares names case-insensitively: Imprimir is the Spanish pack's imprimir.
    d = copy_tutorial(tmp_path, "shopping-list-spanish")
    for file in ("program.py", "english.py"):
        edit(d / file, "presupuesto", "Imprimir")
    with refused(d.name, "program.py") as caught:
        tutorial_payload(load_tutorial(d), bundles)
    assert "'Imprimir'" in str(caught.value) and "'print'" in str(caught.value)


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


@pytest.mark.parametrize("file", ["program.py", "english.py"])
def test_a_bidi_control_in_a_program_is_refused(tmp_path, file):
    d = copy_tutorial(tmp_path)
    edit(d / file, "# ", "# \u202e")
    with refused(d.name, file) as caught:
        load_tutorial(d)
    assert "U+202E" in str(caught.value)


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


def test_a_mistake_without_its_transcript_is_refused(tmp_path):
    d = copy_tutorial(tmp_path)
    (d / "mistake.txt").unlink()
    with refused(d.name, "mistake.txt"):
        load_tutorial(d)


def test_a_mistake_whose_line_is_not_in_the_program_is_refused(tmp_path):
    d = copy_tutorial(tmp_path)
    data = yaml.safe_load((d / "tutorial.yml").read_text(encoding="utf-8"))
    data["mistake"]["find"] = "اعرض(الطبق, 7)"
    (d / "tutorial.yml").write_text(
        yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
    )
    with refused(d.name, "tutorial.yml"):
        load_tutorial(d)


def test_answers_must_be_a_list_of_lines(tmp_path):
    d = copy_tutorial(tmp_path, "quiz-bengali")
    data = yaml.safe_load((d / "tutorial.yml").read_text(encoding="utf-8"))
    data["answers"] = "পূর্ব"
    (d / "tutorial.yml").write_text(
        yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
    )
    with refused(d.name, "tutorial.yml"):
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
