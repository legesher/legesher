# Changelog

All notable changes to the Amharic language pack will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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

## [0.0.2] - 2026-04-29

### Added

- `self` and `cls` reserved word translations [CORE-710]

## [0.0.1] - 2026-03-10

### Added

- Initial Amharic language pack for Python 3.10-3.14 (CORE-690)
- 39 keyword translations using Ge'ez script
- 72 built-in function and type translations
- 69 exception class translations
- Version inheritance chain (3.10 -> 3.11 -> 3.12 -> 3.13 -> 3.14)
- Translation Source: Claude AI Model
