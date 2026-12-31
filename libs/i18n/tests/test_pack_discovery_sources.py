"""Which source a pack is loaded from: the tree, ``legesher-packs``, or the bundled copy.

The loader looks in this order (CORE-3101): the monorepo tree, the installed
``legesher-packs``, the copy bundled in the ``legesher-i18n`` wheel. A pack an
earlier source found is not replaced by a later one.

Each source here is a temporary directory holding a byte-for-byte copy of one
real pack from the tree, so the tests can tell sources apart by path alone and
no word is changed anywhere. The language is chosen from the registry: the
first one whose words carry a combining mark, so the words compared after the
copy are ones a lossy read would damage.

An installed distribution named ``legesher-i18n-{target}-{lang}`` is not a
source. No pack is published on its own; every pack ships in ``legesher-packs``
(CORE-2414). The tests leave the environment's installed distributions as they
are, and one installs such a distribution first on the path, so a step that read
them would show here.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import shutil
import sys
import unicodedata
from pathlib import Path

import pytest
import yaml

from legesher_i18n import pack_loader
from legesher_i18n.language_registry import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader

TARGET = "python"
TREE = pack_loader._MONOREPO_PACKS_ROOT


def _module_dir(root: Path, language: str) -> Path:
    return root / TARGET / language / f"legesher_i18n_{TARGET}_{language}"


def _has_combining_mark(text: str) -> bool:
    return any(unicodedata.category(ch) in ("Mn", "Mc") for ch in text)


def _first_language_with_combining_marks() -> str:
    for code in sorted(get_active_language_codes()):
        base = _module_dir(TREE, code) / "packs" / "3.10.yml"
        data = yaml.safe_load(base.read_text(encoding="utf-8"))
        if any(_has_combining_mark(v) for v in (data.get("keywords") or {}).values()):
            return code
    raise AssertionError("no registered language has a keyword with a combining mark")


LANGUAGE = _first_language_with_combining_marks()


def _copy_pack(root: Path) -> Path:
    """Copy LANGUAGE's module directory from the tree under ``root``."""
    dest = _module_dir(root, LANGUAGE)
    shutil.copytree(_module_dir(TREE, LANGUAGE), dest)
    return dest


@pytest.fixture
def sources(tmp_path, monkeypatch):
    """Point the loader at empty temporary sources; return a builder for each."""
    tree = tmp_path / "tree"
    bundled = tmp_path / "bundled"
    site = tmp_path / "site"
    monkeypatch.setattr(pack_loader, "_MONOREPO_PACKS_ROOT", tree)
    monkeypatch.setattr(pack_loader, "_BUNDLED_PACKS_ROOT", bundled)
    monkeypatch.syspath_prepend(str(site))
    monkeypatch.delitem(sys.modules, pack_loader.PACKS_PACKAGE, raising=False)

    def make_package(*, with_packs: bool = True) -> Path:
        package = site / pack_loader.PACKS_PACKAGE
        package.mkdir(parents=True)
        (package / "__init__.py").write_text('"""Test copy."""\n', encoding="utf-8")
        if with_packs:
            _copy_pack(package)
        importlib.invalidate_caches()
        return package

    return {
        "tree": lambda: _copy_pack(tree) and tree,
        "package": make_package,
        "bundled": lambda: _copy_pack(bundled) and bundled,
        "site": site,
    }


def _served_from(root: Path) -> Path:
    loader = LanguagePackLoader()
    pack = loader.load(LANGUAGE, TARGET, "3.10", enforce_min_interpreter=False)
    loaded = Path(pack.inheritance_chain[-1]).resolve()
    assert loaded.is_relative_to(root.resolve()), (
        f"{LANGUAGE} 3.10 loaded from {loaded}, expected a file under {root}"
    )
    return loaded


def test_the_tree_wins_over_the_package_and_the_bundled_copy(sources):
    tree = sources["tree"]()
    sources["package"]()
    sources["bundled"]()
    _served_from(tree)


def test_the_package_wins_over_the_bundled_copy(sources):
    package = sources["package"]()
    sources["bundled"]()
    _served_from(package)


def test_the_package_alone_serves_the_pack(sources):
    package = sources["package"]()
    _served_from(package)


def test_the_bundled_copy_serves_when_nothing_else_is_installed(sources):
    bundled = sources["bundled"]()
    _served_from(bundled)


def test_a_package_without_pack_folders_falls_through_to_the_bundled_copy(sources):
    """A source checkout or an editable install of legesher-packs holds no packs."""
    sources["package"](with_packs=False)
    bundled = sources["bundled"]()
    _served_from(bundled)


def test_an_unusable_package_spec_is_treated_as_not_installed(sources, monkeypatch):
    sources["package"]()
    bundled = sources["bundled"]()
    real_find_spec = importlib.util.find_spec

    def find_spec(name, *args, **kwargs):
        if name == pack_loader.PACKS_PACKAGE:
            raise ValueError(f"{name}.__spec__ is None")
        return real_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    _served_from(bundled)


def test_an_installed_per_language_distribution_is_not_a_source(sources):
    """The loader reads three sources; a per-language distribution is none of them.

    A fourth step once read installed ``legesher-i18n-{target}-{lang}``
    distributions and let them replace what the other three found. No pack is
    published that way, so the step went with the per-language release train
    (CORE-2414). This one is installed first on the path, with every file of
    the real pack, and the bundled copy still serves.
    """
    bundled = sources["bundled"]()
    site = sources["site"]
    module = f"legesher_i18n_{TARGET}_{LANGUAGE}"
    distribution = f"legesher-i18n-{TARGET}-{LANGUAGE}"
    shutil.copytree(_module_dir(TREE, LANGUAGE), site / module)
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
    _served_from(bundled)


def test_the_release_number_sits_beside_the_tables_it_came_with(sources):
    """The directory discovery returns holds both the tables and ``__init__.py``."""
    package = sources["package"]()
    sources["bundled"]()
    module_dir = LanguagePackLoader()._discover_packs()[f"{TARGET}-{LANGUAGE}"]
    assert module_dir == _module_dir(package, LANGUAGE)
    assert (module_dir / "__init__.py").read_bytes() == (
        _module_dir(TREE, LANGUAGE) / "__init__.py"
    ).read_bytes()


def test_words_with_combining_marks_load_unchanged_from_the_package(sources):
    package = sources["package"]()
    _served_from(package)
    from_package = LanguagePackLoader().load(
        LANGUAGE, TARGET, "3.10", enforce_min_interpreter=False
    )
    tree_data = yaml.safe_load(
        (_module_dir(TREE, LANGUAGE) / "packs" / "3.10.yml").read_text(encoding="utf-8")
    )
    marked = {
        term: word
        for term, word in tree_data["keywords"].items()
        if _has_combining_mark(word)
    }
    assert marked, f"{LANGUAGE} was chosen for its combining marks but has none"
    for term, word in marked.items():
        loaded = from_package.keywords[term]
        assert loaded.encode("utf-8") == word.encode("utf-8"), (term, loaded, word)
        assert unicodedata.normalize("NFC", loaded) == loaded, (term, loaded)
