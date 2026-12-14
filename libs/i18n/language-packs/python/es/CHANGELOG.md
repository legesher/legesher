# Changelog - legesher-i18n-python-es

All notable changes to this language pack.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Words for the five terms Python 3.15 added, in a new `3.15.yml`: `lazy`,
  `frozendict`, `sentinel`, `__lazy_import__` and `ImportCycleError`.
  Experimental: generated, not yet reviewed by a native speaker. [CORE-2833]
- The 55 error messages and traceback lines, in a `messages` section of the
  3.10, 3.11 and 3.12 files. They are the Spanish translations the catalog
  already rendered, now carried by the pack. A `legesher-i18n` release from
  before the `messages` section refuses this pack's `3.10.yml`, so this
  version needs `legesher-i18n` 0.28.0, the first release that reads it. [CORE-2630]

### Fixed

- Requires `legesher-i18n` 0.28.0 or later, the first release that reads the
  pack's `messages` section. Installed next to an older `legesher-i18n`, the
  pack failed to load (0.26.0 and older) or its Spanish error messages were not
  read from it (0.27.0).

## [0.0.4] - 2026-04-29

### Added

- `self` and `cls` reserved word translations [CORE-710]

## [0.0.3] - 2026-03-19

### Fixed

- **Quality Review**: Fixed 5 incorrect builtin translations [AYA-160]
  - `globals`: `eltérminotraducido` → `globales` (was placeholder text, literally "the translated term")
  - `ellipsis`: `ipsislo` → `elipsis` (was not a real Spanish word)
  - `vars`: `devuelve_el_diccionario_de_variables` → `variables` (was verbose description)
  - `pow`: `elevaraunapotencia` → `potencia` (was overly long)
  - `bytes`: `secuencia_inmutable_de_bytes` → `bytes_inmutables` (was description, not a name)

### Added

- Community review suggestions from Latino programming language added to translations.db

## [0.0.2] - 2026-01-26

### Changed

- **Translation Completeness**: All 174 terms now have native translations
- **Validation Fixes**: Fixed translations containing invalid characters (spaces, hyphens, parentheses)
- **Quality Improvements**: Replaced English loan words with native language equivalents where appropriate

## [0.0.1] - 2025-12-09

### Added

- **Initial Spanish (Español) Language Pack**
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
