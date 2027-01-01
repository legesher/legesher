# Changelog - legesher-core

All notable changes to legesher-core are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!--next-version-placeholder-->

## [Unreleased]

## [0.33.1] - 2026-12-30

## [0.33.0] - 2026-12-29

### Changed

- `legesher-core` requires `legesher-i18n` at its own version or later, and
  each release now writes that floor itself. Before, the floor was raised by
  hand and could trail the code. [CORE-3121]

## [0.32.0] - 2026-12-22

### Added

- `legesher_core.types.TranslationCoverage` and `LLMTranslator.last_coverage`:
  how many items the last `translate_code` call sent to the backend, how many
  came back untranslated, and how many names the identifier map translated (an
  entry that maps a name to itself does not count). [CORE-2659]

### Changed

- `TextTranslationBackend.translate_batch` returns a sequence and may answer
  `None` for an item it could not translate. `LLMTranslator` treats `None` and
  empty text the same way: it keeps the item's original text and writes no
  identifier-map entry for it, so a later run asks for it again. An empty
  answer used to become the name `_empty`. [CORE-2659]

## [0.31.1] - 2026-12-15

### Changed

- `name_positions.SOFT_KEYWORDS` holds `lazy`. A test compares the set with
  the term inventory in `legesher-i18n`, and that package's tests compare the
  inventory's soft keywords with the list of the interpreter running them.
  The set serves every target grammar: a pack file for a target older than
  3.15 has no word for `lazy`, so there it is a plain name
  (`docs/names-and-pack-words.md`). `migration` reads the same set where it
  read the running interpreter's list. [CORE-2931]

### Fixed

- A lazy import (Python 3.15) is read as an import. In `lazy import input`
  and `lazy from input import range` the module name was translated as the
  builtin it is spelled like, in both directions and in both backends; it is
  now kept as written, and the imported names are the file's own, exactly as
  without `lazy`. In `lazy import lazy` the first word is the keyword and the
  second the module. Outside a lazy import, `lazy` is treated as the other
  soft keywords are. [CORE-2931]
- Round-trip verification reports a name spelled like `lazy`, or like a
  pack's word for it, as it reports `match` and `case`: `soft_keyword` where
  the name is used or bound, `kept_pack_term` where a native keyword argument
  is kept. A lazy import itself is no finding. `round_trip.term_kind` calls
  `lazy` a keyword, so `legesher translate` names it as one in its collision
  warning. [CORE-2931]

## [0.31.0] - 2026-12-14

## [0.30.1] - 2026-12-14

## [0.30.0] - 2026-12-14

### Added

- `legesher_core.migration.migrate_text` moves a file from one release of a
  pack's words to another: only the words that changed take a new spelling,
  and the file's English reading must not change. A name that would read as
  something else is a conflict, reported with a name to use instead.
- The git filter warns, and still filters, when the project's
  `pack_versions` names a release whose words differ from the installed
  pack's.

## [0.29.1] - 2026-12-13

## [0.29.0] - 2026-12-07

### Added

- `legesher_core.round_trip.colliding_names(written, sent, returned)`: the
  names of the source that a round trip gives back as another word, with
  where each stands, or None when the three texts do not tokenize one for
  one. `legesher translate`'s collision warning and the collision exposure
  report both read it.
- `legesher_core.round_trip.term_kind(word, mapper)` says whether a word a
  name came back as is a keyword, a builtin or exception name, or another
  word, and `compiles(source)` whether source compiles with none of the
  caller's future flags. `legesher translate` and the collision exposure
  report both use them.
- `TokenTranslator.from_pack(pack)`: the translator `from_language_pack`
  builds, from a pack already loaded, such as one taken from another
  revision. `from_language_pack` now loads the pack and calls it.
- `legesher_core.keyword_names.keyword_words_used_as_names(localized,
  english)`: when the English a localized file reads as does not parse, the
  occurrences on the failing line that the engine read as a hard keyword and
  that, read as a name instead, let the file parse or move the error on to a
  later line, other than as an indentation error. One tuple per reading;
  empty when the English parses, when nothing on the line qualifies, or when
  the two texts do not tokenize one for one. `legesher run` and
  `legesher translate` use it to name a keyword's word used as a name.

### Changed

- The README's round-trip claim now holds on Python 3.12 and later unless a
  name is spelled like one of the pack's words, and says what differs on 3.10
  and 3.11. `docs/names-and-pack-words.md` states the rule (a pack word is as
  reserved as the English word it stands for) and where the engine does not
  yet follow it; a test across every pack checks it against the engine.

