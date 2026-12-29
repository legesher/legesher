"""Which directory a pack is loaded from (CORE-3101, CORE-3104).

The loader reads packs from one place: the installed ``legesher-packs``, or,
when ``LEGESHER_PACKS_DIR`` is set, the pack tree that variable names. Never
both, and never the pack tree of a checkout unless the variable names it.
``legesher-i18n`` itself carries no pack file.

Two sets of packs are used here, and no test reads the monorepo's tree:

* the installed ``legesher-packs``, which is where every other engine test
  gets its packs;
* the fixture pack in ``tests/fixtures/pack_tree`` (see its README), whose
  language code no release can ever use and whose words carry combining
  marks, so a test can tell the two sources apart by what was loaded and not
  by a path alone.

An installed distribution named ``legesher-i18n-{target}-{lang}`` is not a
source. No pack is published on its own; every pack ships in ``legesher-packs``
(CORE-2414). The tests leave the environment's installed distributions as they
are, and one installs such a distribution first on the path, so a step that read
them would show here.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import logging
import shutil
import sys
import unicodedata
from pathlib import Path

import pytest

from legesher_i18n import pack_loader, word_history
from legesher_i18n.exceptions import LanguagePackError, PackNotFoundError
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import PACKS_DIR_ENV, LanguagePackLoader

TARGET = "python"
FIXTURE_TREE = Path(__file__).parent / "fixtures" / "pack_tree"
FIXTURE = "qaa"


def _module_dir(root: Path, language: str) -> Path:
    return root / TARGET / language / f"legesher_i18n_{TARGET}_{language}"


def _has_combining_mark(text: str) -> bool:
    return any(unicodedata.category(ch) in ("Mn", "Mc") for ch in text)


def _installed_root() -> Path:
    root = pack_loader._packs_package_root()
    assert root is not None and (root / TARGET).is_dir(), (
        f"this environment has no installed legesher-packs with pack files "
        f"(found {root}). The monorepo installs it as a built package: run "
        "`uv sync`. An editable install holds no pack file."
    )
    return root


def _first_installed_language_with_combining_marks() -> str:
    loader = LanguagePackLoader()
    for code in sorted(get_active_language_codes()):
        pack = loader.load(code, TARGET, "3.10", enforce_min_interpreter=False)
        if any(_has_combining_mark(word) for word in pack.keywords.values()):
            return code
    raise AssertionError("no registered language has a keyword with a combining mark")


@pytest.fixture(autouse=True)
def only_the_sources_under_test(monkeypatch):
    """No override from the caller's shell."""
    monkeypatch.delenv(PACKS_DIR_ENV, raising=False)


@pytest.fixture
def fake_site(tmp_path, monkeypatch):
    """A directory ahead of site-packages; returns a builder for a
    ``legesher_packs`` there that shadows the installed one."""
    site = tmp_path / "site"
    monkeypatch.syspath_prepend(str(site))
    monkeypatch.delitem(sys.modules, pack_loader.PACKS_PACKAGE, raising=False)

    def make_package(*, with_packs: bool = True) -> Path:
        package = site / pack_loader.PACKS_PACKAGE
        package.mkdir(parents=True)
        (package / "__init__.py").write_text('"""Test copy."""\n', encoding="utf-8")
        if with_packs:
            shutil.copytree(FIXTURE_TREE / TARGET, package / TARGET)
        importlib.invalidate_caches()
        return package

    return make_package


def _served_from(root: Path, language: str, tier: str = "3.10") -> Path:
    loader = LanguagePackLoader()
    pack = loader.load(language, TARGET, tier, enforce_min_interpreter=False)
    loaded = Path(pack.inheritance_chain[-1]).resolve()
    assert loaded.is_relative_to(root.resolve()), (
        f"{language} {tier} loaded from {loaded}, expected a file under {root}"
    )
    return loaded


# -- the fixture pack is what its README says ------------------------------------


def test_the_fixture_pack_cannot_be_a_real_languages():
    assert FIXTURE not in get_active_language_codes()
    assert "qaa" <= FIXTURE <= "qtz", "ISO 639 keeps qaa to qtz for private use"
    assert not _module_dir(_installed_root(), FIXTURE).exists()


