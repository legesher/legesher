<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-ml pack_version=0.0.5 python=3.15 code=ml bcp47=ml digest=6116bfa924b0 -->
# Malayalam (മലയാളം) error messages | `legesher-i18n-python-ml v0.0.5`

Read Python's error messages in Malayalam. This file lists the messages Python shows when a program stops, each beside the Malayalam sentence shipped in the latest release `legesher-i18n-python-ml v0.0.5`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/ml/ml-messages-v0.0.5-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Malayalam. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Malayalam sentences now |
| --- | :---: | :---: |
| Comma | `,` | `,` |
| Semicolon | `;` | `;` |
| Question mark | `?` | `?` |
| Full stop | `.` | `.` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Malayalam would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `traceback.header` | Traceback (most recent call last): | ട്രേസ്ബാക്ക് (ഏറ്റവും പുതിയ കോൾ അവസാനം): | Python 3.10+ | ⬜ |  |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | ഫയൽ "{file}", വരി {line}, {name} എന്നതിൽ | Python 3.10+ | ⬜ |  |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | ഫയൽ "{file}", വരി {line} | Python 3.10+ | ⬜ |  |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | മുകളിലെ എക്സെപ്ഷൻ താഴെയുള്ള എക്സെപ്ഷന്റെ നേരിട്ടുള്ള കാരണമായിരുന്നു: | Python 3.10+ | ⬜ |  |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | മുകളിലെ എക്സെപ്ഷൻ കൈകാര്യം ചെയ്യുന്നതിനിടെ മറ്റൊരു എക്സെപ്ഷൻ സംഭവിച്ചു: | Python 3.10+ | ⬜ |  |  |

## Syntax and indentation errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | അസാധുവായ സിന്റാക്സ് | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | അസാധുവായ സിന്റാക്സ്. ഒരു കോമ ചേർക്കാൻ മറന്നുപോയോ? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | 'print' വിളിക്കുമ്പോൾ ബ്രാക്കറ്റുകൾ ഇല്ല. print(...) എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | ഇവിടെ ഒരു ലിറ്ററലിന് മൂല്യം നൽകാൻ കഴിയില്ല. '=' എന്നതിന് പകരം '==' എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | ഇവിടെ ഒരു എക്സ്പ്രഷന് മൂല്യം നൽകാൻ കഴിയില്ല. '=' എന്നതിന് പകരം '==' എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | അവസാനിപ്പിക്കാത്ത സ്ട്രിംഗ് ലിറ്ററൽ (വരി {line}-ൽ കണ്ടെത്തി) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | അവസാനിപ്പിക്കാത്ത മൂന്ന് ഉദ്ധരണിചിഹ്നങ്ങളുള്ള സ്ട്രിംഗ് ലിറ്ററൽ (വരി {line}-ൽ കണ്ടെത്തി) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | '{bracket}' ഒരിക്കലും അടച്ചിട്ടില്ല | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.expected_colon` | expected ':' | ':' പ്രതീക്ഷിച്ചു | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | ദശാംശ പൂർണ്ണസംഖ്യാ ലിറ്ററലുകളിൽ മുന്നിലുള്ള പൂജ്യങ്ങൾ അനുവദനീയമല്ല; ഒക്ടൽ പൂർണ്ണസംഖ്യകൾക്ക് 0o പ്രിഫിക്സ് ഉപയോഗിക്കുക | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | പകരം 'from ... import ...' ഉപയോഗിക്കാനാണോ ഉദ്ദേശിച്ചത്? | Python 3.12+ | ⬜ |  |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | f-string: '}' ന് മുമ്പ് സാധുവായ ഒരു എക്സ്പ്രഷൻ ആവശ്യമാണ് | Python 3.12+ | ⬜ |  |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | വരി {line}-ലെ '{statement}' സ്റ്റേറ്റ്മെന്റിന് ശേഷം ഇൻഡന്റ് ചെയ്ത ഒരു ബ്ലോക്ക് പ്രതീക്ഷിച്ചു | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unexpected_indent` | unexpected indent | അപ്രതീക്ഷിതമായ ഇൻഡന്റ് | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | ഇൻഡന്റ് കുറച്ച സ്ഥാനം പുറത്തുള്ള ഒരു ഇൻഡന്റേഷൻ നിലയുമായും പൊരുത്തപ്പെടുന്നില്ല | Python 3.10+ | ⬜ |  |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | ഇൻഡന്റേഷനിൽ ടാബുകളും സ്പേസുകളും പൊരുത്തമില്ലാതെ ഉപയോഗിച്ചിരിക്കുന്നു | Python 3.10+ | ⬜ |  |  |

