<!-- legesher-review-template format=2 pack=legesher-i18n-python-sv pack_version=0.0.7 python=3.15 code=sv bcp47=sv digest=e6eb3f257680 -->
# Swedish (Svenska) Language Pack | `legesher-i18n-python-sv v0.0.7`

![legesher-i18n-python-sv v0.0.7](https://img.shields.io/badge/legesher--i18n--python--sv-v0.0.7-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Latin](https://img.shields.io/badge/Script-Latin-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in Swedish. This file lists the Swedish words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-sv v0.0.7`, please continue.

- [ ] Copy this file to `reviews/sv/sv-v0.0.7-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
- [ ] Fill in [About you](#about-you).
- [ ] Answer every row of [Keywords](#keywords) (40 rows).
- [ ] Answer every row of [Built-in Functions](#built-in-functions) (76 rows).
- [ ] Answer every row of [Exceptions](#exceptions) (71 rows).
- [ ] Answer every row of [Reserved Words](#reserved-words) (2 rows).
- [ ] Tick the Required boxes in [Before you submit](#before-you-submit).
- [ ] Choose one answer on the `Credit me as` line in [Before you submit](#before-you-submit).
- [ ] Open a pull request for this one language, with signed-off commits (`git commit -s`).

To answer a row, replace the ⬜ in its `Response` column with the sign of one tag below,
about the word already in the pack. Type the sign only. Every row needs one, and the review check
fails while any row still shows ⬜.

| Tag | Name | It means | Also fill in |
| --- | ---- | -------- | ------------ |
| 🟢 | endorse | I would teach this word as it is. | `Comments`: optional |
| 🟡 | endorse + note | I would teach it, with a limit. | `Comments`: the limit |
| 🔵 | prefer another | I would teach a different word. | `Suggested`: that word |
| 🔴 | flag | Wrong meaning, harmful or wrong register. | `Comments`: why |
| 🟣 | unsure | I don't know this one well enough. | `Comments`: why |
| ⬜ | not answered | Not answered yet. Every row starts this way. | Replace it with one sign |

`Suggested` is open on every row, so you can endorse the current word and still offer another one
there. A word in `Suggested` adds an option and never replaces the current one. Comments and
suggestions are welcome on every row, whatever the tag. They help us bring each term into the
language pack. Prefer the shortest word that still reads naturally, because people type it often.
When an idea needs a phrase, put the short word in `Suggested` and the full phrase in `Comments`,
the way Python shortens "else if" to `elif`.

Describe a word with hashtags in `Comments`:

| Hashtag | What it says about the word |
| --- | --- |
| `#established` | People already use it: in classrooms, textbooks or programming communities. |
| `#loanword` | Borrowed from another language, often English, and used as it is or adapted. |
| `#coinage` | A new word, made for this concept. |
| `#transliteration` | A word from another language, written in your script by how it sounds. |
| `#region` | Used in one region or dialect, not everywhere the language is spoken. |
| `#formal` | Formal register, the language of textbooks and official writing. |
| `#informal` | Everyday, casual register. |
| `#harmful` | Offensive or harmful. Use it with 🔴 only. |

A hashtag describes the word in `Suggested` when the row has one, and otherwise the word already in
the pack. On a 🔴 row, hashtags always describe the word already in the pack, even when `Suggested`
has a word. They also give the flag its reason: `#formal` or `#informal` for the wrong register,
`#transliteration` for a transliteration, `#harmful` for a harmful word.

Leave the `Key`, `English`, `Swedish · v0.0.7 · Python 3.15` and `Applies to` columns as they are.
They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to Swedish (keep one): native speaker · fluent · professional · learning

## Before you submit

Required:

- [ ] These suggestions and comments are my own work. AI help with formatting is fine; the
      linguistic judgment is mine.
- [ ] I sign off under the Developer Certificate of Origin.
- [ ] I license my suggestions and comments under Apache-2.0.
- [ ] I agree to the Code of Conduct.
- [ ] I have read "Your contributions and your data" (CONTRIBUTOR_PRIVACY.md, version 1.0) and agree.

Optional:

- [ ] My contribution data may appear in research datasets and publications (never my identity).

Credit me as (keep one): anonymous · my GitHub handle · this name: `<name>`

Do not put an email address in this file. It is public. To reach us privately, write to
<contribute@legesher.com>.

## Language Details

| Attribute | Value |
| --------- | ----- |
| **Language** | Swedish |
| **Native Name** | Svenska |
| **Script** | Latin |
| **Pack** | `legesher-i18n-python-sv` v0.0.7 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `swe` |
| **BCP 47 Tag** | `sv` |
| **Text Direction** | Left-to-Right (LTR) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to Swedish (40 terms).

| Key | English | Swedish · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `och` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `som` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `assertera` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `asynkron` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `vänta` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `stoppa` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `fall` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `klass` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `fortsätt` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `definiere` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `tabort` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `annansom` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `annär` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `förutom` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `förutom*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `falsk` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `slutliggare` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `för` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `från` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `globala` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `om` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `importera` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `i` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `är` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `lambdafunktionen` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `uppskjuten` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `matcha` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `nada` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `ejlokal` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `inte` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `eller` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `gå` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `utlåda` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `retur` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `verkligen` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `prova` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `typ` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `medan` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `med` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `gebe` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in Swedish (76 terms).

| Key | English | Swedish · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__importera__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__uppskjutenimportera__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `absolut_värde` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `asynk_Iterator` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `alla` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `nastaAnvarende` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `valfri` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `asciiSträng` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `binär` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `boolesk` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `paus` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `byteArray` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `byteData` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `användbar` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `karakter` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `classmethodMetod` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `kompilera` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `komplex` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `tabortettattribut` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `ordbok` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `direktori` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `divMod` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `ellipsen` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `uppräkna` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `utvärdera` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `exekvering` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `filtera` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `flytta` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `formatera_värde` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `frystordbok` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `frozensett` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `attfåtillgångtillettattribut` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `globalavärden` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `attha` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `hasha` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `hjelp` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `hexa` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `objekt_id` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `inmatning` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `ent` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `ärInstansAv` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `subklassen` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `iterera` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `längd` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `lista` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `lokala` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `kartläggning` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `maxima` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `minnesvy` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `minsta` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `nästa` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `ej_implementerad` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `objekt` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `okta` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `öppna` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `ordning` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `upphöj` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `skrivaut` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `egenskap` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `omfattning` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `repr_str` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `omvärrdig` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `runda` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `vaktpost` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `uppsat` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `sättEgenskap` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `slices` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `ordnat` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `statiskmetod` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `sträng` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `summa` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `superObjekt` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `ordnad_olika` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `typ` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `variabler` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `zippa` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | Swedish · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `aritmetiskfel` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `asserteringsfel` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `attributfeil` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `basen_exception` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `basertulevärdighetshav` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `blockerandeIoFel` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `brottnöje` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `bufferfel` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `bytesvarnings` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `childprocessfeil` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `anslutningsstoppfel` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `anslutningsfel` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `anslutningsnekarfejl` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `connectionresetting` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `deprektionsvarning` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `kodningvarning` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `miljöfel` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `fel` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `undantag` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `exceptionGrupp` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `filexistserror` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `filenfinnsinte` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `floatError` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `tidigareVarning` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `generatörsutgång` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `importcirkelfel` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `importfeil` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `importvarning` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `indentationfel` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `indexfeil` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `interrupterror` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `iofel` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `ärMappFel` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `tasttröttning` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `nyckelfel` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `sökfeil` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `minnebråk` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `modulenotfunnetfel` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `Namnfeltsfel` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `not_a_directory_error` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `not_implemented_error` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `osfeil` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `överflödesfel` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `väntandeavskrivningsvarning` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `behörighetshavelse` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `processlookupfeil` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `pythonslutförandefel` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `rekursionsfel` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `referensfel` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `resursavvisning` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `körtypererror` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `runtimevarning` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `stoppaasynkrotisering` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `stoppiteration` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `syntaxfel` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `syntaxvarning` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `systemfel` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `systemutgång` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `tabbortfellet` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `tidsgränssöttning` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `typfel` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `obundenlokalfel` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `unicodedecodefeil` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `unicodeencodefeil` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `unicodefeil` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `unicodetranslatefeil` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `unicodevarning` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `användarvarning` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `värdefel` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `varning` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `nolldelningstjänst` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | Swedish · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `klass_själv` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `sig_själv` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing Swedish Python code with Legesher:

```python
# Exempel: Fakultetsfunktion med felhantering

från typing importera Optional

definiere fakultet(n):
    """Beräkna fakulteten av n."""
    om n < 0:
        utlåda värdefel("Negativa tal är inte tillåtna")
    annansom n == 0 eller n == 1:
        retur 1
    annär:
        retur n * fakultet(n - 1)

definiere huvud():
    tal = [ent(x) för x i omfattning(6)]

    för nummer i tal:
        resultat = fakultet(nummer)
        skrivaut(f"{nummer}! = {resultat}")

    # Demonstrera while-loop
    rakna = 0
    medan rakna < 3:
        skrivaut(f"Räknare: {rakna}")
        rakna += 1

    # Demonstrera try/except
    prova:
        fakultet(-1)
    förutom värdefel som felmeddelande:
        skrivaut(f"Fel: {felmeddelande}")
    slutliggare:
        skrivaut("Klart!")

om __name__ == "__main__":
    huvud()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the Swedish pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("sv", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_sv_code, from_lang="sv", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/sv/sv-v0.0.7-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `Swedish` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
