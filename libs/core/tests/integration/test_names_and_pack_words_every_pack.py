"""A pack word is exactly as reserved as the English word it stands for (CORE-2151).

``libs/core/docs/names-and-pack-words.md`` states that rule and lists where
the engine does not yet follow it. This sweep holds the page's statements
to the engine, English to native and back, for every active pack and both
backends, with every word read from the pack's own table:

* A hard keyword's word used as a name reads as the keyword (the rule), in
  every position the page names: an assignment, a keyword-argument name, a
  class attribute, a name imported from a module, a ``global`` name, a
  function name, an ``except ... as`` name, a decorator, and a bare use of a
  module imported under that name. If the engine starts reading these words
  by position (CORE-2548), this fails by design; change the page with it.
* It is kept as written after a dot, as a module name in ``import`` and
  ``from``, in a dotted import path, and before a dot in a file that imports
  a module so named, with the exceptions the page lists: the word for
  ``import`` after a dot outside an import and anywhere in a ``from``
  statement's module path, and the word for ``as`` as the first name of any
  clause of a plain ``import``.
* English ``match`` and ``case`` used as names are kept after a dot and as a
  keyword-argument name, shown as the pack's word where the file binds them,
  and come back unchanged.
* A name spelled like the pack's word for a soft keyword comes back as the
  soft keyword, and one spelled like its word for a builtin comes back as the
  builtin, except where the engine keeps it (after a dot, a keyword-argument
  name, a module name), which it does only while the file does not bind it.

A word is left out when English source cannot hold it as a plain name: it is
not an identifier, it is the English keyword itself, another English keyword
or soft keyword, or a word the forward hop would translate (an English
builtin or implicit parameter).

CPython 3.10 and 3.11 split a word that carries a combining mark
(``tests/interpreter_gaps.py`` gap 1, CORE-2192), and the token backend then
cannot read it back. No case is dropped: every case runs, a token-backend
case on those interpreters may differ only where gap 1 explains it, and a
last test fails when gap 1 stops explaining anything, so a fix announces
itself. The tree-sitter backend checks every word on every interpreter.
"""

from __future__ import annotations

import builtins
import functools
import keyword
import sys
import unicodedata

import pytest

from legesher_core import create_translator_from_language_pack
from legesher_i18n import get_active_language_codes
from legesher_i18n.pack_loader import LanguagePackLoader
from tests.interpreter_gaps import (
    PURE_PYTHON_TOKENIZER,
    fragmenting_renderings,
    translated_fragments,
)

RUNNING_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"

LANGUAGES: tuple[str, ...] = tuple(
    sorted(code for code in get_active_language_codes() if code != "en")
)

GAP_1 = (
    "CORE-2192: pure-Python tokenize (CPython 3.10 and 3.11) splits a word that "
    "carries a combining mark, so the token backend cannot read it back "
    "(tests/interpreter_gaps.py, gap 1)"
)

#: ``(English source, English it reads as)``. ``{w}`` is the pack's word,
#: ``{k}`` the English keyword it stands for.
KEYWORD_POSITIONS: tuple[tuple[str, str], ...] = (
    ("{w} = 1\n", "{k} = 1\n"),
    ("zqf({w}=1)\n", "zqf({k}=1)\n"),
    ("class Zq:\n    {w} = 1\n", "class Zq:\n    {k} = 1\n"),
    ("from zqm import {w}\n", "from zqm import {k}\n"),
    ("def zqf():\n    global {w}\n", "def zqf():\n    global {k}\n"),
    ("def {w}():\n    pass\n", "def {k}():\n    pass\n"),
    (
        "try:\n    pass\nexcept Exception as {w}:\n    pass\n",
        "try:\n    pass\nexcept Exception as {k}:\n    pass\n",
    ),
    ("@{w}\ndef zqf():\n    pass\n", "@{k}\ndef zqf():\n    pass\n"),
)

