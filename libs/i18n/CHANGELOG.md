# Changelog - legesher-i18n

All notable changes to legesher-i18n are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!--next-version-placeholder-->

## [Unreleased]

### Added

- Review file format 2. Every pack's `REFERENCE.md` review template has a
  Response column between Applies to and Suggested, and every row ships as
  `⬜`. The reviewer answers each row about the word already in the pack by
  typing one sign: 🟢 endorse, 🟡 endorse + note (the limit in Comments),
  🔵 prefer another (the word in Suggested), 🔴 flag (why in Comments) or
  🟣 unsure (why in Comments). The sign may be followed by its own name, bare
  or in brackets, and GitHub's shortcodes (`:green_circle:`, `:yellow_circle:`,
  `:large_blue_circle:`, `:red_circle:`, `:purple_circle:` and
  `:white_large_square:` for ⬜) read as their signs; a name without its sign
  is refused with the sign to write, and a refusal lists the signs alone.
  `check-review-files` and `import-review-file` fail a format 2 file while any
  row is unanswered or missing, naming each row by key and line, and name a
  sign that is unknown, contradicts its name, or lacks what it asks for.
  Suggested is read on every row: 🟢 with a word there endorses both words. A
  flag on a word the database holds reaches `option_flags` (reason
  `wrong_meaning`, the comment as its note); unsure is recorded as
  commentary. A format 2 session's kit version names its format
  (`reference-md/format-2/...`). [CORE-3137]
- Descriptor hashtags in a format 2 row's Comments are recorded:
  `#established`, `#loanword`, `#coinage`, `#transliteration`, `#region`,
  `#formal` and `#informal` each become an `option_annotations` row (one per
  option, contributor and kind) on the word in Suggested, or on the current
  word when Suggested is empty. On a 🔴 row they describe the flagged word
  only, with or without a word in Suggested (bundle 1.2 `flags[].annotations`);
  on an unsure row with no word in Suggested they stay in the comment and a
  parse note says so. Hashtags stay in the comment text; an
  unknown one is only text; `#register` is retired and gets a note. A hashtag
  is read straight after a word in any script (`insulto#harmful`,
  `คำหยาบ#harmful`) as after a space; a name that runs on into Latin letters,
  digits, `_` or `-` is another word, and text inside a link (a URL or a
  Markdown link target, which may hold one level of parentheses, and its
  title) is never a hashtag. A URL runs to the next space, as GitHub's own
  links do, so when it has swallowed the words after it (a character outside
  ASCII between its scheme or `www.` and the `#`), a hashtag the reader knows
  at its end gets a parse note saying to put a space before it; a link's own
  ASCII anchor gets none. Which letters are Latin comes from a table derived
  from Unicode 17.0, not from the running Python, so Latin letters read alike
  on every supported Python. A digit or combining mark from a newer Unicode,
  or a character whose NFKC form changed, still follows the running
  interpreter. The descriptors, the
  flag reason and the `#harmful` rule all come from that one reading. Format 1
  files are not read for hashtags, and the published corpus still leaves
  annotations out. On a 🔴 row, `#formal` or `#informal` records the flag's
  reason as `register_mismatch` and `#transliteration` as `transliteration`
  (the first in `Comments` when both appear, with a note); otherwise the
  reason is `wrong_meaning`. [CORE-3137]
- `#harmful` in a 🔴 row's Comments records the flag's reason as `offensive`,
  the first time a review produces that reason. It is a flag reason only,
  never a descriptor: nothing reaches `option_annotations` for it. It
  outranks `#formal`, `#informal` and `#transliteration` wherever it stands,
  with a note naming the reason it outranked, so a harmful word in a shipped
  pack can always be found; descriptor hashtags on the same row still
  describe the flagged word. On any other row `#harmful` fails the check and
  the import for that row, naming it and saying to answer 🔴. The template's
  hashtag table lists it last (`FLAG_HASHTAG_MEANINGS`, beside
  `DESCRIPTOR_MEANINGS`). [CORE-3137]
- A format 2 review file is named
  `reviews/<tag>/<tag>-v<pack-version>-<github-username>.md`, the version
  being the template's `pack_version` pin (`REVIEW_FILE_VERSION_PREFIX` holds
  the `v`). `check-review-files` and `import-review-file` refuse a format 2
  file under any other name, a version in the name that differs from the pin,
  and a username that is not the pull request's author; each message gives
  the full expected path. The name is read from the known folder and the
  version, so hyphenated tags and usernames split correctly. The template's
  first step prints the name with the pack's version. A format 1 file keeps `<tag>-<github-username>.md` and
  `<tag>-<github-username>-<pack-version>.md`. [CORE-3137]
- A format 2 review's declarations are in the pull request description, not
  the file. The relationship to the language and the credit choice are
  tick-one boxes, followed by the five Required statements, word for word as
  before; `legesher_i18n.intake.review_declarations` holds them once, and the
  reference generator writes the block to
  `libs/i18n/templates/pull-request-declarations.md`, which
  `make check-generated-reference` keeps current. The template loses About
  you, Before you submit, the GitHub username line and the to-do boxes that
  pointed at them; the email warning stays. `check-review-files` takes
  `--description-file` and `--description-editor`. A description that holds
  a less-than sign (`<`) or a footnote marker (`[^`) anywhere, code included,
  is not read: HTML can make GitHub show a box differently from how it is
  written, and GitHub moves a footnote, boxes and all, to the end of the
  page. The check names the character, the lines it is on (three at most,
  then a count) and what to remove, and prints nothing from the description;
  no box in it counts and no choice is recorded. The block to paste holds
  neither character (its name placeholder is `your name`), so a description
  kept as the pull request template gives it is never refused. Any other
  description is read as GitHub renders it, its blocks built as cmark-gfm,
  GitHub's Markdown engine, builds them: list items and the blocks inside
  them, paragraphs and their lazy lines, fences and indented code; a box only
  where GitHub's task list shows one (right after the line's first marker,
  with a space, tab, line tabulation or form feed after it), ticked when
  `[x]` stands anywhere on its line; and a statement wrapped onto the next
  line, a backslash escape and a character reference read as they render. A
  box GitHub ticks only for an `[x]` later on its line is never a tick, and
  neither is a box after a quoted line four spaces or more in once a list
  item has opened in that quote; a choice such a box ticks leaves the
  relationship or credit at its safe default. A box whose words may look like
  a statement or a choice on the page without being its words (emphasis; a
  link, image or math around them; an emoji code, which GitHub draws outside
  code; a character that shows nothing, a Hangul filler included; a letter of
  another script that may look like an ASCII one, or any Latin letter outside
  ASCII; a digit that looks like a letter; a direction control) is a copy of
  it, never a tick, and so is a box GitHub shows numbered, in a list inside a
  numbered item or indented, ticked or not (a ticked one leaves a choice it
  shows at its safe default); a letter of another script that looks like none
  keeps the words apart, and a control character is not a space. The name
  choice is its opening words then one code span, or words with no backtick,
  and nothing after: GitHub shows every word after the code span. A name
  typed without a code span that holds an escape, a character reference,
  emphasis, an underscore beside a space, punctuation or a symbol (`A+_b_+C`
  shows `b` in italics), a strikethrough, a link, an autolink, math, an emoji
  code or a backslash line break is no name, since GitHub shows it otherwise
  than typed; an underscore between letters, digits or combining marks and a
  colon are kept as typed. The check names each Required statement that is
  missing, unticked, reworded (a change of case included), listed more than
  once (such a copy counts) or moved into a quote, a numbered list, a list
  inside a numbered item or an indented list; refuses a description last
  saved by anyone but the pull request's author or by an account GitHub no
  longer names (an empty `--description-editor`), and a pull request whose
  format 2 reviews cover more than one language (a review file it deletes
  counts for none); and prints the block to paste once per pull request when
  it is missing. A relationship or credit left open is a note. The refusal
  searches the whole description; the reader reads at most the 65,536
  characters GitHub keeps of a description, in time that
  grows with its length and no faster. `import-review-file` fetches the
  description, its last editor
  and `lastEditedAt` with the pull request and applies the same rules; a
  description edited after the merge is refused until a maintainer has read
  it and passes `--accept-description-edited-after-merge`, which the
  session's report records. It keeps its own copy in the new
  `session_declarations` table, which the corpus export never reads (no column
  holds a login: the editor is the salted contributor id). The text can be
  erased and its digest stays: a withdrawn contributor's description is
  stored on a replay, and carried forward on a rebuild, without its text, and
  the withdrawal runbook erases it in the durable database and checks it. A
  second import of the same pull request that would record another session is
  refused. A format 2 review asks no research
  question, so a 1.2 bundle carries no `attestations.research_use`. Format 1
  files keep their declarations in the file. [CORE-3167]
- The format 2 template opens with the four steps every reviewer text uses:
  copy your language's template and save it under the name it gives, answer
  every row, open a pull request for that one language with each commit
  signed off (on github.com in-your-language adds the sign-off), and in the
  pull request description, which opens already filled in from the pull
  request template, keep the text and tick the declarations. The
  second-review rule, the links to the reviewing guide and the email warning
  follow. The footer "How to submit this review" is gone; its rule on leaving
  the first line and the fixed columns sits beside the tag legend. The
  template and the check's messages say "emoji", not "sign", and the file name
  placeholder is `<username>`. The template says that the check fails while a
  row lacks what its tag's `Also fill in` column asks for, that a 🔴 row with
  no reason hashtag is recorded as a wrong meaning, and that Notes for Future
  Updates are not published. Pack READMEs point to the template and the
  reviewing guide instead of listing how to choose a word, and
  `libs/i18n/REVIEWING.md` is two links. [CORE-3167]
- An endorsement given with a limit (🟡 endorse + note) is stored apart from a
  plain one: format 2 bundles are bundle 1.2, whose endorsements carry
  `limited` (with the limit required in `comment`), and the importer records
  each such endorsement, with the limit's own text, in the new
  `endorsement_limits` table (append-only, keyed to the session's
  `session_endorsements` link; an existing database gains it on its next
  import). When a reviewer updates their own file, their live endorsement is
  reused and keeps its first comment, so a limit given later is kept only on
  its limit row, and the import report notes every reused endorsement whose
  earlier comment differs from a comment the new review gave. A limit without
  its text fails the import at the write itself, as an elicitation the schema
  does not know does on `session_options`: those writes skip only a repeat of
  their key. The corpus export is unchanged: the
  table is never exported, `limit_text` is a forbidden column, and the
  endorsements config keeps its columns. Format 1's `Keep` is not marked, so
  format 1 bundles and their session uids do not move. [CORE-3137]
- The template shows the newest Python release the term inventory registers
  (3.15), and its badge range ends there. Every pack has a 3.15 file, so the
  template shows its 3.15 words. When a later release is registered before its
  pack files ship, a template shows the words that release reads from the
  pack's newest file and lists the release's new terms as rows with no word,
  so a reviewer can offer the first word or answer unsure. A review imports
  only into a database that holds a concept for every row it answers; when
  one is missing, the import refuses the file and names each row, its release
  and the fix. [CORE-3137]
- The template opens with its title (`<Language> Language Pack | <package>
  v<version>`), the reviewer's checklist (each step linked to its
  section, each term section with its row count), the tag legend, a table of
  the descriptor hashtags with what each says about a word, and a note on word
  length: prefer the shortest word that still reads naturally, and put
  a phrase in Comments with its short form in Suggested. The columns to leave
  as they are name the pack's column as its header shows it
  (`Hindi · v0.0.6 · Python 3.15`). Every pack version a reader sees carries a
  `v`; the hidden first line keeps the bare number. The badges show the pack
  and its version, the Python range (`3.10-3.15`), its script and its status;
  the direction badge is gone, and a right-to-left pack still says so in a
  note above its tables and in Language Details. [CORE-3137]
- `LEGESHER_PACKS_DIR` names a pack tree to read in place of the installed `legesher-packs`: an absolute path to a
  directory laid out like `libs/i18n/language-packs/`. While it is set the loader reads that tree and nothing
  else, and the word history is that tree's own `history/` or none. A relative path, a path that is not a
  directory and a directory with no pack each raise `LanguagePackError`. [CORE-3104]
- `LanguagePackLoader(packs_dir=...)` reads one pack tree in place of the installed `legesher-packs` and of
  `LEGESHER_PACKS_DIR`, under the same rules. The pack audit and the dataset export use it, so they load the files
  they walk. [CORE-3104]

### Changed

- The loader reads packs from one place: the installed `legesher-packs`. It no longer reads
  `libs/i18n/language-packs/` beside a source checkout of this package, so a checkout that is not installed with
  `legesher-packs` finds no pack until `LEGESHER_PACKS_DIR` names a tree. When no pack is found the loader logs
  one warning that says where it looked and what to install or set. An environment made with `pip` reads the
  `legesher-packs` that `pip` installed, which is the published release unless `libs/packs` was installed from the
  checkout. [CORE-3104]
- The import reply no longer states how often the screening queue is read:
  it says a maintainer screens the options before they compete for the
  pack. [CORE-3141]
- Format 1 review files still parse, check and import as before, each
  against the format 1 template it was copied from, and keep their kit version
  and bundle bytes. What they meet differs on purpose in four places: a parse
  note when a format 1 row's Comments start with a format 2 tag emoji (the row
  stays commentary); one problem, not one per row, when a table has the other
  format's shape; the refusal text when a format 1 file's first line is
  edited to `format=2`, which now names both formats; and the rules in the
  next entry, which hold for a review file in either format. The template
  metadata reads `format=1` and `format=2`. [CORE-3137]
- A review file in either format is read in time that grows with its size
  and no faster. A file with a line longer than 5,000 characters is not
  read: the check names the lines and says to shorten them (no template line
  comes near that length), and a first line that long is not a template's
  first line. A line ends at a line feed, a carriage return or the pair,
  as it does on GitHub's page, and `check-review-files` and
  `import-review-file` split a file the same way, so one file is one review
  to both. `check-review-files` reads a committed review file as its commit
  holds it, as the import does, and the file on disk only when it was
  edited since or is not committed yet. A term table must start with the template's header row, with its
  separator row (`| --- | --- |`) on the next line: a table whose header row
  was removed or reworded, or whose header is not directly above its
  separator, is a problem that names the line and says what to copy back;
  before, it went unnoticed. A format 2 `Suggested` cell that shows nothing
  but is not empty (a code span of spaces and a mark that draws nothing
  included) reads as empty, with a note, so a `prefer another` row still
  needs its word. The check's report prints each value a contributor wrote
  (in the file, its path or the pull request description, and the names of
  the author and the last editor) inside a code span. Both commands print a
  control or direction character as its code point (`U+202E`), so a report
  reads the same in a terminal, a log and a posted comment. A field repeated
  on a template's first line is named once.
  [CORE-3137]

### Removed

- The copy of every language pack inside the wheel (`legesher_i18n/bundled_packs/`) and the build hook that put
  it there. `legesher-i18n` requires `legesher-packs`, which holds the same files, so an install with its
  dependencies behaves as before. An install made without dependencies (`pip install --no-deps`) needs
  `legesher-packs` beside it. [CORE-3104]
- The pack loader no longer looks for installed distributions named
  `legesher-i18n-<target>-<language>`, which could replace what the other
  sources found. None was ever published. [CORE-2414]
- The `pyproject.toml` the pack exporter writes for a new pack carries no
  `[tool.semantic_release]` section, like every pack now. [CORE-2414]

## [0.33.1] - 2026-12-30

### Changed

- The language-packs dataset card, as `scripts/export_packs.py` writes it,
  links the `legesher-packs` page on PyPI and the in-your-language repository
  under a Related heading, and says the pack files ship in one package where
  it said each language ships as its own distribution. [CORE-3105]
- The warning that `AnthropicProvider`, `CohereAyaProvider` and `OpenAICompatProvider` log when the prompt builder
  is unavailable gives the length of the text being translated, in characters, where it gave the text or its
  first fifty characters. The line still names the two languages and says that style guides are not applied.
  [CORE-3398]

### Fixed

- `python -m legesher_i18n.scripts.audit_packs` and `enforce_data_contract`
  read the packs of every programming language in the tree. They read Python
  only, and passed without naming the others. In the audit, a pack for a
  language other than Python must have a `default.yml`, the file served when
  no version is named. [CORE-3373]

## [0.33.0] - 2026-12-29

### Changed

- `legesher-i18n` requires `legesher-packs` (`>=0.1.0,<0.2.0`), so installing it installs every language pack
  from that package, and the loader reads them from there. The packs inside this wheel stay in this release as a
  fallback; a later release removes them. [CORE-3104]
- The packaged default Claude model is `claude-haiku-5-5`. The previous
  default, `claude-3-5-sonnet-20241022`, was retired on 28 October 2025, so a
  call that named no model failed. `LEGESHER_ANTHROPIC_MODEL` or an explicit
  model still wins. [CORE-2320]
- `AnthropicProvider` allows 16,000 output tokens for one answer by default,
  up from 1,024. The default model thinks before it answers, and the
  thinking counts against the limit. [CORE-2320]

### Fixed

- `AnthropicProvider` reads the text of an answer that starts with a thinking
  block. It read the first block only, so a model that thinks first failed
  with `'ThinkingBlock' object has no attribute 'text'`. An answer the model
  declined, one cut off at the output limit and one with no text now raise a
  `TranslationError` that names the stop reason. [CORE-2320]
- `scripts/export_canon.py` exports a canon rebuilt from today's pack
  database. Seven `decided_by` labels such a rebuild brings had no role, and
  the export refused at the first one: the first-words batches for Ukrainian,
  Nepali, Swahili, Filipino and Xhosa, the six Ukrainian showcase words, and
  the Python 3.15 words. Each now maps to `automated`. Ukrainian is no longer
  held back from the artifact, because its pack has shipped, so the canon
  carries the same languages as the corpus and the packs. [CORE-3249]

## [0.32.0] - 2026-12-22

### Added

- 53 more language packs carry the 55 error messages and traceback lines, in a
  `messages` section of their 3.10, 3.11 and 3.12 files, so every pack but
  English now does. They are machine translations, not yet reviewed by native
  speakers. Each of these packs moves one patch release and, like the Spanish
  and Arabic packs, requires `legesher-i18n` 0.28.0 or later. The
  `pyproject.toml` the pack exporter writes for a new pack carries the same
  requirement. [CORE-2028]
- `legesher_i18n.style_guides.STYLE_GUIDES_DIR` names the style-guide folder
  for every reader. [CORE-2659]
- `ProviderBackendAdapter.take_failures()` returns why items came back
  untranslated since it was last called. [CORE-2659]

### Changed

- `ProviderBackendAdapter.translate_batch` answers `None` for an item it could
  not translate, not the item's original text. [CORE-2659]

### Fixed

- The style guides moved from `libs/i18n/style-guides/` into the package, at
  `legesher_i18n/style-guides/`, so the wheel and the sdist carry them and
  `StyleGuideLoader()` finds them from an installed package. [CORE-2659]
- `AnthropicProvider.translate_batch_with_context` answers a name its model's
  answer left out, or an empty answer, with empty text and the reason in
  `metadata["error"]`, not with the original text. `TranslationCoordinator`
  does not cache such a result. A caller that reads the provider's results
  directly must treat empty text as untranslated; `legesher-core` does so from
  this release, and a `legesher-core` up to 0.31.1 turns empty text into the
  name `_empty`, so upgrade the two together. [CORE-2659]

## [0.31.1] - 2026-12-15

### Added

