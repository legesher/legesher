---
title: Use the language packs in your own tool
description: Load Legesher's language packs as JSON, look up terms in both directions, and write a pack for another programming language.
---

A language pack lists what one human language calls the words of one programming language: `print` is `imprimir` in
the Spanish pack for Python. This guide shows how to load a pack into your own software, and how to write one for a
programming language Legesher does not publish.

The published packs cover Python, in 56 human languages. They are open data under the Apache-2.0 licence.

## Choose where to read from

| Source                                                                                             | Use it when                                              | Python versions                                  | From a web page |
| -------------------------------------------------------------------------------------------------- | -------------------------------------------------------- | ------------------------------------------------ | --------------- |
| [JSON files on Hugging Face](https://huggingface.co/datasets/legesher/language-packs/tree/main/json) | You want a whole pack, or your code runs in the browser  | One file for all versions, with the newest words | Yes             |
| [`GET /v1/languages/{lang}/terms`](/api/languages/#read-a-languages-terms)                         | You want the terms of one Python version, from a server  | One version per request                          | No              |
| [`legesher-packs`](https://pypi.org/project/legesher-packs/) on PyPI                               | You want the packs installed with a Python project       | One YAML file per version                        | No              |

None of them needs a key. The rest of this guide uses the JSON files.

## Load a pack

Each file is at `json/<locale>/<target>.json`, where `target` is the programming language:

```bash
curl -L https://huggingface.co/datasets/legesher/language-packs/resolve/main/json/es/python.json
```

```json
{
  "locale": "es",
  "target": "python",
  "package_version": "0.0.8",
  "tier": "experimental",
  "pl_version_range": "3.10-3.15",
  "keywords": { "False": "falso", "None": "nulo", "...": "..." },
  "builtins": { "abs": "valorabsoluto", "...": "..." },
  "exceptions": { "arithmeticerror": "erroraritmético", "...": "..." },
  "implicit_params": { "cls": "misma_clase", "self": "mismo" }
}
```

`main` always holds the newest release, and a release can change words. To keep the same words until you choose to
update, replace `main` with a release tag, such as `language-packs-v0.6.0`.

To find out which languages have a pack, read `locales` in
[`manifest.json`](https://huggingface.co/datasets/legesher/language-packs/resolve/main/manifest.json), or call
[`GET /v1/languages`](/api/languages/#list-the-languages) for their names and writing direction.

### Fields

| Field              | Meaning                                                                                                  |
| ------------------ | -------------------------------------------------------------------------------------------------------- |
| `locale`           | Legesher's code for the human language. It can be shorter than the BCP 47 tag: `zh` is `zh-Hans`.        |
| `target`           | The programming language.                                                                                |
| `package_version`  | The pack's own version. It changes when the pack does.                                                   |
| `tier`             | The pack's status. Every pack is `experimental` today: no native speaker has signed off on it.           |
| `pl_version_range` | The versions of the programming language the pack covers.                                                |
| `keywords`         | Words the grammar reserves, such as `if`.                                                                |
| `builtins`         | Names available without an import, such as `print`.                                                      |
| `exceptions`       | Error types. The keys are lowercase here: `valueerror`, where the API returns `ValueError`.              |
| `implicit_params`  | The parameter names `self` and `cls`. The API returns them as `reserved_words`.                          |

In every section, the key is the programming language's own word and the value is the localized one. A later release
can add sections, so ignore any you do not know.

## Look up terms in both directions

Build one pair of maps per section, and keep the sections apart. Python's `type` is both a keyword and a builtin, and
many packs use the same word for both.

```js
const SECTIONS = ['keywords', 'builtins', 'exceptions', 'implicit_params'];

async function loadPack(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status}: ${url}`);
  const pack = await response.json();

  const sections = {};
  for (const name of SECTIONS) {
    const toLocal = new Map(Object.entries(pack[name] ?? {}));
    const toSource = new Map();
    for (const [source, local] of toLocal) {
      if (toSource.has(local)) {
        throw new Error(`${name}: "${local}" stands for both ${toSource.get(local)} and ${source}`);
      }
      toSource.set(local, source);
    }
    sections[name] = { toLocal, toSource };
  }
  return sections;
}

const root = 'https://huggingface.co/datasets/legesher/language-packs/resolve/main/json';
const spanish = await loadPack(`${root}/es/python.json`);

spanish.builtins.toLocal.get('print'); // 'imprimir'
spanish.builtins.toSource.get('imprimir'); // 'print'
```

## Write a pack for another programming language

Give your file the same shape, and serve it from your own address. This one covers a small lambda calculus with `let`. It
takes `lambda` and `in` from the Spanish pack for Python:

```json
{
  "locale": "es",
  "target": "lambda-calculus",
  "package_version": "0.0.1",
  "tier": "experimental",
  "pl_version_range": "1.0",
  "keywords": { "lambda": "funcion_anonima", "let": "sea", "in": "en" },
  "builtins": {},
  "exceptions": {},
  "implicit_params": {}
}
```

Follow these rules, so a program can be localized and then turned back into the original:

- **One word per value.** Use letters, digits and underscores, with no spaces. The one exception in the Python packs is
  `except*`, whose values keep the `*`.
- **No repeated values inside a section.** Two keys with the same value cannot be told apart on the way back.
- **Words only.** Leave punctuation such as `.` and `(` to your tokenizer. A language made only of symbols has little to
  put in a pack.
- **Every section present.** Use `{}` for a section your language does not need.

These files are for your own tool. The Legesher engine and API do not load them.

## Related

- [Languages](/api/languages/): the two language routes, with every field they return.
- [Supported Languages](/reference/supported-languages/): what each review stage means.
- [The dataset card](https://huggingface.co/datasets/legesher/language-packs): the same packs as tables, with one row
  per term and Python version.