#: Kept as written, with the English keywords whose word stands there as
#: the keyword instead, and what it reads as then.
KEPT_POSITIONS: tuple[tuple[str, dict[str, str]], ...] = (
    ("zqx.{w} = 1\n", {"import": "zqx.import = 1\n"}),
    ("import {w}\n", {"as": "import as\n"}),
    ("from {w} import zqx\n", {"import": "from import import zqx\n"}),
    ("from zqa.{w} import zqx\n", {"import": "from zqa.import import zqx\n"}),
    ("import zqa.{w}\n", {}),
    ("import zqa, {w}\n", {"as": "import zqa, as\n"}),
    ("import {w}\nzqy = {w}.path\n", {"as": "import as\nzqy = as.path\n"}),
)

#: Kept before a dot, read as the keyword where it stands bare.
MODULE_THEN_BARE = (
    "import {w}\nzqz = hasattr({w}, 'x')\n",
    "import {w}\nzqz = hasattr({k}, 'x')\n",
    {"as": "import as\nzqz = hasattr(as, 'x')\n"},
)

#: Where a soft keyword's or builtin's word is kept as written, unless the
#: file binds the name.
KEPT_UNLESS_BOUND = ("zqx.{w} = 1\n", "zqf({w}=1)\n", "import {w}\n")

#: The file binds the name, so it reads as the word's term after a dot too.
BOUND_THEN_DOT = ("{w} = 1\nzqx.{w} = 2\n", "{k} = 1\nzqx.{k} = 2\n")

#: English soft keywords used as names: ``(English source, its localized
#: text)``, with ``{m}`` and ``{c}`` the pack's words for ``match`` and
#: ``case``. Each comes back to English unchanged.
ENGLISH_SOFT_NAMES = (
    ("zqr.match(zqp)\n", "zqr.match(zqp)\n"),
    ("zqf(match=1)\n", "zqf(match=1)\n"),
    ("match = zqr.match(zqp)\n", "{m} = zqr.{m}(zqp)\n"),
    ("zqf(case=1)\n", "zqf(case=1)\n"),
    ("case = 1\n", "{c} = 1\n"),
)


@functools.cache
def translators(code: str, tree_sitter: bool):
    forward = create_translator_from_language_pack(
        "python", code, RUNNING_VERSION, use_tree_sitter=tree_sitter
    )
    return forward, forward.reverse()


@functools.cache
def pack(code: str):
    return LanguagePackLoader().load(code, target="python", version=RUNNING_VERSION)


def _plain(word: str, english: str, implicit: set[str]) -> bool:
    return (
        word.isidentifier()
        and word != english
        and not keyword.iskeyword(word)
        and not keyword.issoftkeyword(word)
        and not hasattr(builtins, word)
        and word not in implicit
    )


@functools.cache
def words(code: str, kind: str) -> tuple[tuple[str, str], ...]:
    """``(English word, pack word)`` of one kind (``hard``, ``soft`` or
    ``builtin``) that English source can hold as a plain name."""
    loaded = pack(code)
    implicit = set(loaded.implicit_params or {})
    if kind == "hard":
        table = {k: (loaded.keywords or {}).get(k) for k in keyword.kwlist}
    elif kind == "soft":
        table = {k: (loaded.keywords or {}).get(k) for k in keyword.softkwlist}
    else:
        # Builtins and exceptions, as the engine holds them.
        table = dict(translators(code, False)[0].mapper.builtin_map)
    return tuple(
        (english, word)
        for english, word in sorted(table.items())
        if word and _plain(word, english, implicit)
    )


def cases(code: str, kind: str) -> list[tuple[str, str, str]]:
    """``(pack word, English source, English it must read as)`` for every
    statement the page makes about words of this kind."""
    out = []
    for english, word in words(code, kind):
        if kind == "hard":
            for source, expected in KEYWORD_POSITIONS:
                out.append((word, source.format(w=word), expected.format(k=english)))
            for source, exceptions in KEPT_POSITIONS:
                text = source.format(w=word)
                out.append((word, text, exceptions.get(english, text)))
            source, expected, exceptions = MODULE_THEN_BARE
            out.append(
                (
                    word,
                    source.format(w=word),
                    exceptions.get(english, expected.format(w=word, k=english)),
                )
            )
        else:
            out.append((word, f"{word} = 1\n", f"{english} = 1\n"))
            for source in KEPT_UNLESS_BOUND:
                text = source.format(w=word)
                out.append((word, text, text))
            source, expected = BOUND_THEN_DOT
            out.append((word, source.format(w=word), expected.format(k=english)))
    return out


