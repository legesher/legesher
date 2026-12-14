# Names spelled like a language pack's words

> **Audience:** Users, who install and use Legesher.

**Status**: the rule, and where the engine does not yet follow it · **Tickets**: CORE-2151, CORE-2548

A language pack gives each Python keyword, builtin and exception a word in another language. A name in
someone's code can be spelled like one of those words. This page states which of those names are allowed,
what the tools do today, and what that means for a round trip. It describes Python 3.12 and later; 3.10 and
3.11 differ in the ways listed at the end.

## The rule

A pack word is exactly as reserved as the English word it stands for. Python has three kinds of word, and a
pack word takes the kind of the word it localizes:

| Kind of word | English examples | In English Python | A name spelled like the pack's word |
| --- | --- | --- | --- |
| Hard keyword | `in`, `and`, `if`, `return`, `True` | reserved everywhere | a conflict: rename the name |
| Soft keyword | `match`, `case`, `type`, `_` | a keyword only in its own statement | allowed outside that statement |
| Builtin | `len`, `list`, `print`, exception names | not reserved; a name that reuses one replaces it | allowed; the author's use wins |

The Swedish pack writes `in` as `i`. In Swedish code `i` is therefore reserved, as `in` is in English, and
`för i i omfattning(3):` does not compile. Name the loop variable something else: `för k i omfattning(3):`.

English Python's own keywords stay reserved in code written in any language: a Spanish file that uses
`while` as a name reads as English that does not compile.

The words in every pack are experimental and may change in a later version. A name that is clear of one
version's words can conflict with a later version's words.

## What the tools do today

- `legesher translate`, from English without `--full`, makes the round trip and warns on stderr about each
  name that is spelled like a word of the target pack and does not come back as written, with the file, line
  and column and what the name reads as. `--fail-on-collision` makes it an error and writes nothing for that
  file. See the CLI's README.
- `legesher_core.round_trip.verify_round_trip` reports such a name under the layer `collision`
  (`round-trip-verification.md`).
- `tests/integration/test_names_and_pack_words_every_pack.py` checks the statements in the next section for
  every keyword's, soft keyword's, builtin's and exception's word of every pack, read from the engine's own
  tables, and for English `match` and `case` used as names, on both backends.

## Where the engine does not yet follow the rule

The rule is the target. In these places the engine differs from it today.

**Hard keywords: kept in a few places where Python would refuse the keyword.** A hard keyword's word is kept
as written:

- after a dot (`x.i`);
- as a module name in `import` and `from`, and in a dotted import path (`import i`, `från i importera j`,
  `import a.i`);
- before a dot, in a file that imports a module so named (`import i` then `i.path`).

Two words read as the keyword in some of those places: the word for `import` after a dot outside an import
(Swedish `x.importera` reads as `x.import`) and anywhere in the module path of a `from` statement, and the word
for `as` as the first name of any clause of a plain `import` (Swedish `importera a, som` reads as
`import a, as`).

Everywhere else the word reads as the keyword: as an assignment target, a keyword-argument name, a class
attribute, a function name, a `global` name, an `except ... as` name, a decorator, a name imported from a
module, and a bare use of a module imported under that name. Swedish `f(i=1)` reads as `f(in=1)`,
`från m importera i` reads as `from m import in`, and after `import i`, `hasattr(i, 'x')` reads as
`hasattr(in, 'x')`. Welsh writes `if` as `os`, so a Welsh file that passes the `os` module to a function reads
as English that does not compile.

**Soft keywords: read as the keyword wherever the file uses or binds the name.** A name spelled like a soft
keyword is shown as the soft keyword's word where the file uses it as a name or binds it. After a dot, as a
keyword-argument name and as a module name it is kept, unless the file binds it. English
`match = re.match(p, s)` becomes Spanish `coincidir = re.coincidir(p, s)` because the line binds `match`;
`m = re.match(p, s)` stays `m = re.match(p, s)`. Either way it comes back to English unchanged, so the code
runs; the localized text reads as the keyword. A name spelled like the pack's word for a soft keyword comes
back as the soft keyword. Tracked in CORE-2613 (`match`, `case`) and CORE-1764 (`type`).

**Builtins: read as the builtin.** A name spelled like a builtin's word is read as the builtin, not as the
author's name, except after a dot, as a keyword-argument name and as a module name, where it is kept unless the
file binds it. The
Spanish word for `list` is `lista`, so an English parameter named `lista` comes back as `list`; the Indonesian
word for `str` is `string`, so a name `string` comes back as `str`. The program may still run while meaning
something else. Tracked in CORE-2614.

Reading a hard keyword's word by its position, so that `i` or `y` could be a name where the grammar leaves no
doubt, goes beyond what English Python allows. It is tracked in CORE-2548.

## What this means for a round trip

English → another language → English is byte-identical when no name in the English source is spelled like a
word of that language's pack, except where the engine keeps such a name as written (the places listed above).
A name spelled like a word of the pack does not come back as written; that is what `legesher translate` warns
about. One such name can also change the words around it: a Polish name `z` (the word for `from`) at the start
of `z = self.gauss_next` comes back as `from = siebie.gauss_next`, with `self` left in Polish.

How often that happens depends on the language. Measured with the engine on the 633 non-test files of the
CPython 3.13 standard library on 4 Dec 2026, 17 packs changed 5% or more of files on the trip (Czech 33%,
Polish 31%, Swedish 29%, Spanish 13%). Almost all of it is one-letter words for `and`, `in`, `or` and `with`
(`i`, `e`, `y`, `o`, `a`, `s`, `v`, `w`, `u`), plus the Welsh `os` for `if`; in Indonesian and Malay it is
`string` for `str`, which changes the meaning without an error. 24 packs had no name in that corpus spelled
like one of their words. The figures change whenever a pack's words change (CORE-3024).

The shared corpus under `libs/core/tests/fixtures/corpus/` is checked through every pack in the default core
run (`tests/integration/test_every_pack.py`) and in the MCP round-trip sweep
(`libs/mcp/tests/test_roundtrip_sweep.py`). The names in that corpus that conflict with a pack are listed in
both as strict xfails naming CORE-1840, so a change that resolves one shows as an XPASS.

## Python 3.10 and 3.11

- The default token backend cannot read back a word that carries a combining mark (CORE-2192), which affects
  every pack with a word that carries such a mark.
  On those interpreters code in those languages does not come back from a round trip even when no name is
  spelled like a pack word. The tree-sitter backend reads these words.
- The token backend leaves the code inside an f-string's braces as written (CORE-3029), so a keyword's word
  there is kept.