- `term_definitions.get_soft_keywords_for_version(version)` lists the soft
  keywords of a Python version (`match`, `case`, `type`, `lazy`), and
  `KEYWORD_FORMS_NOT_SOFT` names the added keyword forms that are not soft
  (`except*`). The list is compared with the running interpreter's in the
  tests, and code that keeps a fixed soft-keyword set compares it with this
  list. [CORE-2931]

### Changed

- The data contract's fixed soft-keyword set holds `lazy`, and a test
  compares it with the term inventory. [CORE-2931]

## [0.31.0] - 2026-12-14

### Added

- Every language pack has a `3.15.yml` with words for the five terms Python
  3.15 added: the soft keyword `lazy`, the built-ins `frozendict`, `sentinel`
  and `__lazy_import__`, and the exception `ImportCycleError`. On Python 3.15
  the loader now serves a 3.15 file where it served the 3.14 one, so these
  five translate. Each word was chosen with the pack's own words in view
  (`frozendict` from the pack's `frozenset` and `dict`, `ImportCycleError`
  from its import errors, `__lazy_import__` from `lazy` and `__import__`).
  All are experimental and waiting for native review. No existing word
  changed. [CORE-2833]
- `version-index.yml` lists Python 3.15. `scripts/translate/backfill_core2833.py`
  and its seed file record every word with its rationale; the pack exporter,
  the regeneration gate and the dataset export write and expect six files per
  pack. [CORE-2833]
- Context briefs for the five terms Python 3.15 added: `lazy`, `frozendict`,
  `sentinel`, `__lazy_import__` and `ImportCycleError`
  (`context/python/`, 187 briefs). The three compound names say which existing
  words of a pack they are built from, and every code example runs on Python
  3.15.
  [CORE-2833]

### Changed

- Every pack file's `python_version_max` is `3.15`, the newest file a pack
  ships. Twenty-five packs still said `3.13` in their base file. [CORE-2833]
- A default run of the generation pipeline translates the term list of Python
  3.15 (`DEFAULT_RUN_PYTHON_VERSION`). [CORE-2833]
- The term screening reports cover the current pack words again. Fifty had
  gone stale when a pack section was renamed; in five of them one or two
  words had also changed. Each report now records the screen of the new and
  changed words as an incremental screen on top of the full one. [CORE-2833]

## [0.30.1] - 2026-12-14

## [0.30.0] - 2026-12-14

### Added

- `legesher_i18n.word_history`: the words of every release of a pack, one
  history file per pack, read and checked offline. A release's words never
  change once written; releases with the same words share them; a file
  changed after it was written is refused. `scripts/build_word_history.py`
  adds each pack's current release to a history directory. The packs
  publish runbook says what a release that changes a word needs.
- A loaded pack carries its release number as `metadata.pack_version`
  (`0.0.5`), beside `version`, the Python grammar it was loaded for. The
  loader reads it from `__version__` in the pack's own `__init__.py`, as text,
  from the directory the tables came from, so it always describes the tables
  that were loaded. A pack file that states `pack_version` is refused.
  `LanguagePackLoader.pack_version(language)` returns the number without
  loading the tables, and `read_pack_version` reads it from a pack directory.

## [0.29.1] - 2026-12-13

### Added

- `scripts/export_packs.py --packs-manifest` pairs a dataset revision with the
  `legesher-packs` release built from the same pack files: it checks every
  pack file and release number the package's manifest lists against the tree,
  then records the package's version and fingerprint in the dataset manifest
  (`legesher_packs`) and names the version in the card's release table. A
  push requires it, tags the revision `language-packs-v<version>` on the Hub,
  and refuses a version the Hub has already tagged. The dataset moves to
  0.6.0. [CORE-3102]

### Changed

- Each pack README's Contributing section sends contributors to the language's
  review file in the in-your-language repository. It no longer asks them to
  edit the pack files, which are generated and replaced at the next
  regeneration. New packs get the same text from the exporter. The packs
  publish runbook no longer miscounts the conditions its push refuses on.
- The review templates, the intake docstrings and
  `docs/intake-moderation-runbook.md` name the contribution repository
  `legesher/in-your-language`. It was renamed from `legesher/language-packs`,
  and the old address redirects, so issue links recorded by earlier imports
  still resolve. An issue imported under the old name and imported again is
  recorded as a second session; the moderation runbook says how to avoid it.
  The moderation runbook, `CLAUDE.md` and the issue parser's docstring say
  the issue forms were removed. The template's "How to submit" steps say a
  suggested word adds an option, and that only the Required boxes must be
  ticked. The Hugging Face dataset
  `legesher/language-packs` keeps its name.

## [0.29.0] - 2026-12-07

### Added

- The pack loader finds an installed `legesher-packs` (import name
  `legesher_packs`). Its sources, in order: the monorepo tree, the installed
  `legesher-packs`, the copy bundled in this wheel. A pack an earlier source
  found is not replaced by a later one, so with both installed the
  `legesher-packs` files are loaded. Installed per-language distributions
  still replace all three until that step is retired. [CORE-3101]

### Changed

- `scripts/README.md` describes the scripts that exist. It described a
  pipeline whose last step called a script that is no longer in the
  repository. The docstring of `scripts/extract_python_content.py` says what
  `--version` and `--versions` do: with the default runtime method they only
  label the output, and the names come from the interpreter that runs it.

## [0.28.3] - 2026-11-24

### Added

- `scripts/repair_v2_audit_findings.py --validations-only`: the recompute
  after a validator-version change. It runs the validation phase alone,
  without the audit-specific phases and without a v1 database, and lists
  every row whose stored `min_interpreter_ok` changed, marking the ones canon
  ratifies (`docs/corpus-publish-runbook.md`).
- `surface_validation.min_interpreter_ok`: the one rule behind the stored
  verdict of that name. The intake path and the repair script both call it;
  each had its own copy.
- `schema_validator.identifier_characters_newer_than` and
  `describe_newer_identifier_characters` say which characters of a value a
  release after a given floor added.
  `schema_validator.TIERED_IDENTIFIER_RELEASE` names the one release boundary
  a pack keeps two spellings across; the exporter and the review check both
  read it.

### Changed

- **`VALIDATOR_VERSION` is `py-identifier-v4`**, because the stored
  `min_interpreter_ok` verdict changed meaning (see Fixed). A corpus database
  stamped by another validator version is brought up to date with
  `--validations-only` (see Added). Where no stored rendering carries a 3.14
  or 3.15 character no verdict changes, but `validator_version` and
  `checked_at` change on every row.
- A report that names a character a newer Python added gives the code point,
  the character's name and the release in one form: `U+200C ZERO WIDTH
  NON-JOINER (CPython 3.13+)`. This rewords the intake report and the review
  check for 3.13 characters too; their verdicts are unchanged. An interpreter
  whose Unicode data predates the character leaves the name out.
- The vocabulary prompt names every release that added identifier characters,
  not only 3.13: the text `scripts/translate/generate_vocabulary.py` sends,
  which now reads the releases from the validator's tables, and both
  statements of the rule in its specification.

### Fixed

- **The remaining readers of the 3.13 identifier table read every release's
  table.** A character that Python 3.14 (Unicode 16.0) or 3.15 (Unicode 17.0)
  added to identifiers was invisible to four places that only knew the 3.13
  table:
  - The intake path stored such a rendering as `min_interpreter_ok = 1`,
    "runs on the oldest supported interpreter". It is now 0, and the report
    names the code point and the release it needs.
  - The review check asked the running interpreter about it, so the verdict
    depended on where the check ran. It now reads the tables: below the
    release a word needs it is not an identifier, on any interpreter. At or
    above that release the running interpreter judges, and one with older
    Unicode tables says it cannot and names the release to run the check on.
    The `version-tier` warning names the release and counts from the row's
    own first version. For a character 3.14 or 3.15 added it also says the
    exporter refuses the word as written.
  - `scripts/translate/yaml_exporter.py`, run on an interpreter new enough to
    accept the value, wrote it into the slot's pack file, which every later
    file extends. Run on an older interpreter it reported the selection as
    corrupt. It now refuses on any interpreter, when the selections are
    loaded, naming the slot, the code point and the release.
  - `scripts/repair_v2_audit_findings.py` recomputed the stored verdict with
    the 3.13 table only.

  No shipped pack carries such a character, so nothing changes for a shipped
  pack.
- A review file whose pinned Python is not a version (`python=3.x`) made the
  review check raise when a suggestion carried a 3.13 character. It now
  reports the pin and checks the rows.

## [0.28.2] - 2026-11-23

### Added

- **The term inventory knows the words Python 3.15 added.**
  `term_definitions` registers the soft keyword `lazy`, the built-ins
  `frozendict`, `sentinel` and `__lazy_import__`, and the exception
  `ImportCycleError`. `classify_term`, `get_keywords_for_version`,
  `get_builtins_for_version`, `get_exceptions_for_version` and
  `get_all_terms_by_category` return them from 3.15 on and not before. No
  pack translates them yet, so code that uses them keeps those words in
  English. The `version-index.yml` entry for 3.15 arrives with the 3.15 pack
  files, because the index is also the list of files every pack ships.
- **`VERSION_ADDITIONS`** in `term_definitions`: one table of what each
  Python release added, with a row for every release from 3.10 to the newest
  one registered (`NEWEST_REGISTERED_VERSION`). Every version-aware accessor
  in the module reads it.

### Changed

- `get_builtins_for_version`, `classify_term` and
  `get_all_terms_by_category` are version-aware for built-ins. They returned
  the same built-ins for every version, which was correct while no supported
  release had added one.
- Version arguments to the `term_definitions` accessors compare as numbers.
  Compared as text, `"3.9"` sorted after `"3.10"`. A version that is not
  `X.Y` numbers (`"latest"`, an empty string) now raises `ValueError`; it
  used to be compared as text and give an arbitrary answer.
- `scripts/translate/import_yaml_to_db.py` and `scripts/translate/pipeline.py`
  classify a term at the newest registered release. They are the two places
  that classify a term before writing its row, and both used the 3.13 lists,
  which would have filed a built-in type added by a later release as a
  function, or as unknown. What a default pipeline run translates is
  unchanged, and is now named (`DEFAULT_RUN_PYTHON_VERSION`).
- `scripts/extract_python_content.py` reports dunder built-ins:
  `__import__`, and `__lazy_import__` on Python 3.15. It skipped every name
  that starts with an underscore, so comparing two releases' extractions
  missed a new one. `__build_class__` and `__loader__` stay out.
- The package declares Python 3.14 and 3.15 in its classifiers.

## [0.28.1] - 2026-11-19

## [0.28.0] - 2026-11-19

### Added

- **The error-message catalog reads translations from the language pack.**
  With no translations database, `load_catalog` takes the English side from
  the catalog seed and the translations from the pack's `messages` section
  for the locale and Python version. An entry is used only when its `src`
  matches the English template that applies, its placeholders agree and it
  carries no field this release does not know; otherwise that message
  prints as the interpreter printed it. On a Python newer than the pack's
  newest file, that file is read. A database with the catalog still wins,
  and an explicit `db_path` is still read alone. [CORE-2630]
- **The pack exporter writes the `messages` section.** Each translation goes
  into the file of the Python version its English wording entered at, with
  the wording's fingerprint, and a stored translation that fails the join
  rules stops the export. The regeneration gate compares the section entry by
  entry, and `import_yaml_to_db.py` reads it back into the database without
  overwriting what is stored. Message translations stay out of the published
  dataset. [CORE-2630]
- **The Spanish and Arabic packs carry their 55 error messages**, so their
  tracebacks render from the pack. The output is unchanged. [CORE-2630]
- **`pack_message_problems`** reports every pack message the catalog would
  skip, with the reason, for one locale and Python version, except an entry
  the pack carried unchanged at a version where its earlier wording applied:
  a later pack file cannot remove an entry. [CORE-2630]
- **Catalog placeholders can declare a kind.** A placeholder on the English
  side may be marked `line` (a line number) or `count`; the CPython catalog
  marks its twelve. `MessageRule.slot_kinds` and `MessageRule.kind_of`
  expose it, so a renderer can tell a line number from a value it must copy
  verbatim. [CORE-2630]
- **The registry records the digits each language writes.** Every language in
  `languages.json` carries `numeral_system`, the CLDR identifier of its native
  numbering system (`arab` for Arabic, `arabext` for Persian and Urdu, `deva`
  for Hindi and Nepali, `beng`, `thai`, `mymr`, `knda`, `gujr`, `mlym`,
  `telu`; `latn` for ASCII digits, which includes Chinese), and
  `decimal_separator` (U+066B `٫` for Arabic, Persian and Urdu; `.` for every
  other language, and always for ASCII digits, since a numeric literal in code
  uses `.`). Both are generated from the `languages` table of
  `translations.db`, which gains a `decimal_separator` column.
  `legesher_i18n.numerals` derives the ten digits from the identifier (every
  system is a block of ten consecutive code points), and the package gains
  `get_numeral_system`, `get_decimal_separator` and `get_native_digits`.
- The style-guide validator checks `supports.native_digits` against the
  registry both ways, and that each guide's "Digits:" note shows digits from
  the registry's system. Five languages profile numerals that are not a digit
  block and stay `latn`: Amharic, Japanese, Korean, Sinhala and Chinese.
- `scripts/set_numeral_systems.py` fills the identifiers and separators in a
  working database that predates them. It changes only empty and old values,
  leaves a recorded CLDR identifier alone, and stops before writing on a row
  it cannot fill. The generator refuses a registry with a missing or unknown
  identifier, a separator other than `.` and U+066B, or a separator that is not
  the one its numeral system is written with.

### Changed

- **Error-message translations come only from the language packs.** The
  CPython catalog seed carries the English side only: keys, templates,
  matchers, placeholders and version tiers. With no translations database,
  a locale whose pack carries no messages prints the interpreter's own text.
  A database still wins in a maintainer checkout. [CORE-2630]
- `languages.numeral_system` holds CLDR identifiers. The values it held before
  (`western_arabic`, `arabic_indic`, `devanagari` and others) are replaced.
  Urdu is `arabext`, not Arabic-Indic, and Persian, Burmese and Kannada had no
  value. `scripts/emit_js_client_pack.py` reads the identifier directly instead
  of translating the old values, and refuses one the JavaScript engine does not
  register (today `arab` and `latn`).
- The style guides' "Digits:" notes for the twelve languages with a native
  digit block say that numeric literals may be typed in those digits and are
  read as ASCII 0-9 when the code runs; identifiers keep ASCII digits. The
  Japanese, Korean and Chinese notes say that code uses ASCII 0-9 and that
  fullwidth digits (`１２３`) are not read as numbers, nor are Chinese
  numerals (`一二三`).

### Fixed

- **The message generation lane can finish a real run.**
  `scripts/translate/generate_messages.py` asks for its own output ceiling:
  current models think before they answer, and that thinking counts against
  it. A response cut off at the ceiling or declined is reported by that
  reason, writes nothing, and still counts against the run's budget. The
  prompt asks for sentences in the language's normal orthography, because
  the style guides describe identifiers, and keeps code inside a template
  verbatim. `scripts/add_message_locale.py` refuses a translation that is
  empty where its English template is not, or worded where it is empty.
  [CORE-2028]
- On a Python newer than every tier a pack has, `LanguagePackLoader.load` serves
  that pack's newest tier instead of raising `PackNotFoundError`. On Python 3.15,
  with packs up to 3.14, the 3.14 tier is served. Tiers only grow, so a newer
  interpreter parses every older one. The newest tier is the pack's own, not the
  newest across all packs, and the rule stays within one major version. It is
  logged once per process, at INFO, naming the requested and the served tier.
  The rule never goes downward: a request below a pack's floor raises
  `UnsupportedInterpreterError` naming the floor, where it used to raise a
  `PackNotFoundError` that listed every language.
- The message catalog takes its pack tier from that rule: `load_catalog`
  reads messages from the tier the loader picks for the interpreter's
  version, the pack's newest tier on a Python newer than the pack. A tier
  missing from the middle of a pack is not filled, and nothing is read on the
  next major version. `pack_message_problems` checks a version past the
  newest tier as that tier.

## [0.27.0] - 2026-11-18

### Added

- **A language pack may carry a `messages` section.** The pack schema accepts
  localized error-message templates, nested by implementation and keyed by
  the message key, each with its text and a fingerprint of the English
  template it translates. The loader merges the section per key along the
  `extends` chain, including a section that appears only in a later
  version's file, and exposes it as `LanguagePack.messages`. A pack load
  checks the section's shape only. Whether a well-formed message is usable
  is decided where the catalog is read, so such a message the catalog cannot
  use never makes a pack unloadable. No shipped pack carries the section
  yet, and nothing reads it at run time yet. See `docs/pack-messages.md`.
  [CORE-2630]

### Fixed

- The interpreter-floor identifier gate knows Python 3.14 (Unicode 16.0) and 3.15
  (Unicode 17.0). It used to know one table, the characters CPython 3.13 added
  over 3.10, so a value that needs 3.14 or 3.15 passed in a tier below. There is
  now one measured table per release, and the rule is one rule: a value that
  needs release V fails in any tier whose `python_version_min` is below V. The
  shipped-pack test judges what every tier file resolves to (its own values over
  the ones it inherits) against its declared floor with the gate itself, instead
  of loading the pack, which on an older interpreter skipped exactly the files
  it should have flagged. `interpreter_needed_for_identifier`
  names the release a value needs, and the vocabulary publish gate uses it, so a
  recommended name with a 3.14 or 3.15 character is refused too. No shipped pack
  carries such a character.

## [0.26.0] - 2026-11-18

## [0.25.1] - 2026-11-03

### Fixed

- **The error-message catalog loads with no translations database.**
  `load_catalog` reads the catalog seed that ships with the package when the
  default database is missing, unreadable or carries no message catalog, so
  tracebacks localize their structure and messages from an installed package
  or a fresh clone. Rows in the database still win, and an explicit `db_path`
  is read alone. [CORE-1679]

## [0.25.0] - 2026-11-03

### Changed

- **A v2 database's schema is created in one transaction.** Each statement
  used to commit on its own, so creating a database took ten times longer
  on macOS and seconds on Windows, and a statement that failed left a
  half-built schema behind. A failure now leaves the database empty.

### Fixed

- **The export manifest names its files with forward slashes on every
  platform.** An export run on Windows filed its checksums under keys
  such as `assets\language-packs-card.png`, so the manifest disagreed with
  the card and the push gate about which files it accounted for.

## [0.24.0] - 2026-11-03

### Added

- **A filled-in review template can be imported.** `legesher-i18n
  import-review-file <path> --pull-request <url>` reads one markdown review
  from a merged `legesher/language-packs` pull request into the same review
  bundle every other lane produces, then runs the usual import: quarantine by
  default, screening, the reply. The file is read from git at the commit the
  pull request merged, never from the working tree. `✓` endorses the current word, `Keep` plus a
  note endorses it with the note recorded, a word in `Suggested` with reasoning
  proposes a replacement, a comment alone is commentary, and Notes for Future
  Updates becomes locale-wide commentary. The contributor's identity comes from
  the pull request author; a file whose name or About-you username names
  someone else is refused. So is a file whose pin, boxes, columns or unchanged
  cells differ from the template it was copied from, with every problem named
  by row key or line. Importing the same file from the same pull request twice
  writes nothing the second time. Review sessions from this lane carry
  `method='github'`, a `reference-md/...` kit version, and `after_reveal` on
  every row, so a critique-first review is told apart from a blind-first one.
- **`legesher-i18n check-review-files`** runs the mechanical checks on review
  files with no database and no salt, for a pull-request check or a
  maintainer's machine: the pin, the boxes, the file name against the pull
  request author, and on each suggestion identifier validity at the pinned
  Python version, NFKC stability, the language's script and format-character
  policy, and collisions with the pack's other words, the file's other
  suggestions and live Python names, earlier-tier spellings included. A
  spelling that is an identifier only from Python 3.13 on a row the pack also
  ships for 3.10 to 3.12 is a warning. Templates and known versions are read
  from the base branch (`--base-ref`, default `origin/main`), never from the
  pull request itself. The report names every failing row by its key and shows
  reviewer text only inside code spans. Run it on Python 3.13 or newer: on
  older Unicode tables it refuses to judge a 3.13-only spelling and fails it.
- **Review bundle 1.1** adds a pull-request source (`source.kind
  'github_pull_request'` and `source.path`) and `locale_commentary`. A 1.0
  bundle may use neither, so no existing session id changes.
- **Every pack's `REFERENCE.md` is now its markdown review template.** The
  generator (`scripts/generate_reference_docs.py`) stamps a hidden first line
  pinning the pack version, the Python view, the registry code and BCP 47
  tag and a digest of the pack's version files; the heading and the language
  column name the same versions. Every term row carries a stable key
  (`keywords.True`, `exceptions.valueerror`), the current word, an
  `Applies to` column stating the Python versions the word covers (with the
  earlier word where a later version file overrides it, as Sinhala's ZWJ
  forms do on 3.13+), and empty `Suggested` and `Comments` columns. The
  consent and attestation block, an About you section, Notes for Future
  Updates and a footer pointing reviewers at
  `reviews/<bcp47>/<bcp47>-<github-username>.md` in language-packs
  replace the edit-the-YAML footer. English gets a file too. A dialect pack
  marks the rows it inherits from its base language. `--languages` and
  `--python-version` select packs and the Python view. The regenerate hook
  also fires on a pack `pyproject.toml`, the version index and the
  generator, and `make check-generated` fails on a version bump without a
  regeneration. `legesher_i18n.intake.review_template` reads the hidden line
  back, derives the bundle `kit_version`, and refuses a review pinned to a
  pack version, Python version or locale that does not exist.
- **Swahili (`sw`), Nepali (`ne`), Filipino (`tl`) and Xhosa (`xh`) ship.**
  Each pack is regenerated DB-first from 184 selections made by an idempotent
  backfill (`scripts/translate/backfill_core2477.py`, `_core2478`,
  `_core2479`, `_core2480`): community candidates kept where they are right
  and replaced, with a recorded reason, where they are wrong in sense or form
  or untranslated English. Seeds keep every multi-word value's word
  boundaries (`hitilafu_ya_thamani`); the shipped value is derived from it
  (`hitilafuyathamani`), and the database records the separated form as a
  candidate row and in each rationale. Each language's open calls are flags
  with both sides' candidate rows in the database, and every run checks all
  flag combinations before it writes anything. The Nepali, Filipino and
  Xhosa backfills share the new `scripts/translate/backfill_common.py`.
  The `sw` script policy forbids `q` and `x`; the Nepali registry row's
  `has_case_distinction` is corrected to false; `NON_PACK_SCRIPTS` and
  `BCP47_FALLBACK` are now empty. [CORE-2181]

- **Ukrainian (`uk`) ships.** The pack is regenerated DB-first from 184
  selections made by the new idempotent `scripts/translate/backfill_core1644.py`,
  which keeps the 2025 community candidates where they are right and replaces
  them, with a recorded reason, where they are wrong in sense or form. Four
  calls are flags with both sides' candidate rows already in the database
  (`--apostrophe`, `--def`, `--none`, `--verbs`), so flipping one is a re-run
  and a regen; the run checks the whole target state before it writes
  anything. The script policy forbids the Russian-only ы э ъ ё for `uk`.
  [CORE-1644]

- **Same-script leakage is a blocking gate.** The script gate cannot see a
  Russian letter in a Ukrainian value, because both are Cyrillic.
  `ScriptPolicy.forbidden_letters` (matched after NFC) is refused by
  `set_selected` and `set_selected_vocabulary`, by the exporter's selection
  load, and by the strict audit's new `forbidden-letter` check, vocabulary
  sections included. New-pack packaging now takes language names from
  `languages.json` (the 26-language map it replaced fell back to the
  upper-cased code), generates the shipped `pyproject.toml` shape, whose
  git-root-relative release paths keep a new pack's first release from
  rewriting the root `pyproject.toml`, and starts the pack changelog under
  `## [Unreleased]` instead of a pre-dated release. Tests pin the pyproject
  template to the most common shipped shape. [CORE-1644]

