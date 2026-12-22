"""Every pack keeps a builtin's name where it cannot be the builtin (CORE-2237).

Two sweeps over every active pack, in both directions:

* English to native: ``builtin_named_positions.py`` in the corpus puts names
  spelled like builtins after a dot and as keyword arguments. Each one must
  come out exactly as written, and the corpus must actually exercise the
  pack (at least one kept name is a term this pack renders differently).
* Native to English: every rendering of every builtin, exception and
  implicit parameter in the pack, after a dot, as a keyword argument and as
  a module path, must come back exactly as written. These inputs come from
  the pack itself, so a new term is covered the day it ships.

Renderings that the running tokenizer cannot read whole (CPython 3.10 and
3.11, ``tests/interpreter_gaps.py`` gap 1) are left out of the native sweep:
the return hop never sees them, so they would pass without testing anything.

A lazy import is an import (CORE-2931). Three more sweeps, at the first tier
whose packs have a word for ``lazy`` (``tests/soft_keyword_tiers.py``). The
tier is the pack's, not the interpreter's, so every interpreter runs them:

* English to native and back: ``lazy `` in front of an import changes the
  pack's word for ``lazy`` in front of the localized import and nothing else.
* Native to English: the pack's own words for ``lazy``, ``import`` and
  ``from`` around each of its renderings as the module path.
* At the tier before, where no pack has a word for it, ``lazy`` is a name.

Two more hold what the lazy-import change must not touch. A native ``lazy``,
``import`` or ``from`` typed in decomposed form (NFD, as macOS produces) is
still the keyword. And in a file that imports a module spelled like the
pack's word for ``match``, ``case`` or ``type``, that word reads as it did
before: a name before ``[`` stays the module, and the statement it opens is
still kept as the module's name, which is the defect CORE-3163 tracks.
"""

from __future__ import annotations

import functools
import io
import sys
import tokenize
import unicodedata

import pytest

from legesher_core import create_translator_from_language_pack
from legesher_core.name_positions import name_roles
from legesher_core.utils import merge_exception_translations
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader
from legesher_i18n.term_definitions import (
    NEWEST_REGISTERED_VERSION,
    get_soft_keywords_for_version,
)
from tests.corpus import CORPUS_DIR
from tests.interpreter_gaps import (
    PURE_PYTHON_TOKENIZER,
    fragmenting_renderings,
    skip_if_return_hop_is_inert,
    translated_fragments,
    unloadable_here,
    xfail_if_return_hop_is_inert,
    xfail_if_unloadable_here,
)
from tests.soft_keyword_tiers import LAZY_TIER, TIER_BEFORE_LAZY

RUNNING_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"

LANGUAGES: tuple[str, ...] = tuple(
    sorted(code for code in get_active_language_codes() if code != "en")
)

CORPUS_FILE = "builtin_named_positions.py"

#: Imports of modules and names spelled like builtins. Each is translated as
#: written and with ``lazy `` in front of every import in it.
IMPORTS = {
    "a module, used later": "import input\nzq1 = input.read()\n",
    "from a module": "from input import range\n",
    "a dotted path, an alias and a second module": "import list.dict as zq2, type\n",
    "a relative import": "from . import input\n",
    # Welsh writes ``if`` as ``os``; Indonesian and Malay write ``str`` as
    # ``string``. A module path holds module names only.
    "a module spelled like a pack's keyword": "from os import zq4\n",
    "a module spelled like a pack's builtin word": (
        "import string\nzq5 = string.capwords(zq6)\n"
    ),
    "both forms in one file": "import input\nfrom list import len\nzq3 = input.read()\n",
}


def with_lazy(text: str, english: str, lazy: str = "lazy") -> str:
    """``text`` with ``lazy`` in front of each line that is an import in
    ``english``, the source ``text`` is or was translated from."""
    lines = zip(text.splitlines(keepends=True), english.splitlines())
    return "".join(
        f"{lazy} {line}" if written.startswith(("import ", "from ")) else line
        for line, written in lines
    )


@functools.cache
def translators(code: str, tree_sitter: bool, version: str = RUNNING_VERSION):
    forward = create_translator_from_language_pack(
        "python", code, version, use_tree_sitter=tree_sitter
    )
    return forward, forward.reverse()


#: One loader for the module: each new loader looks for the installed packs
#: again, which costs more than the load itself.
_LOADER = LanguagePackLoader()


@functools.cache
def pack(code: str, version: str = RUNNING_VERSION):
    return _LOADER.load(code, target="python", version=version)


def tokens_of(source: str) -> list[tokenize.TokenInfo]:
    return list(tokenize.generate_tokens(io.StringIO(source).readline))


