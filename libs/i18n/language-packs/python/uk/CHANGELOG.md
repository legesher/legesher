# Changelog - legesher-i18n-python-uk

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
- Ukrainian (Українська) language pack: keywords, builtins, exceptions
  and implicit parameters for Python 3.10 through 3.14, with version-aware
  inheritance (3.10 base, each later version extending the one before).
  Experimental: generated, not yet reviewed by a native speaker.

### Changed

- Requires `legesher-i18n` 0.28.0 or later, the first release that reads the
  pack's `messages` section. With an older `legesher-i18n` the pack does not
  load (0.26.0 and older refuse its `3.10.yml`) or its error messages are not
  read (0.27.0).
