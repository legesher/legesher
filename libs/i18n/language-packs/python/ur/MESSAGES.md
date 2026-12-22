<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-ur pack_version=0.0.6 python=3.15 code=ur bcp47=ur digest=fe5def5defff -->
# Urdu (اردو) error messages | `legesher-i18n-python-ur v0.0.6`

Read Python's error messages in Urdu. This file lists the messages Python shows when a program stops, each beside the Urdu sentence shipped in the latest release `legesher-i18n-python-ur v0.0.6`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/ur/ur-messages-v0.0.6-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Urdu. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Urdu sentences now |
| --- | :---: | :---: |
| Comma | `,` | `،` |
| Semicolon | `;` | `؛` |
| Question mark | `?` | `؟` |
| Full stop | `.` | `۔` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Urdu would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

Urdu reads from the right. Each Urdu sentence in this file sits between `<div dir="rtl">` and `</div>`, which is what makes GitHub show it from the right inside a table.

- The `Your translation` cell already holds an empty pair. Type your sentence between the two parts.
- If you delete the pair, your answer still counts. Only the way the cell is shown changes.
- Do not add hidden direction characters to fix how a line looks. The review check refuses them, and so does the language pack.

## Traceback lines

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `traceback.header` | Traceback (most recent call last): | <div dir="rtl">ٹریس بیک (سب سے حالیہ کال آخر میں):</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | <div dir="rtl">فائل "{file}"، لائن {line}، {name} میں</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | <div dir="rtl">فائل "{file}"، لائن {line}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | <div dir="rtl">اوپر والا ایکسیپشن نیچے والے ایکسیپشن کی براہ راست وجہ تھا:</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | <div dir="rtl">اوپر والے ایکسیپشن کو سنبھالتے ہوئے ایک اور ایکسیپشن پیش آیا:</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Syntax and indentation errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | <div dir="rtl">غلط سنٹیکس</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | <div dir="rtl">غلط سنٹیکس۔ کیا آپ کوما لگانا بھول گئے؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | <div dir="rtl">'print' کو کال کرتے وقت قوسین موجود نہیں۔ کیا آپ کا مطلب print(...) تھا؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | <div dir="rtl">یہاں لٹریل کو قدر تفویض نہیں کی جا سکتی۔ کیا آپ کا مطلب '=' کے بجائے '==' تھا؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | <div dir="rtl">یہاں ایکسپریشن کو قدر تفویض نہیں کی جا سکتی۔ کیا آپ کا مطلب '=' کے بجائے '==' تھا؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | <div dir="rtl">اسٹرنگ لٹریل بند نہیں ہوا (لائن {line} پر پتہ چلا)</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | <div dir="rtl">تین اقتباسی نشانات والا اسٹرنگ لٹریل بند نہیں ہوا (لائن {line} پر پتہ چلا)</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | <div dir="rtl">'{bracket}' کبھی بند نہیں ہوا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.expected_colon` | expected ':' | <div dir="rtl">':' متوقع تھا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | <div dir="rtl">اعشاری صحیح عدد کے لٹریلز میں شروع کے صفر کی اجازت نہیں؛ آکٹل صحیح اعداد کے لیے 0o سابقہ استعمال کریں</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | <div dir="rtl">کیا آپ اس کے بجائے 'from ... import ...' استعمال کرنا چاہتے تھے؟</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | <div dir="rtl">f-string: '}' سے پہلے ایک درست ایکسپریشن ضروری ہے</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | <div dir="rtl">لائن {line} پر '{statement}' اسٹیٹمنٹ کے بعد انڈینٹ کیا ہوا بلاک متوقع تھا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.unexpected_indent` | unexpected indent | <div dir="rtl">غیر متوقع انڈینٹ</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | <div dir="rtl">انڈینٹ کم کرنے کی جگہ کسی بیرونی انڈینٹیشن سطح سے مطابقت نہیں رکھتی</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | <div dir="rtl">انڈینٹیشن میں ٹیب اور اسپیس کا غیر یکساں استعمال</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Name errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `NameError.not_defined` | name '{name}' is not defined | <div dir="rtl">نام '{name}' متعین نہیں ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | <div dir="rtl">نام '{name}' متعین نہیں ہے۔ کیا آپ کا مطلب تھا: 'self.{name}'؟</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | <div dir="rtl">نام '{name}' متعین نہیں ہے۔ کیا آپ کا مطلب تھا: '{suggestion}'؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | <div dir="rtl">نام '{name}' متعین نہیں ہے۔ کیا آپ '{module}' کو امپورٹ کرنا بھول گئے؟</div> | Python 3.12+ | ⬜ | <div dir="rtl"> </div> |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | <div dir="rtl">مقامی متغیر '{name}' کو قدر تفویض ہونے سے پہلے استعمال کیا گیا</div> | Python 3.10 only | ⬜ | <div dir="rtl"> </div> |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | <div dir="rtl">مقامی متغیر '{name}' تک رسائی ممکن نہیں، کیونکہ یہاں اس کے ساتھ کوئی قدر وابستہ نہیں</div> | Python 3.11+ | ⬜ | <div dir="rtl"> </div> |  |