## [0.28.3] - 2026-11-24

## [0.28.2] - 2026-11-23

### Changed

- The package declares Python 3.14 and 3.15 in its classifiers.

## [0.28.1] - 2026-11-19

### Fixed

- Requires `legesher-i18n` 0.28.0 or later. The native-digit reader imports
  the registry's digit and decimal-separator lookups, which 0.27.0 and older
  do not have, so `legesher-core` 0.28.0 next to an older `legesher-i18n`
  failed at import.

## [0.28.0] - 2026-11-19

### Added

- A numeric literal typed in the source language's own digits is read as
  ASCII, in the token and tree-sitter backends: Arabic-Indic for Arabic,
  Extended Arabic-Indic for Persian and Urdu, Devanagari for Hindi and
  Nepali, and the digits of Bengali, Gujarati, Kannada, Malayalam, Telugu,
  Thai and Burmese, as the language registry records them. A program that
  writes `x = ١٢٣ + 456` now translates and runs; before, the English form
  failed with `SyntaxError: invalid character`. Every form is read digit for
  digit: grouping underscores, leading zeros, exponents and imaginary
  literals, and in Arabic, Persian and Urdu both `٫` and `.` as the decimal
  point. Each literal is read on its own: one that mixes native and ASCII
  digits, uses another script's digits or runs into a name is left as typed,
  and so are prefixed literals (`0x`, `0b`, `0o`). Strings, comments,
  f-string text and identifiers keep their digits. One character is replaced
  by one, so line and column numbers do not move.
  `legesher_core.native_digits.fold_code_digits` holds the rules.
- `TokenTranslator` and `TreeSitterTranslator` carry `source_language` and
  `target_language`. `from_language_pack` sets them, `reverse()` swaps them,
  and the source language decides which digits are read. A translator built
  from maps has neither and reads ASCII digits only.
- The engine reads native digits and never writes them. A translation for
  display and the return leg of a round trip carry ASCII digits, and the git
  clean filter does not touch digits, so git stores the file as typed. The
  round-trip check reports such source as not byte-identical under the new
  layer `digits`. A line holding both a native mark and a native digit is
  named for the cause of its first differing character; a line with a fold
  and a second difference is classified by the second and reported at its
  column. The language server does not read native digits yet, so the
  editor still marks such a literal as an error.
- `legesher_core.native_digits.read_native_code` reads source as the engine
  does, native punctuation first and then native digits; both backends and
  the round-trip check call it, so the order is decided in one place.
- `legesher_core.utils.continues_identifier` is the identifier-continuation
  rule the import hook and the digit fold share: a native digit after a
  combining mark (`संख्या१`) stays part of its identifier on CPython 3.10 and
  3.11, whose tokenizer splits the word there.

### Changed

- `round_trip.SCHEMA_VERSION` is 1.2.0. `RoundTripReport`'s keys are
  unchanged; the version moves because `layer` can now be `punctuation`
  (added in 0.26.0 without a bump) or `digits`, so a reader keyed on the
  version can tell the set of values grew.

## [0.27.0] - 2026-11-18

## [0.26.0] - 2026-11-18

### Added

- Native punctuation in code position is read as its ASCII mark, in the token
  and tree-sitter backends and in every pack: the Arabic comma and semicolon
  (`،` `؛`) and the fullwidth comma, semicolon, colon and parentheses
  (`，` `；` `：` `（` `）`). A program typed on an Arabic, Persian or Urdu
  keyboard, or with a Chinese, Japanese or Korean input method in fullwidth
  mode, now translates and runs; before, the English form failed with
  `SyntaxError: invalid character`. A mark inside a string, a comment or the
  text of an f-string is kept byte for byte. One character is replaced by one,
  so line and column numbers do not move. In incomplete code the marks are
  read up to the point the tokenizer cannot read past (a bracket still open,
  an unterminated string) and the rest is left as typed, so a mark after that
  point can still come back beside an English keyword. `legesher_core.native_punctuation`
  holds the table (`NATIVE_PUNCTUATION`) and the function both backends call
  (`fold_code_punctuation`).