- **The translations schema v2 has a reference again, and it cannot go
  stale.** `docs/schema-v2-reference.md` describes every table, column,
  index, trigger and view in `schema_v2.sql`. It is generated: the structure
  is parsed from the SQL (and checked against SQLite's own reading of it),
  and every description comes from the new `schema_v2.descriptions.yml`.
  The generator refuses, naming the offender, when the two disagree: a table,
  column, view, trigger or enumerated value with no description, a
  description of something the SQL no longer has, or prose comments in the
  SQL. `make generate-schema-reference` regenerates the page, a pre-commit
  hook runs it when the schema changes, and `make check-generated` fails
  when the committed page is stale, without needing a database. The page
  covers v2 only; the v1 pack database (`schema.py`) is out of its scope.
  [CORE-2232]

- **The 2026-08-18 audit's corpus repairs are a committed, idempotent
  ritual.** New `scripts/repair_v2_audit_findings.py` supersedes the
  audit's v2 defects with provenance and never edits them: the nine starred
  `except*` mirrors (da/de/fi/hi/mk/pt/ru/te/th) whose star-less
  migration-era options could never become canon-eligible, and the five
  corrected selections (th `pow`/`global`, hu `classmethod`, tr `globals`,
  ms `locals`) whose canon rows still ratified the junk values. Canon
  replacement is wholesale delete-and-insert at the `experimental` rung
  with the v1 decision timestamp preserved, and the run then backfills
  `option_validations.min_interpreter_ok` corpus-wide: the migrated rows
  carried the schema default, a stamp rather than a verdict, and now carry the
  computed answer at the current validator version, after a zero-drift
  recomputation of every stored verdict. Every surface it writes is read
  from v1 at run time; `--dry-run` executes the whole run, verification
  included, against a throwaway copy. Run on 2026-09-22 against the
  durable database's file, the repair closed the v1↔v2 canon delta at
  9,452 = 9,452 and left 18 options honestly reading
  `min_interpreter_ok = 0` (17 si U+200D, 1 ja U+30FB); the durable copy
  itself takes the repair when the data repository merges the result.
  Options are minted unscoped, exactly as the migration mints them, so a
  rebuild from current v1 reproduces the repaired rows' public option ids;
  on a rebuild the script lifts the five corrections to `experimental` and
  fills `min_interpreter_ok`. It is a step of the corpus publish runbook's
  rebuild sequence and runs on CPython 3.13 or later. The canon export maps
  its `decided_by`, and the v1 star-fix decider a rebuild carries, to the
  `automated` role, so the repaired rows publish.
  [CORE-1973] [CORE-1972]

- **The intake gates now run the invisible-character net, and canon reads
  the verdict.** The pack layer has refused forbidden format and
  Default_Ignorable characters since CORE-1591; the contribution path now
  applies the same policy-aware check — the same `script_policy` allowlist,
  so Persian/Urdu ZWNJ and Sinhala ZWJ still pass where those orthographies
  require them — to every new surface a review bundle submits. A payload
  like U+034F, a Hangul filler, a variation selector or a tatweel is
  invisible yet identifier-valid, NFKC-stable and script-consistent, so
  every prior mechanical gate read it as clean. The verdict persists as
  `option_validations.format_chars_clean`, mechanical cleanliness (and with
  it the trusted-rung fast path) requires it, and canon selection refuses
  any option that fails the scan — or was never scanned: a carried-forward
  database is upgraded in place, with the verdict computed by running the
  real check over every stored surface, never stamped. [CORE-2029]

- **A corpus rebuild can no longer silently lose the intake layer.** The
  community writes straight into v2 — most screened community options exist
  in no v1 table — so a rebuild from v1 used to drop their options,
  provenance, validations, endorsements, contributors, sessions, commentary
  and every `option_screenings` clearing decision, and regress every canon
  selection to the `machine` rung, all with no error anywhere. New
  `scripts/carry_forward_screenings.py` carries the whole intake layer from
  the previous database into a fresh build: community options travel with
  their full closure, concept ids are remapped through slugs (integer ids
  renumber across rebuilds), and verdict rows keep their original ids
  because the latest row per option IS the verdict. It refuses rather than
  papers over — a screening-schema version mismatch (fingerprinted
  transitively over the verdict-reading DDL), a contributor-salt mismatch, a
  screened option absent from both the rebuild and the carried set, a
  conflicting target history, a canon-selected option with quarantine
  history to replay, and a source table with no carry policy all stop the
  run — and a re-run is a reported no-op, with source-side verdict deltas
  carried incrementally. The corpus publish runbook's build step is now the
  full rebuild-integrity sequence: move the superseded build aside (and
  refuse to overwrite it on a retry), rebuild from v1, upgrade a scratch
  copy of the durable database and carry the intake layer from it, re-run
  `correct_canon_review_rung.py`, and verify counts against the durable
  copy before anything is exported.

- **The language-packs dataset splits into four configs.** `pl_terminology`
  carries the programming language's own terminology — every term, symbol
  name, variable convention and error-message template, each with the set of
  target versions it is valid for — with no natural language in it. `packs`
  carries per-(language × target) state: the pack's own semver and its
  maturity tier. `vocabulary` reduces to the renderings, and `locales` to
  natural-language identity. Gaps become queryable: a `pl_terminology` entry
  with no matching `vocabulary` row for a language is a gap in that pack,
  stated by the data. The per-version JSON mirrors are replaced by one
  loadable `json/<language>/<target>.json` per pairing — the translations
  alone, with the pack's version and the range it covers.

- **Language packs can now say what a symbol is called, and which short
  variable names a language's programmers actually type.** Two new pack
  sections: `symbols` maps a stable slug to the name speakers use for a mark
  (`colon` → "dos puntos", `underscore` → "guion bajo"), and
  `variable_conventions` maps a variable *role* to the idiomatic short name
  for it (`loop_index` → `i`, `throwaway` → `_`). Teaching text and error
  messages need both, and neither is derivable from a rule — which is exactly
  why they belong in the packs rather than the style guides, where the README
  had been pointing all along.

  The two sections validate differently because they hold different things. A
  symbol name is prose: it has spaces, it is never executed, and the identifier
  gate would reject every correct value; what it must be is unpadded, free of
  control characters, and short enough to be a name rather than a definition. A
  variable convention is a real identifier someone types into their own code,
  so it takes the full PEP 3131 gate plus rules a translation does not: no
  character that only became identifier-legal in CPython 3.13 (a recommended
  name has no version overlay to be tiered into), stable under Unicode
  normalization (Python NFKC-folds identifiers at parse time, so a fullwidth
  `ｉ` would silently bind `i`; the Thai SARA-AM allowance the term gates
  apply carries over unchanged), no soft-keyword star (the trailing `*` is a
  term-section device, and refusing it keeps the literal `except*` out of a
  partition whose pack loader rejects it), not a Python keyword, and not a
  surface this pack already translates a term to — the engine would rewrite
  it, and the variable would not survive translation. One function is the
  authority for both regimes, called from the schema layer, the strict
  validator, the database write boundary, the exporter and the generation
  script, and a regression suite asserts the database gate and pack-load
  return the same verdict value by value, so no two layers can disagree
  about what is publishable.

  Both sections are optional and all-or-nothing. A language with no vocabulary
  exports exactly as it did before, so the 51 shipped packs are untouched and
  vocabulary can be filled one language at a time; a section that is present
  but incomplete is skipped with a warning rather than emitted half-filled,
  because a pack carrying 20 of 33 symbol names would put English fallbacks
  inside localized teaching text with nothing to signal it.

  The canonical inventory — 33 symbols, 15 variable roles, their glyphs and
  their English values — is code rather than data, for the same reason the term
  inventory is: it is identical in every language. English is seeded from it
  and never generated. The other 50 locales come from a linguist-framed prompt
  that asks what speakers *say* rather than for a calque of the English name,
  and that tells the model outright that `i` is usually the right answer for a
  loop counter — the interesting finding is which roles a language genuinely
  renames, and a response that renames all fifteen describes no real codebase.
  Generated values enter at the experimental tier, where the packs already sit.

  Nothing was removed from any style guide: across all 61 guide files there was
  no vocabulary-shaped key to remove.

- **The language canon publishes as its own dataset.** `legesher/language-canon`
  carries 9,375 terminology decisions across 51 languages — which rendering was
  selected for each programming concept in each language, and how much review
  stands behind that choice. It completes a three-artifact split that the names
  had been blurring: the corpus is the evidence, the canon is the decision, and
  the packs are what ships. Until now "canon" was doing double duty as a second
  name for the packs dataset.

  Two configs. `canon` carries one row per decision (`concept`, `locale`,
  `option_uid`, `surface_form`, `status`, `identity_ok`, `decided_by`,
  `decided_at`); `locales` carries one row per language with its identity and
  its ladder state, so a reader can see how far along a language is without
  downloading the whole thing. Language attributes live only in `locales` and
  `canon` joins on `locale` — deliberately unlike the packs dataset, where the
  same attributes are repeated across 46,512 rows.

  The dataset is published early and says so. Rows sit at `machine` or
  `experimental` and climb to `reviewed` and `official` as native review lands;
  the card states plainly that nothing has reached `reviewed`, that 32
  renderings have had input from a single native speaker, and that what moves a
  rendering up the ladder is still being defined. `status` and `decided_by`
  answer different questions on purpose — how much review, and who decided — so
  one reviewer becomes visible without promoting anything. Row rung is not pack
  tier, and the card says that too.

  Three exclusions, each deliberate: JavaScript-scoped selections (unreviewed
  draft terminology, and the same set the pack exporter already drops), the six
  Ukrainian showcase rows that have no pack behind them, and the raw
  `decided_by` values, which are published as a role because the column carries
  internal issue keys and contributor handles in the clear. `decision_reason`,
  `source_file` and `source_revision` are withheld this revision — the first
  needs a controlled vocabulary, and the other two name files that do not exist.
  [CORE-1985]
- **Community submissions now pass an automated moderation gate at intake.**
  No community rendering goes live unscreened: on top of the mechanical
  validator suite the importer already runs, a new safety stage screens every
  newly-minted option for bidi/invisible-character injection, homoglyph and
  confusable-skeleton spoofing (of English keywords and of established words
  in the same locale), per-locale offensive-term wordlists (word-boundary
  aware; lists live in the private data home), spam heuristics, and
  per-contributor rate limits. Findings escalate to a human — the gate never
  auto-rejects. Contributors whose maintainer-verified rung meets the
  fast-path bar have clean options released immediately; everyone else stays
  quarantined for the import ritual exactly as before. Verdicts land in the
  same auditable `option_screenings` trail the interim ritual writes (as
  `auto-gate-v1`), so rankings, reviewer views and the corpus export needed
  no schema change. A model screen is a pluggable linguist-review hook; the
  default is offline and blocks nothing. New `rescreen-flagged` command pulls
  visible community options with open flags back behind the screen, and
  `quarantine-queue` now lists escalations first, then higher submitter
  rungs. Three policy knobs ship as configuration with conservative
  defaults: quarantine fully hidden, screening verdicts private (an opt-in
  flag exports a sanitized trail), escalations to maintainers plus certified
  reviewers. [CORE-1797]

### Fixed

- **`import-issue` matches the issue URL whole.** A trailing newline after the
  issue number is now refused, as anything else after it already was.

- **The example program in every pack's `REFERENCE.md` now round-trips
  through its pack.** Twelve of the hand-written example identifiers were
  also a word of their language's pack, so three examples did not parse (a
  variable named with the word for `yield` in Greek, for `False` in Dutch
  and Chinese) and nine shadowed a builtin or an exception name (`EOFError`
  in Arabic, Hindi, Norwegian, Swedish and Turkish; `OSError` in Hungarian
  and Korean; `enumerate` in Bengali and Burmese). Each has a plain
  replacement that is not a pack word, and the twelve templates are
  regenerated. The contract test now reverse-translates every example
  through its pack and compiles it, and refuses an example identifier that
  equals any word of the pack once both are NFKC-normalised, as Python
  compares names.

- **Review issues from the live language-packs form now import, and a
  chosen display name is recorded.** The issue parser did not know the
  form's optional "Your language, if you chose Other" field, so it read that
  section as part of the language answer and refused every submission for
  having no locale code. It now knows that field and reads the "Your display
  name, if you chose one" input. A contributor who picks display-name credit gets
  `credit_preference = 'name'` with the name stored in NFC. A name box left
  blank, or holding only invisible characters such as a lone zero-width
  joiner, records the contributor as anonymous and leaves a parse note asking
  the maintainer to check the contribute inbox or ask in the reply. A test
  now compares the parser's field order with a dated copy of the live form
  under `tests/fixtures/issue_forms/`; refresh that copy when the form changes.

- **`nb` and `fil` renderings are no longer default-denied as
  script-inconsistent.** The v2 reference layer names these languages by
  their BCP 47 subtags while the script-policy tables are keyed by pack id
  and v1 code (`no`, `tl`), so both the intake path and any recomputation
  resolved NO policy for them and refused every rendering's script, a
  misclassification of the locale rather than a verdict about the word
  (290 stored verdicts disagreed with recomputation for exactly this
  reason). `surface_validation` now carries the subtag-to-policy aliases,
  applied to both the script allowlist and the format-char allowlist.
  [CORE-1973]

- **Five renderings that were never translations are replaced** — th `pow`
  and th `global` carried prompt residue (one literally read "this symbol
  will be translated into Thai"), and hu `classmethod`, tr `globals`, ms
  `locals` were untranslated English carrying an article
  (`the_classmethod`, `theglobalvariables`, `thelocalvariables`). The new
  values follow each pack's existing conventions (tr `globals` mirrors
  `locals`=`yereldeğişkenler`; ms `locals` mirrors
  `globals`=`pembolehubahsejagat`) and are recorded as pending native
  review. Breaking for code that used the old identifiers.

- **Every shipped pack now declares `Apache-2.0` in its own
  `metadata.license`.** All 255 pack files said `MIT`, contradicting the
  distribution that ships them: the monorepo `LICENSE`, `libs/i18n`'s
  `pyproject.toml`, and all 51 per-pack `pyproject.toml` files have declared
  `Apache-2.0` throughout. The stale field was the only thing saying otherwise,
  and it was about to become a second, conflicting public licence claim next to
  the canon dataset card. Nothing was relicensed — the packaging metadata is
  unchanged, and the pack exporter already defaulted new packs to `Apache-2.0`;
  only the in-file field was out of date. A test now pins the two claims
  together so they cannot drift apart again. [CORE-1043]

- **The canon packs dataset card no longer cites internal issue keys.** The
  Maturity section closed its promotion-criteria sentence with one, and the
  licence-disagreement note carried another. Both are read outside the
  project, where an issue key resolves to nothing; the sentences say what they
  said without them. A test now asserts the rule across every file the packs
  export writes — card, manifest, the resolved JSON packs and both Parquet
  files — matching the guard already standing over the corpus export.
  [CORE-1905]