def test_every_fixture_word_carries_a_combining_mark_in_nfc(monkeypatch):
    monkeypatch.setenv(PACKS_DIR_ENV, str(FIXTURE_TREE))
    pack = LanguagePackLoader().load(FIXTURE, TARGET, "3.11")
    words = {**pack.keywords, **pack.builtins, **pack.exceptions}
    assert len(words) >= 6, words
    for term, word in words.items():
        assert _has_combining_mark(word), (term, word)
        assert unicodedata.normalize("NFC", word) == word, (term, word)
        assert word.isidentifier(), (term, word)


# -- the installed package --------------------------------------------------------


def test_without_the_variable_every_registered_language_comes_from_the_installed_package():
    installed = _installed_root().resolve()
    found = LanguagePackLoader()._discover_packs()
    wrong = sorted(
        f"{code}: {found.get(f'{TARGET}-{code}')}"
        for code in get_active_language_codes()
        if f"{TARGET}-{code}" not in found
        or not found[f"{TARGET}-{code}"].resolve().is_relative_to(installed)
    )
    assert not wrong, f"not discovered under {installed}:\n" + "\n".join(wrong)


def test_the_loader_reads_no_checkout_tree_by_itself():
    """The directory beside the package, where a checkout keeps the pack tree,
    is not a source: only the installed package and the variable are."""
    beside = Path(pack_loader.__file__).resolve().parent.parent / "language-packs"
    found = LanguagePackLoader()._discover_packs()
    from_checkout = sorted(
        key for key, path in found.items() if path.resolve().is_relative_to(beside)
    )
    assert not from_checkout, (
        f"{len(from_checkout)} packs were discovered under {beside} with "
        f"{PACKS_DIR_ENV} unset, first {from_checkout[:3]}"
    )
    assert not hasattr(pack_loader, "_MONOREPO_PACKS_ROOT")
    assert not hasattr(pack_loader, "_BUNDLED_PACKS_ROOT")


def test_a_copy_inside_legesher_i18n_is_not_a_source(tmp_path, monkeypatch, fake_site):
    """A ``bundled_packs`` folder inside the package, as wheels up to 0.33
    carried, is not read: with no packs in ``legesher-packs`` nothing loads."""
    package = tmp_path / "legesher_i18n"
    shutil.copytree(FIXTURE_TREE, package / "bundled_packs")
    monkeypatch.setattr(pack_loader, "__file__", str(package / "pack_loader.py"))
    fake_site(with_packs=False)
    loader = LanguagePackLoader()
    assert loader._discover_packs() == {}
    with pytest.raises(PackNotFoundError):
        loader.load(FIXTURE, TARGET, "3.10")


def test_a_package_alone_serves_its_packs(fake_site):
    package = fake_site()
    _served_from(package, FIXTURE)
    assert list(LanguagePackLoader()._discover_packs()) == [f"{TARGET}-{FIXTURE}"]


def test_a_package_without_pack_folders_serves_nothing_and_says_why(fake_site, caplog):
    """A source checkout or an editable install of legesher-packs holds no packs."""
    package = fake_site(with_packs=False)
    with caplog.at_level(logging.WARNING, logger=pack_loader.__name__):
        assert LanguagePackLoader()._discover_packs() == {}
    assert str(package) in caplog.text and PACKS_DIR_ENV in caplog.text, caplog.text
    with pytest.raises(PackNotFoundError):
        LanguagePackLoader().load(FIXTURE, TARGET, "3.10")


def test_an_unusable_package_spec_is_treated_as_not_installed(
    fake_site, monkeypatch, caplog
):
    fake_site()
    real_find_spec = importlib.util.find_spec

    def find_spec(name, *args, **kwargs):
        if name == pack_loader.PACKS_PACKAGE:
            raise ValueError(f"{name}.__spec__ is None")
        return real_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    with caplog.at_level(logging.WARNING, logger=pack_loader.__name__):
        assert LanguagePackLoader()._discover_packs() == {}
    assert "is not installed" in caplog.text, caplog.text