- The engine reads these marks and never writes them. A translation for
  display and the return leg of a round trip carry ASCII punctuation, and the
  git clean filter does not touch punctuation, so git stores the file as
  typed. `legesher guard` is unchanged: it still refuses the fullwidth marks
  in code position, and the Arabic marks pass it. As before, the clean filter
  and the guard do not normalize stray keywords in a file with a native mark
  in code position when it is new, or when its committed version also has
  one. Source that uses a native
  mark in code position runs and does not come back byte-identical: the
  round-trip check reports `round-trip FAILED` with the new layer
  `punctuation`, named only when the mark is the whole difference on its
  line, and credits the other layers the trip exercised. `RoundTripReport`'s
  keys and schema version are unchanged, `layer` gains the value
  `punctuation`, and a verdict line for source without native marks reads as
  before.

### Fixed

- An implicit parameter (`self`, `cls`) typed in another Unicode form of the
  pack's word translates as that word, in the token and tree-sitter backends,
  as keywords and builtins already do. This covers decomposed text (as macOS
  produces), fullwidth letters, presentation forms and ligatures, all of which
  Python reads as the same name. Before, the tree-sitter backend left a
  decomposed spelling untranslated and both backends left a compatibility
  spelling, so the English form held a second name.
- The full (model-backed) translation no longer hands such a spelling of an
  implicit parameter to the model as a user-defined name: the extractor asks
  the same lookup the translators use.

## [0.25.1] - 2026-11-03

## [0.25.0] - 2026-11-03

### Fixed

- A name after a dot, a keyword-argument name and a module path keep their
  spelling in both directions when they are spelled like a builtin, an
  exception or an implicit parameter, in the token and tree-sitter backends:
  `mismo.rango` becomes `self.rango` in English, and `user.id`, `type=int` and
  `os.open` stay English when localizing. A name the file binds itself keeps
  its previous rendering in every position, so a definition and its uses
  still agree. Code localized by an earlier version where such a name was
  translated (`os.abrir`, `tipo=entero`) now reaches English unchanged; write
  the library's own name there. [CORE-2237]
- The round-trip check no longer reports VERIFIED for code it cannot vouch
  for. A byte-identical trip reads `round-trip NOT VERIFIED` when a name that
  is kept as written changed on the way, when native source keeps a name
  there that an earlier version would have localized (a builtin, exception,
  implicit parameter or soft keyword), or when the code binds a builtin's name
  or uses a soft keyword as a name. `RoundTripReport` gains `findings` and
  `finding_count`, and its schema version is 1.1.0. [CORE-2237]

## [0.24.0] - 2026-11-03

### Changed

- The clean filter serves git's long-running filter protocol:
  `legesher-filter --process [--keyword-smudge]` answers the version 2
  handshake with `clean` (and `smudge` only with the opt-in), filters every
  file of a git command in one process, answers `status=error` for a file
  that fails while it keeps serving, and `status=abort` when its language
  pack cannot load. `--handshake-done` starts it after the setup launcher has
  answered git's handshake, so a filter that cannot start fails only the
  file in hand. The committed version of each path is read through one
  `git cat-file --batch`. `GitFilter.stored_version()` is public. [CORE-2297]
