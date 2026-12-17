# Changelog - legesher-i18n-python-fi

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

### Fixed

- `except*` now carries the mirrored trailing `*`: `exceptiivi` →
  `exceptiivi*`. The translator handles `except*` as a compound — it strips a
  trailing `*` from the translation and re-emits the source's own `*` token.
  Without the mirror, reverse translation could not match the compound, so
  the plain `except` entry matched and the `*` landed on an already complete
  `except*`, producing `except**`, which does not parse. Syntax marker only:
  the translated word is unchanged. [CORE-1839]

- **Term screening**: Replaced corruption-class translations flagged by the
  CORE-401 screening sweep; fixed at the DB layer and re-exported [CORE-1763]
  - `for`: `forza` → `jokaiselle`
  - `while`: `juhana` → `kun`
  - `globals`: `kaikkivaltias` → `globaalit`
  - `overflowerror`: `yliulostusvirhe` → `ylivuotovirhe`

## [0.0.4] - 2026-04-29

### Added

- `self` and `cls` reserved word translations [CORE-710]

## [0.0.3] - 2026-02-25

### Fixed

- **Collision Resolution**: Resolved translation collisions where the same translated word mapped to
  multiple Python terms, breaking round-trip translation [CORE-605]
  - Changed terms: or, any

## [0.0.2] - 2026-01-26

### Changed

- **Translation Completeness**: All 174 terms now have native translations
- **Validation Fixes**: Fixed translations containing invalid characters (spaces, hyphens, parentheses)
- **Quality Improvements**: Replaced English loan words with native language equivalents where appropriate

## [0.0.1] - 2025-12-09

### Added

- **Initial Finnish (Suomi) Language Pack**
  - Complete keyword translations for Python 3.10-3.14
  - Built-in function and type translations
  - Exception class translations
  - Version-aware inheritance system (3.10 → 3.11 → 3.12 → 3.13 → 3.14)
  - Support for Python 3.10+ features (match/case)
  - Support for Python 3.11+ features (except\*)
  - Support for Python 3.12+ features (type parameter syntax)

### Technical Details

- **Python Versions**: 3.10, 3.11, 3.12, 3.13, 3.14
- **Inheritance Depth**: 5 levels (3.10 base → 3.14)
- **Translation Source**: Aya AI Model
- **Format**: YAML with version inheritance

## Links

- [GitHub Repository](https://github.com/legesher/legesher)
- [Legesher Monorepo](../../../)