## Type errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | <div dir="rtl">{op} کے لیے غیر معاون آپرینڈ اقسام: '{left}' اور '{right}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | <div dir="rtl">'{obj_type}' قسم کے آبجیکٹ کو کال نہیں کیا جا سکتا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | <div dir="rtl">'{obj_type}' قسم کے آبجیکٹ پر انڈیکس استعمال نہیں کیا جا سکتا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | <div dir="rtl">'{obj_type}' قسم کے آبجیکٹ پر اعادہ نہیں کیا جا سکتا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | <div dir="rtl">{func}() کو {expected} پوزیشنل آرگیومنٹس چاہئیں، لیکن {given} دیے گئے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | <div dir="rtl">{func}() کو {count} لازمی پوزیشنل آرگیومنٹ نہیں ملا: '{name}'</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | <div dir="rtl">{func}() کو {count} لازمی پوزیشنل آرگیومنٹس نہیں ملے: {names}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | <div dir="rtl">str کے ساتھ صرف str جوڑا جا سکتا ہے ("{other_type}" نہیں)</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Attribute and import errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | <div dir="rtl">'{obj_type}' قسم کے آبجیکٹ میں '{attr}' ایٹریبیوٹ نہیں ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | <div dir="rtl">'{obj_type}' قسم کے آبجیکٹ میں '{attr}' ایٹریبیوٹ نہیں ہے۔ کیا آپ کا مطلب تھا: '{suggestion}'؟</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | <div dir="rtl">ماڈیول '{module}' میں '{attr}' ایٹریبیوٹ نہیں ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | <div dir="rtl">'{module}' سے نام '{name}' امپورٹ نہیں کیا جا سکتا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | <div dir="rtl">'{module}' نام کا کوئی ماڈیول نہیں ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Index, key and value errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `IndexError.list_index` | list index out of range | <div dir="rtl">فہرست کا انڈیکس حد سے باہر ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `IndexError.string_index` | string index out of range | <div dir="rtl">اسٹرنگ کا انڈیکس حد سے باہر ہے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | <div dir="rtl">بیس {base} کے ساتھ int() کے لیے غلط لٹریل: {value}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | <div dir="rtl">ان پیک کرنے کے لیے بہت زیادہ قدریں (متوقع {expected})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | <div dir="rtl">ان پیک کرنے کے لیے کافی قدریں نہیں (متوقع {expected}، ملیں {got})</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Arithmetic errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | <div dir="rtl">صفر سے تقسیم</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ZeroDivisionError.float_division` | float division by zero | <div dir="rtl">اعشاری عدد کی صفر سے تقسیم</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | <div dir="rtl">صحیح عدد کی تقسیم یا ماڈیولو صفر سے</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |

## Other errors

| Key | English | Urdu · v0.0.6 | Applies to | Response | Your translation | Comments |
| --- | --- | ---: | --- | :---: | ---: | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | <div dir="rtl">[Errno {errno}] ایسی کوئی فائل یا ڈائریکٹری نہیں: {filename}</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | <div dir="rtl">ریکرشن کی زیادہ سے زیادہ گہرائی سے تجاوز ہو گیا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | <div dir="rtl">جنریٹر نے StopIteration اٹھایا</div> | Python 3.10+ | ⬜ | <div dir="rtl"> </div> |  |