### Changed

- **`schema_v2.sql` is now structure only.** Its comments (794 in all: 719
  on their own lines, 75 at the ends of code lines) moved into
  `schema_v2.descriptions.yml`, leaving only a 12-line header and the section
  banners, and the file shrank from 2001 to 1312 lines. The prose kept its wording apart from punctuation (dashes became
  colons, commas and full stops) and a few deliberate rewrites: the header's
  stale claim that v2 supersedes v1 is corrected, the `source` value table
  became a described value list, and personal references were removed. The DDL is unchanged: every
  object's comment-stripped definition is identical, and so is the
  carry-forward screening fingerprint, so existing databases need nothing.
  [CORE-2232]

- **Full-code translation stopped leaking model calls.** The batch
  identifier path is restored end-to-end: context-carrying batches now go
  through `PromptBuilder.build_identifier_prompt(identifiers=[...])` /
  `build_text_prompt(texts=[...])` as one API round-trip per batch instead
  of one call per identifier. The response cache keys on a hash of the
  translation context instead of being bypassed whenever context is
  present, so repeat runs with identical context hit the cache. The
  Anthropic provider sends the static system prompt with `cache_control`
  so provider-side prompt caching applies, and cache reads/writes appear
  in its usage accounting. [CORE-1805]

- **The model-provider layer is one layer now.** The generation pipeline's
  Claude model delegates to the translation API's Anthropic provider, so one
  Anthropic client, one retry loop, and one JSON parser serve both surfaces.
  `PromptBuilder` is the sole prompt source — HF/tiny-aya generations now
  receive the same style-guide-aware prompts as every other model, and the
  inline legacy prompts are deleted. Language names derive from
  `languages.json` alone (the three drifting in-code copies are gone). The
  Anthropic model ID is configurable via `LEGESHER_ANTHROPIC_MODEL`, and the
  generation pipeline prices calls through the operator-supplied rates
  configuration instead of hardcoded constants. A PromptBuilder failure is
  loud: providers warn and flag results with `prompt_source`, and the
  generation pipeline refuses to run without style-guide-aware prompts.
  [CORE-1804]

- **The published corpus dataset card is now about the corpus, and nothing
  else.** It opens with a banner image and says plainly that this is a
  growing, append-only dataset — a snapshot of the evidence to date, not a
  finished vocabulary. Sections run orientation first, then provenance, then
  posture: what this corpus is, languages, configs, where each rendering came
  from, then upstream projects / Legesher-produced renderings / community
  contributions / machine-generated renderings, then licence and privacy. The
  four provenance sections used to be nested under the licence heading, which
  buried the substance of the corpus under a legal one; they now read as one
  argument, that upstream, Legesher and the models all *propose* while only
  community endorsements *attest*, and that the quality signal is the
  `options`→`endorsements` join rather than the `sources` column.

  Configs is a table. The locale list is a flowing `` `tag` Name `` list
  rather than a table, because a markdown table must carry a header row and
  every column held the same thing — the header was either repeated labels or
  an empty band. It also reflows on a phone instead of forcing a horizontal
  scrollbar.

  Two long-form commitments moved off the card into companions it links, both
  shipped by the exporter and both on the push allowlist: `NOTICE` for the
  upstream licence text (retention is preserved — the text moved, it did not
  go) and `PRIVACY.md` for the privacy posture, which had grown to restate
  what the community section already said.

  Gone: the private-first banner, the corpus/canon split, and the
  derived-counts section. The canon is documented where the canon lives, and
  the count rule now rides on the `endorsements` config where a consumer would
  look for it.

  **No published file cites an internal ticket.** These are read outside the
  project, where a bare issue key is an unresolvable reference; a test asserts
  it across the card and both companions. [CORE-1904]

## [0.23.0] - 2026-08-16

### Added

- **The intake write path: reviewer submissions become corpus rows
  (CORE-1688).** Two new commands feed one six-stage verification pipeline —
  `legesher-i18n import-review-bundle <file>` for canonical review-bundle
  files, and `legesher-i18n import-issue <url>` for the existing
  `language_pack_review` issue form's ✅/❓/🤔 notation. Schema and semantic
  failures return the bundle with an actionable report; mechanical validator
  failures ingest as canon-ineligible evidence without dropping the session;
  quality signals only ever warn — no stage compares a human submission
  against model output. Re-importing the same submission is a no-op
  (content-addressed session uids). The bundle wire contract ships as a repo
  artifact (`legesher_i18n/intake/bundle_schema.json`). Consent is recorded
  at identity minting (notice version + date); a submission without consent
  asserted ingests as evidence but mints no identity. The withdrawal
  tombstone rule from the contributor-withdrawal runbook is enforced from the
  first import: a bundle predating a withdrawal writes evidence with no
  identity column, one postdating it halts for a human — and a halted import
  posts no reply at all, because every sentence available to say there would
  disclose the withdrawal on the contributor's own public issue.

  A submission is treated as untrusted throughout. The GitHub issue the reply
  is posted to is named by the maintainer (`--reply-to`, or the URL given to
  `import-issue`) and validated, never read from submission content. A
  bundle's `claimed_rung` sets a contributor's rung only when that contributor
  first appears, so a submission cannot promote someone else and double the
  weight of their endorsements. Recorded consent is written forward only: a
  stored credit preference — `oss-pre-notice` included — is never rewritten by
  an import, because changing it is a maintainer action. A structurally
  invalid bundle writes nothing, not even a `contributors` row. Imports refuse
  the public development salt, and refuse a salt whose fingerprint disagrees
  with the target database's `build_meta`.
- **Quarantine-by-default for community submissions (CORE-1828).** Every
  option a community submission creates lands with an auditable `quarantined`
  screening verdict: invisible to standings, rankings, the second-endorsement
  queue and terminology export, refused by the canon gate, and held out of
  the corpus export (counted in the export reconciliation ledger). Clearing
  is a distinct, attributed maintainer act — `legesher-i18n clear-option
  <uid> --verdict cleared --by <you>` — and `legesher-i18n quarantine-queue`
  is the triage lens. The interim ritual (the maintainer is the screen until
  CORE-1797's automated gate ships) is documented in
  `docs/intake-moderation-runbook.md`, and every import run ends with a push to
  the durable data home.
- `LanguagePackLoader.list_available_versions(target)` — the pack version
  index: the union of `X.Y` pack files across every discovered pack, so
  callers can derive the set of supported Python versions instead of
  keeping a parallel list by hand. Validated against the loader's own
  version grammar, so the index can never offer a name `load()` refuses.
  [CORE-1806]
- `LanguagePackLoader.refresh_discovery()` — drops the pack-discovery cache
  while keeping already-parsed packs. Discovery is what goes stale when a
  pack is installed mid-process; `clear_cache()` remains the heavier hammer
  for when pack *content* may have changed on disk. [CORE-1806]
- **Pre-notice consent is recorded rather than left blank (CORE-1780).**
  Everyone in the v1 data contributed before `CONTRIBUTOR_PRIVACY.md` existed,
  so `consent_version` now reads `oss-pre-notice` for them, dated to their
  earliest recorded work. It is not a signature and grants nothing: they keep
  `credit_preference = 'anonymous'` and withdrawal applies identically. Notice
  1.0 is forward-looking. `unresolved:` keys stay blank, since one label
  standing for two people records nobody's consent.
- **Contributor withdrawal path (CORE-1780).** A contributor may ask to be
  forgotten, and the request is now honourable: `migrate_to_v2.py` gains a
  `Withdrawn` marker that replaces a person's identity entry in the
  contributor identity map (held in the private data home since CORE-1794),
  carrying their opaque contributor id instead of
  the username it was minted from. Their endorsements survive; the identity
  cannot be re-created by a rebuild. `--publish` refuses a withdrawn id the
  corpus has never published, and refuses a person half-converted across two v1
  labels.
- **`CONTRIBUTOR_PRIVACY.md`** — the versioned notice contributors agree to,
  recorded against `contributor_identities.consent_version`.
- **`docs/contributor-withdrawal-runbook.md`** — the operator procedure, the
  verification queries, and the rule a future review-bundle importer must
  follow.
- **Style guides carry word-formation rules, and they reach the prompt
  (CORE-1706).** New optional `naming.word_formation` field — a list of rules
  for how terms are *coined* in a language (compounding, clipping, which roots
  stay distinct), as opposed to `naming.case_substitute`, which is about how a
  caseless script stands in for PEP 8 casing. Declared in `_schema.json`,
  documented in the style-guide field reference, sketched in `_template.yml`,
  and rendered into the translation prompt's Naming Conventions section by
  `PromptBuilder._format_naming_rules`. Rules only — the vocabulary they shape
  lives in the packs.

  First user is the **si guide, now 0.2.0**, harvested from the first
  native-speaker review of the Sinhala pack: four word-formation rules (verb
  keywords built as root + කරන්න clip to the bare root only where the root
  keeps the action sense; X-error / X-warning modifiers are subject nouns, not
  past participles; error / exception / warning keep three distinct roots,
  mirroring Python's hierarchy; established full forms beat invented clippings
  for rare coined terms) plus two `script.constraints` profile lines — the
  spaceless-compound garden-path risk, and the SOV/postpositional word-order
  profile, which is per-construct rather than blanket and flags grammar-aware
  reordering as a research horizon, not a pack-fixable issue.

- **Identity-translation marker populated and surfaced (CORE-1355).** The
  v1→v2 migration now sets `canon_selections.identity_ok` wherever the
  canon surface equals the concept's English term (NFKC + casefold — the
  shared rule is `is_identity_translation` in `schema_v2.py`), and reports
  the count in its ledger. A new `canon_coverage` view splits coverage
  into translated terms vs deliberate cognates so cognates are never
  counted as gaps. `find_untranslated.py` reports allowlisted cognates as
  their own summary class and gains `--check-db`, which drift-checks the
  intentional-loanword allowlist against the corpus DB's selected
  translations (one policy, two layers); drift blocks even under
  `--warn-only`, and the pre-commit hook now runs it.

- **Term-screening sweep + release gate (CORE-401).** Every translated
  term across all pack sections is screened for profanity, slurs, and
  unfortunate readings using the linguist framing
  (`scripts/translate/prompts/term_screening_prompt.md`); per-language
  findings live in `reports/term-screening/<lang>.yml`. The
  `screen_terms.py --gate` step is mechanical and blocking: an unscreened
  language, a report whose coverage digest no longer matches the pack
  surface (i.e. the pack changed since the screen), or an untriaged flag
  all fail — so every new pack on the way to 103 is screened at birth.
  Flags are triaged in `scripts/translate/term_screening_triage.yml`
  (fixed at the DB layer, or accepted with rationale) and route to native
  review; the screen never rewrites translations.

- **Showcase example transpile gate (CORE-1403).**
  `scripts/validate_showcase_examples.py` verifies every preview repository
  showcase `hello_world.py` against its shipped Python pack: the example
  must reverse-translate to canonical English through the engine
  (`create_translator_from_language_pack` + `reverse()`, the GitFilter
  construction) and the result must `ast.parse`. Any regressed language
  exits non-zero. Examples root resolves from `--examples-root`, then
  `LEGESHER_PREVIEW_ROOT`, then the sibling preview repository
  checkout; contributors without the checkout are never blocked (the
  pre-commit hook `validate-showcase-examples` runs
  `--skip-if-missing --quiet` on pack-file changes). Coverage gaps —
  examples without a pack, packs without an example — report as
  warnings, with `--strict-coverage` promoting missing examples to
  failures.

- **"Packs are data, not code" contract enforcement (CORE-1453).** New
  `legesher_i18n.data_contract` module and
  `enforce_data_contract` gate (pre-commit hook
  `enforce-pack-data-contract`): pack files are refused when they exceed a
  1 MiB size cap, carry YAML tags or anchors/aliases, declare top-level
  keys outside the pack schema, or hold non-http(s) URLs in metadata; the
  merged pack must round-trip render↔execute byte-identically (Python
  soft-keyword divergence exempt). The pack schema now fails closed on
  unknown keys (`extra="forbid"`), pack metadata gains a
  `review_status` trust tier (`experimental`/`reviewed`/`official`,
  default `experimental`), and `LanguagePackLoader.load(strict=True)`
  warns when loading any pack below `official`.

- **Localized error-message catalog goes live (CORE-1679).** The messages
  partition (`message_templates` / `message_translations` /
  `message_endorsements`) — shipped DEFERRED/inert with schema v2 — is now
  active in the operational `translations.db`.
  `scripts/activate_messages_partition.py` applies the partition's DDL read
  back verbatim from `schema_v2.sql` (idempotent, additive-only), and the
  database now carries a seeded CPython catalog: 55 templates (SyntaxError,
  NameError, TypeError, AttributeError, Import/ModuleNotFound, Index/Key,
  ValueError, ZeroDivision, Indentation/Tab, FileNotFound, Recursion,
  UnboundLocal, StopIteration, KeyboardInterrupt, AssertionError families
  plus the traceback structural strings) with anchored, named-group matchers
  and version-tiered rewordings (`version_added`/`version_removed`; the 3.11
  UnboundLocalError rewording and 3.12 suggestion messages are separate
  rows), fully translated into Spanish and Arabic at `status='machine'` (110
  translations, review-gated per the pack-correction policy). The seeder
  gained matcher discipline (compile + anchoring + group/placeholder parity +
  round-trip against the template's own example) and per-template version
  tiers. New read API `legesher_i18n.messages.load_catalog(locale,
  python_version)` returns compiled, SQLite-free rules with English fallback
  and graceful degradation on databases without the partition;
  `match_message` renders a localized message with slot values preserved.
  The messages track stays excluded from the HF corpus one-way door;
  publishing message translations remains gated on content-addressed keys.
  Message matching is safe by construction: `match_message` takes an
  exception-type scope (`key_prefix`), unscoped calls exclude catch-all
  rules (`KeyError.key`), rule order is contractual (`ORDER BY id`, seed
  order, more-specific suggestion rules first), and `load_catalog` opens
  the database read-only (a missing path returns an empty catalog instead
  of creating a stray file). Known v2-cutover gap, made loud:
  `migrate_to_v2.py` does not carry message rows into a v2 build — it now
  refuses a source carrying them unless
  `--acknowledge-message-rows-not-migrated` is passed (the v2 build is then
  re-seeded via `seed_message_templates.py`).
- **Publish-build hardening for the HF corpus (CORE-1312).** The v1→v2
  migration is target-aware: concepts dedupe by slug across programming
  languages (python `break` + javascript `break` = one concept, per-PL
  `terms` rows), canon selections carry their term's PL scope, python
  `type`'s builtin/soft-keyword duality splits into two concepts with the
  second `terms` row as `export_role='secondary'`, and
  `concepts.definition_en` seeds from the context briefs' Quick Summary
  instead of publishing `TODO:` placeholders (ledger reports
  `definitions_seeded` / `definitions_todo`). The corpus push gained four
  in-code gates (governance approval, intended-target confirmation,
  `build_meta` publish/salt-fingerprint provenance, Hub-auth preflight), an
  upload allowlist so only exporter-written files reach the Hub, and
  `NEVER_EXPORT` now declares the whole review-intake layer plus
  `option_flags`/`build_meta` by name. Operator flow documented in
  `docs/corpus-publish-runbook.md`.
- **Client-shape pack emitter for JavaScript-target locales (CORE-1371).**
  `scripts/emit_js_client_pack.py` renders the canonical selections into the
  `@legesher/core` `LanguagePack` TypeScript shape for vendoring into
  the JavaScript engine repository (`packages/packs/src/packs/<locale>.ts`). Registry-driven
  metadata (bcp47 locale, direction, DB numeral-system vocabulary mapped to
  the CLDR numbering-system id, `languages.status` as stability); fail-loud
  completeness — a partial pack is never emitted (CORE-1400 rule 4);
  deterministic output (alphabetical, timestamp-free, source commit pinned
  in the DO-NOT-EDIT header) so the same DB state emits byte-identical
  artifacts.
- **Arabic translations for the JavaScript (JEJ) surface (CORE-1371).**
  All 62 terms (17 keywords / 16 builtins / 29 members) curated in a
  linguist-framed run over the Tier-1 context briefs, the JS Target Guide,
  and the `ar` style-guide chain, recorded to `translations.db` with full
  provenance (`source='claude_agent'`, per-term `model_rationale`) and
  selected through the CORE-1400 publish gate. Bare-form (unvocalized)
  convention throughout; 11 keywords pre-seeded from the shipped Python
  `ar` pack; underscore compounds per the target GUIDE. The recording
  script (`scripts/record_js_ar_terms.py`) carries the curation table and
  pre-write gates (Arabic-block charset, no tatweel/ZWJ/ZWNJ, NFC/NFKC
  fixed points, identifier validity, in-partition uniqueness), so the DB
  delta is reproducible.

- **Target-aware pipeline + JavaScript term seeding (CORE-1371 prep).**
  `scripts/seed_js_terms.py` seeds the 62-term JEJ inventory from
  `context/javascript/index.json` into the `terms` table with target-neutral
  categories (`keyword`/`builtin`/`member` — added to `TermCategory` and
  `TERM_TYPE_YAML_SECTIONS`, where `member` maps to the CORE-1582 `members`
  section). Split validated (17/16/29) before any write; re-seeding refused;
  `--dry-run` supported; python rows untouched. `PipelineConfig.target` +
  `run_pipeline.py --target`: non-python targets source their inventory from
  the seeded DB and fail loud when unseeded, `ClaudeModel` threads the
  target into the `PromptBuilder` (Target Guide + JS rules reach generation
  prompts), and the DB write uses the seeded row's category instead of the
  python classifier. Python behavior byte-unchanged.
- **`members` partition in the MLCP pack schema (CORE-1582).** First-class
  extended-optional field for member/property-name translations — labels
  bounded by their receiver, for member-bearing targets such as JavaScript.
  `LanguagePackSchema.members` rides the shared mapping validator and every
  strict safety check via `_TRANSLATION_SECTIONS`; the duplicate audit
  enforces in-partition uniqueness (`member_duplicates`) while the
  cross-section collision pass deliberately excludes members — cross-partition
  homonyms are an intended feature there, the receiver disambiguates.
  `LanguagePack.members` loads, merges through `extends` inheritance, and
  reports in `repr`; the audit seam reads members tolerantly
  (`getattr(..., {})`) so pack-like stubs and pre-field packs audit as empty.
  Python packs are byte-unchanged.
- **`of` + `log` context briefs — the corpus follows the CORE-1571 surface
  widening (60 → 62).** Two new Tier-1 briefs in `context/javascript/`,
  authored in the linguist-not-translator framing with their `reference.md`
  citations (§ For-Of Loops; § Logs & Assertions › Logging). `of.md` centers
  the in/of distinctness constraint — Python spells value-iteration with
  "in," JavaScript's `in` is key presence, and the two words share the
  collision-gated keywords partition, so the pair must be chosen jointly.
  `log.md` centers the record/write sense against the logarithm and
  print-machine pulls, with qualified-binding guidance (one word may serve
  `console.log` and `Math.log`; the receiver disambiguates, as in English).
  `index.json` gains both entries (total 62, target note re-anchored to the
  Legesher-owned surface @ `c1deb12`), and the corpus README's counts, term
  lists, and held-terms section move to the post-widening truth — the held
  list is now the remaining `console.*` family pending CORE-1609 Q1.
- **JavaScript target profile + GUIDE wired into the PromptBuilder
  (CORE-1608).** The JS-critical slice of the CORE-1503 target-profile
  system. `spec/targets/javascript/profile.json` carries the machine-readable
  target facts — version grammar `^es\d{4}$`, the keywords/builtins/members
  partitions, identifier grammar including Arabic script, contextual
  keywords — with the prompt-consumed rule strings under `prompt_rules`;
  `GUIDE.md` carries the prose the rules can't (members are property names,
  camelCase preservation, `$`/`_` handling, the bare-form Arabic convention)
  and renders into the system prompt as a "Target Guide" section between the
  style guide and the critical rules. The new `TargetProfileLoader` mirrors
  `StyleGuideLoader`'s directory convention and fails loud on an unreadable
  profile; `PromptBuilder(target=...)` performs pure data substitution, with
  the python default pinned byte-identical by test and verified old-vs-new
  at 154/154 prompt pairs across all 51 languages.