def gap_1(code: str, tree_sitter: bool, word: str, source: str) -> bool:
    """Whether gap 1 can explain a miss: only the token backend on CPython
    3.10 and 3.11, when the word or another pack word in the localized text
    is split."""
    if tree_sitter or not PURE_PYTHON_TOKENIZER:
        return False
    native = translators(code, tree_sitter)[0].translate_code(source)
    return bool(fragmenting_renderings([word]) or translated_fragments(source, native))


def check(code: str, kind: str, tree_sitter: bool) -> tuple[list[str], int]:
    """Every case that does not read as the page says, and how many cases gap
    1 explains. A case gap 1 explains is allowed to differ, case by case; one
    it does not explain is wrong."""
    forward, back = translators(code, tree_sitter)
    wrong, explained = [], 0
    for word, source, expected in cases(code, kind):
        returned = back.translate_code(forward.translate_code(source))
        if returned == expected:
            continue
        if gap_1(code, tree_sitter, word, source):
            explained += 1
            continue
        wrong.append(f"{source!r} came back as {returned!r}, not {expected!r}")
    return wrong, explained


BACKENDS = pytest.mark.parametrize(
    "tree_sitter", [False, True], ids=["token", "tree-sitter"]
)
KINDS = pytest.mark.parametrize("kind", ["hard", "soft", "builtin"])


@BACKENDS
@KINDS
@pytest.mark.parametrize("code", LANGUAGES)
def test_the_page_holds_for_every_word_of_the_pack(code, kind, tree_sitter):
    # Every pack has words of every kind that can be plain names today; a
    # pack without any would leave this kind unchecked, so it fails here.
    assert cases(code, kind), (
        f"{code}: no {kind} word can be a plain name in English source"
    )
    wrong, _ = check(code, kind, tree_sitter)
    assert not wrong, (
        f"{code} ({kind}): the engine no longer does what "
        "libs/core/docs/names-and-pack-words.md says. If that is intended "
        "(CORE-2548, CORE-2613, CORE-2614), change the page with it:\n"
        + "\n".join(wrong)
    )


@BACKENDS
@pytest.mark.parametrize("code", LANGUAGES)
def test_english_soft_keywords_used_as_names(code, tree_sitter):
    """``match`` and ``case`` as English names: kept after a dot and as a
    keyword-argument name, shown as the pack's word where the file binds
    them, and back to English unchanged either way."""
    forward, back = translators(code, tree_sitter)
    words = {
        "m": forward.mapper.keyword_map.get("match"),
        "c": forward.mapper.keyword_map.get("case"),
    }
    if not all(words.values()):
        pytest.skip(f"{code}: no word for match or case")
    wrong = []
    for source, localized in ENGLISH_SOFT_NAMES:
        expected = localized.format(**words)
        native = forward.translate_code(source)
        returned = back.translate_code(native)
        if native == expected and returned == source:
            continue
        if gap_1(code, tree_sitter, words["m" if "match" in source else "c"], source):
            continue
        wrong.append(f"{source!r} -> {native!r} -> {returned!r}, not {expected!r}")
    assert not wrong, f"{code}:\n" + "\n".join(wrong)


def test_the_sweep_reaches_marked_words_and_gap_1_stays_earned():
    """Latin proves nothing, and the gap-1 allowance must stay earned.

    Every kind of word includes some with a combining mark. On 3.10 and 3.11
    gap 1 explains some cases on the token backend, and when it explains
    none, CORE-2192 is fixed and the allowance should go. (From 3.12 it
    explains nothing by construction.)
    """
    explained = 0
    for kind in ("hard", "soft", "builtin"):
        marked = [
            f"{code}:{word}"
            for code in LANGUAGES
            for _, word in words(code, kind)
            if any(unicodedata.category(ch) in ("Mn", "Mc") for ch in word)
        ]
        assert marked, f"no {kind} word with a combining mark is swept"
        explained += sum(check(code, kind, False)[1] for code in LANGUAGES)
    if PURE_PYTHON_TOKENIZER:
        assert explained, f"{GAP_1}: it explains no case any more; drop the allowance"