def renderings(code: str, version: str = RUNNING_VERSION) -> dict[str, str]:
    """``{english: native}`` for every name a pack renders that is not a
    keyword, as the engine sees them (exceptions in Python's spelling)."""
    loaded = pack(code, version)
    names = {
        **merge_exception_translations(loaded.builtins, loaded.exceptions or {}),
        **(loaded.implicit_params or {}),
    }
    return {english: native for english, native in names.items() if native != english}


@pytest.fixture(autouse=True)
def _loadable(request):
    callspec = getattr(request.node, "callspec", None)
    code = callspec.params.get("code") if callspec else None
    if code:
        xfail_if_unloadable_here(request, code, RUNNING_VERSION)


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("code", LANGUAGES)
def test_english_names_survive_the_forward_hop(code, tree_sitter):
    source = (CORPUS_DIR / CORPUS_FILE).read_text(encoding="utf-8")
    forward, _ = translators(code, tree_sitter)
    native = forward.translate_code(source)
    # Gap 1 splits the native rendering when it is read back, so the two
    # token lists no longer line up; the round trip of the same file is the
    # strict pin.
    skip_if_return_hop_is_inert(
        source,
        native,
        pinned_by=f"test_every_pack.py::test_round_trip_is_byte_identical[{code}-{CORPUS_FILE}]",
    )
    before, after = tokens_of(source), tokens_of(native)
    assert len(before) == len(after), f"{code}: the forward hop changed the token count"

    kept = name_roles(before, forward.mapper.get_keyword).kept
    rendered = renderings(code)
    exercised = [
        before[index].string for index in kept if before[index].string in rendered
    ]
    assert exercised, f"{code}: the corpus keeps no name this pack renders"
    for index, role in kept.items():
        assert after[index].string == before[index].string, (
            f"{code}: line {before[index].start[0]}: {role} "
            f"{before[index].string!r} became {after[index].string!r}"
        )


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("code", LANGUAGES)
def test_native_names_survive_the_return_hop(code, tree_sitter):
    rendered = renderings(code)
    loaded = pack(code)
    keyword_renderings = set(loaded.keywords.values())
    unreadable = set(fragmenting_renderings(rendered.values()))
    natives = sorted(
        {
            native
            for native in rendered.values()
            # A rendering that is also one of the pack's keywords is the
            # identifier/keyword collision class (CORE-2151), not this one.
            if native.isidentifier()
            and native not in keyword_renderings
            and native not in unreadable
        }
    )
    if not natives and unreadable:
        pytest.skip(
            f"{code}: every rendering is split by pure-Python tokenize "
            "(tests/interpreter_gaps.py, gap 1; CORE-2192)"
        )
    assert natives, f"{code}: no rendering to test"
    _, reverse = translators(code, tree_sitter)
    for native in natives:
        # ``import q4.{native}`` binds ``q4``, not the rendering, so
        # the attribute and keyword-argument rows are kept on their own
        # rule. The other names carry a digit so no pack's word can match
        # them (cs and pl spell ``from`` as ``z``).
        source = (
            f"q1.{native}\nq2({native}=1)\n"
            f"from {native}.{native} import q3\nimport q4.{native}\n"
        )
        assert reverse.translate_code(source) == source, f"{code}: {native!r}"