- **Safe pack regeneration: canonical selection rule + exporter rework +
  verification gate (CORE-1400).** Full pack regeneration from
  `translations.db` is now safe. A documented selection rule
  (`legesher_i18n/selection.py`, `docs/translation-selection.md`) decides the
  canonical value per (term, language): a validity gate (PEP 3131 identifier
  check with the `except*` soft-keyword allowance) that dirty candidates can
  never pass, a shipped-pack anchor, then a source-trust order with
  deterministic tiebreaks. `set_selected` enforces the gate at the write
  boundary, and `backfill_core1400.py` completed the selection layer for all
  51 packs (9,384 slots, zero conflicts) — including the dual-slot `type`
  term (3.10 builtin vs 3.12 soft keyword, now two term rows under
  `UNIQUE(name, programming_language, category)`) and the `en` identity rows
  for `self`/`cls`/`except*`. The YAML exporter now reads ONLY
  `selected_translations`, rewrites sections authoritatively (add / remove /
  relocate), preserves `reserved_words`, headers, metadata, and key order,
  applies the CORE-1521 interpreter-floor tiering (Sinhala ZWJ), refuses to
  emit partial packs, and is YAML-only by default (packaging files are
  created only when missing — no more `[tool.uv.sources]` overrides or
  version resets). `scripts/verify_pack_regen.py` is the standing gate: it
  regenerates all 51 packs into a sentinel-stamped scratch tree and
  classifies every difference against the shipped packs — including
  `not_regenerated` (an export that silently produced nothing),
  `export_failed`, `not_compared`/`unexpected_pack` (coverage asserted
  against the `languages.json` matrix, both directions), `unknown_section`,
  and informational `comment_lost`; current result is 0 blocking
  differences across 255 of 255 expected files. ⚠️ **Behavior changes:**
  `get_or_create_term` is category-aware and now RAISES `ValueError` on an
  ambiguous name (e.g. `type`) with no resolving category — pass `category=`
  or `allow_duplicate_name=True`; `get_term_by_name` /
  `get_translations_for_term` / `get_selected_by_name` gained a `category`
  kwarg to address dual-slot names; `export_all_languages` now raises
  `BulkExportError` at end of run (after completing healthy languages)
  where it previously logged and returned a partial dict, with
  data-integrity failures (`IncompleteSelectionError`,
  `CorruptSelectionError`, `UnparseablePackError`,
  `InterpreterFloorCollisionError` — a ZWJ-strip that would collapse two
  different terms now raises instead of emitting an unreversible pack)
  ranked above environmental ones; and the pipeline's skip-existing check
  reads the same term slot it writes, ending the perpetual re-translation
  of `type`. `__import__` joined `BUILTIN_FUNCTIONS` (every shipped pack
  carries the slot; the stdlib-baseline guard's dunder filter now
  allowlists it).

- **JEJ message-template seed + append-once seeder (CORE-1378).** The v2
  message tables shipped deliberately empty; this is the designed fill path.
  `legesher_i18n/db/seeds/v8_jej_messages.json` carries the 35-template JEJ
  learner-facing catalog (generic `jej.<id>` keys, `implementation='v8'`,
  `version_added='0.1.0'`) with English templates, declared placeholder
  contracts, and draft Arabic entering at `status='machine'` pending native
  review. `scripts/seed_message_templates.py` validates before any write
  (placeholder parity per surface, zero stored bidi controls per the ratified
  code-vs-display policy, locales must pre-exist — never created as a side
  effect), refuses to re-seed an existing (implementation, version_added)
  set (revisions land as a new `version_added`), supports `--dry-run`, and
  never touches the operational v1 `translations.db`. Tests run the shipped
  seed against the real `schema_v2.sql` DDL.

- **JavaScript/JEJ term-context corpus — 60 Tier-1 translation briefs
  (CORE-1370).** `context/javascript/` mirrors `context/python/`: one brief
  per term of the JEJ teaching surface (16 keywords / 16 builtins / 28
  members, matching the upstream courseware source at `0fca239` exactly),
  plus `index.json` and a corpus README. Each brief records which uniqueness
  rule governs the term — standalone (one concept ↔ one native term) for
  keywords and builtins, qualified (in-partition reversibility only) for
  members — and member briefs carry the full receiver set with an
  AST-decided definition (non-computed `MemberExpression.property`, not
  dot-adjacency) so chosen words survive String→Array widening. `toString`
  and `valueOf` are pre-flagged for native review (radix-conversion vs
  date-text gap hidden by English); `log` and `of` are deliberately absent,
  held pending the upstream widening decision. All 60 docs and the index
  pass `validate_and_fix_context_docs.py` clean.
- **HF corpus exporter — five-config Parquet + dataset card + reconciliation
  (CORE-1505).** `scripts/export_corpus.py` exports the v2 corpus to the
  `legesher/language-corpus` dataset as five Parquet configs (concepts, terms,
  options, endorsements, contributors). The export is read-only over the v2
  DB and strips everything private by construction: `contributor_identities`,
  `build_meta`, the LLM `rationale` column, and all integer surrogate ids —
  contributors appear only as opaque `c_…` tokens plus review rung. Pinned
  Arrow schemas, a `reconciliation.json` ledger cross-checking exported row
  counts against the source DB, and a refusal gate that aborts if any
  config's SQL so much as mentions a private table fail the build loudly.
  Repo creation is private-first per CORE-1502: `push_to_hub` creates the
  repo itself with `private=True` and never flips visibility.
- **Concept-centric translations schema v2 with an endorsement corpus
  (CORE-1501).** Additive: `translations.db` is read-only throughout; nothing
  migrates in place. The unit of translation becomes a *concept*, options are
  content-addressed (`option_uid` = truncated SHA-256 of the rendering, never
  an AUTOINCREMENT id), endorsements are one-row-per-attestation with counts
  derived, and the canon may only ratify a corpus option.
  - `legesher_i18n/db/schema_v2.sql` / `schema_v2.py` — DDL, loader,
    frozen-identifier helpers. `connect()` turns on `PRAGMA foreign_keys`
    **and** `PRAGMA recursive_triggers` (both are per-connection and OFF by
    default; the latter is what stops `INSERT OR REPLACE` from slipping past
    the append-only triggers).
  - `contributor_id` = `c_` + HMAC-SHA256(key=salt, msg=GitHub username),
    truncated to 16 hex — an opaque, publishable token; the username persists
    only in the never-exported `contributor_identities` table. The salt is
    immutable forever and escrowed; `--publish` refuses unpublishable salts
    **before** building, and each built DB records `sha256(salt)[:16]` in the
    private `build_meta` table so the push script can verify which salt minted
    it.
  - `scripts/migrate_to_v2.py` — v1 → v2 migration (16,710 translations →
    11,335 options + 16,710 provenance rows; 5,087 canon selections with 49
    refused by the CORE-1400 validation gate — see the CORE-1514 gate fix
    below). Pipeline labels mint no endorsements; words a review rejected stay
    as evidence under a neutral `source_detail` and endorse nothing.

### Changed

- **Showcase-example gate is blocking (CORE-1779).** The
  `validate-showcase-examples` pre-commit hook no longer runs in report
  mode: a pack edit that breaks a preview repository `hello_world.py`
  showcase now fails the commit. The 11 regressions pending at gate
  introduction were cleared (example repairs in the preview repository plus the
  CORE-1763 term replacements; 51/51 on a real run), and the script's
  `--warn-only` flag was removed so the gate cannot be quietly
  re-softened. Operational notes live in `docs/quality-gates.md`.
- `contributor_identities.withdrawn_at` is specified as redact-and-tombstone:
  identifying columns NULL, consent cleared, the row retained so a replayed
  review bundle cannot re-mint an erased identity. Comments describing the
  earlier delete-based mechanism are corrected.
- The dataset card's withdrawal text states that no published revision is
  affected by a withdrawal, and points at both documents.
- `rationale` / `model_rationale` join `FORBIDDEN_COLUMNS`, putting the "model
  reasoning text is never published" promise under the existing audit.
- **BREAKING (corpus consumers): `options.sources` is now cut on obligation
  (CORE-1720).** The published provenance vocabulary changes from
  `import` / `community` / `model` / `maintainer` / `literature` to four
  values — `legesher`, `upstream`, `community`, `model` — each answering
  *what do we owe for this row?*: nothing beyond the dataset licence,
  another project's notice and credit, an individual's credit-and-withdrawal
  rights, or disclosure of which model. The old cut described which pipeline
  inserted a row, which put our own packs, curated corrections and two other
  open-source projects' work into one 13,650-row `import` bucket — so nothing
  in the published vocabulary said a third-party licence applied. Two
  reclassifications are worth knowing: the legacy `community` rows lifted from
  `legesher/legesher-translations` are now `upstream` (a licence notice is not
  ours to drop on request, which is what `community` implies), and
  machine-*composed* values are `legesher` rather than `model` (a human
  assembled them from existing pack material). The dataset card now carries the
  verbatim upstream notices, an explicit "changes were made" statement for the
  Apache-2.0 source, and the model disclosure; its licence is `cc-by-4.0`. An
  unmapped source now stops the migration instead of defaulting into "we wrote
  this". Nothing is republished by this change — it takes effect at the next
  corpus export.
- **Pack audit gates are now target-aware (CORE-1372).** `audit_packs.py` and
  `audit_collisions.py` gain a `--target` flag (default `python`) and no longer
  hard-code the `language-packs/python` path; the seven path-hard-coded tests
  route through a shared `tests/` helper. The two checks in `validate_pack_strict`
  that are Python-specific are switched off for non-Python targets via neutral
  toggles — the cross-*partition* collision pass (CPython `tokenize` dispatches
  flat, so a shared value round-trips to the wrong token — CORE-710) and the
  CPython-XID `check_min_interpreter_identifier`. A JavaScript pack therefore
  passes through the same gates without them misfiring (acorn's AST is
  category-aware, so cross-partition homonyms are legal there), while
  intra-partition reversibility still runs for every target. The pre-commit
  `validate_language_pack_yaml.py` hook — which runs on every target's packs —
  gates its cross-section check the same way. The engine never branches on the
  target; each caller supplies the toggle. Per-target version grammar,
  identifier rules, and the remaining Python-isms stay with the per-target
  profile work in CORE-1503.
- **Sinhala now supports Python 3.10–3.12 via a no-ZWJ variant (CORE-1521).**
  Sinhala conjuncts are written `consonant + virama + ZWJ (U+200D) + consonant`,
  and ZWJ is a valid identifier character only on CPython 3.13+ (Unicode 15.1);
  on 3.10–3.12 it is a hard `SyntaxError`. The `si` packs are re-tiered so each
  interpreter gets a spelling it can parse: the base `3.10.yml` carries the 17
  affected values in their **non-conjunct (ZWJ-stripped)** form with the floor
  reverted to 3.10 (3.11/3.12 likewise), and a `3.13.yml` overlay restores the
  correct **ZWJ conjunct** spellings with the 3.13 floor. `translations.db`
  keeps the canonical conjunct forms (matched by the 3.13+ tier); the lower-tier
  no-ZWJ forms are a pack-layer compatibility downgrade. Verified: all `si` 3.10
  values compile on Python 3.10; every 3.13 conjunct is the same word as its
  3.10 form minus the joiner. New `TestSinhalaInterpreterTiers` +
  `test_no_xid_313_only_char_below_the_declared_floor` (a general guard for any
  pack) pin it. **Native-review-gated:** the non-conjunct spellings await a
  Sinhala reviewer's sign-off before this ships.
- **BCP 47 backfill applied to `languages.bcp47` (CORE-1512, promote slice 1).**
  The reviewed proposal TSV is now written into the database: 3 corrections
  (`sr` → `sr-Cyrl`, `uz` → `uz-Latn`, `mn` → `mn-Cyrl`) and 5 NULL-fills
  (`ne`, `sw`, `uk`, `xh` bare tags; `tl` → `fil` per the 2026-07-15 decision).
  All 56 rows now carry a registry-canonical tag; zero NULLs. Applied via the
  new `scripts/apply_bcp47_backfill.py` (dry-run by default, TSV-validated,
  single-transaction, refuses `needs_review=yes` rows), verified by full
  `.dump` diff — exactly 8 `languages.bcp47` cells changed, nothing else.
  `languages.json` / VS Code `languages.ts` regenerated (`mn`/`sr`/`uz`
  metadata only), and the three packs' `REFERENCE.md` language tables updated
  to match (`no`/`zh` already carried their overrides). New `TestBackfillApplied`
  guards pin DB == TSV **and** every pack REFERENCE.md's "BCP 47 Tag" row ==
  the DB column in CI. The
  language *key* (`code`) is unchanged — the key flip is a separate CORE-1512
  decision scoped against the v2 cutover.

### Fixed

- **`except*` reverse-translated to `except**` in nine packs (CORE-1839).**
  The translator treats `except*` as a compound: it strips a trailing `*`
  from the translation and re-emits the source's own `*` token. Nine packs
  stored a translation without that mirror, so the compound lookup missed on
  the way back, the plain `except` entry matched instead, and the `*` landed
  on an already complete `except*` — producing `except**`, which does not
  parse. Corrected at the selection layer and re-exported; the translated
  word is unchanged in every case, only the syntax marker was added.

| Pack | Before | After |
| --- | --- | --- |
| `da` | `undtiden` | `undtiden*` |
| `de` | `abgesehenvon` | `abgesehenvon*` |
| `fi` | `exceptiivi` | `exceptiivi*` |
| `hi` | `अपराधिक` | `अपराधिक*` |
| `mk` | `освен_ѕвезда` | `освен_ѕвезда*` |
| `pt` | `exceptar` | `exceptar*` |
| `ru` | `кроме` | `кроме*` |
| `te` | `మినహాయింపుగుంపు` | `మినహాయింపుగుంపు*` |
| `th` | `เครื่องมือที่ใช้ในการเอาเป็น` | `เครื่องมือที่ใช้ในการเอาเป็น*` |

  The identifier check now *requires* the mirror rather than merely allowing
  it, in both directions and exactly once: a `*`-suffixed term must have a
  `*`-suffixed translation, a term without one cannot take a value with one,
  and `except*: except**` is rejected. Keyed on the source term's own
  trailing `*` rather than soft-keyword membership, so a starless soft
  keyword is never forced to grow one. It rejects at schema construction, so
  a pack in this state can no longer be loaded, and a data-level test asserts
  the invariant across every shipped pack. The unit test that previously
  accepted the unmirrored form — justified by "both forms ship today" — was
  encoding the defect as a specification; the shipped state was evidence of
  the bug, not the rule.

  **Behavior change worth flagging:** the check now rejects at schema
  construction, so an unmirrored value fails the *entire pack load* rather
  than one entry. Language packs are independently versioned distributions
  and `_discover_packs` prefers an installed pack over the in-repo one, so a
  new engine paired with an old pack disables that language outright instead
  of mistranslating one keyword. That is the safer failure — `except**` does
  not parse either, and a hard error names the cause — but it is a hard
  error, not a downgrade. Anyone pinning packs independently of the engine
  should upgrade both.

- **Ten corruption-class terms replaced across six packs (CORE-1763).** The
  CORE-401 screening sweep flagged ten shipped values as machine-translation
  damage rather than translation-taste questions — a leaked translator
  placeholder (he `globals`), wrong-language words (fi `for`), given names
  (fi `while`), and an expletive fragment (pl `hasattr`) among them. Each
  replacement was selected at the DB layer with recorded provenance and the
  affected packs (da, fi, he, ko, no, pl) re-exported; the six languages were
  re-screened and the docs-site snippets regenerated.
- **Post-merge review fixes for the release gates (CORE-1774).** The
  metadata URL guard now catches slash-less URIs (`javascript:alert(1)`,
  `data:`) — the previous pattern required `://`, which the dangerous
  schemes never use. Term-screening triage keys now include the localized
  surface, so a regen that swaps a flagged word for a different one
  arrives untriaged instead of inheriting the old acceptance (the 24
  ledger entries are migrated). The showcase-example gate resolves the
  preview checkout from linked git worktrees via the git common dir
  instead of skipping vacuously. One policy, one implementation: the
  identity-compare rule and the pack-section inventory are now imported
  from their canonical homes rather than mirrored, and the corpus-push
  auth error names the renamed `hf auth login` CLI.

- **`db collisions` errors on a missing database instead of creating one
  (CORE-1497).** With no `--db-path` and no database present, the command now
  exits 1 with "Database not found" and creates no file — previously it
  silently created an empty database and reported zero collisions. An
  explicitly passed `--db-path` must now exist, matching `db stats` and
  `db vacuum`.
- **Python `ar` pack: `while` is now `طالما` ("as long as"), was `حتى`
  ("until") (CORE-1371).** The shipped value inverted the truth sense of
  the loop. Corrected at the DB layer and re-exported through the
  selection-sourced regen; the superseded value stays in the suggestions
  pool for the decision trail.
- **`context/javascript/console.md`**: the note on `log` predated
  CORE-1571 — `log` ships in the member surface; only the remaining
  `console.*` members stay held (CORE-1609 Q1).
- **v2 canon-validation gate corrected in both directions (CORE-1514, from the
  Q7 triage on CORE-1501).** The honest `validate_surface` check was
  simultaneously over- and under-inclusive: it refused 25 legitimate Thai
  SARA-AM selections and every locale's `except*`, while passing 12 of 15
  mixed-script confusables. Three fixes, in `schema_v2.sql` + `migrate_to_v2.py`:
  - **`nfkc_delta_class` on `option_validations`** records *why* a value is
    NFKC-unstable as a fact (`sara-am-only` = the delta is exclusively U+0E33,
    which CPython itself normalizes per PEP 3131; `other` = anything else). The
    canon trigger accepts `sara-am-only` as explicit policy — gated by
    `identifier_valid` + `script_consistent` — while `other` stays a hard block.
  - **Term-aware identifier validation** carries the source term's structural
    affixes: `except*` validates the stem `ከቀረ` and requires the mirrored `*`.
    No blanket `*` allowance elsewhere; dunders are already valid identifiers.
  - **Real, locale-aware script-consistency** reuses the shared `script_policy`
    table (default-deny) instead of the old `len(scripts) <= 1` heuristic, so a
    Cyrillic-in-Thai confusable (`บайтс`) is refused while a legitimate Japanese
    Han+Kana value is not. The canon trigger now gates on `script_consistent`.
  - Net effect on the migration: the 25 Thai SARA-AM selections and `am
    except*` **lift into canon**; 46 previously-shipped cross-script values
    (real corruptions like `pl bool` = `布尔` and `nb except` = `u犁ksluttelse`,
    untranslated English, and loanwords) are **newly blocked** and become the
    CORE-1318 generation-layer / native-review workload. Canon refusals move
    26 → 49; the validator version bumps to `py-identifier-v2`.

