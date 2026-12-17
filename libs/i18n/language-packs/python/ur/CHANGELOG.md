# Changelog - legesher-i18n-python-ur

All notable changes to this language pack.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- The 55 error messages and traceback lines, in a `messages` section of the
  3.10, 3.11 and 3.12 files. Legesher's tracebacks show them in place of
  CPython's English wording. They are machine translations, not yet reviewed
  by a native speaker. [CORE-2028]
- Words for the five terms Python 3.15 added, in a new `3.15.yml`: `lazy`,
  `frozendict`, `sentinel`, `__lazy_import__` and `ImportCycleError`.
  Experimental: generated, not yet reviewed by a native speaker. [CORE-2833]

### Changed

- Requires `legesher-i18n` 0.28.0 or later, the first release that reads the
  pack's `messages` section. With an older `legesher-i18n` the pack does not
  load (0.26.0 and older refuse its `3.10.yml`) or its error messages are not
  read (0.27.0).

## [0.0.3] - 2026-04-29

### Added

- `self` and `cls` reserved word translations [CORE-710]

## [0.0.2] - 2026-03-19

### Changed

- **Native Speaker Review** ([@rafaym1](https://github.com/rafaym1)):
  Applied 2 translation suggestions from community review [AYA-160]
  - `type` (builtin): `قسم` → `نوعیت` (reviewer preference for disambiguation)
  - `userwarning` (exception): `صارفانتباہ` → `صارفاطلاع` (reviewer preference)

### Added

- Community review suggestions added to translations.db with source `community_review`
  - [@sarr266](https://github.com/sarr266) & [@rafaym1](https://github.com/rafaym1)'s
    ur_modern (English transliterations in Urdu script) alternatives
  - Universal Python project Urdu alternatives

## [0.0.1] - 2026-03-10

### Added

- **Initial Urdu (اردو) Language Pack**
  - Complete keyword translations for Python 3.10-3.14
  - Built-in function and type translations
  - Exception class translations
  - Version-aware inheritance system (3.10 -> 3.11 -> 3.12 -> 3.13 -> 3.14)
  - Support for Python 3.10+ features (match/case)
  - Support for Python 3.11+ features (except\*)
  - Support for Python 3.12+ features (type parameter syntax)

### Translation Conventions

- **Underscores for readability**: Compound translations that combine a noun with a verb
  or predicate use underscores to improve readability in Nastaliq script (e.g.,
  `delattr` -> `خاصیت_مٹاؤ`, `isinstance` -> `مثال_ہے`). Single-concept compounds
  are concatenated without separators (e.g., `async` -> `غیرہمزمان`).

### Technical Details

- **Python Versions**: 3.10, 3.11, 3.12, 3.13, 3.14
- **Inheritance Depth**: 5 levels (3.10 base -> 3.14)
- **Translation Source**: Tiny Aya AI Model
- **Format**: YAML with version inheritance

## Links

- [GitHub Repository](https://github.com/legesher/legesher)
- [Legesher Monorepo](../../../)
