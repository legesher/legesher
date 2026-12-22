<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-ko pack_version=0.0.7 python=3.15 code=ko bcp47=ko digest=b445e6588aae -->
# Korean (한국어) error messages | `legesher-i18n-python-ko v0.0.7`

Read Python's error messages in Korean. This file lists the messages Python shows when a program stops, each beside the Korean sentence shipped in the latest release `legesher-i18n-python-ko v0.0.7`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/ko/ko-messages-v0.0.7-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Korean. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Korean sentences now |
| --- | :---: | :---: |
| Comma | `,` | `,` |
| Semicolon | `;` | none |
| Question mark | `?` | `?` |
| Full stop | `.` | `.` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Korean would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `traceback.header` | Traceback (most recent call last): | 트레이스백 (가장 최근 호출이 마지막): | Python 3.10+ | ⬜ |  |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | 파일 "{file}", {line}번째 줄, {name} 안 | Python 3.10+ | ⬜ |  |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | 파일 "{file}", {line}번째 줄 | Python 3.10+ | ⬜ |  |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | 위의 예외가 다음 예외의 직접적인 원인이었습니다: | Python 3.10+ | ⬜ |  |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | 위의 예외를 처리하는 중에 다른 예외가 발생했습니다: | Python 3.10+ | ⬜ |  |  |

## Syntax and indentation errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | 잘못된 구문입니다 | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | 잘못된 구문입니다. 쉼표를 빠뜨리지 않았나요? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | 'print' 호출에 괄호가 없습니다. print(...)를 쓰려고 했나요? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | 여기서는 리터럴에 값을 대입할 수 없습니다. '=' 대신 '=='를 쓰려고 했나요? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | 여기서는 식에 값을 대입할 수 없습니다. '=' 대신 '=='를 쓰려고 했나요? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | 닫히지 않은 문자열 리터럴입니다 ({line}번째 줄에서 발견) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | 닫히지 않은 삼중 따옴표 문자열 리터럴입니다 ({line}번째 줄에서 발견) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | '{bracket}' 괄호가 닫히지 않았습니다 | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.expected_colon` | expected ':' | ':' 기호가 필요합니다 | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | 10진수 정수 리터럴은 0으로 시작할 수 없습니다. 8진수 정수에는 0o 접두사를 사용하세요 | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | 대신 'from ... import ...'를 사용하려고 했나요? | Python 3.12+ | ⬜ |  |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | f-string: '}' 앞에 올바른 식이 필요합니다 | Python 3.12+ | ⬜ |  |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | {line}번째 줄의 '{statement}' 문 다음에 들여쓴 블록이 필요합니다 | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unexpected_indent` | unexpected indent | 예상하지 못한 들여쓰기입니다 | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | 내어쓰기한 위치가 바깥쪽의 어떤 들여쓰기 수준과도 맞지 않습니다 | Python 3.10+ | ⬜ |  |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | 들여쓰기에 탭과 공백이 섞여 있습니다 | Python 3.10+ | ⬜ |  |  |

## Name errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `NameError.not_defined` | name '{name}' is not defined | 이름 '{name}'이(가) 정의되지 않았습니다 | Python 3.10+ | ⬜ |  |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | 이름 '{name}'이(가) 정의되지 않았습니다. 'self.{name}'을(를) 쓰려고 했나요? | Python 3.12+ | ⬜ |  |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | 이름 '{name}'이(가) 정의되지 않았습니다. '{suggestion}'을(를) 쓰려고 했나요? | Python 3.10+ | ⬜ |  |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | 이름 '{name}'이(가) 정의되지 않았습니다. '{module}'을(를) 가져오는 것을 잊었나요? | Python 3.12+ | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | 지역 변수 '{name}'이(가) 값이 할당되기 전에 참조되었습니다 | Python 3.10 only | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | 이 위치에서는 지역 변수 '{name}'에 연결된 값이 없어 접근할 수 없습니다 | Python 3.11+ | ⬜ |  |  |

## Type errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | {op}에 지원되지 않는 피연산자 형식: '{left}', '{right}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | '{obj_type}' 객체는 호출할 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | '{obj_type}' 객체는 인덱스로 접근할 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | '{obj_type}' 객체는 반복할 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | {func}()은(는) 위치 인수를 {expected}개 받지만 {given}개가 주어졌습니다 | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | {func}()에 필요한 위치 인수 {count}개가 빠졌습니다: '{name}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | {func}()에 필요한 위치 인수 {count}개가 빠졌습니다: {names} | Python 3.10+ | ⬜ |  |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | str에는 str만 연결할 수 있습니다 ("{other_type}"은(는) 연결할 수 없습니다) | Python 3.10+ | ⬜ |  |  |

## Attribute and import errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | '{obj_type}' 객체에 '{attr}' 속성이 없습니다 | Python 3.10+ | ⬜ |  |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | '{obj_type}' 객체에 '{attr}' 속성이 없습니다. '{suggestion}'을(를) 쓰려고 했나요? | Python 3.10+ | ⬜ |  |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | '{module}' 모듈에 '{attr}' 속성이 없습니다 | Python 3.10+ | ⬜ |  |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | '{module}'에서 이름 '{name}'을(를) 가져올 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | '{module}'(이)라는 이름의 모듈이 없습니다 | Python 3.10+ | ⬜ |  |  |

## Index, key and value errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `IndexError.list_index` | list index out of range | 리스트 인덱스가 범위를 벗어났습니다 | Python 3.10+ | ⬜ |  |  |
| `IndexError.string_index` | string index out of range | 문자열 인덱스가 범위를 벗어났습니다 | Python 3.10+ | ⬜ |  |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | 밑이 {base}인 int()에 잘못된 리터럴: {value} | Python 3.10+ | ⬜ |  |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | 풀어낼 값이 너무 많습니다 ({expected}개 필요) | Python 3.10+ | ⬜ |  |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | 풀어낼 값이 부족합니다 ({expected}개 필요, {got}개 받음) | Python 3.10+ | ⬜ |  |  |

## Arithmetic errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | 0으로 나눌 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.float_division` | float division by zero | 부동소수점 수를 0으로 나눌 수 없습니다 | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | 정수 나눗셈이나 나머지 연산에서 0으로 나눌 수 없습니다 | Python 3.10+ | ⬜ |  |  |

## Other errors

| Key | English | Korean · v0.0.7 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | [Errno {errno}] 그런 파일이나 디렉터리가 없습니다: {filename} | Python 3.10+ | ⬜ |  |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | 최대 재귀 깊이를 초과했습니다 | Python 3.10+ | ⬜ |  |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | 제너레이터가 StopIteration을 발생시켰습니다 | Python 3.10+ | ⬜ |  |  |