- **Corrected the 609 pack-validation findings at the generation layer and
  flipped the pack-audit gate to blocking (CORE-1318).** All 609 findings
  (foreign-script, keyword-collision, NFKC-instability, min-interpreter-xid,
  duplicate-target, illegal-format-char) — 166 distinct across 23 languages —
  are cleared; the CORE-1514 canon gate now refuses **0** selections (was 49).
  - **87 best-effort native-script corrections** across 20 languages, applied
    surgically to `translations.db` (`selected_translations` + a new
    `translations` option row each) and the pack YAMLs in lockstep — no
    regeneration (`translations.db` stays the hand-editable source until
    CORE-1400). Corruptions (`pl bool` `布尔` → `logiczny`, `ko zerodivisionerror`
    `零의나눗셈오류` → `영나눗셈오류`), untranslated English (`de ValueError` →
    `Wertfehler`), and embedded-Latin renderings (`th for` `เทคนิคfor` → `วนรอบ`)
    become genuine target-script terms. The old values remain as non-selected
    corpus options (evidence, per the CORE-1400 reframe).
  - **Systemic fixes:** the `except*` keyword now carries its mirrored `*`
    (`<except-word>*`) in 14 locales, resolving every `except`/`except*`
    duplicate-target and collision; the Sinhala packs declare
    `python_version_min: '3.13'` (its ZWJ conjuncts require the Unicode 13.0 XID
    update), clearing all 51 min-interpreter-xid findings.
  - **Interpreter-floor guard now enforced at load (CORE-1517).**
    `python_version_min` was advisory only, so the version-aware loader still
    served the ZWJ-bearing Sinhala `3.10`/`3.11`/`3.12` packs to interpreters
    that `SyntaxError` on them. `LanguagePackLoader.load()` now raises
    `UnsupportedInterpreterError` when a pack's declared floor exceeds the
    version being loaded for; the pack auditor and exporters pass
    `enforce_min_interpreter=False` to inspect raw packs, so the blocking gate
    is unaffected. Generalizes to any future 3.13-only pack.
  - **`check_normalization` now accepts the SARA-AM-only NFKC class** (shared
    `script_policy.nfkc_delta_class`, mirroring the v2 canon gate), so the pack
    auditor and the corpus validator agree on what "dirty" means.
  - **New `check_term_length` rule (`descriptions-as-terms`)** flags
    sentence-length values (≥40 code points) as **warnings** — a machine
    translation emitting a definition where a term belongs. `audit_packs.py` now
    separates blocking **errors** from advisory **warnings**; the gate
    (`validate-packs.yml`) fails CI on errors only, so the 65 remaining
    long-description warnings surface for native review without blocking.
  - Regenerated the 22 affected `REFERENCE.md` files.
- **A failed `--sync` no longer looks like a failed import (CORE-1838).** The
  write-through to the durable data home raised a traceback *after* the import
  had already committed, which reads as "nothing landed" and invites a re-run.
  It now says the import is committed and the push is what needs fixing, and
  exits `4` — the ritual is import *and* push, so a scripted caller must not
  read success from a database that never left the workstation.
- **`clear-option` explains the canon refusal.** Withholding a canon-selected
  word raises the mirrored schema trigger; that surfaced as a raw
  `sqlite3.IntegrityError`. It now says to pull the word from
  `libs/i18n/canon/<locale>.toml` first, so a demotion stays a reviewed text
  change.
- **Downgrading `credit_preference` to `anonymous` drops the credit it stopped
  authorizing.** `display_name` and `github_handle` survived the downgrade, so
  a contributor who moved to anonymous kept publishable credit attached to a
  preference that forbids it. The lateral moves between `name` and `handle`
  have the same shape and are tracked as CORE-1844.
- **The screening upgrade now repairs everything that READS a verdict
  (CORE-1838).** The intake ritual carries the previous operational database
  forward rather than rebuilding it, and the upgrade that installs the
  screening objects onto that file only installed the table and its two views.
  The objects that *enforce* screening — `option_standings`,
  `terminology_export`, the maintainer queue and the canon guard — stayed in
  their pre-screening form, so on a carried-forward database a quarantined
  submission still ranked in standings, still surfaced as a `legesher
  translate` term alternate, and was still canon-eligible, with no error
  anywhere. The upgrade now derives the whole object set from the shipped
  schema and replaces the stale view and trigger bodies instead of skipping
  them.
- **`quarantine-queue` and `clear-option` work on a carried-forward database.**
  Both died with `no such table` when they were the first intake command run
  against one — which is the normal order, since the triage lens is what a
  maintainer opens before importing anything.
- **The corpus export reads a database that predates screening.** The export
  opens the database read-only on purpose, so it cannot install the screening
  objects; it now reads their absence as what it is — no verdict was ever
  recorded, so nothing is withheld — instead of failing with `no such table:
  option_withheld`.
- **Parse notes from an imported issue reach the ledger.** `import-issue` is
  the only lane that produces them (an unknown term, a credit choice the form
  cannot express), and it was not handing them to the importer: they printed to
  the terminal and the `--json-report` ledger recorded `"parse_notes": []`.
  They are now a `parse` stage on the report, on every run — including a
  re-import of a submission already accepted, which is exactly when a
  maintainer goes looking for them.

### Security

- **Pack values containing any Default_Ignorable code point are now blocking
  findings (CORE-1591).** The format-char gate policed bidi controls, tatweel,
  BOM, and category-`Cf` invisibles, but the non-`Cf` members of Unicode's
  Default_Ignorable_Code_Point set — U+034F COMBINING GRAPHEME JOINER (Mn),
  the Hangul fillers U+115F/U+1160/U+3164 (Lo), the variation selectors
  (U+FE00–U+FE0F, U+E0100–U+E01EF), the Mongolian FVS (U+180B–U+180D,
  U+180F) — render as nothing, are `.isidentifier()`-True, are NFKC-stable,
  and pass the script-consistency gate (Mn reads as `Inherited`; the fillers
  sit inside Hangul blocks). A pack value `valid<U+034F>name` therefore
  rendered identically to `validname` yet was a different identifier.
  `check_format_chars` now runs a second net over the full property set (new
  `default-ignorable-char` error code) via a static Unicode 15.1 range table
  in `script_policy` — mirroring `unicode_guard._DEFAULT_IGNORABLE_RANGES`
  from the engine-side half (CORE-1559); consolidation into one shared table
  is tracked as CORE-1597. Existing `Cf` semantics and the per-language
  allowlist (Sinhala ZWJ, Persian/Urdu ZWNJ) are unchanged; all 255 shipped
  packs audit clean with zero new findings.
- **The Stage-0 issue parser reads the fields the contributor form actually
  has (CORE-1838).** The community review form was rewritten (CORE-397) around
  the same time the importer landed, and the parser was still reading the old
  one: it looked for a native-speaker checkbox that had become a four-way
  dropdown, so every reviewer — native speakers included — was recorded at the
  lowest rung, a published value that weights endorsements. It also dropped the
  form's consent checkbox and credit choice, so contributors who explicitly
  consented were given no identity at all. All three are now read, with the
  privacy-notice version taken from the checkbox's own label so a version bump
  re-consents naturally. Only an actual native claim counts as native: "fluent"
  no longer inherits a native speaker's weight, which the single old checkbox
  had allowed.
