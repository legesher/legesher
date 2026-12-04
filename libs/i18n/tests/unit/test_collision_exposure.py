"""The collision exposure report counts what its docstring says (CORE-3024).

Every case is built from each active pack's own table: a name spelled like
the pack's word for a hard keyword breaks the file read back, a name spelled
like its word for a builtin changes the file's meaning with no error, and a
file with neither costs nothing. No word is written into these tests.

Where the running tokenizer splits the word (CPython 3.10 and 3.11 and a
word that carries a combining mark, ``tests/interpreter_gaps.py`` gap 1),
the report counts the file as not measured, and the test says so.
"""

from __future__ import annotations

import builtins
import json
import keyword
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
from collision_exposure import (  # noqa: E402
    SKIPPED_DIRS,
    Exposure,
    corpus_files,
    PACKS_PATH,
    main,
    measure,
    pack_at,
    report_lines,
    stdlib_corpus,
    translator_from,
)

from legesher_core import TokenTranslator  # noqa: E402
from legesher_i18n import get_active_language_codes  # noqa: E402

LANGUAGES = sorted(code for code in get_active_language_codes() if code != "en")
PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"
REPO = Path(__file__).resolve().parents[4]
GAP_1 = "tests/interpreter_gaps.py, gap 1; CORE-2192"


def _english_terms(translator: TokenTranslator) -> set[str]:
    mapper = translator.mapper
    return (
        set(mapper.keyword_map)
        | set(mapper.builtin_map)
        | set(mapper.implicit_param_map)
        | set(keyword.kwlist)
        | set(keyword.softkwlist)
        | set(dir(builtins))
    )


def _keyword_word(translator: TokenTranslator) -> tuple[str, str]:
    """The first hard keyword, in English order, whose word can be a name."""
    terms = _english_terms(translator)
    for english, word in sorted(translator.mapper.keyword_map.items()):
        if keyword.iskeyword(english) and word not in terms and word.isidentifier():
            return word, english
    raise AssertionError("no hard keyword's word can be a name")


def _builtin_word(translator: TokenTranslator) -> tuple[str, str] | None:
    """The first builtin whose word can be a name and is not a keyword's word."""
    terms = _english_terms(translator)
    keyword_words = set(translator.mapper.keyword_map.values())
    for english, word in sorted(translator.mapper.builtin_map.items()):
        if word not in terms and word not in keyword_words and word.isidentifier():
            return word, english
    return None


def _file(name: str) -> tuple[str, str]:
    return ("program.py", f"{name} = 1\nprint({name})\n")


