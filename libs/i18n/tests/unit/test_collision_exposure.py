"""The collision exposure report counts what its docstring says (CORE-3024).

Every case is built from each active pack's own table: a name spelled like
the pack's word for a hard keyword breaks the file read back, one spelled
like its word for a builtin or a soft keyword changes the file's meaning with
no error, and a file with neither costs nothing. No word is written into
these tests.

CPython 3.10 and 3.11 split a word that carries a combining mark
(``tests/interpreter_gaps.py`` gap 1, CORE-2192). Whether that applies is
decided from the texts, never from the report's output: where it does, the
report must count no collision for the file (it is not measured, or the
engine leaves the word alone); everywhere else the counts are exact.
"""

from __future__ import annotations

import builtins
import json
import keyword
import shutil
import subprocess
import sys
import tarfile
import unicodedata
from pathlib import Path

import pytest
import yaml

pytest.importorskip("legesher_core", reason="the report runs the engine")

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
from collision_exposure import (  # noqa: E402
    PACKS_PATH,
    Exposure,
    changed_languages,
    corpus_files,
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
OLD_TOKENIZER = sys.version_info < (3, 12)
REPO = Path(__file__).resolve().parents[4]
MARKS = ("Mn", "Mc", "Cf")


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


def _word(
    translator: TokenTranslator, table: dict[str, str], wanted
) -> tuple[str, str] | None:
    """The first ``(word, English term)`` of ``table`` that English source can
    hold as a plain name, among the terms ``wanted`` accepts."""
    terms = _english_terms(translator)
    keyword_words = set(translator.mapper.keyword_map.values())
    for english, word in sorted(table.items()):
        if (
            wanted(english)
            and word not in terms
            and word.isidentifier()
            and (english in translator.mapper.keyword_map or word not in keyword_words)
        ):
            return word, english
    return None


def _marks(text: str) -> set[str]:
    return {ch for ch in text if unicodedata.category(ch) in MARKS}


def _gap_1(source: str, sent: str) -> bool:
    """Gap 1 applies: the old tokenizer, and a mark in the localized text
    that the English does not have (a split word)."""
    return OLD_TOKENIZER and bool(_marks(sent) - _marks(source))


def _measure_name(language: str, word: str) -> tuple[Exposure, bool]:
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    source = f"{word} = 1\nprint({word})\n"
    result = measure(language, "working tree", translator, [("program.py", source)])
    return result, _gap_1(source, translator.translate_code(source)) or (
        OLD_TOKENIZER and bool(_marks(word))
    )


def _no_collision(result: Exposure) -> bool:
    return (result.breaks, result.changes_meaning, result.words) == (0, 0, {})


def _check(language: str, word: str, english: str, *, breaks: bool, kind: str) -> None:
    result, gap = _measure_name(language, word)
    if gap:
        assert _no_collision(result), result
        return
    assert result.not_measured == 0, result
    assert (result.breaks, result.changes_meaning) == ((1, 0) if breaks else (0, 1))
    counts = (result.keyword_files, result.builtin_files, result.other_name_files)
    assert (
        counts == {"keyword": (1, 0, 0), "builtin": (0, 1, 0), "other": (0, 0, 1)}[kind]
    )
    assert result.words == {f"{word}={english}": 1}


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_keywords_word_breaks_the_file(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(translator, translator.mapper.keyword_map, keyword.iskeyword)
    assert found, f"{language}: no hard keyword's word can be a name"
    _check(language, *found, breaks=True, kind="keyword")


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_builtins_word_changes_the_meaning(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(translator, translator.mapper.builtin_map, lambda term: True)
    if found is None:
        pytest.skip(f"{language}: no builtin's word can be a name")
    _check(language, *found, breaks=False, kind="builtin")


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_a_soft_keywords_word_counts_as_a_keyword(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(
        translator, translator.mapper.keyword_map, lambda term: term == "match"
    )
    if found is None:
        pytest.skip(f"{language}: no word for match that can be a name")
    _check(language, *found, breaks=False, kind="keyword")


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_name_spelled_like_the_word_for_self_counts_as_another_word(language):
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(
        translator, translator.mapper.implicit_param_map, lambda term: term == "self"
    )
    if found is None:
        pytest.skip(f"{language}: no word for self that can be a name")
    _check(language, *found, breaks=False, kind="other")


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_file_with_no_such_name_costs_nothing(language):
    result, gap = _measure_name(language, "total")
    assert _no_collision(result), result
    assert result.other_differences == 0
    if not gap:
        assert result.not_measured == 0, result


def test_words_are_counted_by_files():
    language = LANGUAGES[0]
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(translator, translator.mapper.keyword_map, keyword.iskeyword)
    assert found
    word, english = found
    corpus = [
        ("a.py", f"{word} = 1\n{word} += 1\n"),
        ("b.py", f"{word} = 2\n"),
        ("c.py", "total = 1\n"),
    ]
    result = measure(language, "working tree", translator, corpus)
    if _gap_1(corpus[0][1], translator.translate_code(corpus[0][1])) or (
        OLD_TOKENIZER and _marks(word)
    ):
        assert _no_collision(result)
        return
    assert result.files == 3 and result.words == {f"{word}={english}": 2}
    assert result.share(result.breaks) == "66.7%"


def test_tied_words_are_listed_alphabetically():
    language = LANGUAGES[0]
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    table = translator.mapper.keyword_map
    first = _word(translator, table, keyword.iskeyword)
    assert first
    second = _word(
        translator, table, lambda term: keyword.iskeyword(term) and term != first[1]
    )
    assert second
    # The word that sorts later goes first, so insertion order is not enough.
    later, earlier = sorted(
        [first, second], key=lambda p: f"{p[0]}={p[1]}", reverse=True
    )
    corpus = [("a.py", f"{later[0]} = 1\n"), ("b.py", f"{earlier[0]} = 1\n")]
    gap = any(
        _gap_1(text, translator.translate_code(text)) or (OLD_TOKENIZER and _marks(w))
        for (_, text), w in zip(corpus, (later[0], earlier[0]))
    )
    result = measure(language, "working tree", translator, corpus)
    if gap:
        assert _no_collision(result)
        return
    assert list(result.words) == [
        f"{earlier[0]}={earlier[1]}",
        f"{later[0]}={later[1]}",
    ]


class _ChangesSpacing:
    """A stand-in for an engine whose return trip changes something other
    than a name (the engine has such cases; the report counts them apart)."""

    mapper = None

    def translate_code(self, text):
        return text

    def reverse(self):
        return _SpacingBack()


class _SpacingBack:
    def translate_code(self, text):
        return text.replace("1 + 2", "1+2")


def test_a_file_that_differs_with_no_name_to_blame_is_counted_apart():
    result = measure("xx", "made up", _ChangesSpacing(), [("a.py", "zqy = 1 + 2\n")])
    assert (result.other_differences, result.breaks, result.changes_meaning) == (
        1,
        0,
        0,
    )
    assert result.words == {} and result.not_measured == 0


def test_shares_are_over_the_files_measured():
    result = Exposure("hi", "working tree", files=10, not_measured=10)
    assert result.share(0) == "n/a"
    result = Exposure("hi", "working tree", files=10, not_measured=6, breaks=1)
    assert result.share(result.breaks) == "25.0%"


def test_the_comparison_is_over_the_files_measured():
    now = Exposure("hi", "working tree", files=10, not_measured=5, breaks=1)
    before = Exposure("hi", "origin/main", files=10, breaks=1)
    text = "\n".join(report_lines([(now, before)], "a corpus"))
    assert "hi: files affected +10.0 points against origin/main." in text


def test_the_comparison_names_the_words_a_change_adds_and_removes():
    now = Exposure("sv", "working tree", files=10, breaks=3, words={"i=in": 3})
    before = Exposure("sv", "origin/main", files=10, breaks=1, words={"o=or": 1})
    text = "\n".join(report_lines([(now, before)], "a corpus"))
    assert "files affected +20.0 points against origin/main" in text
    assert "New words taking names: i=in" in text
    assert "No longer taking names: o=or" in text


def test_the_corpus_leaves_out_tests_hidden_and_installed_packages(tmp_path):
    kept = ["json/decoder.py", "email/mime/text.py", "testing_tools.py"]
    left_out = [
        "test/test_json.py",
        "unittest/test/test_case.py",
        "ctypes/tests/test_bytes.py",
        "idlelib/idle_test/test_run.py",
        "site-packages/pkg/mod.py",
        ".venv/lib/mod.py",
        "__pycache__/x.py",
    ]
    for name in kept + left_out:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
    assert corpus_files(tmp_path) == sorted(tmp_path / name for name in kept)


def test_the_default_corpus_is_the_standard_library():
    root, files = stdlib_corpus()
    assert files and all(path.is_relative_to(root) for path in files)


# -- comparing with another revision, in a repository of its own --------------


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture
def pack_repo(tmp_path):
    """A repository holding one real pack. Its commit renames the pack's word
    for one hard keyword; the working tree has the real word back. Returns
    the repository, the commit, the language, the word and the keyword."""
    language = LANGUAGES[0]
    translator = TokenTranslator.from_language_pack(language, PYTHON)
    found = _word(translator, translator.mapper.keyword_map, keyword.iskeyword)
    assert found
    word, english = found
    repo = tmp_path / "repo"
    pack = repo / PACKS_PATH / language
    shutil.copytree(REPO / PACKS_PATH / language, pack)
    base_file = pack / f"legesher_i18n_python_{language}" / "packs" / "3.10.yml"
    original = base_file.read_text(encoding="utf-8")
    data = yaml.safe_load(original)
    assert data["keywords"][english] == word, (
        f"{language}: {english} is not in the 3.10 file"
    )
    data["keywords"][english] = f"zq{word}"
    _git(repo, "init", "-q", "-b", "main")
    base_file.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "renamed")
    commit = _git(repo, "rev-parse", "HEAD")
    base_file.write_text(original, encoding="utf-8")
    return repo, commit, language, word, english


def test_a_pack_is_read_as_it_was_at_the_revision(pack_repo, tmp_path):
    repo, commit, language, word, english = pack_repo
    module_dir = pack_at(commit, language, tmp_path / "out", repo)
    assert module_dir is not None
    assert (
        translator_from(module_dir, language).mapper.keyword_map[english] == f"zq{word}"
    )


def test_a_pack_absent_at_the_revision_is_none(pack_repo, tmp_path):
    repo, commit, *_ = pack_repo
    assert pack_at(commit, "xx", tmp_path / "out", repo) is None


def test_changed_languages_reads_the_working_tree_against_the_revision(pack_repo):
    repo, commit, language, *_ = pack_repo
    assert changed_languages(commit, repo) == [language]


def test_changed_since_measures_from_the_merge_base(pack_repo, tmp_path, capsys):
    repo, commit, language, word, english = pack_repo
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.py").write_text(f"{word} = 1\n", encoding="utf-8")
    # A branch ahead of this one puts the real word back; the merge base is
    # still this branch's commit, where the word was renamed, so the base
    # holds no collision. Measured at the branch itself, it would.
    _git(repo, "stash", "-q")
    _git(repo, "checkout", "-q", "-b", "ahead")
    _git(repo, "stash", "apply", "-q")
    _git(repo, "commit", "-q", "-am", "ahead")
    _git(repo, "checkout", "-q", "main")
    _git(repo, "stash", "pop", "-q")
    args = ["--repo", str(repo), "--corpus", str(corpus), "--jobs", "1", "--json"]
    assert main([*args, "--changed-since", "ahead"]) == 0
    report = json.loads(capsys.readouterr().out)
    [pair] = report["packs"]
    assert pair["now"]["language"] == language
    assert commit[:9] in pair["base"]["pack_version"]
    assert pair["base"]["error"] is None
    if not (OLD_TOKENIZER and _marks(word)):
        assert pair["now"]["words"] == {f"{word}={english}": 1}
        assert pair["base"]["words"] == {}


def test_a_bad_reference_or_corpus_exits_2(pack_repo, tmp_path):
    repo, _, language, *_ = pack_repo
    assert main(["--repo", str(repo), "--base", "no-such-ref", "--lang", language]) == 2
    assert main(["--repo", str(repo), "--base=--output=x", "--lang", language]) == 2
    assert not (Path.cwd() / "x").exists() and not (repo / "x").exists()
    assert main(["--corpus", str(tmp_path / "missing"), "--lang", language]) == 2


def test_an_archive_with_a_link_out_of_the_tree_is_refused(pack_repo, tmp_path):
    repo, _, language, *_ = pack_repo
    link = repo / PACKS_PATH / language / f"legesher_i18n_python_{language}" / "outside"
    link.symlink_to("/etc/passwd")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "link")
    commit = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(tarfile.TarError):
        pack_at(commit, language, tmp_path / "out", repo)


def test_no_extraction_without_tarfile_filters(pack_repo, tmp_path, monkeypatch):
    """Without tarfile's extraction filters there is no unfiltered fallback:
    pack_at refuses, and the base row says why."""
    repo, commit, language, *_ = pack_repo
    monkeypatch.delattr(tarfile, "data_filter")
    with pytest.raises(RuntimeError, match="extraction filters"):
        pack_at(commit, language, tmp_path / "out", repo)
    assert not (tmp_path / "out").exists()


def test_a_pack_that_cannot_load_is_a_row_not_a_crash(tmp_path, capsys):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    language = LANGUAGES[0]
    assert (
        main(
            [
                "--lang",
                "xx",
                "--lang",
                language,
                "--corpus",
                str(tmp_path),
                "--jobs",
                "1",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "| xx | working tree | could not measure:" in out
    assert f"| {language} | working tree | 0 (0.0%)" in out


def test_the_sweep_reaches_words_that_carry_combining_marks():
    """Latin proves nothing: some pack's chosen keyword word carries a mark,
    and gap 1 applies on 3.10 and 3.11 and nowhere else."""
    marked, gapped = [], []
    for code in LANGUAGES:
        translator = TokenTranslator.from_language_pack(code, PYTHON)
        found = _word(translator, translator.mapper.keyword_map, keyword.iskeyword)
        assert found
        if _marks(found[0]):
            marked.append(code)
        if _measure_name(code, found[0])[1]:
            gapped.append(code)
    assert marked, "no pack's chosen keyword word carries a combining mark"
    assert bool(gapped) == OLD_TOKENIZER, gapped