- **Screening gained the `rejected` verdict** the moderation runbook already
  described (harmful, spam or injection content, distinct from "held for eyes I
  do not have"), and every gate now asks one `option_withheld` view instead of
  ten copies of a verdict list — stated as "not cleared", so a verdict added
  later is withheld by default rather than silently visible.
- **A submission cannot shape the reply we sign (CORE-1838).** `--reply` posts
  the import report to the contributor's issue under the maintainer's account,
  and the report quotes surface forms, locales and slugs straight from the
  submission — so backticks, tags or a leading list/heading marker could style
  or restructure a comment carrying our name. Every quoted detail now renders
  as a single inline code span with its own backticks stripped.
- **A contributor cannot forge the form fields that decide their standing
  (CORE-1838).** A GitHub issue form renders every field under a `###`
  heading, and a contributor can type `###` into any textarea — so a
  submission that selected "I am learning it" could award itself the native
  rung (double endorsement weight on a published column) by repeating the
  heading in a free-text box, and a decoy consent line could forge the notice
  version or suppress identity minting. Headings are now matched against the
  form's declared field order, a repeated heading refuses the import outright,
  and consent is read only from its own section.

## [0.22.0] - 2026-07-15

### Added

- **BCP 47 locale validator + audited backfill proposal (CORE-1500).** Prepares
  the language key to move from a 2-letter ISO 639-1 `code` to a BCP 47 locale
  tag. Additive only: `translations.db` is untouched, the primary key is not
  flipped, and no pack directory moves.
  - `legesher_i18n/bcp47.py` — parse / validate / canonicalize, in three
    strictness layers (well-formed, valid, canonical), plus `fallback_chain()`
    implementing RFC 4647 "Lookup" (`ar-EG` → `ar`).
  - `legesher_i18n/data/iana-language-subtag-registry.tsv` — a vendored IANA
    snapshot (File-Date `2026-06-14`, 9,296 records) so validation is offline
    and deterministic. Pinned in tests by record count **and** a SHA-256 of the
    data rows, so a truncated or silently-edited snapshot fails CI.
  - `legesher_i18n/db/migrations/bcp47_backfill.tsv` — the 56-row proposal.
    6 tags change, each script case decided from shipped pack content:
    `zh` → `zh-Hans`, `sr` → `sr-Cyrl`, `uz` → `uz-Latn`, `mn` → `mn-Cyrl`, and
    `no` → `nb`, `tl` → `fil` (all six confirmed by Madison 2026-07-15, along
    with `su` keeping the bare tag). The other 50 are unchanged; 48
    carry a registry `Suppress-Script`, so the bare tag is provably canonical.
  - A pack's locale is what its YAML `language:` field declares, **not** what
    its directory is called — so `no/` and `zh/` keep their directories, Python
    module names, and published dist names. The TSV records
    `current_pack_dir` and `default_slug_if_new` separately for exactly this
    reason.
  - `legesher_i18n/scripts/propose_bcp47_backfill.py` now **raises** rather than
    stamping a bare tag with an unverified "no script contrast" rationale when a
    language has no `Suppress-Script` and no editorial decision — the failure
    mode that would otherwise mis-tag `az`, `ku`, `sd`, `ha`, `ky`, `tg`, `ff`
    during the 103-language expansion.
  - `canonicalize()` validates and canonicalizes **variant** subtags like every
    other subtag (review fix): an unregistered variant (`en-foobar`) raises
    `ValueError` instead of passing through, and a deprecated variant with a
    registered replacement is substituted (`ja-Latn-hepburn-heploc` →
    `ja-Latn-hepburn-alalc97`), restoring the `is_canonical(canonicalize(x))`
    invariant.

## [0.21.3] - 2026-07-12

### Fixed

- **Four small database/provider quick wins (2026-07-12 Phase C review):**
  `TranslationDatabase.close()` previously closed only the calling thread's
  connection, leaking any opened from other threads — every connection is now
  tracked under a `threading.Lock` and closed together, and the class
  supports the context-manager protocol (`with TranslationDatabase() as db:`)
  [CORE-610]; `get_stats()` builds its four count queries as explicit
  literals instead of f-string table-name interpolation (defensive — the
  names were hardcoded) [CORE-609]; the default `db_path` resolves via
  `default_db_path()`, which detects the install location — a source
  checkout / editable install (no `site-packages`/`dist-packages` path
  component, `pyproject.toml` marker above the module) keeps the in-repo
  `legesher_i18n/db/translations.db` (unchanged behavior), while installed
  environments get `~/.legesher/translations.db`, seeded once from the
  bundled copy, so the bundled database is never mutated in place (CLI
  `db init`/`db stats`/`db vacuum` resolve the same default at command time
  instead of import time; `--db-path` overrides unchanged) [CORE-601]; and
  `api/providers/anthropic.py` passes mypy with 0 errors (was 10:
  `union-attr` on `context`/`_prompt_builder`/`client`, a `call-overload` on
  the kwargs dict, and a `no-any-return` in `_parse_json_response`) via local
  bindings that survive closure boundaries and an `isinstance` guard on the
  parsed JSON — no `type: ignore` suppressions [CORE-816].

## [0.21.2] - 2026-07-12

### Fixed

- **Three garbled pack translations caught while building the showcase cards:**
  `de` `str` shipped as `diestrTypKonvertierung` — a literal mash of "die str
  Typ Konvertierung" and, at 22 chars, the longest token across all 51 packs —
  now `Zeichenkette` (the ticket-specified standard German CS term, pending
  native review); `de` and `da` `repr` both shipped the *French*
  `représentation` (copy-paste leak), now `repräsentation` (de) /
  `repræsentation` (da). Fixed surgically in each pack's `3.10.yml` and
  `REFERENCE.md`; `translations.db` gets the corrections as new candidate rows
  plus flipped `selected_translations` (tagged `core-1303`, pending native
  review), mirroring the CORE-1317 pattern — no pack regeneration. [CORE-1303]

## [0.21.1] - 2026-07-12

## [0.21.0] - 2026-07-11

### Added

- **Selected translations for 5 under-covered core terms across all 51 Python
  language packs** — `__import__`, `type`, `encodingwarning`, `exceptiongroup`,
  and `baseexceptiongroup`, each previously present in only 0–5 languages in
  `selected_translations` despite mostly already shipping in the packs. This
  reconciles the DB to the shipped packs and adds the missing `__import__`
  builtin (generated as `__<word>__`, dunder-wrapped; experimental, pending
  native review) plus the missing `type` builtins in 22 packs. Driven by an
  idempotent, collision-guarded backfill script (`scripts/translate/backfill_core606.py`)
  that makes surgical, additive YAML edits — no full pack regeneration. [CORE-606]

### Fixed

- **Two pre-existing pack translation bugs surfaced by the collision guard:**
  `fi` shipped `exception` and `exceptiongroup` both as `ohje` (a round-trip
  collision) — `exceptiongroup` is now `poikkeusryhmä`; `de`
  `baseexceptiongroup` was the untranslated identity `BaseExceptionGroup`, now
  `Basisausnahmegruppe`. [CORE-606]

## [0.20.0] - 2026-07-09

## [0.19.0] - 2026-07-09

## [0.18.1] - 2026-07-09

## [0.18.0] - 2026-07-09

### Changed

- **`PromptBuilder` consumes the rules/profile style guide.**
  `_build_style_guide_section` now renders the fields the field reference marks
  as prompt-consumed: `naming.case_substitute` (plus the conventions the script
  can express, read from the `supports` flags), `script.name` /
  `script.direction` / `script.constraints`, and the `formatting` rules. It no
  longer reads the removed `translation` block — word choices, symbol names, and
  boolean constants come from the language packs, not the style guide. This
  activates the guides that were inert: CORE-1392/1393/1394 built the schema,
  the guides, and the loader; this is the consumer that puts them into the
  prompt.

## [0.17.1] - 2026-07-09

## [0.17.0] - 2026-07-09

### Changed

- **`StyleGuideLoader` now resolves the full `extends` chain; the pack gate
  gained an ASCII-digit check.** The loader follows each guide's declared
  `extends` list transitively (base → direction → script-family → language) with
  de-duplication and cycle detection, so the script-family overlays are
  consulted for their member languages — this supersedes the 0.14.0 note that
  the chain was "declarative for now." Parsed files are cached (each was read
  2–3× per load) and unsafe `extends` targets (path separators / `..`) are
  rejected. `SchemaValidator.validate_pack_strict` gained `check_ascii_digits`
  (identifiers must use ASCII digits 0-9) and stays safety-only: stylistic
  preferences such as identifier length are guidance for the translation prompt
  (CORE-1395), not pack warnings.

## [0.16.0] - 2026-07-09

### Added

- **Per-language style guides for all 51 languages, on the rules/profile schema.**
  Every language in `languages.json` now has a guide built on the schema shipped
  in 0.15.0: the `supports` capability flags (case conventions plus script
  profile — `native_digits`, `combining_marks`, `requires_word_separator`,
  `diacritics_in_identifiers`, `cursive_joining`), `naming` rules,
  `script.constraints` (including a per-language native-digit profile), and a
  rendering font. Rules only — the word choices, symbol names, and boolean
  vocabulary live in the language packs, not here. The capability flags are
  derived from / consistent with `languages.json`, and every guide passes
  `validate_style_guides.py`. es/zh/ur were migrated onto the same schema.
  These are structured first drafts; native review is on the rules (iterative,
  non-blocking), not per-term.
- **Base and family overlays aligned to the rules/profile schema.** The
  `python.yml` base and the eight family overlays (`_ltr`, `_rtl`, `_cjk`,
  `_arabic`, `_brahmic`, `_cyrillic`, `_ethiopic`, `_sea-spaceless`) were reduced
  to minimal structural nodes — `language`, `extends`, `version`, `status`, and
  documentation only. They previously carried old-schema content (`translation`,
  `symbol_vocabulary`, `register`, `text_direction`, …) that leaked into every
  merged language guide through the `extends` chain; with the overlays now
  content-free, a merged guide contains exactly the leaf language's rules. The
  loader-facing tests were migrated to assert the rules/profile shape.

## [0.15.0] - 2026-07-09

### Added

- **Style-guide schema, template, validator, and README.** The canonical,
  documented format for per-language Python style guides: `_schema.json` (the
  `supports` capability flags plus the `naming` / `script` / `formatting` /
  `rendering` structure and enums), a copy-to-add-a-language `_template.yml`, a
  `validate_style_guides.py` that checks structure and consistency with
  `languages.json` (the case flags match `has_case_distinction`, the direction
  matches `rtl`, the extends chain resolves), and a `README.md` field reference.
  Establishes a style guide as a set of English rules plus a language/script
  profile — the foundation the per-language guides are regenerated onto.

## [0.14.0] - 2026-07-05

### Added

- **Six script-family style overlays** (`_cjk`, `_brahmic`, `_arabic`,
  `_cyrillic`, `_ethiopic`, `_sea-spaceless`) extending the
  `python.yml` + `_ltr`/`_rtl` architecture, so per-language guides shrink
  to a handful of native-reviewer decisions. They encode: morphology as the
  case substitute for caseless scripts (callables are verb phrases, classes
  noun compounds), underscore as the universal separator (required for
  spaceless scripts), an explicit per-language constants strategy (no
  uppercase exists), abbreviation granularity per script (letters /
  characters / whole words), identifier length budgets, ASCII-digit policy,
  and the NFKC fixed-point rule (#4).
- **`symbol_vocabulary` sections** — what symbols are *called* in the target
  language (the underscore is universal in code; its name is not) — filled
  for es/zh/ur with slots for the remaining languages (#4).
- **`rendering.noto_font` hints** per script family so the extension renders
  packs with the right glyphs (Urdu = Noto Nastaliq Urdu, noted as needing
  taller line-height); `zh.yml`/`ur.yml` now extend their family overlays
  (#4).

  *Note:* the `extends` chain is declarative for now — `StyleGuideLoader` and
  `PromptBuilder` still merge base + direction + language directly, so the
  family overlays document intent but are not yet resolved at load time.
  Runtime resolution of the overlay chain is planned as a follow-up (#4).

## [0.13.1] - 2026-07-05

### Changed

- **Context briefs cover every term and describe only the term.** 61 new
  Tier-1 translation briefs complete coverage of the terms database (183
  files): the 58 previously missing exceptions (connection/os_io, file/OS,
  warning, arithmetic/encoding, runtime/memory/base, system/syntax/import
  families) plus `except*`, `self`, and `cls` — every runnable claim in
  their code examples executed against a live interpreter. 13 older briefs
  gained cross-references to the new siblings, and `index.json` was
  regenerated (182 entries).
- **Per-language translation content removed from all briefs.** The
  "Translation Examples (Good & Bad)" sections, es/ar/zh/hi
  existing-translation tables, and "Recommended Form by Language Family"
  prescription tables are gone (the latter retitled "Recommended Form",
  keeping the semantic form guidance and forms-to-avoid reasoning); the
  "Translation Output Format" block is a language-neutral placeholder.
  Rationale: unreviewed samples read as authoritative anchors and family
  prescriptions pre-commit what a linguist should derive — concrete examples
  now belong to prompt assembly, injected from live pack data. English
  etymology, English-meaning ambiguity analysis, and Unicode-demo code
  (`ascii`/`chr`/`ord`/`str`) are kept. The tier-1 template and the
  validator's required-section list (now 10 sections) match the new shape
  (#2).

### Fixed

- **Fabricated `basegeneratorexit` term removed everywhere.** The name is not
  a real Python exception — it originated in `term_definitions.py`
  (mislabeled "3.12+ internal") and propagated into the database and every
  shipped pack; it was flagged as a shipped-pack corruption during the
  Unicode audit. Removed from `translations.db` (1 term + 82 candidate
  translations + 27 selected translations, cascade-verified; 181 terms
  remain), the `term_definitions.py` source line, and 51 pack YAML + 50
  REFERENCE.md files. The collision audit passes on the resulting tree (#3).

## [0.13.0] - 2026-06-11

### Added

- **Unicode / script safety validation layer for language packs**
  (51 -> 103 expansion hardening). A new `legesher_i18n/script_policy.py`
  module is the single source of truth for which Unicode scripts and format
  characters are legitimate in each of the 51 shipped languages, via a
  per-language `ScriptPolicy` (allowed scripts, writing direction, allow-listed
  format chars, NFKC normalization). Script detection (`scripts_of`) is built on
  pure `unicodedata` — no new third-party dependency. `SchemaValidator` gains a
  `Finding` dataclass and six new safety checks plus an aggregator:
  - `check_normalization` — value must equal its NFC and NFKC forms (catches
    Thai SARA AM / Lao U+0EB3 instability that breaks identifier round-tripping).
  - `check_script_consistency` — rejects foreign-script bleed-through (e.g.
    Chinese `布尔` in a Polish `bool`, Cyrillic in Thai, Hangul in Hindi) against
    the per-language allowlist; default-deny for unregistered codes.
  - `check_format_chars` — rejects bidi controls (U+202A-202E / U+2066-2069 /
    U+200E / U+200F / U+061C), tatweel (U+0640), and the BOM (U+FEFF), plus any
    `Cf` format char not explicitly allow-listed (Sinhala ZWJ, Persian/Urdu
    ZWNJ).
  - `check_keyword_collisions` — a translation must not equal (nor NFKC-fold to)
    a live Python keyword/soft-keyword/builtin unless it is that key's own
    target; catches the fullwidth `ｉｆ` -> `if` spoof and active-keyword
    collisions (`globals` -> `global`, `except*` -> `except`, `print` -> `in`).
  - `check_min_interpreter_identifier` — static XID membership check flagging
    ZWJ/ZWNJ-bearing values (e.g. Sinhala conjuncts) whose pack declares a
    minimum interpreter below 3.13. The boundary is the CPython version, not a
    single Unicode version: 3.10/3.11/3.12 ship Unicode 13.0/14.0/15.0 and raise
    `SyntaxError` on these, while 3.13+ (Unicode 15.1) accepts them as XID. Never
    calls `compile()`, so the check is deterministic on any interpreter.
  - `validate_pack_strict` — runs all of the above plus the previously-dead
    `check_duplicates` and `check_identifier_validity` passes (the intentional
    `keywords.type == builtins.type` duplicate is allow-listed).
- **`legesher_i18n/scripts/audit_packs.py`** — audits every working-tree pack
  with `validate_pack_strict`, prints a report grouped by language and
  finding-code, and exits non-zero on findings. Runnable as
  `python -m legesher_i18n.scripts.audit_packs [--lang CODE] [--quiet]`.
- **`.github/workflows/validate-packs.yml`** — CI job running the audit in
  **non-blocking** (`continue-on-error`) report mode while data-correction PRs
  are still pending. Flips to blocking pre-103-expansion.
- **New test suites** under `libs/i18n/tests/` (all green, synthetic fixtures):
  `test_unicode_normalization.py`, `test_script_consistency.py`,
  `test_format_chars.py`, `test_keyword_collisions.py`, `test_path_traversal.py`,
  `test_min_interpreter_identifier.py`, `test_script_policy_coverage.py`
  (asserts all 51 codes are policied + unknown -> default-deny), and
  `test_new_language_onboarding.py` (a golden "what a new pack must satisfy"
  checklist that doubles as onboarding docs).

### Fixed

- **Path-traversal guard in `LanguagePackLoader.load`.** The `version` argument
  was joined directly into a pack filename (`{version}.yml`) with no validation,
  making it a path-traversal primitive. `load` now validates `version` against
  `^(\d+\.\d+|default)$` and raises `ValueError` for anything else, before any
  filesystem access. `version=None` (load `default.yml`) is still accepted; the
  `lru_cache` is preserved.

## [0.12.0] - 2026-06-11

## [0.11.3] - 2026-06-11

### Added

- **Database**: Seeded 6 Ukrainian (`uk`) keyword/builtin translations from the
  language-showcase work (`def`, `print`, `return`, `if`, `str`, `None`; source
  `claude`) and set them as `uk`'s provisional selected translations — `uk`
  previously had community suggestions but no selections. Drafts pending native
  review; to be reused on the next `uk` translation run. [CORE-1299]

## [0.11.2] - 2026-05-14

### Changed

- **`CohereAyaProvider` error logs now surface exception class + SDK metadata**
  ([CORE-870]). The previous `logger.error("Cohere Aya translation failed: %s", e)`
  pattern called `str(e)` directly, which returns an empty body for some
  cohere V2 SDK exceptions (notably `TooManyRequestsError`) whose message
  lives on `.body` / `.headers` attributes. Result was log lines ending in
  `Cohere Aya translation failed:` with nothing after the colon. Now every
  error log + raised `TranslationError` includes `type(e).__name__`, falls
  back to `repr(e)` when `str(e)` is empty, and surfaces `status_code` /
  `code` / `x-debug-trace-id` from response headers when present. Logging
  itself is wrapped in defensive try/except so a malformed exception can
  never break the logger. Discovered while diagnosing AYA-213 cond5
  failures: 18 of 28 logged failures rendered as empty errors that turned
  out to be 429 rate limits in disguise. Touches
  `libs/i18n/legesher_i18n/api/providers/cohere_aya.py` plus a new
  `libs/i18n/tests/test_cohere_aya_error_fidelity.py` covering empty-str,
  ApiError-shaped, non-empty-str, and broken-metadata cases.

## [0.11.1] - 2026-05-07

## [0.11.0] - 2026-05-03

### Added

- **PromptBuilder `_CRITICAL_RULES` "no structured/labeled output format"
  rule** (CORE-1048). Second, narrower bullet appended to `_CRITICAL_RULES`
  that explicitly forbids wrapping a translation in any structured
  key/value, label, JSON, or paired format, and forbids joining the
  original identifier to the translation with separators like
  `original_name_X_translated_name_Y`. Smaller models (`tiny-aya-global`
  3.35B params, observed on cond5 ur) follow the CORE-950 "no explanation"
  rule but still emit labeled mappings — distinct failure mode that the
  prior wording buried in a single multi-clause bullet. Two distinct list
  items render as two distinct constraints, which materially improve
  prompt-following salience for small models. Universal rule (no
  per-model override). [CORE-1048]

## [0.10.1] - 2026-05-01

### Fixed

- **`TestCrossSectionCollisionGate` Windows encoding bug**
  ([CORE-1126]): three `pack_yml.write_text(...)` calls in the
  CORE-950 integration tests were missing explicit
  `encoding="utf-8"`. On Windows the system codepage (cp1252)
  can't encode Arabic/Urdu pack content -> `UnicodeEncodeError`
  before the validator was even invoked. Added explicit utf-8
  encoding; tests pass cross-platform now. No product behavior
  change.

## [0.10.0] - 2026-05-01

### Added

- **PromptBuilder `forbidden_values` kwarg** on `build_identifier_prompt`.
  Renders a "Reserved Translation Values" block in the user prompt so the
  LLM is unlikely to propose a translation that collides with reserved pack
  values (`keywords` / `builtins` / `exceptions` / `reserved_words` from
  CORE-710). Caller passes the flat list; deduplication and a 500-entry cap
  happen inside the formatter. Threaded end-to-end through the three
  PromptBuilder-aware providers (`anthropic`, `cohere_aya`, `openai_compat`)
  and `LLMTranslator._translate_identifiers`. [CORE-950]
- **PromptBuilder `examples` kwarg** on `build_identifier_prompt` and
  `build_text_prompt`. Few-shot anchoring via `[{"original": str,
"translation": str}, ...]` rendered in the user prompt as a "Few-Shot
  Examples" table. Capped at 25 entries (3-10 is the research sweet spot;
  25 is generous headroom for callers anchoring on multiple term families).
  Malformed entries are skipped with a `logger.warning` so a caller with a
  typo (`origin` instead of `original`) gets a visible signal. [CORE-950]
- **PromptBuilder `preserve_module_names` flag** on `__init__` (keyword-only,
  default `False`). When `True`, the system prompt instructs the model to
  leave module/library import names (`torch`, `numpy`, etc.) literally
  unchanged. The default preserves Cond-5 full-translation behavior;
  execution-targeted use cases flip the flag. [CORE-950]
- **Script-aware `snake_case` substitute rule** (CORE-950). When the target
  language's script lacks upper/lowercase distinction, `_CRITICAL_RULES`
  emits a rule that overrides the base "PascalCase stays PascalCase"
  guidance. Two-tier lookup: per-language style guide override
  (`script.has_case_distinction`) wins; otherwise read from
  `languages.json`'s new `has_case_distinction` field; default `True`.
  Covers all 17 non-cased supported languages (Arabic family, CJK, Brahmic,
  SE-Asian, Ge'ez). Empirically validated against `gemma3:12b` on `ja`
  (clean Kanji) and `ur` (clean Urdu Nastaliq). [CORE-950]
- **`languages.json` schema field**: `has_case_distinction: bool` for all
  51 supported languages (sits next to `rtl`). Now the canonical source of
  truth for language script properties; `LANGUAGE_CASE_DISTINCTION` is
  loaded at module import. [CORE-950]
- **Cross-section collision audit script**:
  `libs/i18n/scripts/audit_collisions.py` runs both DB-level
  (`legesher-i18n db collisions`) and pack-level
  (`schema_validator.cross_section_collisions`) audits across the canonical
  pack list derived from `languages.json`. Fails on missing or misnamed
  packs (regression-protection contract). Wired into the `lint` job in
  `.github/workflows/ci.yml`. [CORE-950]

### Changed

- **`_CRITICAL_RULES` no-trace-wrapper rule**: each translation value the
  LLM emits must be the bare translation — explicitly forbids prefix /
  suffix / explanation / markup / trace-format wrappers, citing the
  `__original_X_translation_Y_Explanation_...` and
  `____translated_identifier_X____` patterns observed empirically on
  `gemma3:12b` zh+ur and Tiny Aya GGUF. Wording clarifies the rule applies
  to individual values inside the response structure, not to the JSON
  object/list output format. [CORE-950]
- **Legacy fallback prompts** in `cohere_aya.py:_SYSTEM_PROMPT` and
  `openai_compat.py:_SYSTEM_PROMPT` now carry the same no-trace-wrapper
  guidance — the path that fires when `PromptBuilder` fails to initialize
  no longer regresses to a weaker prompt. (Anthropic's legacy fallback
  uses structured-JSON output and is unaffected.) [CORE-950]
- **CohereAyaProvider token-count read path**: defensive multi-path lookup
  (`usage.tokens.X` → `usage.billed_units.X` → direct attributes) covers
  Cohere V2 SDK 6.x build variants. Fixes `tokens_in/tokens_out=0`
  regression that broke `get_usage()` totals and `cost_estimate_usd`.
  [CORE-950]
- **`validate_language_pack_yaml.py` collision detection** uses
  `SchemaValidator.check_duplicates()` as the single source of truth.
  Previously the script's own ad-hoc duplicate pass produced double error
  messages for cross-section collisions involving keyword/builtin/exception
  pairs (Copilot review on PR #237). Side benefit: extends coverage to
  reserved_words / operators / standard_library intra-section duplicates
  that the local pass missed. [CORE-950]

### Fixed

- **Pre-commit hook now blocks cross-section collisions at YAML edit time**.
  The existing `validate-language-pack-yaml` hook calls
  `SchemaValidator.check_duplicates()`'s `cross_section_collisions` output
  so a pack edit introducing the AYA-213 Cycle-4 Urdu failure mode (e.g.
  `reserved_words.self` matching `keywords.in`) fails fast before commit.
  Integration test in `tests/integration/test_validate_pack_yaml_cross_section.py`.
  [CORE-950]

## [0.9.3] - 2026-04-29

### Added

- **Reserved Words category**: New `reserved_words:` section in pack YAML
  schema for translating Python conventions like `self` and `cls`
  deterministically (CORE-710 closes the AYA-213 Cycle-4 Urdu
  `self → میں` collision failure mode). All 51 packs ship with self/cls
  translations selected via reflexive-pronoun framing. [CORE-710]
- **Schema**: `LanguagePackSchema.reserved_words` field (optional,
  defaults to empty); extended `check_duplicates`,
  `check_identifier_validity`, `get_validation_report` with
  reserved_word coverage. [CORE-710]
- **Term system**: `TermCategory` Literal extended with
  `"reserved_word"`; `RESERVED_WORDS = ["self", "cls"]` canonical list;
  `get_reserved_words_for_version()` accessor;
  `TERM_TYPE_YAML_SECTIONS` mapping includes
  `"reserved_word" → "reserved_words"`. [CORE-710]
- **Database**: `terms.category` accepts `reserved_word`; backfilled 16
  missing language rows (`bs, ca, cs, fa, gd, gl, hr, kn, lv, mk, mn,
my, ro, sr, su, uz`) into the languages table. [CORE-710]

### Changed

- `mypy --strict` now passes on public API files (`__init__.py`, `pack_loader.py`,
  `language_registry.py`, `version_detector.py`, `version_index.py`,
  `schema_validator.py`, `prompt_builder.py`, `style_guides.py`, `exceptions.py`).
  Fixes: added `dict[str, Any]` annotation to the `results` accumulator in
  `SchemaValidator.check_completeness_enhanced` so `.append()` / numeric comparisons
  on its values type-check; added `-> None` to `LanguagePackLoader.clear_cache`;
  rewrote `get_language_name`, `get_native_name`, and `is_rtl_language` in
  `language_registry.py` to narrow the TypedDict before chained `.get()` calls
  (strict mode rejects the `.get(key, default)` default-as-dict pattern on
  TypedDicts since the default must match the specific key's value type).
- Added `py.typed` marker (PEP 561) so downstream consumers type-check imports
  from `legesher_i18n` correctly. This also resolves cross-package type-check
  errors in `legesher_core` that previously surfaced when it imported
  `LanguagePackLoader`. (CORE-1183)

- Fill in Google-style docstrings on 10 public classes and the `language_registry`
  module docstring: `LanguagePackLoader`, `PromptBuilder`, `StyleGuideLoader`,
  `LanguagePackMetadata`, `LanguagePackSchema`, `SchemaValidator`,
  `PythonVersionDetector`, `PythonVersionInfo`, `VersionIndex`. Converts remaining
  NumPy-style section headers (`Parameters`/`Returns`/`Raises`) in `prompt_builder.py`
  and `style_guides.py` methods to Google-style (`Args:`/`Returns:`/`Raises:`) for
  consistency with the class-level docstrings. Document the `LANGUAGE_METADATA` and
  `CANONICAL_LANGUAGE` module-level constants in `language_registry.py` since Python
  constants cannot carry their own `__doc__`. Docstring-only; no code behavior
  changes. (CORE-1173)

## [0.9.2] - 2026-04-20

### Fixed

- Collapse duplicate `__all__` assignment in `legesher_i18n/__init__.py` into one
  canonical list of 30 exported names. The previous file declared `__all__` twice;
  Python rebinds on the second assignment, so the first list was dead code. The two
  lists had diverged — `PromptBuilder` and `StyleGuideLoader` were absent from the
  live `__all__` while `load_language_pack` was absent from the dead one.
  `from legesher_i18n import *` now includes all exported symbols. Direct imports
  (`from legesher_i18n import PromptBuilder`) were unaffected. (CORE-1174, #224)

## [0.9.1] - 2026-04-17

## [0.9.0] - 2026-04-10

## [0.8.1] - 2026-04-03

## [0.8.0] - 2026-04-02

### Added

- Per-language coding style guides (PEP 8 equivalents) for zh, es, ur with hierarchical
  YAML files: `python.yml` (base) -> `_ltr/_rtl.yml` (direction) -> `{lang}.yml` (CORE-706)
- `StyleGuideLoader`: loads and deep-merges hierarchical style guide files with in-memory caching
  and RTL auto-detection from `languages.json` (CORE-706)
- `PromptBuilder`: provider-agnostic prompt composition returning cacheable
  `(system_prompt, user_prompt)` tuples with language framing, style rules, identifier
  glossary, and string preservation rules (CORE-706)
- Shared `response_parser.parse_llm_response()` for extracting translations from
  JSON responses across all LLM providers (CORE-706)
- `context` parameter added to `TranslationProvider.translate()` base class and all
  6 provider implementations for forwarding PromptBuilder context (CORE-706)
- PromptBuilder wired into Anthropic, OpenAI-compat, and Cohere Aya providers (CORE-706)
- Cohere Aya API translation provider (`CohereAyaProvider`) for hosted Aya models (AYA-191)
- OpenAI-compatible translation provider (`OpenAICompatProvider`) for local models —
  works with vLLM, Ollama, llama.cpp, LocalAI (AYA-191)
- `ProviderBackendAdapter` bridging async `TranslationCoordinator` to sync
  `TextTranslationBackend` protocol from legesher-core (AYA-191)

### Fixed

- Backend adapter forwards per-item context to providers instead of discarding it;
  uses batch API when no context is present for performance (CORE-706)
- Coordinator skips cache when context is provided (different prompts per context) (CORE-706)
- Cohere/OpenAI-compat provider exceptions wrapped in `TranslationError` for
  coordinator fallback handling (AYA-191)
- OpenAI-compat provider handles `base_url` with or without `/v1` suffix (AYA-191)
- OpenAI-compat catches JSON decode and response shape errors as `TranslationError` (AYA-191)
- Batch adapter returns original text for failed translations instead of empty strings (AYA-191)

## [0.7.3] - 2026-03-19

## [0.7.2] - 2026-03-18

- Version bump to align with foundation suite (no functional changes)

## [0.7.1] - 2026-03-16

## [0.7.0] - 2026-03-16

### Added

- **22 new language packs** — expanding Legesher from 29 → 51 supported
  languages (CORE-675, CORE-707)
  - **Bengali (বাংলা)** (CORE-718), **Bosnian (Bosanski)** (CORE-720),
    **Catalan (Català)** (CORE-735), **Croatian (Hrvatski)** (CORE-742),
    **Czech (Čeština)** (CORE-744), **Galician (Galego)** (CORE-756),
    **Gujarati (ગુજરાતી)** (CORE-764), **Irish (Gaeilge)** (CORE-769),
    **Kannada (ಕನ್ನಡ)** (CORE-795), **Latvian (Latviešu)** (CORE-807),
    **Macedonian (Македонски)** (CORE-808)
  - **Malayalam (മലയാളം)** (CORE-837), **Mongolian (Монгол)** (CORE-848),
    **Burmese (မြန်မာ)** (CORE-853), **Persian (فارسی)** (CORE-860),
    **Romanian (Română)** (CORE-879), **Scottish Gaelic (Gàidhlig)** (CORE-905),
    **Serbian (Српски)** (CORE-906), **Sundanese (Basa Sunda)** (CORE-915),
    **Telugu (తెలుగు)** (CORE-954), **Uzbek (O'zbek)** (CORE-961),
    **Welsh (Cymraeg)** (CORE-962)
  - Each pack includes complete Python 3.10–3.14 translations (37 keywords,
    72 builtins, 66 exceptions) with version inheritance
  - 3,850 new translations (175 per language × 22 languages)
  - Zero collisions across all 51 languages
  - Translation sources: Aya-101 AI Model (21 packs), Claude AI (Bosnian)
  - Persian (fa) is the 4th RTL language (joining Arabic, Hebrew, Urdu)
  - 3 Celtic languages added: Irish, Scottish Gaelic, Welsh
- **Language registry**: 22 new entries in `languages.json` with full metadata
  (native names, ISO 639-2 codes, script/family/numeral system)
- **REFERENCE.md**: Generated translation reference docs for all 22 new packs

## [0.6.0] - 2026-03-11

### Added

- **3 new language packs** — expanding Legesher from 26 → 29 supported
  languages (CORE-687)
  - **Amharic (አማርኛ)**: First Ge'ez-script language — complete Python
    3.10–3.14 translations (37 keywords, 72 builtins, 66 exceptions) with
    zero collisions. Translation source: Claude AI Model (CORE-690)
  - **Sinhala (සිංහල)**: First South Asian script language — complete Python
    3.10–3.14 translations (37 keywords, 72 builtins, 66 exceptions) with
    zero collisions. Translation source: Claude AI Model (CORE-1128)
  - **Urdu (اردو)**: Third RTL language in Legesher (joining Arabic and
    Hebrew) — complete Python 3.10–3.14 translations (37 keywords, 72
    builtins, 66 exceptions) with zero collisions. Translation source: Tiny
    Aya AI Model (CORE-1071)
  - 540 new translations imported into the translation database (180 per
    language, 0 collisions across all 29 languages)
  - Translation database updated: 40 total languages (29 YAML packs + 11
    legacy community)
- **Generic HuggingFace translation engine** — pluggable architecture for
  AI-powered translations, making it trivial to add new models (CORE-686)
  - `HFModelProfile` dataclass + registry — adding a new HF model requires
    only ~10 lines of profile config
  - `HuggingFaceModel` — local inference engine with lazy model loading,
    device auto-detection (CUDA/MPS/CPU), and retry with exponential backoff
  - `HuggingFaceAPIModel` — cloud inference engine via HF Inference API with
    built-in rate limiting
  - 4 pre-registered Tiny Aya (3.35B) profiles: earth, fire, water, global
    (CohereLabs/tiny-aya-{variant}) targeting underserved languages
  - New CLI flags: `--models hf|hf-api|tiny-aya|tiny-aya-api`,
    `--hf-profile <name>`, `--tiny-aya-variant earth|fire|water|global`
  - `DEFAULT_LANGUAGE_NAMES` mapping with 70+ languages (ISO 639-1 and 639-3)
  - 40 unit tests covering profiles, registry, prompt builder, dry-run
    translations, and pipeline validation — all run without ML dependencies

## [0.5.1] - 2026-03-01

### Changed

- **Consolidate Translation Databases** (CORE-594)
  - Redesign from flat single-table schema to normalized 4-table schema
    (`terms`, `languages`, `translations`, `selected_translations`)
  - Consolidate 3 drifted SQLite databases into one source of truth:
    179 terms, 38 languages, 2,445 translations, 4,527 selected translations
  - Rewrite `TranslationDatabase` API to use `term_id` foreign keys with
    cascading deletes instead of string-based `term`/`term_type` columns
  - Add `selected_translations` table decoupling active translation choices from suggestion sources
  - Add `terms` table with `UNIQUE(name, programming_language)` for multi-language extensibility
  - Add `languages` table preserving all 26 YAML pack languages + 12 legacy community languages
  - Update `pipeline.py`, `import_yaml_to_db.py`, `yaml_exporter.py` for new schema
  - Add CLI `db` subcommands: `init`, `stats`, `vacuum`
  - Rewrite test suite for new schema (40 unit tests, 4 integration tests)

### Fixed

- **Resolve 41 translation collisions across 17 languages** (CORE-605)
  - Same translated word mapped to 2+ Python terms, breaking round-trip translation
  - Add `find_collisions()` API and `db collisions` CLI command
  - Add collision guard to `set_selected()` preventing future collisions
  - Upgrade pre-commit YAML validator from warnings to errors for duplicates
  - Bump affected packs to v0.0.3: ar, el, fi, he, hi, hu, it, ko, no, pl, pt,
    ru, sv, th, tr, vi, zh
- Replace `datetime.UTC` with `timezone.utc` for Python 3.10 compatibility (CORE-662)

## [0.5.0] - 2026-02-01

### Changed

- Version bumped to align with monorepo v0.5.0 release
- No functional changes beyond 0.4.1 for i18n infrastructure

## [0.4.1] - 2026-01-31

### Added

- **Bundle Language Packs in i18n Wheel** (CORE-559)
  - Language pack YAML files now included directly in the `legesher-i18n` wheel
  - Users no longer need to install separate language pack packages
  - All 26 language packs available out of the box

### Fixed

- **Fix 33 mixed-script translations across 5 language packs** (CORE-531)
  - Greek (el): 15 entries — remove Latin characters, fully translate to Greek
  - Hebrew (he): 8 entries — remove Latin/Cyrillic, fix `property` invalid identifier (had `"` quotes)
  - Russian (ru): 8 entries — remove Latin characters, fully translate to Cyrillic
  - Arabic (ar): 1 entry — fix `memoryview` mixed Latin+Arabic
  - Finnish (fi): 1 entry — fix `isadirectoryerror` mixed scripts
- **Fix Japanese `in` keyword** (CORE-531): `～が～の中にある` → `含む` (valid Python identifier)
- **Add missing `type` builtin** to Spanish (`tipo`) and Arabic (`نوع`) packs (CORE-531)

## [0.4.0] - 2026-01-27

### Changed

- Version bumped to align with monorepo release
- No functional changes beyond 0.2.1 for i18n infrastructure

## [0.2.1] - 2026-01-26

### Added

- **New CLI Export Commands** (CORE-555)
  - `export json`: Export language pack to JSON format with Python doc links
  - `export csv`: Export language pack to CSV format with examples
  - `export all`: Export all available language packs with progress bar
  - All export commands support `--output -` for stdout piping
  - All export commands support `--dry-run` for preview mode
  - All commands now support `--quiet/-q` flag for CI/script usage

- **New CLI Registry Commands** (CORE-555)
  - `registry list`: List all available language packs with status
  - `registry validate`: Validate language pack translations against English reference
  - Support for `--strict` mode that fails on warnings

- **REFERENCE.md Auto-Generation** (CORE-555)
  - `scripts/generate_reference_docs.py` generates comprehensive REFERENCE.md for all 25 languages
  - Merges all version YAML files (3.10-3.14) with proper inheritance
  - Pre-commit hook auto-regenerates when YAML files change
  - Localized example code for each language

- **GitHub Actions Sync Workflow** (CORE-555)
  - `.github/workflows/sync-reference-docs.yml` syncs REFERENCE.md to the preview repository
  - Triggers on REFERENCE.md changes to main branch
  - Supports manual dispatch with force-sync option

- **Language Name Fallbacks** (CORE-555)
  - Added `LANGUAGE_NAME_FALLBACKS` dictionary for 26 common languages
  - Cached `_get_language_name()` function with `@lru_cache` for performance

### Changed

- **Schema Validator Enhanced Soft Keyword Support** (CORE-555)
  - `check_identifier_validity()` now passes source_key for soft keyword translations
  - Translations of soft keywords (e.g., `excepto*` for `except*`) validate correctly

### Fixed

- **Schema Validator Soft Keywords Support** (CORE-555)
  - Added `SOFT_KEYWORDS` set to handle Python 3.11+ soft keywords like `except*`
  - `except*` now passes schema validation instead of failing as invalid identifier
  - Translations of soft keywords also validate correctly (e.g., `excepto*` for Spanish)
  - Reference: <https://docs.python.org/3/reference/lexical_analysis.html#soft-keywords>

- **CLI Test Version Assertion** (CORE-555)
  - Fixed test expecting "0.0.1" to correctly expect "0.2.0"

## [0.2.0] - 2026-01-25

### Added

- **New Language Packs** (v0.2.0)
  - English (en): 39 keywords, 71 builtins, 69 exceptions, Python 3.10-3.14 (canonical reference)
  - All 26 languages: Complete translations via Aya AI Model pipeline

- **Comprehensive Directory Structure Tests** (PR #49)
  - New test file `tests/test_directory_structure.py` with 12 tests
  - Validates directory existence, path configuration, and inheritance
  - Tests PackLoader default path, YAML exporter, and CLI validation
  - Ensures backward compatibility (old `languages/` path not used)

### Changed

- **Language Pack Reorganization into Hierarchical Structure** (CORE-530)
  - Reorganized language packs from `programming_languages/` into hierarchical `language-packs/python/{lang}/` structure
  - Each language pack is now an independently versioned package (ar, es, en, fr, zh, etc.)
  - Enables focused releases per language (e.g., `python-ar` v1.2.0 independent of `python-es` v1.0.5)
  - Refactored `LanguagePackLoader` with importlib-based package discovery
  - Updated language-server integration to use new paths
  - Renamed legacy community archive: `language-packs/` → `language-packs-archive/`

- **Language Pack Version Constraints**
  - All language packs now require `>=0.2.0,<1.0.0`
  - Added Python 3.14 support across all language packs
  - Improved translation quality using Aya AI Model pipeline

### Fixed

- **Spanish Language Pack YAML Boolean Parsing** (PR #49)
  - Fixed `not: no` being parsed as boolean `False` instead of string `"no"`
  - Used YAML `!!str` type tag to force string type: `not: !!str no`
  - Fix survives pre-commit pretty-format-yaml hook

- **Python 3.14 Language Pack Support** (PR #49)
  - Added Python 3.14 language packs for all languages
  - Updated compatibility metadata in 3.10-3.13 packs to include 3.14
  - Fixed English language pack: expanded builtins, added `except*` keyword (3.11), corrected metadata

## [0.1.0] - 2025-11-07

### Added

- **Version-Aware Language Pack System** (#3, b4c01f5)
  - Dynamic language pack loading with automatic Python version detection (3.10-3.13+)
  - Pack inheritance system where child packs extend parents by defining only new features
  - Multi-strategy Python version detection: `pyproject.toml` → `.python-version` → runtime
  - Comprehensive security: path traversal protection, circular inheritance detection
  - High-performance caching for repeated pack loads
  - Complete Spanish (es) and Arabic (ar) language packs across all Python versions
  - `LanguagePackLoader` with version awareness and inheritance resolution
  - `PythonVersionDetector` for automatic environment version detection
  - `VersionIndex` for managing pack compatibility and inheritance chains
  - `SchemaValidator` with Pydantic-based validation
  - Package structure follows PEP 8 naming conventions (legesher_i18n)
  - Dependencies: pyyaml, pydantic, packaging

- **Translation Infrastructure and Language Packs** (#14, 5785621)
  - Complete translation infrastructure with bidirectional keyword mapping
  - Example language packs demonstrating inheritance and version-specific features
  - Two-tier context template system for AI and human translators
  - **Tier 1 Template** (1000-1500 words): Optimized for AI translation models with examples-first approach
  - **Tier 2 Template** (5000+ words): Comprehensive reference for human translators and beta testers
  - Comprehensive linguistic standards covering 8 critical areas:
    - Register & Formality Strategy (language-specific definitions)
    - Transliteration vs Translation Rules (decision framework)
    - Compound Term Strategy (builtins like isinstance, hasattr)
    - Capitalization & Case Conventions (comprehensive cross-script)
    - RTL Language Practical Requirements (Arabic, Hebrew IDE testing)
    - Ambiguity Resolution Framework (4-priority hierarchy)
    - Honorific & Politeness Levels (Japanese, Korean, Hindi neutral forms)
    - Gendered Language Rules (Romance, Arabic, German consistency)
  - Documentation expanded from 334 to 1,468 lines for translation quality
  - Expected AI translation approval rate: 85-90%

- **Auto-Update GitHub Actions Workflow** (#20, 033c822)
  - Automated monitoring of CPython repository for new major releases
  - Python content extraction script for all localizable elements:
    - 39 keywords (35 hard + 4 soft) via keyword module
    - 49 built-in functions with docstrings for IDE hover support
    - Built-in types with categorization
  - Two extraction methods: runtime (default) and GitHub API fetch
  - Multi-version support with comprehensive JSON output and metadata
  - GitHub Actions workflow for detecting new Python versions within 1 week
  - Automatic issue creation for new version language pack updates
  - Zero external dependencies beyond stdlib (urllib, json, yaml)
  - Successfully tested with Python 3.14 (184 items extracted)
  - Scripts: `extract_python_content.py`, `monitor_python.py`, `generate_language_pack.py`, `translate_content.py`

- **Translation API Integration** (#22, 71b40dd)
  - Multi-provider translation API with quality-based fallback system
  - Three translation providers with unified interface:
    - **DeepL**: Premium quality for European languages (133+ languages)
    - **Google Translate**: Best for Asian languages with broad coverage
    - **LibreTranslate**: Self-hosted, open-source, privacy-focused (20+ languages)
  - Quality scoring matrix for language pair optimization
  - Intelligent provider selection based on quality scores per language pair
  - Async/await support for high-performance translation
  - Usage tracking: characters translated, request counts, cost estimation
  - Rate limiting (10 req/sec default, configurable per provider)
  - SQLite and Redis cache backends for translation caching
  - Quality validator for translation verification
  - Usage tracker with cost monitoring and analytics
  - Dashboard for monitoring translation API usage and costs
  - CLI tools: `legesher-api` for provider management and monitoring
  - Optional installation: `pip install legesher-i18n[api]`
  - Zero cost option via self-hosted LibreTranslate

- **Comprehensive Language Pack Validation** (#23, aa7ff26)
  - MLCP v1.0 specification conformance validation
  - Three conformance levels: core (keywords), extended (+operators), full (+stdlib)
  - Duplicate detection across all mapping types (keywords, operators, builtins)
  - Enhanced completeness checking with version-index integration
  - Extended MLCP v1.0 schema supporting:
    - Operators (arithmetic, logical, comparison, bitwise)
    - Standard library mappings
    - Cultural notes and annotations
  - ISO 639-1/639-2 language code validation (2-3 letter codes)
  - Comprehensive error reporting with actionable messages
  - VALIDATION.md documentation (comprehensive validation guide)
  - Test coverage: 25+ validation tests across conformance levels
  - Schema enhancements: +350 lines to `schema_validator.py`
  - Security: validates pack structure, prevents malformed packs

- **Language Pack Validation CLI and Compatibility Matrix** (#24, bda4dc9)
  - Command-line interface for language pack validation and testing
  - Compatibility matrix generator for keyword coverage across Python versions
  - Interactive validation with rich terminal output (colors, tables, progress bars)
  - Commands:
    - `validate`: Validate language pack YAML files with MLCP conformance
    - `test`: Test pack loading and inheritance resolution
    - `matrix`: Generate keyword compatibility matrix across Python versions
    - `info`: Display detailed pack information and statistics
  - Matrix generation script: `generate_compatibility_matrix.py`
  - Markdown documentation generation for compatibility (e.g., `es-keywords.md`)
  - Pre-commit hook documentation for automated validation
  - CI/CD integration documentation for GitHub Actions
  - Entry point: `legesher-i18n` command
  - Dependencies: click (CLI framework), rich (terminal formatting)
  - CLI test coverage: 260+ lines testing all commands

### Performance

- **Translation Speed**: <2ms average per pack load (with caching)
- **Cache Hit Rate**: >95% for repeated pack loads
- **Test Coverage**: 187 passing tests, 5 skipped (99.97% passing rate)
- **Test Suite Size**: 3,657 lines across 12 test files
- **Supported Python Versions**: 3.10, 3.11, 3.12, 3.13
- **Supported Languages**: Spanish (es), Arabic (ar), English (en) reference
- **Language Packs**: 13 total (4 Python versions × 3 languages + version-index.yml)
- **API Provider Coverage**: 3 providers (DeepL, Google, LibreTranslate) with 150+ languages
- **Memory Usage**: <20MB for typical language pack operations

### Technical Details

- **Architecture**: Inheritance-based pack system with version-aware loading
- **Storage Format**: YAML for language packs with Pydantic schema validation
- **API Design**: Async-first with optional sync wrappers
- **Security**: Path traversal protection, circular inheritance detection, ISO language code validation
- **Caching Strategy**: In-memory LRU cache for pack loader, SQLite/Redis for translation API
- **Testing**: pytest with async support (pytest-asyncio) and mocking (pytest-mock, responses)
- **Documentation**: 7 markdown files covering linguistic standards, API usage, and validation
- **Scripts**: 5 automation scripts for extraction, monitoring, generation, and translation
- **Dependencies**: Minimal required (pyyaml, pydantic, packaging, click, rich)
- **Optional Dependencies**: Translation API providers (deepl, google-cloud-translate, httpx, redis)
- **API Stability**: Public API stable, internal API may change
- **MLCP Compliance**: Full v1.0 specification support
- **Breaking Changes**: None (first release)

---

## Development Info

### Running Tests

```bash
cd libs/i18n
uv run pytest tests/ -v
```

### Test Coverage

```bash
cd libs/i18n
uv run pytest tests/ --cov=legesher_i18n --cov-report=html
open htmlcov/index.html
```

### Running CLI

```bash
cd libs/i18n

# Validate a language pack
uv run legesher-i18n validate language-packs/python/es/legesher_i18n_python_es/packs/3.13.yml

# List available language packs
uv run legesher-i18n registry list

# Validate all language packs
uv run legesher-i18n registry validate --lang all
```

### Translation API Setup

```bash
# Install with API support
uv add legesher-i18n[api]

# Or for development
cd libs/i18n
uv sync --group dev
```

### Contributing

See [CONTRIBUTING.md](../../CONTRIBUTING.md) for guidelines.

---

## Links

- [GitHub Repository](https://github.com/legesher/legesher)
- [Issue Tracker](https://github.com/legesher/legesher/issues)
- [Legesher Monorepo CHANGELOG](../../CHANGELOG.md)
- [Documentation](./docs/README.md)
- [Linguistic Standards](./docs/linguistic-standards.md)
- [Translation API Guide](./docs/translation-api.md)
- [Validation Guide](./docs/VALIDATION.md)