def _skip_if_not_measured(result: Exposure) -> None:
    if result.not_measured:
        pytest.skip(
            f"{result.language}: the tokens do not line up on Python {PYTHON} ({GAP_1})"
        )


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_keywords_word_breaks_the_file(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    word, english = _keyword_word(translator)
    result = measure(language, "working tree", translator, [_file(word)])
    _skip_if_not_measured(result)
    assert (result.files, result.breaks, result.changes_meaning) == (1, 1, 0)
    assert (result.keyword_files, result.builtin_files) == (1, 0)
    assert result.words == {f"{word}={english}": 1}


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_builtins_word_changes_the_meaning(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _builtin_word(translator)
    if found is None:
        pytest.skip(f"{language}: no builtin's word can be a name")
    word, english = found
    result = measure(language, "working tree", translator, [_file(word)])
    _skip_if_not_measured(result)
    # The name comes back as the builtin, e.g. `str = 1`: it compiles, and
    # means something else.
    assert (result.breaks, result.changes_meaning) == (0, 1)
    assert (result.keyword_files, result.builtin_files) == (0, 1)
    assert result.words == {f"{word}={english}": 1}


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_file_with_no_such_name_costs_nothing(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    result = measure(language, "working tree", translator, [_file("total")])
    assert (result.breaks, result.changes_meaning, result.not_measured) == (0, 0, 0)
    assert result.words == {}


def test_words_are_counted_by_files_not_occurrences():
    language = LANGUAGES[0]
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    word, english = _keyword_word(translator)
    corpus = [_file(word), ("b.py", f"{word} = 2\n{word} += {word}\n"), _file("total")]
    result = measure(language, "working tree", translator, corpus)
    _skip_if_not_measured(result)
    assert result.files == 3
    assert result.words == {f"{word}={english}": 2}
    assert result.share(result.breaks) == pytest.approx(200 / 3)


def test_the_comparison_names_the_words_a_change_adds_and_removes():
    now = Exposure("sv", "working tree", files=10, breaks=3, words={"i=in": 3})
    before = Exposure("sv", "origin/main", files=10, breaks=1, words={"o=or": 1})
    lines = report_lines([(now, before)], "a corpus")
    text = "\n".join(lines)
    assert "files affected +20.0 points against origin/main" in text
    assert "New words taking names: i=in" in text
    assert "No longer taking names: o=or" in text


def test_the_corpus_leaves_out_tests_and_installed_packages(tmp_path):
    kept = ["json/decoder.py", "email/mime/text.py", "testing_tools.py"]
    left_out = [
        "test/test_json.py",
        "unittest/test/test_case.py",
        "ctypes/tests/test_bytes.py",
        "idlelib/idle_test/test_run.py",
        "site-packages/pkg/mod.py",
        "__pycache__/x.py",
    ]
    for name in kept + left_out:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
    assert corpus_files(tmp_path) == sorted(tmp_path / name for name in kept)


def test_the_default_corpus_is_the_standard_library():
    root, files = stdlib_corpus()
    assert files, "the standard library has no .py file"
    assert all(path.is_relative_to(root) for path in files)
    for path in files:
        assert not SKIPPED_DIRS & set(path.relative_to(root).parts[:-1]), path


def test_a_pack_taken_from_a_revision_loads_with_its_inheritance(tmp_path):
    """``--base`` reads a pack as it was at a revision; at HEAD, for a pack the
    working tree has not changed, it gives the same words as the loader."""
    language = next(
        (
            code
            for code in LANGUAGES
            if subprocess.run(
                [
                    "git",
                    "-C",
                    str(REPO),
                    "diff",
                    "--quiet",
                    "HEAD",
                    "--",
                    f"{PACKS_PATH}/{code}",
                ],
                check=False,
            ).returncode
            == 0
        ),
        None,
    )
    if language is None:
        pytest.skip("every pack differs from HEAD in this working tree")
    module_dir = pack_at("HEAD", language, tmp_path, REPO)
    assert module_dir is not None, f"git archive found no {language} pack at HEAD"
    taken = translator_from(module_dir, language)
    loaded = TokenTranslator.from_language_pack(language, PYTHON)
    assert taken.mapper.keyword_map == loaded.mapper.keyword_map
    assert taken.mapper.builtin_map == loaded.mapper.builtin_map


def test_a_pack_that_did_not_exist_at_a_revision_is_none(tmp_path):
    assert pack_at("HEAD", "xx-not-a-pack", tmp_path, REPO) is None


def test_main_prints_json_for_a_corpus_directory(tmp_path, capsys):
    language = LANGUAGES[0]
    word, english = _keyword_word(TokenTranslator.from_language_pack(language, PYTHON))
    (tmp_path / "a.py").write_text(f"{word} = 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "c.py").write_text("def broken(:\n", encoding="utf-8")
    assert (
        main(["--lang", language, "--corpus", str(tmp_path), "--jobs", "1", "--json"])
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    now = report["packs"][0]["now"]
    # The file that does not compile as English is not in the corpus.
    assert now["files"] == 2
    if now["not_measured"]:
        pytest.skip(
            f"{language}: the tokens do not line up on Python {PYTHON} ({GAP_1})"
        )
    assert now["words"] == {f"{word}={english}": 1}


def test_the_sweep_reaches_words_that_carry_combining_marks():
    """Latin proves nothing: some pack's keyword word chosen above must carry
    a combining mark, or the cases never leave Latin script."""
    if sys.version_info < (3, 12):
        pytest.skip(
            f"words with combining marks are split by pure-Python tokenize ({GAP_1})"
        )
    marked = [
        code
        for code in LANGUAGES
        if any(
            unicodedata.category(ch) in ("Mn", "Mc")
            for ch in _keyword_word(TokenTranslator.from_language_pack(code, PYTHON))[0]
        )
    ]
    assert marked, "no pack's chosen keyword word carries a combining mark"
