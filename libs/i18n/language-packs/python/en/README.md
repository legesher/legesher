# legesher-i18n-python-en

English language pack for Python in Legesher.

## Overview

This package provides English translations for Python keywords and built-in functions, enabling developers to write
Python code in English with full Legesher support.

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
uv pip install legesher-i18n legesher-i18n-python-en

# Or with pip
pip install legesher-i18n legesher-i18n-python-en
```

## Usage

The language pack is automatically discovered by `legesher-i18n` when installed:

```python
from legesher_i18n import LanguagePackLoader

# Load English pack for Python 3.12
loader = LanguagePackLoader()
pack = loader.load("en", "python", "3.12")

# Use translated keywords
print(pack.keywords["def"])     # "def"
print(pack.keywords["class"])   # "class"
print(pack.keywords["return"])  # "return"
```

## Example Code

```python
# Write Python in English!
def greet(name):
    return f"Hello, {name}!"

class Person:
    def __init__(self, name):
        self.name = name

    def introduce(self):
        print(f"My name is {self.name}")
```

## Translation Coverage

This pack provides translations for:

- **Keywords**: All Python keywords (def, class, if, for, etc.)
- **Built-ins**: Common built-in functions (print, len, range, etc.)
- **Operators**: Logical operators (and, or, not)
- **Constants**: True, False, None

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

- Use clear, standard English terminology
- Prefer commonly used programming terms
- Maintain consistency with existing translations
- Test with various code editors

## License

Apache License 2.0 - See [LICENSE](../../../LICENSE) for details.

## Related Packages

- [legesher-i18n](../i18n) - Core language pack system
- [legesher-i18n-python-es](../i18n-python-es) - Spanish language pack
- [legesher-i18n-python-ar](../i18n-python-ar) - Arabic language pack
- [legesher-core](../core) - Translation engine

## Version History

See [CHANGELOG.md](CHANGELOG.md) for version history.
