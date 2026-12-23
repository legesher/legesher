<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-ru pack_version=0.0.7 python=3.15 code=ru bcp47=ru digest=e0110217067e -->
# Russian (Русский) error messages | `legesher-i18n-python-ru v0.0.7`

Read Python's error messages in Russian. This file lists the messages Python shows when a program stops, each beside the Russian sentence shipped in the latest release `legesher-i18n-python-ru v0.0.7`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/ru/ru-messages-v0.0.7-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Russian. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Russian sentences now |
| --- | :---: | :---: |
| Comma | `,` | `,` |
| Semicolon | `;` | `;` |
| Question mark | `?` | `?` |
| Full stop | `.` | `.` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Russian would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

## Traceback lines

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `traceback.header` | Traceback (most recent call last): | Трассировка (последний вызов в конце): | Python 3.10+ | ⬜ |  |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | Файл "{file}", строка {line}, в {name} | Python 3.10+ | ⬜ |  |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | Файл "{file}", строка {line} | Python 3.10+ | ⬜ |  |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | Указанное выше исключение было непосредственной причиной следующего исключения: | Python 3.10+ | ⬜ |  |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | Во время обработки указанного выше исключения возникло другое исключение: | Python 3.10+ | ⬜ |  |  |

## Syntax and indentation errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | недопустимый синтаксис | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | недопустимый синтаксис. Возможно, вы забыли запятую? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | Отсутствуют скобки при вызове 'print'. Возможно, вы имели в виду print(...)? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | здесь нельзя присвоить значение литералу. Возможно, вы имели в виду '==' вместо '='? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | здесь нельзя присвоить значение выражению. Возможно, вы имели в виду '==' вместо '='? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | незавершённый строковый литерал (обнаружен в строке {line}) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | незавершённый строковый литерал в тройных кавычках (обнаружен в строке {line}) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | скобка '{bracket}' так и не была закрыта | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.expected_colon` | expected ':' | ожидалось ':' | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | ведущие нули в десятичных целочисленных литералах не допускаются; для восьмеричных чисел используйте префикс 0o | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | Возможно, вы хотели использовать 'from ... import ...'? | Python 3.12+ | ⬜ |  |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | f-string: перед '}' требуется допустимое выражение | Python 3.12+ | ⬜ |  |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | ожидался блок с отступом после оператора '{statement}' в строке {line} | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unexpected_indent` | unexpected indent | неожиданный отступ | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | уменьшение отступа не соответствует ни одному внешнему уровню отступа | Python 3.10+ | ⬜ |  |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | непоследовательное использование табуляции и пробелов в отступах | Python 3.10+ | ⬜ |  |  |

## Name errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `NameError.not_defined` | name '{name}' is not defined | имя '{name}' не определено | Python 3.10+ | ⬜ |  |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | имя '{name}' не определено. Возможно, вы имели в виду: 'self.{name}'? | Python 3.12+ | ⬜ |  |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | имя '{name}' не определено. Возможно, вы имели в виду: '{suggestion}'? | Python 3.10+ | ⬜ |  |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | имя '{name}' не определено. Возможно, вы забыли импортировать '{module}'? | Python 3.12+ | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | обращение к локальной переменной '{name}' до присваивания | Python 3.10 only | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | нельзя обратиться к локальной переменной '{name}': здесь с ней не связано значение | Python 3.11+ | ⬜ |  |  |

## Type errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | неподдерживаемые типы операндов для {op}: '{left}' и '{right}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | объект типа '{obj_type}' не является вызываемым | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | объект типа '{obj_type}' не поддерживает индексирование | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | объект типа '{obj_type}' не является итерируемым | Python 3.10+ | ⬜ |  |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | {func}() принимает позиционных аргументов: {expected}, но передано: {given} | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | {func}(): не хватает обязательных позиционных аргументов ({count}): '{name}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | {func}(): не хватает обязательных позиционных аргументов ({count}): {names} | Python 3.10+ | ⬜ |  |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | к str можно присоединить только str (не "{other_type}") | Python 3.10+ | ⬜ |  |  |

## Attribute and import errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | у объекта типа '{obj_type}' нет атрибута '{attr}' | Python 3.10+ | ⬜ |  |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | у объекта типа '{obj_type}' нет атрибута '{attr}'. Возможно, вы имели в виду: '{suggestion}'? | Python 3.10+ | ⬜ |  |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | у модуля '{module}' нет атрибута '{attr}' | Python 3.10+ | ⬜ |  |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | не удаётся импортировать имя '{name}' из '{module}' | Python 3.10+ | ⬜ |  |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | Нет модуля с именем '{module}' | Python 3.10+ | ⬜ |  |  |

## Index, key and value errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `IndexError.list_index` | list index out of range | индекс списка вне допустимого диапазона | Python 3.10+ | ⬜ |  |  |
| `IndexError.string_index` | string index out of range | индекс строки вне допустимого диапазона | Python 3.10+ | ⬜ |  |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | недопустимый литерал для int() с основанием {base}: {value} | Python 3.10+ | ⬜ |  |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | слишком много значений для распаковки (ожидалось {expected}) | Python 3.10+ | ⬜ |  |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | недостаточно значений для распаковки (ожидалось {expected}, получено {got}) | Python 3.10+ | ⬜ |  |  |

## Arithmetic errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | деление на ноль | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.float_division` | float division by zero | деление с плавающей точкой на ноль | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | целочисленное деление или остаток от деления на ноль | Python 3.10+ | ⬜ |  |  |

## Other errors

| Key | English | Russian · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | [Errno {errno}] Нет такого файла или каталога: {filename} | Python 3.10+ | ⬜ |  |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | превышена максимальная глубина рекурсии | Python 3.10+ | ⬜ |  |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | генератор выбросил StopIteration | Python 3.10+ | ⬜ |  |  |
