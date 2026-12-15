<!-- legesher-review-template format=2 pack=legesher-i18n-python-pt pack_version=0.0.6 python=3.15 code=pt bcp47=pt digest=dacdb1da8606 -->
# Portuguese (Português) Language Pack | `legesher-i18n-python-pt v0.0.6`

![legesher-i18n-python-pt v0.0.6](https://img.shields.io/badge/legesher--i18n--python--pt-v0.0.6-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Latin](https://img.shields.io/badge/Script-Latin-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in Portuguese. This file lists the Portuguese words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-pt v0.0.6`, please continue.

- [ ] Copy this file to `reviews/pt/pt-v0.0.6-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Leave the `Key`, `English`, `Portuguese · v0.0.6 · Python 3.15` and `Applies to` columns as they
are. They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to Portuguese (keep one): native speaker · fluent · professional · learning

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
| **Language** | Portuguese |
| **Native Name** | Português |
| **Script** | Latin |
| **Pack** | `legesher-i18n-python-pt` v0.0.6 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `por` |
| **BCP 47 Tag** | `pt` |
| **Text Direction** | Left-to-Right (LTR) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to Portuguese (40 terms).

| Key | English | Portuguese · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | --------------------------------- | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `e` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `como` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `afirmar` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `assíncrono` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `aguardar` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `quebrar` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `caso` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `classe` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `continuar` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `definir` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `apagar` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `senãose` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `senão` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `excepto` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `exceptar*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `falso` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `finalmente` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `por` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `de` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `declara_global` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `se` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `importar` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `em` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `é` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `funcao_anonima` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `adiado` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `combinar` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `nada` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `nãolocal` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `não` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `ou` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `passar` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `elevar` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `retornar` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `verdadeiro` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `tentar` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `tipo` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `enquanto` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `com` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `renderizar` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in Portuguese (76 terms).

| Key | English | Portuguese · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | --------------------------------- | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__importar__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__importaradiado__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `valorabsoluto` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `iter_async` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `todos` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `próximoasync` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `qualquer` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `asciiToString` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `binário` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `booleano` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `pausa` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `conjuntoDeBytes` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `byte` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `chamável` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `caractere` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `classemétodo` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `compilar` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `complexo` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `deletaAtributo` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `dicionário` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `diretório` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `divmodo` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `ellipse` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `enumeração` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `avaliar` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `execução` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `filtro` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `flutuar` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `formatar` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `dicionáriocongelado` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `conjuntocongelado` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `obter_atributo` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `globais` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `teratributo` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `resumo_hash` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `ajuda` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `hexadecimal` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `identificador` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `entrada` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `inteiro` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `ehInstanciaDe` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `subclassede` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `iterar` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `comprimento` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `lista` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `locais` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `mapear` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `máximo` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `viewdememória` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `mínimo` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `próximo` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `nãoimplementado` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `objeto` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `octal` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `abrir` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `ordinal` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `eleelevadoapotênciade` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `imprimir` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `propriedade` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `faixa` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `representação` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `reverter` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `redondar` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `sentinela` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `conjunto` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `definirAtributo` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `fatiar` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `ordenado` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `estático` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `stringa` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `soma` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `superClasse` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `tupla` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `tipo` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `variaveis` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `zipar` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | Portuguese · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | --------------------------------- | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `erroaritmético` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `errodeafirmação` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `errodeatributo` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `exceçãobase` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `grupodeexceçãobase` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `errodeESbloqueante` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `errodepipequebrada` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `errodebuffer` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `avisodebytes` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `errodeprocessofilho` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `errodeabortarconexão` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `errodeconexão` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `erroderecusadeconexão` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `resetar_conexão` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `avisodedepreciação` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `avisodecodificação` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `errodeambiente` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `errodeeof` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `exceção` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `grupodeexceções` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `errodearquivojáexistente` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `errodearquivonãoencontrado` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `errodeponteflutuante` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `aviso_futuro` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `geradordesaída` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `errodeimportaçãocircular` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `errodeimportação` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `avisodeimportação` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `errodeindentação` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `ErrodeÍndice` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `errodeinterrupção` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `errodeES` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `errodediretórioinválido` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `interrupçãodoteclado` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `errodechave` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `errodepesquisa` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `errodememória` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `errodemódulonãoencontrado` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `ErrodeNome` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `errodenãoserumdiretório` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `errodeimplementaçãonãorealizada` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `errodesistema` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `errodeestouro` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `avisodedepreciaçãopendente` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `errodepermissão` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `errodeprocuração` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `errofinalizaçãopython` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `erroderecursão` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `errodereferência` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `avisoderecurso` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `errodetempodeexecução` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `avisodetempodeexecução` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `pararaiteraçãoassíncrona` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `excecaoDeIteracaoParada` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `errodesintaxe` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `avisodesintaxe` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `errosistema` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `saídadosistema` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `errodetabulação` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `errodetempolimite` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `errodetipo` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `errodereferêncialocalnãodefinida` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `errodedecodificaçãodeUnicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `errordecodificaçãounicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `errodeunicode` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `errodetraduçãodeunicod` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `avisodeunicode` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `avisodousuário` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `errodevalor` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `aviso` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `errodedivisãoporzero` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | Portuguese · v0.0.6 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | --------------------------------- | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `própria_classe` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `próprio` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing Portuguese Python code with Legesher:

```python
# Exemplo: Função fatorial com tratamento de erros

de typing importar Optional

definir fatorial(n):
    """Calcular o fatorial de n."""
    se n < 0:
        elevar errodevalor("Números negativos não são permitidos")
    senãose n == 0 ou n == 1:
        retornar 1
    senão:
        retornar n * fatorial(n - 1)

definir principal():
    numeros = [inteiro(x) por x em faixa(6)]

    por numero em numeros:
        resultado = fatorial(numero)
        imprimir(f"{numero}! = {resultado}")

    # Demonstrar laço while
    contador = 0
    enquanto contador < 3:
        imprimir(f"Contador: {contador}")
        contador += 1

    # Demonstrar try/except
    tentar:
        fatorial(-1)
    excepto errodevalor como erro:
        imprimir(f"Erro: {erro}")
    finalmente:
        imprimir("Pronto!")

se __name__ == "__main__":
    principal()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the Portuguese pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("pt", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_pt_code, from_lang="pt", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/pt/pt-v0.0.6-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `Portuguese` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