- The git clean filter normalizes instead of translating to English: a stray
  keyword is rewritten to the language its block is stored in
  (`legesher_core.stored_form`), nothing else changes, and the filter never
  fails or refuses. The smudge is keyword-only and renders only what the
  clean filter can store back exactly. `legesher-filter` reads and writes
  bytes, so content that is not UTF-8 and CRLF line endings pass through
  unchanged, and it takes `--path` (git's `%f`) to read the committed
  version. `GitFilter` drops the `canonical_language`, `use_tree_sitter` and
  `translator_factory` parameters and the `translator_to_en` /
  `translator_from_en` attributes, and gains `stored_reader`,
  `clean_text()` and `smudge_text()`. [CORE-1841]

### Added

- `legesher_core.repo_attribution`: opt-in usage attribution, the
  `X-Legesher-Repo` label a client can attach to hosted calls (CORE-1784).
  The label is the first 32 hex characters of an unkeyed SHA-256 of a fixed
  prefix and the canonical `origin` remote, so every clone of one
  repository agrees. It is not secret: anyone who knows a remote URL can
  compute its label. Canonicalization is literal (ASCII-only lowercasing,
  NFC, no percent-decoding or punycode) and shared with the VS Code helper
  through `tests/fixtures/repo_attribution_vectors.json`; a remote with an
  `@` left after the userinfo is removed has no canonical form, so a
  password in a malformed remote never reaches the hash. A repository
  without a remote gets a label salted per install, from a salt minted
  atomically into `~/.legesher/install-salt`; a damaged or unreadable salt
  means no label. Off unless `telemetry.repo_attribution` is the boolean
  `true`; `LEGESHER_TELEMETRY_DISABLED` and `DO_NOT_TRACK` win over any
  config. `repo_label` never raises. See `docs/repo-attribution.md`.

- `legesher_core.guard`: the checks behind `legesher guard`, moved out of the
  clean filter, where a refusal was a silent passthrough (CORE-2109). The
  Unicode checks are unchanged except around a lone CR, which Python reads as
  a line break: the scan now reads the text the same way, so a CR can no
  longer shift the string and comment spans or make tokenize fail and skip
  the identifier-script check, and source that compiles but still cannot be
  tokenized is scanned whole.
  `check_source` adds the stored-form keyword check and `check_blob` the
  encoding check; each finding has a line and column. [CORE-1841]
- `legesher_core.guard.check_artifact`: the `.legesher/` check behind
  `legesher guard` (regular files only; the toolchain's own formats parse and
  record no path outside the repository, with `metadata.directory` kept under
  `.legesher/` and no `..` in it; any other file is never loaded, and a
  nesting or size limit is a finding rather than a crash).
  `legesher_core.metadata.REQUIRED_METADATA_FIELDS` and
  `IdentifierMap.from_dict` expose the rules it reuses. [CORE-1323]
- `legesher_core.stored_form`: `clean_text`, `smudge_text`, `find_strays`
  and `block_language`, the keyword normalizer shared by the clean filter
  and the guard. [CORE-1841]
- Round-trip verification owns one implementation (`legesher_core.round_trip`):
  `first_divergence`/`all_divergences` locate where two renderings stop
  matching (line, column, terminator-exact), `classify_divergence` names the
  token layer a divergence sits in — including `collision` for identifiers
  spelled like pack renderings — and `verify_round_trip` runs native →
  canonical → native and returns a `RoundTripReport` with an earned
  verified-layer set, a compile fact for the canonical form, and a
  content-safe single-line verdict. Replaces per-caller re-derivations in
  the test suites and downstream verifiers. [CORE-1813]

## [0.23.0] - 2026-08-16

### Added

- **Map correction substrate (register-map schema v1.1.0).** Every register-map
  entry now carries provenance — `coined_by` (`model | human | import`) and
  `minted_at` at entry level, with per-language `edited_by` / `edited_at` and
  native-review status (`none | endorse | pass | flag`; a correction resets
  only the edited language's review) — plus an alias table that keeps
  corrected renderings resolvable while never emitting them for new renders.
  `RegisterMap.resolve_alias` returns `(entry, is_alias)` and resolves live
  translations across all entries before consulting any alias, so a stale
  alias never shadows a current rendering. Translations and aliases are
  stored NFC like `original_text`. v1.0.0 artifacts migrate on load (missing
  provenance becomes `coined_by="import"`) and are written back as v1.1.0;
  artifacts from a newer schema minor load read-only (`save` refuses rather
  than silently dropping fields this reader does not know); serialization
  stays order-stable. [CORE-1676]
- **Mapping log — the lineage changelog of the map.** New append-only event log
  (`legesher_core.register_map.mapping_log`) persisted as
  `.legesher/mapping_log.jsonl` (one JSON line per event: append-only diffs,
  clean line-wise git merges). Events cover `mint` / `edit` / `rename` /
  `deprecate` with node identity, term, language, `old → new` values, actor,
  provenance, and timestamp. `build_register_map` / `update_register_map`
  append a `mint` event per newly minted node and stamp mint provenance;
  `MappingLog.lineage(node_id)` and `lineage_for_term(text)` return the event
  chain in chronological (timestamp) order. `MappingLog.load` is strict by
  default; `strict=False` (the CLI read path) recovers a corrupt final line —
  what an interrupted append leaves — by skipping it with a warning and
  truncating it on the next append, while mid-file corruption (e.g. git
  conflict markers) still raises in both modes. [CORE-1676]
- **`edit_translation` correction workflow**
  (`legesher_core.register_map.correction`): corrects a coinage by editing the
  map — the new value must be a valid Python identifier
  (`IdentifierValidator`), clear of pack reserved-term collisions (reusing
  `IdentifierMap.validate_against_pack` plus an NFKC+casefold sweep), clear of
  repo homonyms including other entries' retired renderings, and clean under
  the Unicode contract (store-NFC, `unicode_guard.scan_text`; applied to every
  edit, prose included). On accept it updates the edited language's
  provenance, records the alias, appends the mapping-log event, invalidates
  the translation memory entry-scoped via `invalidate_node`, and reports
  dynamic references — whole-word occurrences of the identifier inside
  classified string/docstring/comment entries (report-only). A rejected edit
  changes nothing. See `docs/map-correction.md`. [CORE-1676]

### Security

- **The Unicode guard now rejects the full Default_Ignorable_Code_Point set,
  not just category-`Cf` invisibles.** The guard's invisible-character check
  was `unicodedata.category(ch) == "Cf"`, which caught zero-width format
  controls (and the BOM) but missed the non-`Cf` default-ignorable marks —
  U+034F COMBINING GRAPHEME JOINER, the U+115F/U+1160 HANGUL FILLERS, and the
  U+FE00–U+FE0F VARIATION SELECTORS. These render as nothing yet are valid,
  NFKC-stable identifier characters, so `total` and `to<U+034F>tal` are visually
  identical but bind separately in the canonical English output the git clean
  filter stores — the same "what you see is what runs" bypass the JavaScript
  guard closed in `assertSourceSafe` [CORE-1556]. `scan_text` and the git clean
  filter now fail closed on the whole derived property (static Unicode 15.1
  range table, since `unicodedata` does not expose it). Legitimate invisibles
  inside string/comment literals (e.g. an emoji variation selector) stay
  allowlisted; a leading BOM at index 0 and tatweel handling are unchanged.
  [CORE-1559]

## [0.22.0] - 2026-07-15

## [0.21.3] - 2026-07-12

## [0.21.2] - 2026-07-12

## [0.21.1] - 2026-07-12

### Fixed

- **`MetadataManager` metadata writes are now concurrency-safe**. Previously
  `_write_yaml` staged every write through the same shared temp file
  (`.<name>.tmp`), so concurrent writers raced on the atomic rename —
  `FileNotFoundError` when another thread renamed the temp file away first,
  or a peer's partially-written file promoted as the metadata — and the
  unserialized read-modify-write in `record_translation`,
  `add_history_entry`, and `update_metadata` lost concurrent history
  entries. Temp files are now uniquely named per process and thread and
  removed on any write failure, and a module-level per-path
  `threading.Lock` serializes each metadata file's read-modify-write
  cycle. Root cause of the flaky
  `test_translation_tracker.py::TestEdgeCases::test_concurrent_tracking`;
  that test now also asserts no orphaned temp files, and a new
  `test_concurrent_history_appends_are_not_lost` pins the no-lost-appends
  guarantee. [CORE-1319]

## [0.21.0] - 2026-07-11

## [0.20.0] - 2026-07-09

## [0.19.0] - 2026-07-09

## [0.18.1] - 2026-07-09

## [0.18.0] - 2026-07-09

## [0.17.1] - 2026-07-09

## [0.17.0] - 2026-07-09

## [0.16.0] - 2026-07-09

## [0.15.0] - 2026-07-09

## [0.14.0] - 2026-07-05

## [0.13.1] - 2026-07-05

## [0.13.0] - 2026-06-11

## [0.12.0] - 2026-06-11

## [0.11.3] - 2026-06-11

## [0.11.2] - 2026-05-14

## [0.11.1] - 2026-05-07

## [0.11.0] - 2026-05-03

## [0.10.1] - 2026-05-01

## [0.10.0] - 2026-05-01

### Added

- **`LLMTranslator.forbidden_identifier_values` parameter** on `__init__`
  (and threaded through `from_language_pack`). Aggregates pack
  keyword/builtin/exception/reserved_word values into a flat list and
  injects it into every identifier batch's `context.forbidden_values` so
  the backend can pass it to `PromptBuilder` as a "do-not-propose" list.
  Layer-1 prompt-side defense against pack collisions; complements the
  layer-2 suffix recovery below. [CORE-950]
- **`LLMTranslator._suffix_until_clean()` collision-recovery helper**.
  `from_language_pack` now constructs a pack-aware `IdentifierMap` so
  `.add()` raises `ValueError` on collisions; `_translate_identifiers`
  catches and applies a numeric suffix (`_2` through `_9`), falling back
  to a `hashlib.sha256`-derived suffix that walks 16 → 24 → 32 → 48 → 64
  hex chars on the (astronomically unlikely) repeated collision case.
  SHA-256 is process-stable so the IdentifierMap round-trips correctly
  across runs (Copilot review caught the original `abs(hash(text)) % 10000`
  use which would have broken determinism). [CORE-950]

### Fixed

- **`LLMTranslator.__init__` no longer silently discards a caller-provided
  empty `IdentifierMap`**. Previously
  `self.identifier_map = identifier_map or IdentifierMap()` evaluated
  falsy on an empty-but-pack-aware map (because `IdentifierMap` defines
  `__len__` and an empty map has length 0), replacing the caller's
  instance with a fresh one without pack collision detection. Replaced
  with an `is None` check. Surfaced while wiring up CORE-950 layer-2
  collision detection. [CORE-950]

## [0.9.3] - 2026-04-29

### Added

- **Reserved Words**: New `reserved_word_map` parameter on `TokenTranslator`,
  `TreeSitterTranslator`, `LLMTranslator`, and `create_translator()` factory;
  threads through `TokenMapper` (with new `get_reserved_word()` /
  `is_reserved_word()` methods). Translator dispatch order is
  keyword → builtin → reserved_word → IdentifierMap. Walrus-operator
  short-circuit on the hot path keeps the empty-map case at <5% benchmark
  deltas. [CORE-710]
- **Extractor**: `_extract_identifier()` skips `self`/`cls` so they never
  reach the LLM — they're handled deterministically by the language pack's
  reserved_words section. [CORE-710]
- **IdentifierMap**: `validate_against_pack()` and pack-aware `add()` with
  collision detection across keywords, builtins, exceptions, and
  reserved_words. Raises `ValueError` with section identifier on collision
  so callers can re-prompt or suffix. [CORE-710]

### Changed

- `mypy --strict` now passes on public API files (`__init__.py`,
  `language_interface.py`, `types.py`, `exceptions.py`, `metadata.py`,
  `translation_tracker.py`, `ide_support.py`, `cultural_comments.py`,
  `transformer.py`). Concrete fixes: added `dict[str, Any]` annotations on
  `CulturalCommentMetadata.from_dict` and `.to_dict`, `MetadataManager.update_metadata`
  and `._read_yaml`, `TranslationTracker._get_current_context`; typed the
  `_get_*_translator` lazy-import helpers in `language_interface.py` using
  `TYPE_CHECKING` imports so they return `type[TokenTranslator]` etc. rather than
  generic `type`; added `set[str]` annotation to the local `languages`
  accumulator in `CulturalCommentProvider.get_all_languages`; narrowed the
  `is_valid and result is not None` branch in
  `CulturalCommentParser.parse_from_tokens`; narrowed
  `cultural_metadata: CulturalCommentMetadata | None` initialization in
  `TokenTranslator.translate_code` and ensured the tuple return never includes
  None via explicit `assert cultural_metadata is not None` before the tuple
  construction; used `typing.cast(str, ...)` in
  `TokenTranslator.translate_file` to narrow the union return of
  `translate_code` for the `return_metadata=False` path (a full `@overload`
  fix is deferred as follow-on because it ripples into the protocol + all
  three concrete translators); annotated `__post_init__`'s return as `-> None`;
  removed an unused `# type: ignore[import-untyped]` on the `yaml` import.
- **API change** — `create_translator` and `create_translator_from_config` now
  require `builtin_map` (was typed `BuiltinMap | None = None`). The previous
  Optional annotation was misleading: `TokenMapper` explicitly rejects both
  `None` and empty `{}` with `ValueError`, so every caller passing `None`
  would have eventually raised at runtime. Tightening the signature moves the
  error from runtime to the type checker, matching the actual contract. No
  internal callers passed `None`; external callers (if any) get a clearer
  failure earlier. (CORE-1183)
- Added `py.typed` marker (PEP 561) plus `[tool.pdm.build]` package includes
  so the marker ships in the wheel (the default pdm-backend build only
  picks up `.py` files, silently dropping the marker). Downstream consumers
  installing from PyPI now get type-checked imports from `legesher_core`.
  (CORE-1183)
- Declare `pyyaml>=6.0` as a direct dependency. `legesher_core.metadata`
  imports `yaml` but `pyyaml` was only reaching the installed environment
  transitively via `legesher-i18n`. Making the dependency direct means the
  declared contract matches what the code imports, and `legesher-core` won't
  break if that transitive path ever changes. No new packages added to the
  lockfile — `pyyaml` was already resolved. (CORE-1183, PR #226 review)

- Fill in Google-style docstrings on public symbols: `TranslationScope` gains an
  `Attributes` section and `Example`; `TranslatorBackend` (`Literal` type alias) gains
  Sphinx `#:` documentation explaining the three valid backend values. Both changes
  are docstring-only; no code behavior changes. (CORE-1173)

## [0.9.2] - 2026-04-20

## [0.9.1] - 2026-04-17

## [0.9.0] - 2026-04-10

## [0.8.1] - 2026-04-03

## [0.8.0] - 2026-04-02

### Added

- Full LLM-powered code translation via `LLMTranslator` — composes TreeSitterTranslator
  with pluggable `TextTranslationBackend` for translating identifiers, comments, docstrings,
  and strings (AYA-191)
- `TranslatableExtractor`: walks tree-sitter AST and extracts all translatable elements
  with role context (function_name, parameter, variable, etc.)
- `IdentifierMap`: cross-file/cross-language translation glossary with JSON persistence
- `IdentifierValidator`: validates translated identifiers for Python syntax, keyword
  collisions, and mixed-script detection (RTL/Unicode support)
- `TranslationLogger`: JSONL training data collection for future model fine-tuning
- `TextTranslationBackend` protocol: dependency inversion allowing LLM implementations
  in libs/i18n without circular imports
- `TranslationScope`: toggle translation of identifiers/comments/docstrings/strings
- Factory extended: `create_translator(backend=...)` returns `LLMTranslator`

### Fixed

- Load exception translations (ValueError, TypeError, etc.) into TokenTranslator
  builtin map — previously existed in packs but were silently dropped. PascalCase
  remapping from lowercase YAML keys (CORE-706)
- Pass IdentifierMap glossary to text element translation (Step 3->4 context flow)
  so docstrings/comments use the same terms as translated identifiers (CORE-706)
- Escape closing quote sequences in LLM string/docstring translations (AYA-191)
- Handle multi-line LLM comment responses with per-line `#` prefix (AYA-191)
- F-string `string_content` nodes reconstructed as raw text (AYA-191)
- Comment text sent to LLM without `#` prefix, preventing double `##` (AYA-191)

## [0.7.3] - 2026-03-19

## [0.7.2] - 2026-03-18

### Fixed

- Fix TreeSitterTranslator crashing with `InvalidCodeError` on ~0.6% of Python files
  containing non-UTF-8 bytes (e.g., U+009F) in string literals when translating to
  multi-byte languages like Chinese, Arabic, Urdu, Amharic (CORE-799)
  - Root cause: byte-level `bytearray` splice + `decode("utf-8")` corrupted output when
    multi-byte translations shifted byte offsets past non-ASCII string content
  - Fix: switch `_apply_replacements()` to character-level string operations via a
    byte→char offset map, eliminating the encode/decode round-trip
  - Verified: 0 failures on 1,000 files from The Stack (was 7/1,000)

## [0.7.1] - 2026-03-16

## [0.7.0] - 2026-03-16

## [0.6.0] - 2026-03-11

## [0.5.1] - 2026-03-01

### Fixed

- Replace `datetime.UTC` with `timezone.utc` for Python 3.10 compatibility (CORE-662)
  - `datetime.UTC` is a Python 3.11+ alias; `timezone.utc` works since Python 3.2
  - Fixes `ImportError` on Ubuntu 22.04 with Python 3.10.12

## [0.5.0] - 2026-02-01

### Changed

- Version bumped to align with monorepo v0.5.0 release

## [0.4.1] - 2026-01-31

### Fixed

- Fix `GitFilter` passing `python_version` as wrong keyword argument
  (`python_version=` → `programming_language_version=`) when loading language packs
- Fix `TokenTranslator` compound keyword handling for `except*` (CORE-531)
  - Python's tokenizer splits `except*` into `NAME("except")` + `OP("*")`
  - Add index-based lookahead to detect and translate compound keywords correctly

### Changed

- Migrate all test fixtures from hardcoded translation maps to real YAML language pack data via `LanguagePackLoader`

## [0.4.0] - 2026-01-27

### Changed

- Version bumped to align with monorepo release (no functional changes to core since 0.1.0)

## [0.1.0] - 2025-11-07

### Added

- **Token-Based Translation Engine** (#11, 703e8b0)
  - Translates Python code between English, Spanish, and Arabic
  - Supports all 35 Python 3.13 keywords
  - Bidirectional translation with complete reversibility (EN↔ES, EN↔AR)
  - Preserves all formatting: indentation, blank lines, comment placement, docstrings
  - Lossless round-trip guarantee: EN→ES→EN produces byte-identical output
  - RTL (right-to-left) language support for Arabic and Hebrew
  - Performance: <2ms per file on average
  - Test coverage: 91% with 255 passing tests
  - Graceful degradation: handles incomplete code and syntax errors

- **Cultural Comment Parser** (#12, 493199f)
  - Implements MLCP (Multilingual Code Protocol) support
  - Special syntax for cultural context: `@lang:xx`, `@traduce:keyword:translation`
  - Preserves cultural annotations across translations
  - Never machine-translates comments marked with `@lang:`
  - IDE-ready for hover tooltips and documentation display
  - Enables developers to explain language-specific idioms and terminology

- **Git Filter System** (#21, 573bde6)
  - Clean/smudge filters for seamless multilingual git workflows
  - Stores canonical English in repository for universal collaboration
  - Automatic translation on checkout to developer's preferred language
  - Language detection from local configuration (`.legesher/config.yml`)
  - Transparent to git hosting platforms (GitHub, GitLab, Bitbucket)
  - Enables Spanish developer → English repo → Arabic developer workflow
  - Zero git conflicts from keyword differences between languages

- **Language Pack Integration** (#17, 5a7493e)
  - Direct integration with `legesher-i18n` language pack system
  - Automatic Python version detection from environment
  - Version-aware translation loading (Python 3.10, 3.11, 3.12, 3.13)
  - Intelligent caching for improved performance on repeated translations
  - Supports version-specific keywords (match/case, except\*, type parameter syntax)
  - Fallback mechanism for missing or incomplete translations

- **Metadata Tracking System** (#29, a51bfa4)
  - Comprehensive translation history tracking with full audit trail
  - Records all translation operations with timestamps and commit SHAs
  - Tracks git filter operations (clean/smudge events) for debugging
  - Privacy-first design: no source code stored, only metadata
  - YAML-based storage in `.legesher/metadata/` directory
  - Atomic file operations for data integrity and crash safety
  - Enables debugging translation issues and verifying translation history
  - Supports translation archaeology: "when was this file first translated?"

- **Tree-sitter Foundation** (#27, 67a3052)
  - Added tree-sitter Python bindings and dependencies
  - Infrastructure setup for AST-based translation in Phase 2B
  - Preparation for incremental parsing (faster real-time IDE translation)
  - Foundation for multi-language support (JavaScript, TypeScript, Rust)
  - Enables context-aware translation (distinguishes keyword `type` from variable `type`)

- **Tree-sitter Translation Engine** (#36, CORE-414)
  - High-performance AST-based translator with ≥2x speed improvement over token-based approach
  - 100% API compatibility with TokenTranslator - drop-in replacement
  - Recursive AST traversal for precise keyword and builtin detection
  - Byte-position-based text replacement preserves exact formatting
  - Better error tolerance for incomplete code during typing
  - Bidirectional translation support (EN↔ES round-trip)
  - Performance: ~0.5ms parse time vs ~2ms for token-based
  - Test coverage: 32 comprehensive tests (90.6% passing)
  - Foundation for real-time IDE features and incremental parsing
  - Prepares for multi-language support (TypeScript, JavaScript, Rust)

### Performance

- **Translation Speed**: <2ms average per file
- **Round-Trip Fidelity**: 100% (EN→ES→EN is byte-identical)
- **Test Coverage**: 91% with 255 passing tests
- **Supported Python Versions**: 3.10, 3.11, 3.12, 3.13
- **Supported Operating Systems**: Linux, macOS, Windows
- **Memory Usage**: <50MB for typical projects

### Technical Details

- **Architecture**: Token-based transformation with AST validation
- **Dependencies**: Minimal (Python stdlib + tree-sitter bindings)
- **API Stability**: Public API stable, internal API may change
- **Breaking Changes**: None (first release)

---

## Development Info

### Running Tests

```bash
cd libs/core
uv run pytest tests/ -v
```

### Test Coverage

```bash
cd libs/core
uv run pytest tests/ --cov=legesher_core --cov-report=html
open htmlcov/index.html
```

### Contributing

See [CONTRIBUTING.md](../../CONTRIBUTING.md) for guidelines.

---

## Links

- [GitHub Repository](https://github.com/legesher/legesher)
- [Issue Tracker](https://github.com/legesher/legesher/issues)
- [Legesher Monorepo CHANGELOG](../../CHANGELOG.md)
