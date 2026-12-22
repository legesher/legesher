<!-- legesher-review-template format=2 pack=legesher-i18n-python-nl pack_version=0.0.6 python=3.15 code=nl bcp47=nl digest=940bd09e14d1 -->
# Dutch (Nederlands) Language Pack | `legesher-i18n-python-nl v0.0.6`

![legesher-i18n-python-nl v0.0.6](https://img.shields.io/badge/legesher--i18n--python--nl-v0.0.6-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Latin](https://img.shields.io/badge/Script-Latin-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in Dutch. This file lists the Dutch words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-nl v0.0.6`, please continue.

- [ ] Copy this file to `reviews/nl/nl-v0.0.6-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Leave the `Key`, `English`, `Dutch · v0.0.6 · Python 3.15` and `Applies to` columns as they are.
They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to Dutch (keep one): native speaker · fluent · professional · learning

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
| **Language** | Dutch |
| **Native Name** | Nederlands |
| **Script** | Latin |
| **Pack** | `legesher-i18n-python-nl` v0.0.6 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `nld` |
| **BCP 47 Tag** | `nl` |
| **Text Direction** | Left-to-Right (LTR) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to Dutch (40 terms).

| Key | English | Dutch · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ---------------------------- | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `en` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `als` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `verifiëren` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `asynchroon` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `wachten` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `breken` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `geval` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `klasse` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `verdergaan` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `definitie` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `verwijderen` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `alswel` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `anders` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `behalve` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `behalve*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `fout` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `tenslotte` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `voor` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `van` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `wereldwijde` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `indien` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `importeren` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `bevat` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `identiek_aan` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `lambda_functie` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `lui` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `overeenkomst` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `niets` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `nietlokaal` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `niet` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `of` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `passeren` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `opheffen` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `teruggeven` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `waar` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `proberen` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `soort` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `terwijl` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `met` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `opbrengen` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in Dutch (76 terms).

| Key | English | Dutch · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ---------------------------- | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__importeer__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__lui_importeer__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `absoluut` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `asynch_iterator` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `alles` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `anexten` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `enige` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `asciiOmzetting` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `binair` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `waarheid` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `pauzepunt` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `byte_array_waarden_reeks` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `bytereeks` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `aanroepbaar` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `karakter` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `classmethode` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `compileren` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `complexe` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `verwijderken` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `woordenboek` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `lijst_alle_eigenschappen_en_methoden` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `deling_met_rest` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `deverteldeterm` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `opnummeren` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `evalueren` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `uitvoeren` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `filteren` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `decimaal_getal` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `opmaak` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `onveranderlijk_woordenboek` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `onveranderlijke_mengset` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `hetophalenvaneenkenmerk` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `deglobalevariabelen` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `heeftattr` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `hashen` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `hulp` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `hexadecimaal` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `unieke_identificator` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `invoer` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `geheel_getal` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `isinstanceVan` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `is_subklasse` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `itereren` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `lengte` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `lijst` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `lokaal` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `kaarten` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `maximaal` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `geheugenvuist` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `minimum` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `volgende` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `nietgeïmplementeerd` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `basis_klasse_voor_al_python_klassen` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `octaal` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `openen` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `ordeer` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `demacht` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `afdrukken` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `eigenschap` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `bereik` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `weergave` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `omgekeerd` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `afronden` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `markering` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `onvolgde_collectie` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `setAttribuut` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `slicen` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `gesorteerd` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `statischemethode` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `tekenreeks` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `som` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `superHogerNiveau` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `tupel` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `soort` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `variabelen` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `zippen` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | Dutch · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ---------------------------- | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `aritmetischefout` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `assertiefout` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `attribuutfout` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `baseuitzondering` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `baseexceptiongroep` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `blokkendIOFout` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `brokenpipefout` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `bufferfout` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `byteswaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `childprocessfout` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `verbindingGebrokenFout` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `verbindingstoring` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `connection_refused_error` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `connectionresetfout` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `depreciatiewaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `encodingwaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `omgevingsfout` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `eindBestandFout` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `uitzondering` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `uitzonderinggroep` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `bestaandeBestandFout` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `filenietgevondenfout` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `floatBijzonderheid` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `toekenningsWaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `generatoruitgang` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `ImportCyclusFout` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `ImportFout` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `importwaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `indentatiefout` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `indexfout` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `interruptiefout` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `iofout` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `is_map_error` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `toetsenbordonderbreking` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `sleutelfout` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `lookupfout` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `geheugentekening` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `modulenietgevondenfout` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `Naamfout` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `nietbestandfout` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `nietimplementatiefout` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `osfout` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `overvloedfout` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `pendingdeprecationwaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `permission_error` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `processlookupfout` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `pythonafrondingsfout` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `recursiefout` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `referentiefout` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `resourcewaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `runtimefout` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `runtimewaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `stopasynciteratie` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `stopiteratie` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `syntaxisfout` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `syntaxwaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `systeemfout` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `systeemafsluiting` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `tabfout` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `timeoutfout` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `typefout` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `ongebondenlokalefout` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `unicodedecodefout` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `unicodeencodefout` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `unicodefout` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `unicodetranslatefout` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `unicodewaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `gebruikerwaarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `waardefout` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `waarschuwing` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `nuldeeltverdelingfout` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | Dutch · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ---------------------------- | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `eigenklasse` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `zichzelf` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing Dutch Python code with Legesher:

```python
# Voorbeeld: Faculteitsfunctie met foutafhandeling

van typing importeren Optional

definitie faculteit(n):
    """Bereken de faculteit van n."""
    indien n < 0:
        opheffen waardefout("Negatieve getallen zijn niet toegestaan")
    alswel n == 0 of n == 1:
        teruggeven 1
    anders:
        teruggeven n * faculteit(n - 1)

definitie hoofd():
    getallen = [geheel_getal(x) voor x bevat bereik(6)]

    voor getal bevat getallen:
        resultaat = faculteit(getal)
        afdrukken(f"{getal}! = {resultaat}")

    # Demonstreer while-lus
    teller = 0
    terwijl teller < 3:
        afdrukken(f"Teller: {teller}")
        teller += 1

    # Demonstreer try/except
    proberen:
        faculteit(-1)
    behalve waardefout als foutmelding:
        afdrukken(f"Fout: {foutmelding}")
    tenslotte:
        afdrukken("Klaar!")

indien __name__ == "__main__":
    hoofd()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the Dutch pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("nl", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_nl_code, from_lang="nl", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/nl/nl-v0.0.6-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `Dutch` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