def test_an_installed_per_language_distribution_is_not_a_source(fake_site):
    """A per-language distribution is not a source, beside ``legesher-packs`` or alone.

    A step once read installed ``legesher-i18n-{target}-{lang}`` distributions
    and let them replace what the other sources found. No pack is published
    that way, so the step went with the per-language release train (CORE-2414).
    This one is installed first on the path, with every file of the fixture
    pack, beside a ``legesher-packs`` that holds no pack: nothing loads.
    """
    site = fake_site(with_packs=False).parent
    module = f"legesher_i18n_{TARGET}_{FIXTURE}"
    distribution = f"legesher-i18n-{TARGET}-{FIXTURE}"
    shutil.copytree(_module_dir(FIXTURE_TREE, FIXTURE), site / module)
    dist_info = site / f"{module}-0.0.1.dist-info"
    dist_info.mkdir(parents=True)
    (dist_info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {distribution}\nVersion: 0.0.1\n",
        encoding="utf-8",
    )
    importlib.invalidate_caches()
    installed = importlib.metadata.distribution(distribution)
    assert Path(installed.locate_file("")).resolve() == site.resolve(), (
        f"the test's {distribution} is not the one installed first on the path"
    )
    spec = importlib.util.find_spec(module)
    assert spec is not None and (Path(spec.origin).parent / "packs").is_dir(), (
        f"the test's {module} cannot be imported, so a step that read it would find nothing"
    )
    loader = LanguagePackLoader()
    assert loader._discover_packs() == {}
    with pytest.raises(PackNotFoundError):
        loader.load(FIXTURE, TARGET, "3.10")


def test_the_release_number_sits_beside_the_tables_it_came_with(fake_site):
    """The directory discovery returns holds both the tables and ``__init__.py``."""
    package = fake_site()
    loader = LanguagePackLoader()
    module_dir = loader._discover_packs()[f"{TARGET}-{FIXTURE}"]
    assert module_dir == _module_dir(package, FIXTURE)
    assert (module_dir / "__init__.py").read_bytes() == (
        _module_dir(FIXTURE_TREE, FIXTURE) / "__init__.py"
    ).read_bytes()
    assert loader.pack_version(FIXTURE) == "0.0.1"


def test_words_with_combining_marks_load_unchanged_from_the_installed_package():
    """Byte for byte, against the installed file read with no loader."""
    import yaml

    language = _first_installed_language_with_combining_marks()
    installed = _installed_root()
    _served_from(installed, language)
    loaded = LanguagePackLoader().load(
        language, TARGET, "3.10", enforce_min_interpreter=False
    )
    on_disk = yaml.safe_load(
        (_module_dir(installed, language) / "packs" / "3.10.yml").read_text(
            encoding="utf-8"
        )
    )
    marked = {
        term: word
        for term, word in on_disk["keywords"].items()
        if _has_combining_mark(word)
    }
    assert marked, f"{language} was chosen for its combining marks but has none"
    for term, word in marked.items():
        assert loaded.keywords[term].encode("utf-8") == word.encode("utf-8"), (
            term,
            word,
        )
        assert (
            unicodedata.normalize("NFC", loaded.keywords[term]) == loaded.keywords[term]
        )


# -- LEGESHER_PACKS_DIR -----------------------------------------------------------


def test_the_variable_names_the_only_source(monkeypatch):
    """With the variable set, the installed package is not read at all: the
    fixture pack loads, and no registered language does."""
    _installed_root()
    monkeypatch.setenv(PACKS_DIR_ENV, str(FIXTURE_TREE))
    loader = LanguagePackLoader()
    assert list(loader._discover_packs()) == [f"{TARGET}-{FIXTURE}"]
    _served_from(FIXTURE_TREE, FIXTURE)
    registered = sorted(get_active_language_codes())[0]
    with pytest.raises(PackNotFoundError):
        loader.load(registered, TARGET, "3.10")
    assert loader.list_available_languages() == [(FIXTURE, FIXTURE.upper())]


