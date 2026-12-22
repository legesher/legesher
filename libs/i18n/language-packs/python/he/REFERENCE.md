<!-- legesher-review-template format=2 pack=legesher-i18n-python-he pack_version=0.0.7 python=3.15 code=he bcp47=he digest=557d979429f2 -->
# Hebrew (עברית) Language Pack | `legesher-i18n-python-he v0.0.7`

![legesher-i18n-python-he v0.0.7](https://img.shields.io/badge/legesher--i18n--python--he-v0.0.7-blue?style=for-the-badge)
![Python 3.10-3.15](https://img.shields.io/badge/Python-3.10--3.15-blue?style=for-the-badge&logo=python&logoColor=white)
![Script: Hebrew](https://img.shields.io/badge/Script-Hebrew-green?style=for-the-badge)
![Status: Experimental](https://img.shields.io/badge/Status-Experimental-yellow?style=for-the-badge)

Write Python code in Hebrew. This file lists the Hebrew words Legesher understands for Python's
programming language (keywords, built-in functions, exceptions and reserved words). To review the
terminology shipped in the latest release `legesher-i18n-python-he v0.0.7`, please continue.

- [ ] Copy this file to `reviews/he/he-v0.0.7-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Leave the `Key`, `English`, `Hebrew · v0.0.7 · Python 3.15` and `Applies to` columns as they are.
They show which version of the language pack you are comparing against. The full guide is
[`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

The words shown are this pack's words for Python 3.15, from its 3.15 version file. It also covers
Python 3.10 to 3.14. Where an earlier Python version uses a different word, the `Applies to` column
shows that word and its versions.

**Note:** This is a right-to-left (RTL) language. RTL support is a work in
progress; the words below render in the same order a Python source line shows
them.

## About you

- GitHub username: `<your-github-username>` (must be the account that opens the pull request)
- Your relationship to Hebrew (keep one): native speaker · fluent · professional · learning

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
| **Language** | Hebrew |
| **Native Name** | עברית |
| **Script** | Hebrew |
| **Pack** | `legesher-i18n-python-he` v0.0.7 |
| **Python view** | 3.15 (version files: 3.10, 3.11, 3.12, 3.13, 3.14, 3.15) |
| **ISO 639-2** | `heb` |
| **BCP 47 Tag** | `he` |
| **Text Direction** | Right-to-Left (RTL) |
| **Status** | Experimental |

## Keywords

These are Python's reserved words translated to Hebrew (40 terms).

| Key | English | Hebrew · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `keywords.and` | `and` | `וגם` | 3.10+ | ⬜ | | |
| `keywords.as` | `as` | `כאשר` | 3.10+ | ⬜ | | |
| `keywords.assert` | `assert` | `להתאמת` | 3.10+ | ⬜ | | |
| `keywords.async` | `async` | `אסינכרוני` | 3.10+ | ⬜ | | |
| `keywords.await` | `await` | `המתין` | 3.10+ | ⬜ | | |
| `keywords.break` | `break` | `להפסיק` | 3.10+ | ⬜ | | |
| `keywords.case` | `case` | `מקרה` | 3.10+ | ⬜ | | |
| `keywords.class` | `class` | `מחלקה` | 3.10+ | ⬜ | | |
| `keywords.continue` | `continue` | `להמשיך` | 3.10+ | ⬜ | | |
| `keywords.def` | `def` | `להגדיר` | 3.10+ | ⬜ | | |
| `keywords.del` | `del` | `מחיקה` | 3.10+ | ⬜ | | |
| `keywords.elif` | `elif` | `אם_אלו` | 3.10+ | ⬜ | | |
| `keywords.else` | `else` | `אחרת` | 3.10+ | ⬜ | | |
| `keywords.except` | `except` | `למעט` | 3.10+ | ⬜ | | |
| `keywords.except*` | `except*` | `למעט*` | 3.11+ | ⬜ | | |
| `keywords.False` | `False` | `כוזב` | 3.10+ | ⬜ | | |
| `keywords.finally` | `finally` | `לבסוף` | 3.10+ | ⬜ | | |
| `keywords.for` | `for` | `לכל` | 3.10+ | ⬜ | | |
| `keywords.from` | `from` | `מהמילה` | 3.10+ | ⬜ | | |
| `keywords.global` | `global` | `גלובלי` | 3.10+ | ⬜ | | |
| `keywords.if` | `if` | `אם` | 3.10+ | ⬜ | | |
| `keywords.import` | `import` | `ייבוא` | 3.10+ | ⬜ | | |
| `keywords.in` | `in` | `ב` | 3.10+ | ⬜ | | |
| `keywords.is` | `is` | `הוּא` | 3.10+ | ⬜ | | |
| `keywords.lambda` | `lambda` | `למבדה` | 3.10+ | ⬜ | | |
| `keywords.lazy` | `lazy` | `עצל` | 3.15+ | ⬜ | | |
| `keywords.match` | `match` | `התאמה` | 3.10+ | ⬜ | | |
| `keywords.None` | `None` | `אין` | 3.10+ | ⬜ | | |
| `keywords.nonlocal` | `nonlocal` | `לאמקומי` | 3.10+ | ⬜ | | |
| `keywords.not` | `not` | `לא` | 3.10+ | ⬜ | | |
| `keywords.or` | `or` | `או` | 3.10+ | ⬜ | | |
| `keywords.pass` | `pass` | `לעבור` | 3.10+ | ⬜ | | |
| `keywords.raise` | `raise` | `להעלות` | 3.10+ | ⬜ | | |
| `keywords.return` | `return` | `החזר` | 3.10+ | ⬜ | | |
| `keywords.True` | `True` | `אמת` | 3.10+ | ⬜ | | |
| `keywords.try` | `try` | `לנסות` | 3.10+ | ⬜ | | |
| `keywords.type` | `type` | `סוג` | 3.12+ | ⬜ | | |
| `keywords.while` | `while` | `בעוד` | 3.10+ | ⬜ | | |
| `keywords.with` | `with` | `עם` | 3.10+ | ⬜ | | |
| `keywords.yield` | `yield` | `הוצא` | 3.10+ | ⬜ | | |

## Built-in Functions

Python's built-in functions and types in Hebrew (76 terms).

| Key | English | Hebrew · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `builtins.__import__` | `__import__` | `__ייבוא__` | 3.10+ | ⬜ | | |
| `builtins.__lazy_import__` | `__lazy_import__` | `__ייבואעצל__` | 3.15+ | ⬜ | | |
| `builtins.abs` | `abs` | `הערךהמוחלט` | 3.10+ | ⬜ | | |
| `builtins.aiter` | `aiter` | `מעגלאיטרטורסינכרוני` | 3.10+ | ⬜ | | |
| `builtins.all` | `all` | `הכל` | 3.10+ | ⬜ | | |
| `builtins.anext` | `anext` | `הבאאקסט` | 3.10+ | ⬜ | | |
| `builtins.any` | `any` | `כל_ערך` | 3.10+ | ⬜ | | |
| `builtins.ascii` | `ascii` | `אסצי` | 3.10+ | ⬜ | | |
| `builtins.bin` | `bin` | `בינארי` | 3.10+ | ⬜ | | |
| `builtins.bool` | `bool` | `בוליאני` | 3.10+ | ⬜ | | |
| `builtins.breakpoint` | `breakpoint` | `השהייה` | 3.10+ | ⬜ | | |
| `builtins.bytearray` | `bytearray` | `מערך_בתים` | 3.10+ | ⬜ | | |
| `builtins.bytes` | `bytes` | `בתים` | 3.10+ | ⬜ | | |
| `builtins.callable` | `callable` | `קריאה` | 3.10+ | ⬜ | | |
| `builtins.chr` | `chr` | `תו` | 3.10+ | ⬜ | | |
| `builtins.classmethod` | `classmethod` | `שיטתמחלקה` | 3.10+ | ⬜ | | |
| `builtins.compile` | `compile` | `להפוךלקוד` | 3.10+ | ⬜ | | |
| `builtins.complex` | `complex` | `מורכב` | 3.10+ | ⬜ | | |
| `builtins.delattr` | `delattr` | `מחיקהשלתכונה` | 3.10+ | ⬜ | | |
| `builtins.dict` | `dict` | `מילון` | 3.10+ | ⬜ | | |
| `builtins.dir` | `dir` | `תיקיה` | 3.10+ | ⬜ | | |
| `builtins.divmod` | `divmod` | `חלוקהושארית` | 3.10+ | ⬜ | | |
| `builtins.ellipsis` | `ellipsis` | `הנקודהפסיק` | 3.10+ | ⬜ | | |
| `builtins.enumerate` | `enumerate` | `לספור` | 3.10+ | ⬜ | | |
| `builtins.eval` | `eval` | `הערכה` | 3.10+ | ⬜ | | |
| `builtins.exec` | `exec` | `הביצועשל` | 3.10+ | ⬜ | | |
| `builtins.filter` | `filter` | `לסנן` | 3.10+ | ⬜ | | |
| `builtins.float` | `float` | `צף` | 3.10+ | ⬜ | | |
| `builtins.format` | `format` | `הפורמט` | 3.10+ | ⬜ | | |
| `builtins.frozendict` | `frozendict` | `מילוןקפוא` | 3.15+ | ⬜ | | |
| `builtins.frozenset` | `frozenset` | `קבוצהקפואה` | 3.10+ | ⬜ | | |
| `builtins.getattr` | `getattr` | `הגטטרייז` | 3.10+ | ⬜ | | |
| `builtins.globals` | `globals` | `טבלת_ערכים_גלובליים` | 3.10+ | ⬜ | | |
| `builtins.hasattr` | `hasattr` | `יש_תכונה` | 3.10+ | ⬜ | | |
| `builtins.hash` | `hash` | `הערךערכיההיסק` | 3.10+ | ⬜ | | |
| `builtins.help` | `help` | `עזרה` | 3.10+ | ⬜ | | |
| `builtins.hex` | `hex` | `הקס` | 3.10+ | ⬜ | | |
| `builtins.id` | `id` | `הזהותהייחודית` | 3.10+ | ⬜ | | |
| `builtins.input` | `input` | `קלט` | 3.10+ | ⬜ | | |
| `builtins.int` | `int` | `שלם` | 3.10+ | ⬜ | | |
| `builtins.isinstance` | `isinstance` | `היש_מופע` | 3.10+ | ⬜ | | |
| `builtins.issubclass` | `issubclass` | `היש_תת_מחלקה` | 3.10+ | ⬜ | | |
| `builtins.iter` | `iter` | `אִיטֵר` | 3.10+ | ⬜ | | |
| `builtins.len` | `len` | `אורך` | 3.10+ | ⬜ | | |
| `builtins.list` | `list` | `רשימה` | 3.10+ | ⬜ | | |
| `builtins.locals` | `locals` | `טבלת_ערכים_מקומיים` | 3.10+ | ⬜ | | |
| `builtins.map` | `map` | `מפה` | 3.10+ | ⬜ | | |
| `builtins.max` | `max` | `הערךהמקסימלי` | 3.10+ | ⬜ | | |
| `builtins.memoryview` | `memoryview` | `תצוגתזיכרון` | 3.10+ | ⬜ | | |
| `builtins.min` | `min` | `הערךהקטןביותר` | 3.10+ | ⬜ | | |
| `builtins.next` | `next` | `הבא` | 3.10+ | ⬜ | | |
| `builtins.notimplemented` | `notimplemented` | `לאמיושם` | 3.10+ | ⬜ | | |
| `builtins.object` | `object` | `עצם` | 3.10+ | ⬜ | | |
| `builtins.oct` | `oct` | `אוקט` | 3.10+ | ⬜ | | |
| `builtins.open` | `open` | `פתוח` | 3.10+ | ⬜ | | |
| `builtins.ord` | `ord` | `אורד` | 3.10+ | ⬜ | | |
| `builtins.pow` | `pow` | `העלכושר` | 3.10+ | ⬜ | | |
| `builtins.print` | `print` | `הדפס` | 3.10+ | ⬜ | | |
| `builtins.property` | `property` | `מאפיין` | 3.10+ | ⬜ | | |
| `builtins.range` | `range` | `טווח` | 3.10+ | ⬜ | | |
| `builtins.repr` | `repr` | `ייצוג` | 3.10+ | ⬜ | | |
| `builtins.reversed` | `reversed` | `הפוך` | 3.10+ | ⬜ | | |
| `builtins.round` | `round` | `עגל` | 3.10+ | ⬜ | | |
| `builtins.sentinel` | `sentinel` | `זקיף` | 3.15+ | ⬜ | | |
| `builtins.set` | `set` | `קבוצה` | 3.10+ | ⬜ | | |
| `builtins.setattr` | `setattr` | `הקצאת_תכונה` | 3.10+ | ⬜ | | |
| `builtins.slice` | `slice` | `חיתוך` | 3.10+ | ⬜ | | |
| `builtins.sorted` | `sorted` | `ממוין` | 3.10+ | ⬜ | | |
| `builtins.staticmethod` | `staticmethod` | `שיטהסטטית` | 3.10+ | ⬜ | | |
| `builtins.str` | `str` | `מִסְטְרִי` | 3.10+ | ⬜ | | |
| `builtins.sum` | `sum` | `סכום` | 3.10+ | ⬜ | | |
| `builtins.super` | `super` | `סופר` | 3.10+ | ⬜ | | |
| `builtins.tuple` | `tuple` | `טופל` | 3.10+ | ⬜ | | |
| `builtins.type` | `type` | `סוג` | 3.10+ | ⬜ | | |
| `builtins.vars` | `vars` | `משתנים` | 3.10+ | ⬜ | | |
| `builtins.zip` | `zip` | `למזג` | 3.10+ | ⬜ | | |

## Exceptions

Exception classes for error handling (71 terms).

| Key | English | Hebrew · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `exceptions.arithmeticerror` | `arithmeticerror` | `שגיאתחשבון` | 3.10+ | ⬜ | | |
| `exceptions.assertionerror` | `assertionerror` | `טעותבטוען` | 3.10+ | ⬜ | | |
| `exceptions.attributeerror` | `attributeerror` | `שגיאתתכונה` | 3.10+ | ⬜ | | |
| `exceptions.baseexception` | `baseexception` | `בסיסיוצאדופן` | 3.10+ | ⬜ | | |
| `exceptions.baseexceptiongroup` | `baseexceptiongroup` | `בסיס_אקסייפטיונגרופ` | 3.11+ | ⬜ | | |
| `exceptions.blockingioerror` | `blockingioerror` | `שגיאתקלטפלטחסימתי` | 3.10+ | ⬜ | | |
| `exceptions.brokenpipeerror` | `brokenpipeerror` | `שגיאתשבירתצינור` | 3.10+ | ⬜ | | |
| `exceptions.buffererror` | `buffererror` | `שגיאת_בופר` | 3.10+ | ⬜ | | |
| `exceptions.byteswarning` | `byteswarning` | `אזהרת_בתים` | 3.10+ | ⬜ | | |
| `exceptions.childprocesserror` | `childprocesserror` | `שגיאת_תהליך_משני` | 3.10+ | ⬜ | | |
| `exceptions.connectionabortederror` | `connectionabortederror` | `שגיאהבניתוקהחיבור` | 3.10+ | ⬜ | | |
| `exceptions.connectionerror` | `connectionerror` | `שגיאת_חיבור` | 3.10+ | ⬜ | | |
| `exceptions.connectionrefusederror` | `connectionrefusederror` | `שגיאהבסירובחיבור` | 3.10+ | ⬜ | | |
| `exceptions.connectionreseterror` | `connectionreseterror` | `התחברות_שגיאה` | 3.10+ | ⬜ | | |
| `exceptions.deprecationwarning` | `deprecationwarning` | `אזהרת_דעיכה` | 3.10+ | ⬜ | | |
| `exceptions.encodingwarning` | `encodingwarning` | `אזהרת_קידוד` | 3.10+ | ⬜ | | |
| `exceptions.environmenterror` | `environmenterror` | `שגיאתסביבה` | 3.10+ | ⬜ | | |
| `exceptions.eoferror` | `eoferror` | `שגיאתסוףקובץ` | 3.10+ | ⬜ | | |
| `exceptions.exception` | `exception` | `חריגה` | 3.10+ | ⬜ | | |
| `exceptions.exceptiongroup` | `exceptiongroup` | `קבוצתחריגים` | 3.11+ | ⬜ | | |
| `exceptions.fileexistserror` | `fileexistserror` | `שגיאתקיוםקובץ` | 3.10+ | ⬜ | | |
| `exceptions.filenotfounderror` | `filenotfounderror` | `שגיאהבמציאתהקובץ` | 3.10+ | ⬜ | | |
| `exceptions.floatingpointerror` | `floatingpointerror` | `שגיאהשלמצביעצף` | 3.10+ | ⬜ | | |
| `exceptions.futurewarning` | `futurewarning` | `אזהרת_עתיד` | 3.10+ | ⬜ | | |
| `exceptions.generatorexit` | `generatorexit` | `יצירתיציאה` | 3.10+ | ⬜ | | |
| `exceptions.importcycleerror` | `importcycleerror` | `שגיאתייבואמעגלי` | 3.15+ | ⬜ | | |
| `exceptions.importerror` | `importerror` | `שגיאהבהעלאה` | 3.10+ | ⬜ | | |
| `exceptions.importwarning` | `importwarning` | `אזהרתייבוא` | 3.10+ | ⬜ | | |
| `exceptions.indentationerror` | `indentationerror` | `שגיאת_הטמעה` | 3.10+ | ⬜ | | |
| `exceptions.indexerror` | `indexerror` | `שגיאתאינדקס` | 3.10+ | ⬜ | | |
| `exceptions.interruptederror` | `interruptederror` | `שגיאהבהפרעה` | 3.10+ | ⬜ | | |
| `exceptions.ioerror` | `ioerror` | `שגיאתקלטפלט` | 3.10+ | ⬜ | | |
| `exceptions.isadirectoryerror` | `isadirectoryerror` | `שגיאת_איסתירייטריישן` | 3.10+ | ⬜ | | |
| `exceptions.keyboardinterrupt` | `keyboardinterrupt` | `הפרעת_מקלדת` | 3.10+ | ⬜ | | |
| `exceptions.keyerror` | `keyerror` | `שגיאתמפתח` | 3.10+ | ⬜ | | |
| `exceptions.lookuperror` | `lookuperror` | `שגיאתחיפוש` | 3.10+ | ⬜ | | |
| `exceptions.memoryerror` | `memoryerror` | `שגיאתזיכרון` | 3.10+ | ⬜ | | |
| `exceptions.modulenotfounderror` | `modulenotfounderror` | `שגיאתמודוללאנמצא` | 3.10+ | ⬜ | | |
| `exceptions.nameerror` | `nameerror` | `שגיאתשם` | 3.10+ | ⬜ | | |
| `exceptions.notadirectoryerror` | `notadirectoryerror` | `שגיאתלא_תיק_דירקטורי` | 3.10+ | ⬜ | | |
| `exceptions.notimplementederror` | `notimplementederror` | `שגיאתלא_יישום` | 3.10+ | ⬜ | | |
| `exceptions.oserror` | `oserror` | `שגיאתמערכתההפעלה` | 3.10+ | ⬜ | | |
| `exceptions.overflowerror` | `overflowerror` | `שגיאהשלהצפה` | 3.10+ | ⬜ | | |
| `exceptions.pendingdeprecationwarning` | `pendingdeprecationwarning` | `אזהרת_הפסקה_שימוש` | 3.10+ | ⬜ | | |
| `exceptions.permissionerror` | `permissionerror` | `שגיאתהרשאה` | 3.10+ | ⬜ | | |
| `exceptions.processlookuperror` | `processlookuperror` | `שגיאת_מציאת_תהליך` | 3.10+ | ⬜ | | |
| `exceptions.pythonfinalizationerror` | `pythonfinalizationerror` | `שגיאתסיוםפייתון` | 3.13+ | ⬜ | | |
| `exceptions.recursionerror` | `recursionerror` | `שגיאהשלחזרה` | 3.10+ | ⬜ | | |
| `exceptions.referenceerror` | `referenceerror` | `שגיאתהפניה` | 3.10+ | ⬜ | | |
| `exceptions.resourcewarning` | `resourcewarning` | `אזהרתמשאב` | 3.10+ | ⬜ | | |
| `exceptions.runtimeerror` | `runtimeerror` | `שגיאתריצה` | 3.10+ | ⬜ | | |
| `exceptions.runtimewarning` | `runtimewarning` | `אזהרתזמןריצה` | 3.10+ | ⬜ | | |
| `exceptions.stopasynciteration` | `stopasynciteration` | `עצירתאיטרציהאסינכרונית` | 3.10+ | ⬜ | | |
| `exceptions.stopiteration` | `stopiteration` | `עצירת_איטרציה` | 3.10+ | ⬜ | | |
| `exceptions.syntaxerror` | `syntaxerror` | `שגיאתתחביר` | 3.10+ | ⬜ | | |
| `exceptions.syntaxwarning` | `syntaxwarning` | `אזהרתסינטקס` | 3.10+ | ⬜ | | |
| `exceptions.systemerror` | `systemerror` | `שגיאתמערכת` | 3.10+ | ⬜ | | |
| `exceptions.systemexit` | `systemexit` | `יציאתמערכת` | 3.10+ | ⬜ | | |
| `exceptions.taberror` | `taberror` | `טאברור` | 3.10+ | ⬜ | | |
| `exceptions.timeouterror` | `timeouterror` | `שגיאהבזמןהמתנה` | 3.10+ | ⬜ | | |
| `exceptions.typeerror` | `typeerror` | `שגיאתסוג` | 3.10+ | ⬜ | | |
| `exceptions.unboundlocalerror` | `unboundlocalerror` | `שגיאתמשתנהמקומילאמאוגד` | 3.10+ | ⬜ | | |
| `exceptions.unicodedecodeerror` | `unicodedecodeerror` | `שגיאתפיוטונידיקודהאוהי` | 3.10+ | ⬜ | | |
| `exceptions.unicodeencodeerror` | `unicodeencodeerror` | `אֶסְקַרֵפראֱמֶתאָחוֹר` | 3.10+ | ⬜ | | |
| `exceptions.unicodeerror` | `unicodeerror` | `שגיאתיוניקוד` | 3.10+ | ⬜ | | |
| `exceptions.unicodetranslateerror` | `unicodetranslateerror` | `שגיאתתרגוםיוניקוד` | 3.10+ | ⬜ | | |
| `exceptions.unicodewarning` | `unicodewarning` | `אזהרתיוניקוד` | 3.10+ | ⬜ | | |
| `exceptions.userwarning` | `userwarning` | `אזהרת_משתמש` | 3.10+ | ⬜ | | |
| `exceptions.valueerror` | `valueerror` | `ערךשגוי` | 3.10+ | ⬜ | | |
| `exceptions.warning` | `warning` | `אזהרה` | 3.10+ | ⬜ | | |
| `exceptions.zerodivisionerror` | `zerodivisionerror` | `שגיאתחלוקתאפס` | 3.10+ | ⬜ | | |

## Reserved Words

Python conventions like `self` and `cls` translated deterministically by the
language pack rather than the LLM (2 terms). Distinct from keywords because they
aren't actual keywords in the Python language.

| Key | English | Hebrew · v0.0.7 · Python 3.15 | Applies to | Response | Suggested | Comments |
| --- | ------- | ----------------------------- | ---------- | -------- | --------- | -------- |
| `implicit_params.cls` | `cls` | `מחלקהעצמה` | 3.10+ | ⬜ | | |
| `implicit_params.self` | `self` | `עצמי` | 3.10+ | ⬜ | | |

## Example Code

Here's an example showing Hebrew Python code with Legesher:

```python
# דוגמה: פונקציית עצרת עם טיפול בשגיאות

מהמילה typing ייבוא Optional

להגדיר עצרת(n):
    """חישוב עצרת של n."""
    אם n < 0:
        להעלות ערךשגוי("מספרים שליליים אינם מותרים")
    אם_אלו n == 0 או n == 1:
        החזר 1
    אחרת:
        החזר n * עצרת(n - 1)

להגדיר ראשי():
    מספרים = [שלם(x) לכל x ב טווח(6)]

    לכל מספר ב מספרים:
        תוצאה = עצרת(מספר)
        הדפס(f"{מספר}! = {תוצאה}")

    # הדגמת לולאת while
    מונה = 0
    בעוד מונה < 3:
        הדפס(f"מונה: {מונה}")
        מונה += 1

    # הדגמת try/except
    לנסות:
        עצרת(-1)
    למעט ערךשגוי כאשר שגיאה:
        הדפס(f"שגיאה: {שגיאה}")
    לבסוף:
        הדפס("סיום!")

אם __name__ == "__main__":
    ראשי()
```

## Usage

```python
from legesher_i18n import LanguagePackLoader

# Load the Hebrew pack for Python 3.15
loader = LanguagePackLoader()
pack = loader.load("he", "python", "3.15")

# Translate code
from legesher import translate
english_code = translate(your_he_code, from_lang="he", to_lang="en")
```

## Notes for Future Updates

Language-wide observations: word order, register, how compounds join. Write them here when you
review; they often matter more than any single word.

## How to submit this review

1. Copy this file to `reviews/he/he-v0.0.7-<your-github-username>.md` in the
   [in-your-language repository](https://github.com/legesher/in-your-language). The username in the name must be the
   account that opens the pull request.
2. Give every row one sign in its `Response` column (the tags are listed at the top of this
   file), fill in `Suggested` and `Comments` where the tag asks for them, and
   leave the first line of the file and the `Key`, `English`, `Hebrew` and `Applies to` columns
   as they are: the importer reads them.
3. Fill in "About you", tick the Required boxes under "Before you submit", and open a pull request
   with one language per pull request. Sign your commits off (`git commit -s`).
4. A second review of the same pack version updates your existing file. After a pack version bump,
   start a new file from the regenerated template, whose name carries the new version.

The guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md); the folder rules are
in [`reviews/README.md`](https://github.com/legesher/in-your-language/blob/main/reviews/README.md).
