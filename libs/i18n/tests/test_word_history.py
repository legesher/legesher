"""The word history: every release's words, kept with the packs (CORE-1893).

``legesher migrate`` reads code with the words of the release it was written
in and writes it with another's, offline. The history is where an earlier
release's words come from. These tests build histories from the real packs in
the tree, from the registry, and check what a reader may trust: the words it
serves are the loader's, a release's words never change, and a file changed
after it was written is refused.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from legesher_i18n import LanguagePackLoader, get_active_language_codes
from legesher_i18n.pack_loader import _tier_versions
from legesher_i18n.schema_validator import interpreter_needed_for_identifier
from legesher_i18n.word_history import (
    WORD_SECTIONS,
    WordHistory,
    WordHistoryError,
    add_release,
    dump_history,
    history_path,
    installed_history_root,
    load_history,
    new_history,
    serve_tier,
    words_digest,
    words_of_pack,
)
from tests.interpreter_gaps import needs_identifier_rules_of

I18N_ROOT = Path(__file__).resolve().parents[1]
PACKS_ROOT = I18N_ROOT / "language-packs"
LANGUAGES = get_active_language_codes()


def module_dir(code: str) -> Path:
    return PACKS_ROOT / "python" / code / f"legesher_i18n_python_{code}"


#: The sections whose values the schema checks with the running interpreter's
#: identifier rules.
IDENTIFIER_SECTIONS = (*WORD_SECTIONS, "members", "variable_conventions")


def language_case(code: str):
    """Ledgered where this interpreter's identifier rules reject a value one
    of the pack's tiers serves, so the pack cannot be read whole here."""
    import yaml

    values = []
    for path in sorted((module_dir(code) / "packs").glob("*.yml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for section in IDENTIFIER_SECTIONS:
            values.extend(str(v) for v in (data.get(section) or {}).values())
    needed = interpreter_needed_for_identifier(" ".join(values))
    if needed is None:
        return code
    return pytest.param(code, marks=needs_identifier_rules_of(needed))


CASES = [language_case(code) for code in LANGUAGES]


def write(history: dict, root: Path) -> Path:
    path = history_path(root, history["language"], history["target"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_history(history), encoding="utf-8")
    return path


@pytest.mark.parametrize("code", CASES)
def test_every_pack_reads_back_as_the_loader_serves_it(
    code: str, tmp_path: Path
) -> None:
    release, words = words_of_pack(module_dir(code), code)
    path = write(add_release(new_history(code), release, words), tmp_path)
    history = WordHistory.load(path)
    assert history.releases() == [release]
    loader = LanguagePackLoader()
    for tier in _tier_versions(module_dir(code) / "packs"):
        served = history.words(release, tier)
        pack = loader.load(code, "python", tier, enforce_min_interpreter=False)
        for section in WORD_SECTIONS:
            assert getattr(served, section) == getattr(pack, section), (tier, section)
        assert served.as_pack().metadata.pack_version == release


def sv_words() -> tuple[str, dict]:
    code = "sv" if "sv" in LANGUAGES else LANGUAGES[-1]
    return words_of_pack(module_dir(code), code)


def changed(words: dict, term: str, word: str) -> dict:
    copy = json.loads(json.dumps(words))
    for tier in copy:
        copy[tier]["keywords"][term] = word
    return copy


def test_releases_with_the_same_words_share_them(tmp_path: Path) -> None:
    release, words = sv_words()
    history = add_release(new_history("sv"), "0.0.1", words)
    history = add_release(history, release, words)
    history = add_release(history, "0.1.0", changed(words, "in", "inom"))
    assert len(history["words"]) == 2
    loaded = WordHistory.load(write(history, tmp_path))
    assert loaded.same_words("0.0.1", release) is True
    assert loaded.same_words(release, "0.1.0") is False
    assert loaded.same_words(release, "9.9.9") is None
    assert loaded.releases() == ["0.0.1", release, "0.1.0"]


def test_a_releases_words_never_change() -> None:
    release, words = sv_words()
    history = add_release(new_history("sv"), release, words)
    assert add_release(history, release, words) == history
    with pytest.raises(WordHistoryError, match="never change"):
        add_release(history, release, changed(words, "in", "inom"))


def test_a_refusal_names_the_programming_language_of_a_pack_that_is_not_python() -> (
    None
):
    """One language can have a pack for each, with the same release number."""
    release, words = sv_words()
    for target, named in (("python", "sv"), ("lambda-calculus", "lambda-calculus/sv")):
        history = add_release(new_history("sv", target), release, words)
        with pytest.raises(WordHistoryError) as refused:
            add_release(history, release, changed(words, "in", "inom"))
        assert str(refused.value).startswith(f"{named} {release} is already")


def test_a_later_tier_holds_only_what_it_changes(tmp_path: Path) -> None:
    release, words = sv_words()
    history = add_release(new_history("sv"), release, words)
    (encoded,) = history["words"].values()
    tiers = sorted(encoded, key=lambda t: tuple(map(int, t.split("."))))
    full = sum(len(encoded[tiers[0]][s]) for s in WORD_SECTIONS)
    for tier in tiers[1:]:
        assert sum(len(v) for v in encoded[tier].values()) < full
    loaded = WordHistory.load(write(history, tmp_path))
    for tier in tiers:
        assert {s: getattr(loaded.words(release, tier), s) for s in WORD_SECTIONS} == {
            s: words[tier][s] for s in WORD_SECTIONS
        }


def test_a_tier_that_drops_a_term_cannot_be_written() -> None:
    release, words = sv_words()
    newest = max(words, key=lambda t: tuple(map(int, t.split("."))))
    words[newest]["keywords"].pop("in")
    with pytest.raises(WordHistoryError, match="drops keywords"):
        add_release(new_history("sv"), release, words)


@pytest.mark.parametrize(
    "tamper",
    ["word", "format", "section", "release", "digest", "language", "missing-words"],
)
def test_a_file_changed_after_it_was_written_is_refused(
    tmp_path: Path, tamper: str
) -> None:
    release, words = sv_words()
    history = add_release(new_history("sv"), release, words)
    (digest,) = history["words"]
    oldest = min(history["words"][digest], key=lambda t: tuple(map(int, t.split("."))))
    if tamper == "word":
        history["words"][digest][oldest]["keywords"]["in"] = "inom"
    elif tamper == "format":
        history["format"] = 2
    elif tamper == "section":
        history["words"][digest][oldest]["symbols"] = {"colon": "kolon"}
    elif tamper == "release":
        history["releases"]["0.0.05"] = digest
    elif tamper == "digest":
        history["releases"][release] = "sha256:" + "0" * 64
    elif tamper == "language":
        history["language"] = "no"
    else:
        history["words"] = {}
    path = (
        _write_as(history, tmp_path)
        if tamper == "language"
        else write(history, tmp_path)
    )
    with pytest.raises(WordHistoryError):
        WordHistory.load(path)


def _write_as(history: dict, root: Path) -> Path:
    path = history_path(root, "sv", history["target"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_history(history), encoding="utf-8")
    return path


def test_a_file_that_is_not_a_history_is_refused(tmp_path: Path) -> None:
    path = history_path(tmp_path, "sv")
    path.parent.mkdir(parents=True)
    for text in ("[]", "{", '{"format": 1}', "\udcff"):
        path.write_text(text, encoding="utf-8", errors="surrogateescape")
        with pytest.raises(WordHistoryError):
            WordHistory.load(path)


def test_the_digest_covers_every_tier_in_full() -> None:
    _, words = sv_words()
    newest = max(words, key=lambda t: tuple(map(int, t.split("."))))
    other = json.loads(json.dumps(words))
    other[newest]["builtins"]["len"] = other[newest]["builtins"]["len"] + "x"
    assert words_digest(words) != words_digest(other)


@pytest.mark.parametrize("code", CASES)
def test_a_history_serves_the_tier_the_loader_serves(code: str) -> None:
    """One rule for which tier serves a Python release, held to the loader's."""
    tiers = _tier_versions(module_dir(code) / "packs")
    loader = LanguagePackLoader()
    for minor in range(8, 20):
        version = f"3.{minor}"
        expected = serve_tier(tiers, version)
        try:
            served = loader.load(code, "python", version, enforce_min_interpreter=False)
        except Exception:
            assert expected is None, version
        else:
            assert expected == served.version, version


def test_the_installed_history_is_the_packs_packages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert installed_history_root() is None or installed_history_root().is_dir()
    package = tmp_path / "site" / "legesher_packs"
    (package / "history").mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    monkeypatch.delitem(sys.modules, "legesher_packs", raising=False)
    assert installed_history_root() == package / "history"
    assert load_history("sv") is None
    release, words = sv_words()
    write(add_release(new_history("sv"), release, words), package / "history")
    assert load_history("sv").releases() == [release]


def test_the_build_script_adds_each_pack_and_keeps_the_rest(tmp_path: Path) -> None:
    tree = tmp_path / "packs"
    codes = [code for code in ("sv", "he") if code in LANGUAGES]
    for code in codes:
        shutil.copytree(PACKS_ROOT / "python" / code, tree / "python" / code)
    history_dir = tmp_path / "history"
    script = I18N_ROOT / "scripts" / "build_word_history.py"
    command = [
        sys.executable,
        str(script),
        "--packs-root",
        str(tree),
        "--history-dir",
        str(history_dir),
    ]
    first = subprocess.run(command, capture_output=True, text=True, check=False)
    assert first.returncode == 0, first.stderr
    files = {code: history_path(history_dir, code).read_bytes() for code in codes}
    again = subprocess.run(command, capture_output=True, text=True, check=False)
    assert again.returncode == 0, again.stderr
    assert {
        code: history_path(history_dir, code).read_bytes() for code in codes
    } == files
    # A word changed without a new release number is refused.
    newest = sorted((tree / "python" / codes[0]).rglob("3.10.yml"))[0]
    text = newest.read_text(encoding="utf-8")
    newest.write_text(text.replace("  in: ", "  in: x", 1), encoding="utf-8")
    refused = subprocess.run(command, capture_output=True, text=True, check=False)
    assert refused.returncode == 1
    assert "never change" in refused.stderr


def test_a_history_too_large_to_be_a_packs_is_refused_before_it_is_built(
    tmp_path: Path,
) -> None:
    """A few kilobytes must not make a reader build sets it will refuse."""
    from legesher_i18n.word_history import MAX_TERMS, MAX_TIERS

    tiers = {f"3.{n}": {"keywords": {"in": "i"}} for n in range(MAX_TIERS + 1)}
    history = new_history("sv")
    history["releases"] = {"0.0.1": "sha256:" + "0" * 64}
    history["words"] = {"sha256:" + "0" * 64: tiers}
    with pytest.raises(WordHistoryError, match="tiers"):
        WordHistory.load(write(history, tmp_path / "a"))
    wide = {f"t{n}": "w" for n in range(MAX_TERMS + 1)}
    history["words"] = {"sha256:" + "0" * 64: {"3.10": {"builtins": wide}}}
    with pytest.raises(WordHistoryError, match="terms"):
        WordHistory.load(write(history, tmp_path / "b"))
