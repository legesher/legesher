<!-- legesher-review-template format=2 pack=legesher-i18n-python-am pack_version=0.0.4 python=3.15 code=am bcp47=am digest=29cf2d66523e -->
# Amharic (አማርኛ) Language Pack | `legesher-i18n-python-am v0.0.4`

![legesher-i18n-python-am v0.0.4](https://img.shields.io/badge/legesher--i18n--python--am-v0.0.4-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Ge'ez](https://img.shields.io/badge/Script-Ge%27ez-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in Amharic. This file lists the Amharic words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-am v0.0.4`, please continue.

- [ ] Copy this file to `reviews/am/am-v0.0.4-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Leave the `Key`, `English`, `Amharic · v0.0.4 · Python 3.15` and `Applies to` columns as they are.
They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to Amharic (keep one): native speaker · fluent · professional · learning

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
| **Language** | Amharic |
| **Native Name** | አማርኛ |
| **Script** | Ge'ez |
| **Pack** | `legesher-i18n-python-am` v0.0.4 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `amh` |
| **BCP 47 Tag** | `am` |
| **Text Direction** | Left-to-Right (LTR) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to Amharic (40 terms).

| Key | English | Amharic · v0.0.4 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `እና` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `እንደ` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `አረጋግጥ` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `ያልተመሳሰለ` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `ጠብቅ` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `አቋርጥ` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `ሁኔታ` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `ክፍል` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `ቀጥል` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `ግለጽ` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `ሰርዝ` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `ካልሆነ` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `ያለበለዚያ` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `ከቀረ` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `ከቀረ*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `ሐሰት` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `በመጨረሻ` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `ለእያንዳንዱ` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `ከ` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `ዓለማቀፍ` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `ከሆነ` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `አስመጣ` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `ውስጥ` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `ነው` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `ላምዳ` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `ሲያስፈልግ` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `አዛምድ` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `ምንም` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `ያልተገደበ` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `አይደለም` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `ወይም` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `አልፍ` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `አንሳ` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `መልስ` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `እውነት` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `ሞክር` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `ዓይነትግለጻ` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `እስከ` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `በ` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `አስገኝ` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in Amharic (76 terms).

| Key | English | Amharic · v0.0.4 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__አስገባ__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__ሲያስፈልግአስገባ__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `ፍጹም` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `ያልተመሳሰለድጋሚ` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `ሁሉም` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `ያልተመሳሰለቀጣይ` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `ማንኛውም` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `አስኪ` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `ሁለታዊ` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `ቡሊያን` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `ማቆሚያ` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `ባይትዝርዝር` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `ባይቶች` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `ሊጠራ` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `ቁምፊ` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `የክፍልዘዴ` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `አቀናብር` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `ውስብስብ` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `ባህሪሰርዝ` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `መዝገበቃላት` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `ማውጫ` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `ክፍልቀሪ` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `ሦስትነጥብ` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `ቁጠር` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `ገምግም` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `አስፈጽም` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `አጣራ` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `ተንሳፋፊ` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `ቅርጸት` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `የቀዘቀዘመዝገበቃላት` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `የቀዘቀዘስብስብ` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `ባህሪአግኝ` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `ዓለማቀፎች` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `ባህሪአለው` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `ሃሽ` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `እርዳታ` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `አስራስድስት` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `መለያ` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `ግብዓት` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `ኢንቲጀር` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `ቅጂነው` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `ንዑስክፍልነው` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `ድጋሚ` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `ርዝመት` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `ዝርዝር` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `አካባቢያዊዎች` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `ተግብር` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `ከፍተኛ` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `ማህደረትዕይንት` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `ዝቅተኛ` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `ቀጣይ` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `አልተተገበረም` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `ነገር` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `ስምንታዊ` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `ክፈት` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `ቅደምተከተል` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `ኃይል` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `አትም` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `ንብረት` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `ክልል` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `ውክልና` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `የተገለበጠ` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `አድብብ` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `ምልክት` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `ስብስብ` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `ባህሪአዘጋጅ` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `ቁራጭ` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `የተደረደረ` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `የማይለዋወጥዘዴ` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `ሕብረቁምፊ` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `ድምር` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `ወላጅ` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `ቱፕል` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `ዓይነት` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `ተለዋዋጮች` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `አጣምር` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | Amharic · v0.0.4 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `የሂሳብስህተት` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `የማረጋገጫስህተት` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `የባህሪስህተት` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `መሠረታዊልዩ` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `መሠረታዊልዩሁኔታቡድን` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `የማገድግብዓትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `የተሰበረቧንቧስህተት` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `የማጠራቀሚያስህተት` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `የባይትማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `የልጅሂደትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `ግንኙነትተቋርጧል` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `የግንኙነትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `ግንኙነትተከልክሏል` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `ግንኙነትተቀይሯል` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `የማቋረጥማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `የኢንኮድማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `የአካባቢስህተት` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `የፋይልመጨረሻስህተት` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `ልዩሁኔታ` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `ልዩሁኔታቡድን` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `ፋይልአለስህተት` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `ፋይልአልተገኘስህተት` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `የተንሳፋፊነጥብስህተት` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `የወደፊትማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `አመንጪመውጫ` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `የማስመጣዑደትስህተት` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `የማስመጣስህተት` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `የማስመጣማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `የገባነትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `የመረጃጠቋሚስህተት` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `የተቋረጠስህተት` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `የግብዓትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `ማውጫነውስህተት` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `የቁልፍሰሌዳማቋረጥ` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `የቁልፍስህተት` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `የፍለጋስህተት` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `የማህደረትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `ሞጁልአልተገኘስህተት` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `የስምስህተት` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `ማውጫአይደለምስህተት` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `ያልተተገበረስህተት` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `የስርዓተክወናስህተት` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `የመትረፍስህተት` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `በመጠባበቅማቋረጥማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `የፈቃድስህተት` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `የሂደትፍለጋስህተት` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `ፓይተንማጠናቀቂያስህተት` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `የድግግሞሽስህተት` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `የማጣቀሻስህተት` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `የሀብትማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `የአፈጻጸምስህተት` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `የአፈጻጸምማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `ያልተመሳሰለድግግሞሽአቁም` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `ድግግሞሽአቁም` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `የአገባብስህተት` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `የአገባብማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `ስርዓትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `ስርዓትውጣ` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `የታብስህተት` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `የጊዜማብቂያስህተት` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `የዓይነትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `ያልተሳሰረአካባቢያዊስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `የዩኒኮድዲኮድስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `የዩኒኮድኢንኮድስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `የዩኒኮድስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `የዩኒኮድትርጉምስህተት` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `የዩኒኮድማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `የተጠቃሚማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `የእሴትስህተት` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `ማስጠንቀቂያ` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `በዜሮማካፈልስህተት` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | Amharic · v0.0.4 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ------------------------------ | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `ክፍልራስ` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `ራስ` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing Amharic Python code with Legesher:

```python
# ምሳሌ፡ ከስህተት አያያዝ ጋር ፋክቶሪያል ተግባር

ከ typing አስመጣ Optional

ግለጽ ፋክቶሪያል(n):
    """የን ፋክቶሪያል ያስላል።"""
    ከሆነ n < 0:
        አንሳ የእሴትስህተት("አሉታዊ ቁጥሮች አይፈቀዱም")
    ካልሆነ n == 0 ወይም n == 1:
        መልስ 1
    ያለበለዚያ:
        መልስ n * ፋክቶሪያል(n - 1)

ግለጽ ዋና():
    ቁጥሮች = [ኢንቲጀር(x) ለእያንዳንዱ x ውስጥ ክልል(6)]

    ለእያንዳንዱ ቁጥር ውስጥ ቁጥሮች:
        ውጤት = ፋክቶሪያል(ቁጥር)
        አትም(f"{ቁጥር}! = {ውጤት}")

    # የእስከ ዙር ማሳያ
    ቆጠራ = 0
    እስከ ቆጠራ < 3:
        አትም(f"ቆጠራ: {ቆጠራ}")
        ቆጠራ += 1

    # የሞክር/ከቀረ ማሳያ
    ሞክር:
        ፋክቶሪያል(-1)
    ከቀረ የእሴትስህተት እንደ ስህተት:
        አትም(f"ስህተት: {ስህተት}")
    በመጨረሻ:
        አትም("ተጠናቋል!")

ከሆነ __name__ == "__main__":
    ዋና()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the Amharic pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("am", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_am_code, from_lang="am", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/am/am-v0.0.4-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `Amharic` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
