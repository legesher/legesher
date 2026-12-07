# Changelog - legesher-packs

All notable changes to legesher-packs are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

This package has its own version line. Below 1.0 the minor number moves when a word is changed, removed or added, a
language is added, or the file format changes. A patch release changes none of those. Each language's own release
number is in its pack's `__init__.py`.

<!--next-version-placeholder-->

## [Unreleased]

### Added

- The package: every language pack, `version-index.yml` and each language's own release number, built from
  `libs/i18n/language-packs/` with the pack files byte for byte. A `manifest.json` lists a checksum for every file, each
  language's number and the source commit, and has room for the generation record and the word history.
  [CORE-3101]