# -- a lazy import is an import (CORE-2931) -------------------------------------


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("source", list(IMPORTS.values()), ids=list(IMPORTS))
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_lazy_import_localizes_as_the_import_it_is(
    code, source, tree_sitter, request
):
    xfail_if_unloadable_here(request, code, LAZY_TIER)
    forward, reverse = translators(code, tree_sitter, LAZY_TIER)
    lazy = pack(code, LAZY_TIER).keywords["lazy"]
    assert lazy != "lazy", f"{code}: no word for lazy at {LAZY_TIER}"

    english = with_lazy(source, source)
    native = forward.translate_code(english)
    assert native == with_lazy(forward.translate_code(source), source, lazy), (
        f"{code}: lazy changed what the import keeps"
    )
    if not tree_sitter:
        xfail_if_return_hop_is_inert(request, english, native)
    assert reverse.translate_code(native) == english


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_native_lazy_import_keeps_its_module_path(code, tree_sitter, request):
    xfail_if_unloadable_here(request, code, LAZY_TIER)
    keywords = pack(code, LAZY_TIER).keywords
    lazy, imported, source_of = keywords["lazy"], keywords["import"], keywords["from"]
    rendered = renderings(code, LAZY_TIER)
    # Tree-sitter reads a word with a combining mark whole on every
    # interpreter, so only the token backend leaves any out.
    unreadable = (
        set() if tree_sitter else set(fragmenting_renderings(rendered.values()))
    )
    natives = sorted(
        {
            native
            for native in rendered.values()
            if native.isidentifier()
            and native not in set(keywords.values())
            and native not in unreadable
        }
    )
    if not natives and unreadable:
        pytest.skip(
            f"{code}: every rendering is split by pure-Python tokenize "
            "(tests/interpreter_gaps.py, gap 1; CORE-2192)"
        )
    assert natives, f"{code}: no rendering to test"
    _, reverse = translators(code, tree_sitter, LAZY_TIER)
    for native in natives:
        source = (
            f"{lazy} {imported} {native}\n"
            f"{lazy} {source_of} {native}.{native} {imported} q3\n"
            f"q4 = {native}.q5\n"
        )
        english = (
            f"lazy import {native}\n"
            f"lazy from {native}.{native} import q3\n"
            f"q4 = {native}.q5\n"
        )
        if not tree_sitter:
            # The pack's own keywords, where the running tokenizer splits them.
            xfail_if_return_hop_is_inert(request, english, source)
        assert reverse.translate_code(source) == english, f"{code}: {native!r}"


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("code", LANGUAGES)
def test_lazy_is_a_name_on_a_target_without_the_soft_keyword(
    code, tree_sitter, request
):
    """A pack file for a grammar older than 3.15 has no word for ``lazy``, so
    the engine leaves it alone wherever it stands."""
    xfail_if_unloadable_here(request, code, TIER_BEFORE_LAZY)
    assert "lazy" not in pack(code, TIER_BEFORE_LAZY).keywords
    forward, reverse = translators(code, tree_sitter, TIER_BEFORE_LAZY)
    source = "lazy = 1\nzq1 = zq2.lazy(lazy, lazy=lazy)\n"
    assert forward.translate_code(source) == source
    assert reverse.translate_code(source) == source


# -- a lazy import typed in decomposed form ------------------------------------


def _nfd(word: str) -> str:
    return unicodedata.normalize("NFD", word)


#: The packs whose word for ``lazy`` has a decomposed spelling, read from the
#: packs. A pack file this interpreter cannot load (gap 2) is left out here
#: and is a strict xfail in every sweep above.
NFD_LANGUAGES: tuple[str, ...] = tuple(
    code
    for code in LANGUAGES
    if not unloadable_here(code, LAZY_TIER)
    and _nfd(pack(code, LAZY_TIER).keywords["lazy"])
    != pack(code, LAZY_TIER).keywords["lazy"]
)


def test_some_pack_has_a_lazy_word_that_decomposes():
    assert len(NFD_LANGUAGES) >= 10, NFD_LANGUAGES


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@pytest.mark.parametrize("code", NFD_LANGUAGES)
def test_a_lazy_import_typed_in_nfd_is_read_as_the_import(code, tree_sitter, request):
    """Text identity is store-NFC, compare-NFKC: the decomposed spelling of
    the pack's ``lazy``, ``import`` and ``from`` is the same word, so the
    statement is the lazy import and its module path is kept."""
    loaded = pack(code, LAZY_TIER)
    lazy, imported, source_of = (
        _nfd(loaded.keywords[term]) for term in ("lazy", "import", "from")
    )
    assert lazy != loaded.keywords["lazy"], "the case this test exists for"
    module = loaded.builtins["input"]
    assert module != "input", f"{code}: no word for input to keep"
    source = (
        f"{lazy} {imported} {module}\n"
        f"q1 = {module}.q2\n"
        f"{lazy} {source_of} {module} {imported} q3\n"
    )
    english = f"lazy import {module}\nq1 = {module}.q2\nlazy from {module} import q3\n"
    if not tree_sitter:
        # A decomposed word carries combining marks, which the pure-Python
        # tokenizer splits (gap 1).
        xfail_if_return_hop_is_inert(request, english, source)
    _, reverse = translators(code, tree_sitter, LAZY_TIER)
    assert reverse.translate_code(source) == english


# -- the other soft-keyword heads beside a module of their name (CORE-3163) ----


#: Per soft keyword: the native statement its word opens and the English that
#: statement is. ``{w}`` is the pack's word for the soft keyword; the other
#: fields are the pack's words for the terms they name.
HEAD_STATEMENTS = {
    "match": (
        "{w} zq1:\n    {case} 1:\n        {pass_}\n",
        "match zq1:\n    case 1:\n        pass\n",
    ),
    "case": (
        "{match} zq1:\n    {w} 1:\n        {pass_}\n",
        "match zq1:\n    case 1:\n        pass\n",
    ),
    "type": ("{w} Zq1 = {int_}\n", "type Zq1 = int\n"),
}

