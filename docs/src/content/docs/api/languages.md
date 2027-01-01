---
title: Languages
description: List the languages the API supports and read each language's translated Python terms, with no key.
---

Both language routes are public and need no key.

## List the languages

```bash
curl https://api.legesher.io/v1/languages
```

```json
{
  "languages": [
    { "code": "am", "name": "Amharic", "native": "አማርኛ", "rtl": false, "status": "experimental", "pack_available": true },
    { "code": "ar", "name": "Arabic", "native": "العربية", "rtl": true, "status": "experimental", "pack_available": true }
  ],
  "count": 56
}
```

| Field            | Meaning                                                                        |
| ---------------- | ------------------------------------------------------------------------------ |
| `code`           | The ISO 639 code to send as `source_lang`, `target_lang` or `language`.        |
| `name`           | The language's name in English.                                                |
| `native`         | The language's name in its own script.                                         |
| `rtl`            | Whether the script is written right to left.                                   |
| `status`         | The pack's review status: `experimental`, `available` or `deprecated`.         |
| `pack_available` | Whether a Python language pack is installed for the language.                  |

A new pack starts as `experimental`.
The rest of these docs name a pack's review stages experimental, reviewed and official; the API reports a reviewed
or official pack as `available`. Every pack is experimental today.
[Supported Languages](/reference/supported-languages/) lists every language.

## Read a language's terms

```bash
curl "https://api.legesher.io/v1/languages/es/terms?python_version=3.13"
```

```json
{
  "language": "es",
  "python_version": "3.13",
  "keywords": { "False": "falso", "None": "nulo", "True": "verdadero", "and": "y", "...": "..." },
  "builtins": { "abs": "valorabsoluto", "all": "todo", "...": "..." },
  "exceptions": { "ArithmeticError": "erroraritmético", "AssertionError": "errordeaserción", "...": "..." },
  "reserved_words": { "self": "mismo", "cls": "misma_clase" }
}
```

Each map goes from Python's English spelling to the language's. `exceptions` keys use the names as they
appear in code (`ValueError`). `reserved_words` holds the conventions `self` and `cls`.

`python_version` is optional and defaults to `3.13`. The API supports `3.10`, `3.11`, `3.12`, `3.13` and
`3.14`; a language with no pack for the version you ask for answers `404 language_pack_not_found`.

## Read them from a web page

A page on any site can read both routes straight from the browser, with no key and no server of your own in
between. This example runs in a module script or inside an `async` function:

```js
const response = await fetch("https://api.legesher.io/v1/languages/es/terms");
const body = await response.json();

if (!response.ok) {
  const requestId = response.headers.get("X-Request-ID");
  throw new Error(`${body.error.code} (request ${requestId})`);
}

console.log(body.keywords.def); // "definir"
```

An error answer from these two routes, such as `422 unsupported_language`, can be read the same way, and so can
the `X-Request-ID` header. One answer from the API cannot: the browser hides an unexpected `500` from the page,
so `fetch` rejects with a network error and there is no body to read. Treat a rejected `fetch` as a reason to
try again later.

The rest of the API is for code that runs on a server. A browser does not let a page on another site read any
other route, `POST /v1/translate` and `GET /v1/me` included. Call those from your own server, where a
[key](/api/keys/) stays private.

## More about each language

The API returns the fields above. The engine's language registry,
[`languages.json`](https://github.com/legesher/legesher/blob/main/libs/i18n/legesher_i18n/languages.json) in
the open-source repository, records more about each language: its ISO 639-2 code and BCP 47 tag, whether its
script has upper and lower case, its numeral system and its decimal separator.
