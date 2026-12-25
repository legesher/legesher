# legesher-i18n-python-mk

Macedonian (Македонски) language pack for Python in Legesher.

> **Status: experimental** — machine-generated translations; community validation in progress.
> Terms may change as native speakers review them.

## Overview

This package provides Macedonian translations for Python keywords and built-in functions,
enabling developers to write Python code in Macedonian.

## Supported Python Versions

- Python 3.10
- Python 3.11
- Python 3.12
- Python 3.13
- Python 3.14
- Python 3.15

## Installation

```bash
uv pip install legesher-i18n legesher-i18n-python-mk
```

## Translation Coverage

- **Keywords**: 40 Python keywords
- **Built-ins**: 76 built-in functions and types
- **Exceptions**: 71 exception classes

## Version Inheritance

- `3.10.yml` - Complete Python 3.10 translations
- `3.11.yml` - Extends 3.10, adds `except*` and exception groups
- `3.12.yml` - Extends 3.11, adds `type` keyword
- `3.13.yml` - Extends 3.12
- `3.14.yml` - Extends 3.13
- `3.15.yml` - Extends 3.14, adds `lazy`, `frozendict`, `sentinel`, `__lazy_import__` and
  `ImportCycleError`

## Contributing

To review these translations or suggest better ones, copy this language's review file in the
[in-your-language repository](https://github.com/legesher/in-your-language), mark what you would change,
and open a pull request. The pack files in this folder are generated, so a direct edit to them is replaced
at the next regeneration.

## License

Apache License 2.0 - See [LICENSE](../../../LICENSE) for details.
