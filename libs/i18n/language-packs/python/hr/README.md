# legesher-i18n-python-hr

Croatian (Hrvatski) language pack for Python in Legesher.

> **Status: experimental** — machine-generated translations; community validation in progress.
> Terms may change as native speakers review them.

## Overview

This package provides Croatian translations for Python keywords and built-in functions, enabling developers to write
Python code in Croatian.

## Supported Python Versions

- Python 3.10
- Python 3.11
- Python 3.12
- Python 3.13
- Python 3.14
- Python 3.15

## Installation

```bash
# Install with legesher-i18n
uv pip install legesher-i18n legesher-i18n-python-hr

# Or with pip
pip install legesher-i18n legesher-i18n-python-hr
```

## Usage

The language pack is automatically discovered by `legesher-i18n` when installed:

```python
from legesher_i18n import LanguagePackLoader

# Load Croatian pack for Python 3.12
loader = LanguagePackLoader()
pack = loader.load("hr", "python", "3.12")

# Use translated keywords
print(pack.keywords["def"])      # "definiraj"
print(pack.keywords["class"])    # "klasa"
print(pack.keywords["return"])   # "vrati"
```

## Translation Coverage

This pack provides translations for:

- **Keywords**: 40 Python keywords
- **Built-ins**: 76 built-in functions and types
- **Exceptions**: 71 exception classes

## Version Inheritance

Language packs use inheritance to minimize duplication:

- `3.10.yml` - Complete Python 3.10 translations
- `3.11.yml` - Extends 3.10, adds new keywords (e.g., `except*`)
- `3.12.yml` - Extends 3.11, adds `type` keyword
- `3.13.yml` - Extends 3.12 (no new keywords)
- `3.14.yml` - Extends 3.13 (no new terms)
- `3.15.yml` - Extends 3.14, adds `lazy`, `frozendict`, `sentinel`, `__lazy_import__` and
  `ImportCycleError`

## Contributing

To review these translations or suggest better ones, copy this language's review file in the
[in-your-language repository](https://github.com/legesher/in-your-language), give every term one answer
in its Response column, and open a pull request. The pack files in this folder are generated, so a
direct edit to them is replaced at the next regeneration.

Translation guidelines:

- Keep translations concise and commonly used
- Maintain consistency with existing translations
- Follow Croatian programming terminology conventions
- Use proper Croatian diacritics (č, ć, đ, š, ž)
- Test with real code examples

## License

Apache License 2.0 - See [LICENSE](../../../LICENSE) for details.

## Version History

See [CHANGELOG.md](CHANGELOG.md) for version history.