def test_the_variable_serves_the_fixtures_words_tiers_and_release(monkeypatch):
    monkeypatch.setenv(PACKS_DIR_ENV, str(FIXTURE_TREE))
    loader = LanguagePackLoader()
    base = loader.load(FIXTURE, TARGET, "3.10")
    assert base.keywords == {"def": "परिभाषित", "in": "בְּתוֹךְ", "return": "أَعِدْ"}
    assert base.builtins == {"print": "พิมพ์"}
    assert "exceptiongroup" not in base.exceptions
    newer = loader.load(FIXTURE, TARGET, "3.11")
    assert newer.exceptions == {"valueerror": "मानत्रुटि", "exceptiongroup": "अपवादसमूह"}
    assert newer.keywords == base.keywords
    assert [Path(p).name for p in newer.inheritance_chain] == ["3.10.yml", "3.11.yml"]
    assert loader.load(FIXTURE, TARGET, "3.14").version == "3.11"
    assert base.metadata.pack_version == newer.metadata.pack_version == "0.0.1"
    assert loader.list_available_versions() == ["3.10", "3.11"]


def test_the_variable_can_name_a_copy_of_the_installed_packs(tmp_path, monkeypatch):
    """The layout the variable expects is the installed package's own."""
    language = _first_installed_language_with_combining_marks()
    installed = _installed_root()
    copy = tmp_path / "copy"
    shutil.copytree(installed / TARGET / language, copy / TARGET / language)
    monkeypatch.setenv(PACKS_DIR_ENV, str(copy))
    loaded = _served_from(copy, language)
    assert (
        loaded.read_bytes()
        == (_module_dir(installed, language) / "packs" / "3.10.yml").read_bytes()
    )


def test_an_empty_value_is_the_same_as_unset(monkeypatch):
    monkeypatch.setenv(PACKS_DIR_ENV, "")
    assert pack_loader._packs_dir_override() is None
    assert pack_loader.packs_root() == pack_loader._packs_package_root()


@pytest.mark.parametrize(
    ("value", "says"),
    [
        ("tests/fixtures/pack_tree", "absolute path"),
        ("{tmp}/missing", "not a directory"),
        ("{tmp}/a-file", "not a directory"),
        ("{tmp}/empty", "holds no pack"),
        ("{tmp}/no-tables", "holds no pack"),
    ],
)
def test_a_value_that_cannot_be_used_raises_and_never_falls_back(
    value, says, tmp_path, monkeypatch
):
    """A wrong path must not serve the installed packs without a word."""
    _installed_root()
    (tmp_path / "a-file").write_text("", encoding="utf-8")
    (tmp_path / "empty").mkdir()
    # A language folder with no tables is not a pack.
    _module_dir(tmp_path / "no-tables", FIXTURE).mkdir(parents=True)
    value = value.replace("{tmp}", str(tmp_path))
    monkeypatch.setenv(PACKS_DIR_ENV, value)
    loader = LanguagePackLoader()
    registered = sorted(get_active_language_codes())[0]
    for use in (
        loader._discover_packs,
        lambda: loader.load(registered, TARGET, "3.10"),
        lambda: loader.has_pack(registered),
        loader.list_available_languages,
    ):
        with pytest.raises(LanguagePackError) as raised:
            use()
        assert not isinstance(raised.value, PackNotFoundError), raised.value
        assert PACKS_DIR_ENV in str(raised.value) and says in str(raised.value), (
            raised.value
        )
        assert value in str(raised.value), raised.value


def test_a_loader_keeps_what_it_discovered_until_refreshed(monkeypatch):
    loader = LanguagePackLoader()
    registered = sorted(get_active_language_codes())[0]
    assert loader.has_pack(registered)
    monkeypatch.setenv(PACKS_DIR_ENV, str(FIXTURE_TREE))
    assert loader.has_pack(registered), "discovery is cached for the loader's life"
    loader.refresh_discovery()
    assert not loader.has_pack(registered) and loader.has_pack(FIXTURE)


# -- the word history comes from the same directory -------------------------------


def test_the_history_is_the_overrides_own_or_none(tmp_path, monkeypatch):
    """With the variable set, the installed package's history would describe
    other tables, so it is not offered."""
    tree = tmp_path / "tree"
    shutil.copytree(FIXTURE_TREE, tree)
    monkeypatch.setenv(PACKS_DIR_ENV, str(tree))
    assert word_history.installed_history_root() is None
    (tree / "history").mkdir()
    assert word_history.installed_history_root() == tree / "history"


def test_without_the_variable_the_history_is_the_installed_packages(fake_site):
    package = fake_site()
    assert word_history.installed_history_root() is None
    (package / "history").mkdir()
    assert word_history.installed_history_root() == package / "history"