## Name errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `NameError.not_defined` | name '{name}' is not defined | '{name}' എന്ന പേര് നിർവചിച്ചിട്ടില്ല | Python 3.10+ | ⬜ |  |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | '{name}' എന്ന പേര് നിർവചിച്ചിട്ടില്ല. 'self.{name}' എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.12+ | ⬜ |  |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | '{name}' എന്ന പേര് നിർവചിച്ചിട്ടില്ല. '{suggestion}' എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.10+ | ⬜ |  |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | '{name}' എന്ന പേര് നിർവചിച്ചിട്ടില്ല. '{module}' ഇംപോർട്ട് ചെയ്യാൻ മറന്നുപോയോ? | Python 3.12+ | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | ലോക്കൽ വേരിയബിൾ '{name}'-ന് മൂല്യം നൽകുന്നതിന് മുമ്പ് അത് ഉപയോഗിച്ചു | Python 3.10 only | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | ലോക്കൽ വേരിയബിൾ '{name}'-ന് ഇവിടെ ഒരു മൂല്യവും ബന്ധിപ്പിച്ചിട്ടില്ലാത്തതിനാൽ അത് ആക്സസ് ചെയ്യാൻ കഴിയില്ല | Python 3.11+ | ⬜ |  |  |

## Type errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | {op} എന്നതിന് പിന്തുണയില്ലാത്ത ഓപ്പറാൻഡ് തരങ്ങൾ: '{left}', '{right}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | '{obj_type}' ഒബ്ജക്റ്റിനെ വിളിക്കാൻ കഴിയില്ല | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | '{obj_type}' ഒബ്ജക്റ്റിൽ ഇൻഡക്സ് ഉപയോഗിക്കാൻ കഴിയില്ല | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | '{obj_type}' ഒബ്ജക്റ്റിലൂടെ ഇറ്ററേറ്റ് ചെയ്യാൻ കഴിയില്ല | Python 3.10+ | ⬜ |  |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | {func}() {expected} പൊസിഷണൽ ആർഗ്യുമെന്റുകൾ സ്വീകരിക്കുന്നു, പക്ഷേ {given} എണ്ണം നൽകി | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | {func}()-ന് ആവശ്യമായ {count} പൊസിഷണൽ ആർഗ്യുമെന്റ് ലഭിച്ചില്ല: '{name}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | {func}()-ന് ആവശ്യമായ {count} പൊസിഷണൽ ആർഗ്യുമെന്റുകൾ ലഭിച്ചില്ല: {names} | Python 3.10+ | ⬜ |  |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | str-നോട് str മാത്രമേ ചേർക്കാൻ കഴിയൂ ("{other_type}" അല്ല) | Python 3.10+ | ⬜ |  |  |

## Attribute and import errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | '{obj_type}' ഒബ്ജക്റ്റിന് '{attr}' എന്ന ആട്രിബ്യൂട്ട് ഇല്ല | Python 3.10+ | ⬜ |  |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | '{obj_type}' ഒബ്ജക്റ്റിന് '{attr}' എന്ന ആട്രിബ്യൂട്ട് ഇല്ല. '{suggestion}' എന്നാണോ ഉദ്ദേശിച്ചത്? | Python 3.10+ | ⬜ |  |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | '{module}' മൊഡ്യൂളിന് '{attr}' എന്ന ആട്രിബ്യൂട്ട് ഇല്ല | Python 3.10+ | ⬜ |  |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | '{module}'-ൽ നിന്ന് '{name}' എന്ന പേര് ഇംപോർട്ട് ചെയ്യാൻ കഴിയില്ല | Python 3.10+ | ⬜ |  |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | '{module}' എന്ന പേരിൽ ഒരു മൊഡ്യൂളും ഇല്ല | Python 3.10+ | ⬜ |  |  |

## Index, key and value errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `IndexError.list_index` | list index out of range | ലിസ്റ്റ് ഇൻഡക്സ് പരിധിക്ക് പുറത്താണ് | Python 3.10+ | ⬜ |  |  |
| `IndexError.string_index` | string index out of range | സ്ട്രിംഗ് ഇൻഡക്സ് പരിധിക്ക് പുറത്താണ് | Python 3.10+ | ⬜ |  |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | ബേസ് {base} ഉള്ള int()-ന് അസാധുവായ ലിറ്ററൽ: {value} | Python 3.10+ | ⬜ |  |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | അൺപാക്ക് ചെയ്യാൻ വളരെയധികം മൂല്യങ്ങൾ (പ്രതീക്ഷിച്ചത് {expected}) | Python 3.10+ | ⬜ |  |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | അൺപാക്ക് ചെയ്യാൻ ആവശ്യത്തിന് മൂല്യങ്ങൾ ഇല്ല (പ്രതീക്ഷിച്ചത് {expected}, ലഭിച്ചത് {got}) | Python 3.10+ | ⬜ |  |  |

## Arithmetic errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | പൂജ്യം കൊണ്ടുള്ള ഹരണം | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.float_division` | float division by zero | ദശാംശ സംഖ്യയെ പൂജ്യം കൊണ്ട് ഹരിക്കൽ | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | പൂർണ്ണസംഖ്യാ ഹരണം അല്ലെങ്കിൽ മോഡുലോ പൂജ്യം കൊണ്ട് | Python 3.10+ | ⬜ |  |  |

## Other errors

| Key | English | Malayalam · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | [Errno {errno}] അത്തരമൊരു ഫയലോ ഡയറക്ടറിയോ ഇല്ല: {filename} | Python 3.10+ | ⬜ |  |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | പരമാവധി റിക്കർഷൻ ആഴം കടന്നു | Python 3.10+ | ⬜ |  |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | ജനറേറ്റർ StopIteration ഉയർത്തി | Python 3.10+ | ⬜ |  |  |
