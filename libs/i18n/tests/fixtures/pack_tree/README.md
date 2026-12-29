# The fixture pack

> **Audience:** Contributors, who change the code, tests and docs, or offer and review the words in a language pack.

A small pack tree for the loader's own tests, laid out like `legesher-packs` and like
`libs/i18n/language-packs/`: `python/<code>/legesher_i18n_python_<code>/`, with the pack's release
number in `__init__.py` beside its tables.

It holds one pack, `qaa`. That code is in the range ISO 639 reserves for private use, so it can
never be a real language's code, and nothing here is a translation. The words are test data: a few
terms, each a word that carries combining marks (Devanagari, pointed Hebrew, vocalised Arabic,
Thai), because a word in Latin letters would survive a lossy read and prove nothing.

The engine's tests read the real packs from the installed `legesher-packs`. They read this tree,
through `LEGESHER_PACKS_DIR`, when a test has to tell one source of packs from another or needs
words that no release will ever change.

No pack hook, generator or release reads this folder.
