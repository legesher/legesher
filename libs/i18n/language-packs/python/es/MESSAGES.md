<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-es pack_version=0.0.8 python=3.15 code=es bcp47=es digest=fe60d62e242e -->
# Spanish (Español) error messages | `legesher-i18n-python-es v0.0.8`

Read Python's error messages in Spanish. This file lists the messages Python shows when a program stops, each beside the Spanish sentence shipped in the latest release `legesher-i18n-python-es v0.0.8`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/es/es-messages-v0.0.8-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Spanish. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Spanish sentences now |
| --- | :---: | :---: |
| Comma | `,` | `,` |
| Semicolon | `;` | `;` |
| Question mark | `?` | `?` `¿` |
| Full stop | `.` | `.` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Spanish would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `traceback.header` | Traceback (most recent call last): | Rastreo (llamada más reciente al final): | Python 3.10+ | ⬜ |  |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | Archivo "{file}", línea {line}, en {name} | Python 3.10+ | ⬜ |  |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | Archivo "{file}", línea {line} | Python 3.10+ | ⬜ |  |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | La excepción anterior fue la causa directa de la siguiente excepción: | Python 3.10+ | ⬜ |  |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | Durante el manejo de la excepción anterior, ocurrió otra excepción: | Python 3.10+ | ⬜ |  |  |

## Syntax and indentation errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | sintaxis inválida | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | sintaxis inválida. ¿Quizás olvidaste una coma? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | Faltan paréntesis en la llamada a 'print'. ¿Quisiste decir print(...)? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | no se puede asignar a un literal aquí. ¿Quizás quisiste decir '==' en lugar de '='? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | no se puede asignar a una expresión aquí. ¿Quizás quisiste decir '==' en lugar de '='? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | literal de cadena sin terminar (detectado en la línea {line}) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | literal de cadena con comillas triples sin terminar (detectado en la línea {line}) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | '{bracket}' nunca se cerró | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.expected_colon` | expected ':' | se esperaba ':' | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | no se permiten ceros iniciales en literales enteros decimales; usa el prefijo 0o para enteros octales | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | ¿Quisiste decir 'from ... import ...'? | Python 3.12+ | ⬜ |  |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | f-string: se requiere una expresión válida antes de '}' | Python 3.12+ | ⬜ |  |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | se esperaba un bloque sangrado después de la sentencia '{statement}' en la línea {line} | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unexpected_indent` | unexpected indent | sangría inesperada | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | la reducción de sangría no coincide con ningún nivel de sangría exterior | Python 3.10+ | ⬜ |  |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | uso inconsistente de tabulaciones y espacios en la sangría | Python 3.10+ | ⬜ |  |  |

## Name errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `NameError.not_defined` | name '{name}' is not defined | el nombre '{name}' no está definido | Python 3.10+ | ⬜ |  |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | el nombre '{name}' no está definido. ¿Quisiste decir: 'self.{name}'? | Python 3.12+ | ⬜ |  |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | el nombre '{name}' no está definido. ¿Quisiste decir: '{suggestion}'? | Python 3.10+ | ⬜ |  |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | el nombre '{name}' no está definido. ¿Olvidaste importar '{module}'? | Python 3.12+ | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | variable local '{name}' referenciada antes de su asignación | Python 3.10 only | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | no se puede acceder a la variable local '{name}' donde no tiene un valor asociado | Python 3.11+ | ⬜ |  |  |

## Type errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | tipo(s) de operando no soportado(s) para {op}: '{left}' y '{right}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | el objeto '{obj_type}' no es invocable | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | el objeto '{obj_type}' no es subindexable | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | el objeto '{obj_type}' no es iterable | Python 3.10+ | ⬜ |  |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | {func}() acepta {expected} argumentos posicionales pero se dieron {given} | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | a {func}() le falta {count} argumento posicional requerido: '{name}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | a {func}() le faltan {count} argumentos posicionales requeridos: {names} | Python 3.10+ | ⬜ |  |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | solo se puede concatenar str (no "{other_type}") a str | Python 3.10+ | ⬜ |  |  |

## Attribute and import errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | el objeto '{obj_type}' no tiene el atributo '{attr}' | Python 3.10+ | ⬜ |  |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | el objeto '{obj_type}' no tiene el atributo '{attr}'. ¿Quisiste decir: '{suggestion}'? | Python 3.10+ | ⬜ |  |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | el módulo '{module}' no tiene el atributo '{attr}' | Python 3.10+ | ⬜ |  |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | no se puede importar el nombre '{name}' desde '{module}' | Python 3.10+ | ⬜ |  |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | No existe ningún módulo llamado '{module}' | Python 3.10+ | ⬜ |  |  |

## Index, key and value errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `IndexError.list_index` | list index out of range | índice de lista fuera de rango | Python 3.10+ | ⬜ |  |  |
| `IndexError.string_index` | string index out of range | índice de cadena fuera de rango | Python 3.10+ | ⬜ |  |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | literal inválido para int() con base {base}: {value} | Python 3.10+ | ⬜ |  |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | demasiados valores para desempaquetar (se esperaban {expected}) | Python 3.10+ | ⬜ |  |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | no hay suficientes valores para desempaquetar (se esperaban {expected}, se obtuvieron {got}) | Python 3.10+ | ⬜ |  |  |

## Arithmetic errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | división por cero | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.float_division` | float division by zero | división de float por cero | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | división entera o módulo por cero | Python 3.10+ | ⬜ |  |  |

## Other errors

| Key | English | Spanish · v0.0.8 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | [Errno {errno}] No existe el archivo o directorio: {filename} | Python 3.10+ | ⬜ |  |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | se excedió la profundidad máxima de recursión | Python 3.10+ | ⬜ |  |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | el generador lanzó StopIteration | Python 3.10+ | ⬜ |  |  |
