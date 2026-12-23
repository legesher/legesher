<!-- legesher-review-template format=2 pack=legesher-i18n-python-fr pack_version=0.0.6 python=3.15 code=fr bcp47=fr digest=4042e82b6202 -->
# French (Français) Language Pack | `legesher-i18n-python-fr v0.0.6`

![legesher-i18n-python-fr v0.0.6](https://img.shields.io/badge/legesher--i18n--python--fr-v0.0.6-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Latin](https://img.shields.io/badge/Script-Latin-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in French. This file lists the French words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-fr v0.0.6`, please continue.

- [ ] Copy this file to `reviews/fr/fr-v0.0.6-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Leave the `Key`, `English`, `French · v0.0.6 · Python 3.15` and `Applies to` columns as they are.
They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to French (keep one): native speaker · fluent · professional · learning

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
| **Language** | French |
| **Native Name** | Français |
| **Script** | Latin |
| **Pack** | `legesher-i18n-python-fr` v0.0.6 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `fra` |
| **BCP 47 Tag** | `fr` |
| **Text Direction** | Left-to-Right (LTR) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to French (40 terms).

| Key | English | French · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `et` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `comme` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `affirmer` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `asynchrone` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `attendre` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `séchapper` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `cas` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `classe` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `continuer` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `défini` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `supprimer` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `sinonsi` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `autre` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `sauf` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `excepter*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `faux` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `enfin` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `pour` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `de` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `dans_espace_de_noms_global` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `si` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `importer` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `dans` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `est` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `fonction_lambda` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `différé` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `correspondere` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `rien` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `nonlocale` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `pas` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `ou` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `passer` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `élever` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `retourner` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `vrai` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `essayer` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `retourne_type` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `tant_que` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `avec` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `dégager` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in French (76 terms).

| Key | English | French · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__importer__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__importerdifféré__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `labsolu` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `iterer` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `tout` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `get_prochain_element` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `nimportequel` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `code_ascii` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `binaire` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `booleen` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `pointdarrêt` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `tableDeBytes` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `octets` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `appelable` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `caractère` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `méthodedeclasse` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `compiler` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `complexe` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `supprimerlattribut` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `dictionnaire` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `liste_attributs_methodes` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `division_entiere_et_residu` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `ellipse` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `énumérer` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `evaluer` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `exécuter` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `filtre` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `flottant` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `formatage` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `dictionnairegelé` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `ensemblegelé` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `obtenirlattribut` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `lesglobaux` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `avoiruneattribut` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `hachage` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `aide` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `hexadécimal` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `lidentifiant` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `entrée` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `entier` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `estInstanceDe` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `estsousclassede` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `itérer` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `lalongueur` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `liste` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `lesvariableslocales` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `mappé` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `maximiser` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `vueDeLaMemoire` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `le_plus_petit` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `suivant` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `non_implémenté` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `objet` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `octal` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `ouvrir` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `codePoint` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `puissance` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `imprimer` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `propriété` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `plage` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `représenter` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `réverser` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `arrondir` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `sentinelle` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `ensemble` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `setattrter` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `tranche` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `trié` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `méthodestatique` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `chaînedecaractères` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `somme` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `classe_parente` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `sequence_ordonnee_inmutabble` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `retourne_type` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `variables` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `zipper` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | French · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `erreurarithmétique` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `erreurdassertion` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `Erreurdattribut` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `exception_de_base` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `groupeDeBaseException` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `erreurdESbloquante` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `erreurdepipecassée` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `erreurdetampon` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `avertissementdebytes` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `erreurdeprocessusenfant` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `erreurdabandondeconnexion` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `erreurdeconnexion` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `erreurderefusdeconnexion` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `resetterlaconnexion` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `avertissementdedépréciation` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `avertissementdencodage` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `erreurdenvironnement` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `erreurdéof` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `lexception` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `groupedexceptions` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `erreurdexistencedefichier` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `erreurdefichiernontrouvé` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `erreurdepointeauflottant` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `avertissementfutur` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `générateurdexit` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `erreurdimportationcirculaire` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `importationerreur` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `avertissementdimportation` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `erreurdindentation` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `erreurdindice` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `erreurdinterruption` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `erreurdES` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `erreurisadirectory` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `interruptionduclavier` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `erreurdeclé` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `erreurderecherche` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `erreurdemémoire` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `erreurdemodulenontrouvé` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `Errordenom` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `erreurnotadirectory` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `erreurdenonimplémentation` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `erreurdusystèmedexploitation` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `erreurdedébordement` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `avertissementdedépréciationenattente` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `erreurdautorisation` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `erreurderecherchedeprocessus` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `erreurfinalisationpython` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `erreurderécursivité` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `erreurderéférence` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `avertissementderessources` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `erreurderuntime` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `avertissementdetempsdexécution` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `arrêtditérationasynchrone` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `arrêtdelitération` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `erreurdesyntaxe` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `avertissementdesyntaxe` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `erreursystème` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `arrêtdusystème` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `erreurdetabulation` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `erreurdedélai` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `erreurdetype` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `erreurderéférencelocalenonliée` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `erreurdedécodageUnicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `erreurDeCodageUnicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `erreurunicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `erreurdetraductiondelunicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `avertissementdeunicode` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `avertissementdelutilisateur` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `valeurincorrecte` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `avertissement` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `erreurdedivisionparzéro` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | French · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `soiclasse` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `soi` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing French Python code with Legesher:

```python
# Exemple: Fonction factorielle avec gestion des erreurs

de typing importer Optional

défini factorielle(n):
    """Calculer la factorielle de n."""
    si n < 0:
        élever valeurincorrecte("Les nombres négatifs ne sont pas autorisés")
    sinonsi n == 0 ou n == 1:
        retourner 1
    autre:
        retourner n * factorielle(n - 1)

défini principal():
    nombres = [entier(x) pour x dans plage(6)]

    pour nombre dans nombres:
        resultat = factorielle(nombre)
        imprimer(f"{nombre}! = {resultat}")

    # Démontrer la boucle while
    compteur = 0
    tant_que compteur < 3:
        imprimer(f"Compteur: {compteur}")
        compteur += 1

    # Démontrer try/except
    essayer:
        factorielle(-1)
    sauf valeurincorrecte comme erreur:
        imprimer(f"Erreur: {erreur}")
    enfin:
        imprimer("Terminé!")

si __name__ == "__main__":
    principal()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the French pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("fr", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_fr_code, from_lang="fr", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/fr/fr-v0.0.6-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `French` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
