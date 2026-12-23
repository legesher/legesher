<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-he pack_version=0.0.7 python=3.15 code=he bcp47=he digest=0e671c1b0db1 -->
# Hebrew (עברית) error messages | `legesher-i18n-python-he v0.0.7`

Read Python's error messages in Hebrew. This file lists the messages Python shows when a program stops, each beside the Hebrew sentence shipped in the latest release `legesher-i18n-python-he v0.0.7`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/he/he-messages-v0.0.7-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
- [ ] Answer every message (51 messages).
- [ ] Fill in the review declarations in the pull request description.
- [ ] Open a pull request for this one language, with signed-off commits (`git commit -s`).

## The names in braces

A name in braces, such as `{line}`, is a gap that Python fills in when the message is shown. Read the table once before you start, so each sentence makes sense with its gaps.

| In braces | What Python puts there | Examples | Messages |
| --- | --- | --- | :---: |
| `{file}` | The path of the file that was running. | `example.py` | 2 |
| `{line}` | A line number in that file. Always a number. | `7`, `3`, `2` | 5 |
| `{name}` | In `traceback.frame`: where that line ran. The name of a function, or `<module>` for code outside any function. | `<module>` | 1 |
| `{name}` | Everywhere else: a name from the person's own code. A variable, a parameter, or something they tried to import. | `contador`, `valor`, `prin` | 8 |
| `{bracket}` | The bracket that was opened and never closed. | `(` | 1 |
| `{statement}` | The Python statement the indented block belongs to, such as `if` or `for`. | `if` | 1 |
| `{suggestion}` | The closest existing name Python found. | `print`, `append` | 2 |
| `{module}` | The name of a module. | `sys`, `math`, `utilidades` | 4 |
| `{op}` | The operator, as a symbol. | `+` | 1 |
| `{left}` | The Python type of the value on the left of the operator. | `int` | 1 |
| `{right}` | The Python type of the value on the right of the operator. | `str` | 1 |
| `{obj_type}` | The Python type of the value. | `int`, `list` | 5 |
| `{func}` | The name of the function that was called. | `saludar` | 3 |
| `{expected}` | How many were expected. Always a number. | `2`, `3` | 3 |
| `{given}` | How many were given. Always a number. | `3` | 1 |
| `{count}` | How many are missing. Always a number. | `1`, `2` | 2 |
| `{names}` | The names of the missing parameters. Python has already put quotes around each one and joined them, in English. | `'a' and 'b'` | 1 |
| `{other_type}` | The Python type of the value that is not text. | `int` | 1 |
| `{attr}` | The attribute that was asked for. | `add`, `apend`, `cuadrado` | 3 |
| `{base}` | The number base. Always a number. | `10` | 1 |
| `{value}` | The text that could not be read as a number, with its own quotes. | `'abc'` | 1 |
| `{got}` | How many arrived. Always a number. | `2` | 1 |
| `{errno}` | The operating system's error number. | `2` | 1 |
| `{filename}` | The path that was not found, with its own quotes. | `'datos.txt'` | 1 |

- Keep each name exactly as written, braces included. Do not translate it.
- Put it wherever it reads naturally in your sentence. The order may differ from the English.
- The review check fails when a name is missing, added or renamed.

## Punctuation

Punctuation that belongs to the sentence follows Hebrew. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Hebrew sentences now |
| --- | :---: | :---: |
| Comma | `,` | `,` |
| Semicolon | `;` | `;` |
| Question mark | `?` | `?` |
| Full stop | `.` | `.` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Hebrew would not, say so in `Comments` or write the sentence your way in `Your translation`.

## How to answer

Replace the ⬜ in a message's `Response` column with the sign of one tag below, about the sentence already in the pack. Type the sign only. Every message needs one, and the review check fails while any message still shows ⬜.

| Tag | Name | It means | Also fill in |
| --- | ---- | -------- | ------------ |
| 🟢 | endorse | I would show a learner this sentence as it is. | `Comments`: optional |
| 🟡 | endorse + note | I would show it, with a limit. | `Comments`: the limit |
| 🔵 | prefer another | I would show a different sentence. | `Your translation`: that sentence |
| 🔴 | flag | Wrong meaning, misleading, harmful or wrong register. | `Comments`: why |
| 🟣 | unsure | I don't know this one well enough. | `Comments`: why |
| ⬜ | not answered | Not answered yet. Every message starts this way. | Replace it with one sign |

`Your translation` is open on every message, so you can endorse the current sentence and still offer another one there. A sentence you write adds an option and never replaces the current one.

Describe a sentence with hashtags in `Comments`: `#formal` or `#informal` for its register, `#region` when it belongs to one region or dialect, `#harmful` (with 🔴 only) when it is offensive or harmful.

