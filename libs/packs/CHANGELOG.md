# Changelog - legesher-packs

All notable changes to legesher-packs are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

This package has its own version line. Below 1.0 the minor number moves when a word is changed, removed or added, a
language is added, or the file format changes. A patch release changes none of those. Each language's own release
number is in its pack's `__init__.py`.

<!--next-version-placeholder-->

## [Unreleased]

### Changed

- The package's page links the [in-your-language repository](https://github.com/legesher/in-your-language), where the
  words in each pack are offered and reviewed: a `Contribute` project link, and a sentence in the README beside the
  dataset link. [CORE-3105]

## [0.1.0] - 2026-12-22

### Added

- The package: every language pack, `version-index.yml` and each language's own release number, built from
  `libs/i18n/language-packs/` with the pack files byte for byte. A `manifest.json` lists a checksum for every file, each
  language's number and the source commit, and has room for the generation record and the word history.
  [CORE-3101]
- A `dataset-revision` build setting records the dataset revision built from the same pack files (its
  `language-packs-v<version>` tag) as the manifest's `dataset_revision`. The release run sets it. [CORE-3102]
- A `3.15.yml` for every language, with words for the five terms Python 3.15 added (`lazy`, `frozendict`, `sentinel`,
  `__lazy_import__`, `ImportCycleError`). Each language's own release number moved with it. No existing word changed.
  [CORE-2833]
- The error messages and traceback lines of every language but English, in the `messages` section of its 3.10, 3.11
  and 3.12 files. Fifty-three languages gained theirs, joining Spanish and Arabic, and their own release numbers moved
  with them. No word changed. [CORE-2028]
- The first release's word history starts from the packs inside every `legesher-i18n` from 0.30.0 on: final releases and
  post-releases, yanked ones included, and no pre-release or development release. Since 0.30.0 the `legesher` CLI
  records each pack's release in a project's `pack_versions`, so a project set up under one of them names a release the
  history holds: `legesher run` stops and names the difference, and `legesher migrate` moves the project. Later releases
  keep those entries; a `legesher-i18n` published after the first release is not added (CORE-3201). [CORE-3152]

### Changed

- A language's release number is read as the loader reads it: three numbers with no leading zero (`0.0.5`, never
  `0.0.05`), from an `__init__.py` of at most 64 KiB, so the manifest and the loader cannot disagree. [CORE-3102]
