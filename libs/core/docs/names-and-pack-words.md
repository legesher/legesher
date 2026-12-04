# Names spelled like a language pack's words

**Status**: the rule, and where the engine does not yet follow it · **Tickets**: CORE-2151, CORE-2548

A language pack gives each Python keyword, builtin and exception a word in another language. A name in
someone's code can be spelled like one of those words. This page states which of those names are allowed,
what the tools do today, and what that means for a round trip.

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

The words in every pack are experimental and may change in a later version. A name that is clear of one
version's words can conflict with a later version's words.

## What the tools do today

- `legesher translate`, from English without `--full`, makes the round trip and warns on stderr about each
  name that is spelled like a word of the target pack and does not come back as written, with the file, line
  and column and what the name reads as. `--fail-on-collision` makes it an error and writes nothing for that
  file. See the CLI's README.
- `legesher_core.round_trip.verify_round_trip` reports such a name under the layer `collision`
  (`round-trip-verification.md`).
- `tests/integration/test_names_and_pack_words_every_pack.py` holds this page to the engine for every hard
  keyword's word of every pack, read from the pack's own table.

## Where the engine does not yet follow the rule

The rule is the target. In these places the engine differs from it today:

- **Hard keywords, more permissive than Python.** A hard keyword's word is kept as written after a dot
  (`x.i`) and as a module name in an import (`import i`, `från i importera j`), where English Python would
  refuse `x.in`. Two words can stand in those places as keywords and read as the keyword there: the word for
  `import` after a dot (`from . import x`) and the word for `as` after a module name (`import m as n`).
  Everywhere else it is read as the keyword, including a keyword-argument name, a class attribute and a name
  imported from a module: Swedish `f(i=1)` reads as `f(in=1)`, and `från m importera i` reads as
  `from m import in`.
- **Soft keywords, everywhere instead of only in their statement.** A name spelled like a soft keyword is
  shown as the soft keyword's word in every position. English `match = re.match(p, s)` becomes Spanish
  `coincidir = re.coincidir(p, s)`. It comes back to English unchanged, so the code runs; the localized text
  reads as the keyword. Tracked in CORE-2613 (`match`, `case`) and CORE-1764 (`type`).
- **Builtins, read as the builtin.** A name spelled like a builtin's word is read as the builtin, not as the
  author's name. The Spanish word for `list` is `lista`, so an English parameter named `lista` comes back as
  `list`; the Indonesian word for `str` is `string`, so a name `string` comes back as `str`. The program may
  still run while meaning something else. Tracked in CORE-2614.

Reading a hard keyword's word by its position, so that `i` or `y` could be a name where the grammar leaves no
doubt, goes beyond what English Python allows. It is tracked in CORE-2548.

## What this means for a round trip

English → another language → English is byte-identical when no name in the English source is spelled like a
word of that language's pack, except where the engine keeps such a name as written (after a dot, as an
imported module name). A name spelled like a word of the pack does not come back as written; that is what
`legesher translate` warns about.

How often that happens depends on the language. Measured on the 633 non-test files of the CPython 3.13
standard library in December 2026, 15 packs left 5% or more of files unable to compile after the trip
(Czech 33%, Swedish 29%, Spanish 13%), almost all through one and two letter words for `and`, `in`, `or` and
`with` (`i`, `e`, `y`, `o`, `a`, `s`). 24 packs had no name in that corpus spelled like one of their words.
The figures change whenever a pack's words change (CORE-3024).

The shared corpus under `libs/core/tests/fixtures/corpus/` is checked through every pack in the default core
run (`tests/integration/test_every_pack.py`) and in the MCP round-trip sweep
(`libs/mcp/tests/test_roundtrip_sweep.py`). The names in that corpus that conflict with a pack are listed in
both as strict xfails naming the ticket, so a change that resolves one shows as an XPASS.