Leave the first line of the file, the key, the English sentence and the sentence in the pack as they are. They show which version of the language pack you are comparing against. The full guide is [`REVIEWING.md`](https://github.com/legesher/in-your-language/blob/main/REVIEWING.md).

## Right to left

Hebrew reads from the right. Each Hebrew sentence in this file sits between `<div dir="rtl">` and `</div>`, which is what makes GitHub show it from the right inside a table.

- The `Your translation` cell already holds an empty pair. Type your sentence between the two parts.
- If you delete the pair, your answer still counts. Only the way the cell is shown changes.
- Do not add hidden direction characters to fix how a line looks. The review check refuses them, and so does the language pack.

## Traceback lines

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `traceback.header` | Traceback (most recent call last): | <div dir="rtl">מעקב קריאות (הקריאה האחרונה בסוף):</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | <div dir="rtl">קובץ "{file}", שורה {line}, בתוך {name}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | <div dir="rtl">קובץ "{file}", שורה {line}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | <div dir="rtl">החריגה שלמעלה הייתה הסיבה הישירה לחריגה הבאה:</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | <div dir="rtl">בזמן הטיפול בחריגה שלמעלה, התרחשה חריגה נוספת:</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Syntax and indentation errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | <div dir="rtl">תחביר לא תקין</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | <div dir="rtl">תחביר לא תקין. אולי שכחת פסיק?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | <div dir="rtl">חסרים סוגריים בקריאה ל-'print'. האם התכוונת ל-print(...)?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | <div dir="rtl">לא ניתן להציב ערך בליטרל כאן. אולי התכוונת ל-'==' במקום '='?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | <div dir="rtl">לא ניתן להציב ערך בביטוי כאן. אולי התכוונת ל-'==' במקום '='?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | <div dir="rtl">ליטרל מחרוזת שלא נסגר (זוהה בשורה {line})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | <div dir="rtl">ליטרל מחרוזת במירכאות משולשות שלא נסגר (זוהה בשורה {line})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | <div dir="rtl">'{bracket}' לא נסגר אף פעם</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.expected_colon` | expected ':' | <div dir="rtl">צפוי ':'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | <div dir="rtl">אפסים מובילים אינם מותרים בליטרלים של מספרים שלמים עשרוניים; השתמשו בקידומת 0o עבור מספרים שלמים אוקטליים</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | <div dir="rtl">האם התכוונת להשתמש ב-'from ... import ...' במקום זאת?</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | <div dir="rtl">f-string: נדרש ביטוי תקין לפני '}'</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | <div dir="rtl">צפוי בלוק מוזח אחרי ההוראה '{statement}' בשורה {line}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.unexpected_indent` | unexpected indent | <div dir="rtl">הזחה לא צפויה</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | <div dir="rtl">ביטול ההזחה אינו תואם אף רמת הזחה חיצונית</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | <div dir="rtl">שימוש לא עקבי בטאבים וברווחים בהזחה</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Name errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `NameError.not_defined` | name '{name}' is not defined | <div dir="rtl">השם '{name}' אינו מוגדר</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | <div dir="rtl">השם '{name}' אינו מוגדר. האם התכוונת: 'self.{name}'?</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | <div dir="rtl">השם '{name}' אינו מוגדר. האם התכוונת: '{suggestion}'?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | <div dir="rtl">השם '{name}' אינו מוגדר. האם שכחת לייבא את '{module}'?</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | <div dir="rtl">נעשה שימוש במשתנה המקומי '{name}' לפני שהוצב בו ערך</div> | Python 3.10 only | ⬜ | <div dir="rtl"> </div> |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | <div dir="rtl">לא ניתן לגשת למשתנה המקומי '{name}' כאן, כי לא משויך אליו ערך</div> | Python 3.11+ | ⬜ | <div dir="rtl"> </div> |  |

## Type errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | <div dir="rtl">סוגי אופרנדים לא נתמכים עבור {op}: '{left}' ו-'{right}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | <div dir="rtl">לא ניתן לקרוא לאובייקט מסוג '{obj_type}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | <div dir="rtl">אובייקט מסוג '{obj_type}' אינו תומך בגישה לפי אינדקס</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | <div dir="rtl">לא ניתן לעבור באיטרציה על אובייקט מסוג '{obj_type}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | <div dir="rtl">{func}() מקבלת {expected} ארגומנטים לפי מיקום, אבל התקבלו {given}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | <div dir="rtl">ל-{func}() חסר {count} ארגומנט נדרש לפי מיקום: '{name}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | <div dir="rtl">ל-{func}() חסרים {count} ארגומנטים נדרשים לפי מיקום: {names}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | <div dir="rtl">ניתן לשרשר ל-str רק str (ולא "{other_type}")</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Attribute and import errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | <div dir="rtl">לאובייקט מסוג '{obj_type}' אין תכונה '{attr}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | <div dir="rtl">לאובייקט מסוג '{obj_type}' אין תכונה '{attr}'. האם התכוונת: '{suggestion}'?</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | <div dir="rtl">למודול '{module}' אין תכונה '{attr}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | <div dir="rtl">לא ניתן לייבא את השם '{name}' מתוך '{module}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | <div dir="rtl">אין מודול בשם '{module}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Index, key and value errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `IndexError.list_index` | list index out of range | <div dir="rtl">אינדקס הרשימה מחוץ לטווח</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndexError.string_index` | string index out of range | <div dir="rtl">אינדקס המחרוזת מחוץ לטווח</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | <div dir="rtl">ליטרל לא תקין עבור int() בבסיס {base}: {value}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | <div dir="rtl">יותר מדי ערכים לפירוק (צפויים {expected})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | <div dir="rtl">אין מספיק ערכים לפירוק (צפויים {expected}, התקבלו {got})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Arithmetic errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | <div dir="rtl">חילוק באפס</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ZeroDivisionError.float_division` | float division by zero | <div dir="rtl">חילוק בנקודה צפה באפס</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | <div dir="rtl">חילוק שלם או מודולו באפס</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Other errors

| Key | English | Hebrew · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | <div dir="rtl">[Errno {errno}] אין קובץ או תיקייה כאלה: {filename}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | <div dir="rtl">חריגה מעומק הרקורסיה המרבי</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | <div dir="rtl">הגנרטור זרק StopIteration</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