CORE_3163 = (
    "CORE-3163: in a file that imports a module spelled like the pack's word "
    "for match, case or type, the word that opens the statement is kept as "
    "the module's name, so the statement stays in the pack's language and the "
    "English does not compile"
)


def _head_words(code: str, soft: str) -> dict[str, str]:
    """The pack's words a case is built from. A pack with no word of its own
    for the soft keyword is a broken case, reported with ``pytest.fail`` so
    that no ``xfail(raises=AssertionError)`` can take it for the known
    defect."""
    loaded = pack(code, LAZY_TIER)
    keywords = loaded.keywords
    word = keywords.get(soft)
    if not word or word == soft:
        pytest.fail(f"{code}: no word of its own for {soft} at {LAZY_TIER}")
    return {
        "w": word,
        "import_": keywords["import"],
        "match": keywords["match"],
        "case": keywords["case"],
        "pass_": keywords["pass"],
        "int_": loaded.builtins["int"],
    }


HEADS = pytest.mark.parametrize("soft", list(HEAD_STATEMENTS))


def test_the_heads_are_the_inventorys_other_soft_keywords():
    """Every soft keyword the inventory registers opens a statement. ``lazy``
    has its own sweeps above; each of the others needs a row here, so a new
    one cannot be left out."""
    registered = set(get_soft_keywords_for_version(NEWEST_REGISTERED_VERSION))
    assert set(HEAD_STATEMENTS) == registered - {"lazy"}


def _explained_by_an_interpreter_gap(
    tree_sitter: bool, source: str, expected: str
) -> bool:
    """Whether gap 1 keeps this case from coming back whatever the engine
    does: the token backend, on a tokenizer that splits a word the trip has
    to translate (``tests/interpreter_gaps.py``)."""
    if tree_sitter or not PURE_PYTHON_TOKENIZER:
        return False
    return bool(translated_fragments(expected, source))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=CORE_3163)
@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@HEADS
def test_a_soft_keyword_statement_beside_a_module_of_its_name(soft, tree_sitter):
    """What the statement must come back as, for every pack. It does not
    yet: the limit on the lazy-import rule (``name_positions``) leaves these
    heads as they were. One case per soft keyword and backend, so the fix,
    or a change that reaches these heads by accident, is six XPASSes.

    Only the comparison is an assertion. A pack that does not load, a case
    that cannot be built and a sweep that checked nothing are failures of
    the test itself, and are raised as such.
    """
    native, english = HEAD_STATEMENTS[soft]
    checked: list[str] = []
    wrong: list[str] = []
    for code in LANGUAGES:
        if unloadable_here(code, LAZY_TIER):
            continue  # gap 2: the pack file does not load on this interpreter
        words = _head_words(code, soft)
        source = "{import_} {w}\n".format(**words) + native.format(**words)
        expected = f"import {words['w']}\n" + english
        if _explained_by_an_interpreter_gap(tree_sitter, source, expected):
            continue
        checked.append(code)
        _, reverse = translators(code, tree_sitter, LAZY_TIER)
        returned = reverse.translate_code(source)
        if returned != expected:
            wrong.append(f"{code}: {source!r} came back as {returned!r}")
    if not checked:
        pytest.fail(f"{soft}: no pack was checked, so nothing is known")
    assert not wrong, f"{len(wrong)} of {len(checked)} packs:\n" + "\n".join(wrong)


@pytest.mark.parametrize("tree_sitter", [False, True], ids=["token", "tree-sitter"])
@HEADS
@pytest.mark.parametrize("code", LANGUAGES)
def test_a_subscripted_name_beside_a_module_of_its_name(
    code, soft, tree_sitter, request
):
    """``coincidir[x]: entero = 3`` after ``importar coincidir`` is the
    module, subscripted and annotated, not a ``match`` statement: the word
    is kept as written."""
    xfail_if_unloadable_here(request, code, LAZY_TIER)
    words = _head_words(code, soft)
    source = "{import_} {w}\n{w}[zq1]: {int_} = 3\n".format(**words)
    expected = "import {w}\n{w}[zq1]: int = 3\n".format(**words)
    if not tree_sitter:
        xfail_if_return_hop_is_inert(request, expected, source)
    _, reverse = translators(code, tree_sitter, LAZY_TIER)
    assert reverse.translate_code(source) == expected


@HEADS
def test_the_head_sweeps_reach_words_with_combining_marks(soft):
    # Latin proves nothing about reading a word whole.
    marked = [
        code
        for code in LANGUAGES
        if not unloadable_here(code, LAZY_TIER)
        and any(
            unicodedata.category(ch) in ("Mn", "Mc")
            for ch in pack(code, LAZY_TIER).keywords[soft]
        )
    ]
    assert len(marked) >= 5, marked
