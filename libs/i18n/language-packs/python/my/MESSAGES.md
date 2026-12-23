<!-- legesher-messages-review-template format=1 pack=legesher-i18n-python-my pack_version=0.0.5 python=3.15 code=my bcp47=my digest=0f296590f046 -->
# Burmese (မြန်မာ) error messages | `legesher-i18n-python-my v0.0.5`

Read Python's error messages in Burmese. This file lists the messages Python shows when a program stops, each beside the Burmese sentence shipped in the latest release `legesher-i18n-python-my v0.0.5`. A person learning to program reads these at the moment they are stuck, so a clear sentence matters more than a literal one.

- [ ] Copy this file to `reviews/my/my-messages-v0.0.5-<your-github-username>.md` in the [in-your-language repository](https://github.com/legesher/in-your-language).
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

Punctuation that belongs to the sentence follows Burmese. Punctuation that belongs to the code stays as it is.

| Mark | In the English | In the Burmese sentences now |
| --- | :---: | :---: |
| Comma | `,` | `၊` |
| Semicolon | `;` | none |
| Question mark | `?` | `?` |
| Full stop | `.` | `။` |
| Colon | `:` | `:` |

- Quote marks directly around a name in braces, as in `'{name}'`, stay as they are. They show where a value from the code starts and ends.
- Marks that are Python itself stay as they are: `'=='`, `':'`, `print(...)`, and the `()` after a function name.
- If a sentence in the pack uses a mark that Burmese would not, say so in `Comments` or write the sentence your way in `Your translation`.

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

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `traceback.header` | Traceback (most recent call last): | ခေါ်ဆိုမှု ခြေရာခံချက် (နောက်ဆုံး ခေါ်ဆိုမှုသည် အဆုံးတွင်): | Python 3.10+ | ⬜ |  |  |
| `traceback.frame` | File "{file}", line {line}, in {name} | ဖိုင် "{file}"၊ စာကြောင်း {line}၊ {name} အတွင်း | Python 3.10+ | ⬜ |  |  |
| `traceback.frame_no_scope` | File "{file}", line {line} | ဖိုင် "{file}"၊ စာကြောင်း {line} | Python 3.10+ | ⬜ |  |  |
| `traceback.cause` | The above exception was the direct cause of the following exception: | အထက်ပါ ခြွင်းချက်သည် အောက်ပါ ခြွင်းချက်၏ တိုက်ရိုက် အကြောင်းရင်း ဖြစ်ခဲ့သည်: | Python 3.10+ | ⬜ |  |  |
| `traceback.context` | During handling of the above exception, another exception occurred: | အထက်ပါ ခြွင်းချက်ကို ကိုင်တွယ်နေစဉ် နောက်ထပ် ခြွင်းချက်တစ်ခု ဖြစ်ပေါ်ခဲ့သည်: | Python 3.10+ | ⬜ |  |  |

## Syntax and indentation errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `SyntaxError.invalid_syntax` | invalid syntax | မမှန်ကန်သော ရေးထုံး | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.invalid_syntax_comma` | invalid syntax. Perhaps you forgot a comma? | မမှန်ကန်သော ရေးထုံး။ ကော်မာ ထည့်ရန် မေ့နေပါသလား? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.missing_parentheses_print` | Missing parentheses in call to 'print'. Did you mean print(...)? | 'print' ကို ခေါ်ရာတွင် ကွင်းများ မပါပါ။ print(...) ဟု ဆိုလိုပါသလား? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_literal` | cannot assign to literal here. Maybe you meant '==' instead of '='? | ဤနေရာတွင် literal ကို တန်ဖိုး သတ်မှတ်၍ မရပါ။ '=' အစား '==' ဟု ဆိုလိုပါသလား? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.cannot_assign_expression` | cannot assign to expression here. Maybe you meant '==' instead of '='? | ဤနေရာတွင် ဖော်ပြချက်ကို တန်ဖိုး သတ်မှတ်၍ မရပါ။ '=' အစား '==' ဟု ဆိုလိုပါသလား? | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_string` | unterminated string literal (detected at line {line}) | မပိတ်ထားသော string literal (စာကြောင်း {line} တွင် တွေ့ရှိသည်) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.unterminated_triple_string` | unterminated triple-quoted string literal (detected at line {line}) | သုံးထပ် ကိုးကားအမှတ်အသားပါ မပိတ်ထားသော string literal (စာကြောင်း {line} တွင် တွေ့ရှိသည်) | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.bracket_never_closed` | '{bracket}' was never closed | '{bracket}' ကို မည်သည့်အခါမျှ မပိတ်ခဲ့ပါ | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.expected_colon` | expected ':' | ':' ရှိရန် မျှော်လင့်ထားသည် | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.leading_zeros` | leading zeros in decimal integer literals are not permitted; use an 0o prefix for octal integers | ဒဿမ ကိန်းပြည့် literal များတွင် ရှေ့ပိုင်း သုညများကို ခွင့်မပြုပါ၊ အဋ္ဌမ ကိန်းပြည့်များအတွက် 0o ရှေ့ဆက်ကို သုံးပါ | Python 3.10+ | ⬜ |  |  |
| `SyntaxError.import_from_suggestion` | Did you mean to use 'from ... import ...' instead? | ၎င်းအစား 'from ... import ...' ကို သုံးရန် ရည်ရွယ်ပါသလား? | Python 3.12+ | ⬜ |  |  |
| `SyntaxError.fstring_valid_expression` | f-string: valid expression required before '}' | f-string: '}' မတိုင်မီ မှန်ကန်သော ဖော်ပြချက် လိုအပ်သည် | Python 3.12+ | ⬜ |  |  |
| `IndentationError.expected_block` | expected an indented block after '{statement}' statement on line {line} | စာကြောင်း {line} ရှိ '{statement}' ကြေညာချက်နောက်တွင် အင်တင့် ထည့်ထားသော block ရှိရန် မျှော်လင့်ထားသည် | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unexpected_indent` | unexpected indent | မမျှော်လင့်ထားသော အင်တင့် | Python 3.10+ | ⬜ |  |  |
| `IndentationError.unindent_mismatch` | unindent does not match any outer indentation level | အင်တင့် လျှော့ချထားမှုသည် ပြင်ပ အင်တင့် အဆင့် မည်သည့်တစ်ခုနှင့်မျှ မကိုက်ညီပါ | Python 3.10+ | ⬜ |  |  |
| `TabError.inconsistent` | inconsistent use of tabs and spaces in indentation | အင်တင့်တွင် tab နှင့် space ကို မညီမညွတ် အသုံးပြုထားသည် | Python 3.10+ | ⬜ |  |  |

## Name errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `NameError.not_defined` | name '{name}' is not defined | '{name}' အမည်ကို သတ်မှတ်မထားပါ | Python 3.10+ | ⬜ |  |  |
| `NameError.self_suggestion` | name '{name}' is not defined. Did you mean: 'self.{name}'? | '{name}' အမည်ကို သတ်မှတ်မထားပါ။ 'self.{name}' ဟု ဆိုလိုပါသလား? | Python 3.12+ | ⬜ |  |  |
| `NameError.not_defined_did_you_mean` | name '{name}' is not defined. Did you mean: '{suggestion}'? | '{name}' အမည်ကို သတ်မှတ်မထားပါ။ '{suggestion}' ဟု ဆိုလိုပါသလား? | Python 3.10+ | ⬜ |  |  |
| `NameError.forgot_import` | name '{name}' is not defined. Did you forget to import '{module}'? | '{name}' အမည်ကို သတ်မှတ်မထားပါ။ '{module}' ကို import လုပ်ရန် မေ့နေပါသလား? | Python 3.12+ | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | local variable '{name}' referenced before assignment | local variable '{name}' ကို တန်ဖိုး မသတ်မှတ်မီ ရည်ညွှန်းခဲ့သည် | Python 3.10 only | ⬜ |  |  |
| `UnboundLocalError.before_assignment` | cannot access local variable '{name}' where it is not associated with a value | local variable '{name}' ကို ဤနေရာတွင် တန်ဖိုး ချိတ်ဆက်မထားသဖြင့် ဝင်ရောက်၍ မရပါ | Python 3.11+ | ⬜ |  |  |

## Type errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `TypeError.unsupported_operand` | unsupported operand type(s) for {op}: '{left}' and '{right}' | {op} အတွက် ပံ့ပိုးမထားသော operand အမျိုးအစားများ: '{left}' နှင့် '{right}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_callable` | '{obj_type}' object is not callable | '{obj_type}' အမျိုးအစား object ကို ခေါ်၍ မရပါ | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_subscriptable` | '{obj_type}' object is not subscriptable | '{obj_type}' အမျိုးအစား object ကို index ဖြင့် ဝင်ရောက်၍ မရပါ | Python 3.10+ | ⬜ |  |  |
| `TypeError.not_iterable` | '{obj_type}' object is not iterable | '{obj_type}' အမျိုးအစား object ကို တစ်ခုချင်း ဖြတ်သန်း၍ မရပါ | Python 3.10+ | ⬜ |  |  |
| `TypeError.arg_count` | {func}() takes {expected} positional arguments but {given} were given | {func}() သည် positional argument {expected} ခု လက်ခံသော်လည်း {given} ခု ပေးထားသည် | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_argument` | {func}() missing {count} required positional argument: '{name}' | {func}() တွင် လိုအပ်သော positional argument {count} ခု မပါပါ: '{name}' | Python 3.10+ | ⬜ |  |  |
| `TypeError.missing_arguments` | {func}() missing {count} required positional arguments: {names} | {func}() တွင် လိုအပ်သော positional argument {count} ခု မပါပါ: {names} | Python 3.10+ | ⬜ |  |  |
| `TypeError.can_only_concatenate_str` | can only concatenate str (not "{other_type}") to str | str ကို str နှင့်သာ ဆက်နိုင်သည် ("{other_type}" မဟုတ်ပါ) | Python 3.10+ | ⬜ |  |  |

## Attribute and import errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `AttributeError.no_attribute` | '{obj_type}' object has no attribute '{attr}' | '{obj_type}' အမျိုးအစား object တွင် '{attr}' attribute မရှိပါ | Python 3.10+ | ⬜ |  |  |
| `AttributeError.no_attribute_did_you_mean` | '{obj_type}' object has no attribute '{attr}'. Did you mean: '{suggestion}'? | '{obj_type}' အမျိုးအစား object တွင် '{attr}' attribute မရှိပါ။ '{suggestion}' ဟု ဆိုလိုပါသလား? | Python 3.10+ | ⬜ |  |  |
| `AttributeError.module_no_attribute` | module '{module}' has no attribute '{attr}' | '{module}' module တွင် '{attr}' attribute မရှိပါ | Python 3.10+ | ⬜ |  |  |
| `ImportError.cannot_import_name` | cannot import name '{name}' from '{module}' | '{module}' မှ '{name}' အမည်ကို import လုပ်၍ မရပါ | Python 3.10+ | ⬜ |  |  |
| `ModuleNotFoundError.no_module` | No module named '{module}' | '{module}' အမည်ရှိ module မရှိပါ | Python 3.10+ | ⬜ |  |  |

## Index, key and value errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `IndexError.list_index` | list index out of range | list index သည် အပိုင်းအခြား ပြင်ပတွင် ရှိနေသည် | Python 3.10+ | ⬜ |  |  |
| `IndexError.string_index` | string index out of range | string index သည် အပိုင်းအခြား ပြင်ပတွင် ရှိနေသည် | Python 3.10+ | ⬜ |  |  |
| `ValueError.int_literal` | invalid literal for int() with base {base}: {value} | အခြေ {base} ဖြင့် int() အတွက် မမှန်ကန်သော literal: {value} | Python 3.10+ | ⬜ |  |  |
| `ValueError.too_many_unpack` | too many values to unpack (expected {expected}) | ဖြေထုတ်ရန် တန်ဖိုး များလွန်းသည် ({expected} ခု မျှော်လင့်ထားသည်) | Python 3.10+ | ⬜ |  |  |
| `ValueError.not_enough_unpack` | not enough values to unpack (expected {expected}, got {got}) | ဖြေထုတ်ရန် တန်ဖိုး မလုံလောက်ပါ ({expected} ခု မျှော်လင့်ထားသည်၊ {got} ခု ရရှိသည်) | Python 3.10+ | ⬜ |  |  |

## Arithmetic errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `ZeroDivisionError.division_by_zero` | division by zero | သုညဖြင့် စားခြင်း | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.float_division` | float division by zero | ဒဿမကိန်းကို သုညဖြင့် စားခြင်း | Python 3.10+ | ⬜ |  |  |
| `ZeroDivisionError.int_division_or_modulo` | integer division or modulo by zero | ကိန်းပြည့်စားခြင်း သို့မဟုတ် အကြွင်းရှာခြင်းတွင် သုညဖြင့် စားခြင်း | Python 3.10+ | ⬜ |  |  |

## Other errors

| Key | English | Burmese · v0.0.5 | Applies to | Response | Your translation | Comments |
| --- | --- | --- | --- | :---: | --- | --- |
| `FileNotFoundError.enoent` | [Errno {errno}] No such file or directory: {filename} | [Errno {errno}] ထိုကဲ့သို့သော ဖိုင် သို့မဟုတ် ဖိုလ်ဒါ မရှိပါ: {filename} | Python 3.10+ | ⬜ |  |  |
| `RecursionError.max_depth` | maximum recursion depth exceeded | recursion အနက် အများဆုံးကို ကျော်လွန်သွားသည် | Python 3.10+ | ⬜ |  |  |
| `RuntimeError.generator_raised_stopiteration` | generator raised StopIteration | generator သည် StopIteration ကို ပေါ်ထွက်စေခဲ့သည် | Python 3.10+ | ⬜ |  |  |
