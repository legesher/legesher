# Changelog - Legesher Monorepo

All notable changes to the Legesher project are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!--next-version-placeholder-->

## [Unreleased]

### Added

- **i18n**: review file format 2. Every pack's review template asks for one
  sign per term in a new Response column (🟢 endorse, 🟡 endorse + note,
  🔵 prefer another, 🔴 flag, 🟣 unsure), opens with a linked checklist and
  the sign legend, shows the newest Python release the term inventory
  registers (3.15), and writes every pack version as `v0.0.3`. The review check fails while a row is unanswered
  and names it. A word in Suggested is an extra option on any row, and
  hashtags in Comments (`#loanword`, `#formal` and five more) are recorded as
  descriptors of the word. `#harmful` on a 🔴 row records the flag as
  offensive, ahead of any other reason, and fails the check on any other row.
  The reviewer's declarations (relationship, credit, the Required statements)
  move from the file to the pull request description, where the check and the
  import read them as GitHub renders them and only as the pull request's
  author saved them, one language per pull request; a description that holds
  a `<` or a footnote marker is not read, and the check says what to remove;
  a description edited after the merge imports only once a maintainer has
  read it. A format 2 review file is named
  `reviews/<tag>/<tag>-v<pack-version>-<github-username>.md`, and the check
  refuses any other name. Format 1 reviews still read, check and import as
  before, apart from three messages (a note when a format 1 comment starts
  with a tag emoji, one problem for a table in the other format's shape, and
  the refusal when a format 1 file's first line is edited to `format=2`) and
  three rules for a review file in either format: a file with a line longer
  than 5,000 characters is not read, a term table without its header row
  directly above its separator row is a problem, and the check's report
  prints values from the file in code spans, with a control or direction
  character as its code point.
  [CORE-3137] [CORE-3167]
- **legesher-i18n**: `LEGESHER_PACKS_DIR` names a pack tree to read in place of the installed `legesher-packs`.
  Give an absolute path. The tree is the only source while the variable is set, and a path that is not a pack
  tree is an error, never a silent return to the installed packs. `LanguagePackLoader(packs_dir=...)` does the
  same for one loader. [CORE-3104]
- **docs**: the Languages page of the API guide says that a web page on any site can read the two language
  routes from the browser, with an example, and that the other routes are called from a server. [CORE-3340]

### Changed

- **docs**: light mode on the documentation site no longer uses deep blue-teal. The current page in the sidebar
  sits on a brand cyan bar, links in the text are near-black with a cyan underline, and the title, focus edges and
  control edges are near-black. Printed pages follow; dark mode is unchanged. [CORE-3456]
- **legesher-i18n**: the wheel carries no language pack. Every pack is read from `legesher-packs`, which
  `legesher-i18n` requires, so an install with its dependencies behaves as before. An install made without
  dependencies (`pip install --no-deps`) needs `legesher-packs` beside it. [CORE-3104]
- **Docs playground**: it installs the `legesher-packs` wheel beside `legesher-core` and `legesher-i18n`, in place
  of one wheel per language. All three wheels are built from this repository. [CORE-3104]

### Removed

- **Release**: the per-language language-pack release train
  (`release-language-packs.yml`), the `[tool.semantic_release]` section in each
  of the 56 packs, and the `all-language-packs` and `i18n-python-*` targets of
  `publish-pypi.yml`. None of them ever released or published a pack. Every
  pack ships in one package, `legesher-packs`, which `release-packs.yml`
  releases with the dataset revision. [CORE-2414]

## [0.33.1] - 2026-12-30

### Added

- **docs**: a set-up page for coding agents at `docs.legesher.io/agent-setup.md`.
  The button on the Onboarding page, now named "Onboard with an agent", copies a
  short prompt to paste into a coding agent. The agent reads the page, asks which
  languages you know, and sets up Legesher with you. [CORE-3370]
- **docs**: a reference page for every language pack on docs.legesher.io, in
  English, Spanish and Arabic. A page leads with the language's own release
  number and its stage, then lists what the language calls Python's keywords,
  built-in functions, exceptions and conventional names such as `self`, with
  the Python version each word starts at. The package release and the dataset
  revision are shown once, as release details. In Spanish and Arabic the pages
  carry the site's needs-review badge, because no speaker has reviewed the
  translation yet. [CORE-3105]

### Changed

- **docs**: the onboarding examples and the supported languages page now say "an AI model" where they named
  a model. [CORE-3235]
- **docs**: the Onboarding page goes from the button straight to the Onboarding
  Checklist. The box of MCP server settings and the small playground are no
  longer on it. The settings are in the MCP server's README, and the playground
  has its own page. [CORE-3370]
- **docs**: "Why Legesher" has a new closing section, "Welcome to a New Digital Future", and
  current figures for English speakers, on the English page.
- **install**: the one-line installers install `legesher` 0.33.0 and
  `legesher-language-server` 0.5.0, with `legesher-core` and `legesher-i18n`
  0.33.0 and `legesher-packs` 0.1.0. The language server they installed
  before, 0.3.1, lost the rest of a file after the first edit. Running one
  again over an earlier install upgrades it. [CORE-3219]
- **CI**: each platform runs the test suites in three jobs side by side
  (core, i18n, and the other five packages together) instead of one job that
  ran all seven in a row and was cancelled at its time limit on slower
  runners. The summary of a run lists every suite with its duration, test
  count and result. [CORE-3169]
- **docs**: the Supported Languages list and the counts in its text are built
  from the `legesher-packs` release pinned in `docs/scripts/requirements.txt`,
  where they were written by hand. `make check-generated-pack-reference` fails
  while the committed page data differs from that release. [CORE-3105]

### Fixed

- **docs**: "Why Legesher" shows `طَبْع` for `print` in Arabic, the word the Arabic pack uses, on the
  English, Spanish and Arabic pages.
- **legesher-language-server**: the server keeps the whole document after an
  edit. One keystroke after a file opened, it held only the character typed,
  so hover and highlighting stopped and a valid file could show a false syntax
  error. The server's own hover, highlighting and diagnostics now follow every
  edit. A file closed and opened again is completed from the text it has now.
  [CORE-3288]

## [0.33.0] - 2026-12-29

### Changed

- **legesher-i18n**: requires `legesher-packs` (`>=0.1.0,<0.2.0`), so `pip install legesher` installs every
  language pack from that package, and the words are read from there. The packs inside the `legesher-i18n`
  wheel stay in this release as a fallback; a later release removes them. [CORE-3104]
- **legesher**, **legesher-core**: from this release on, `legesher` requires
  `legesher-core` and `legesher-i18n` at its own version or later, and
  `legesher-core` requires `legesher-i18n` the same way. The three packages
  share one version, and each release now writes these floors itself. Before,
  a floor was raised by hand and could trail the code:
  `pip install -U legesher` could keep an older `legesher-core` or
  `legesher-i18n` that lacked something the new CLI uses. Upgrading one of the
  three now brings the siblings it requires up with it. [CORE-3121]
- **legesher-i18n**: the default Claude model is `claude-haiku-5-5`. The
  previous default was retired on 28 October 2025, so
  `legesher translate --full` with an Anthropic key failed unless a model was
  named. `--llm-model` or `LEGESHER_ANTHROPIC_MODEL` still picks another.
  [CORE-2320]

### Fixed

- **legesher-i18n**: an answer from a Claude model that thinks first is read
  instead of failing. A declined or cut-off answer is reported with its
  reason. [CORE-2320]

## [0.32.0] - 2026-12-22

### Added

- **Language packs**: Python's error messages and traceback lines are
  translated in 53 more packs, in a `messages` section of their 3.10, 3.11 and
  3.12 files, so every pack but English now carries them. Legesher's
  tracebacks in these languages show the translated wording in place of
  CPython's English. They are machine translations, not yet reviewed by native
  speakers. These packs now require `legesher-i18n` 0.28.0 or later, the first
  release that reads the section. [CORE-2028]

### Fixed

- **legesher-i18n**: the style guides ship inside the package, so
  `legesher translate --full` can build its model prompts from an installed
  wheel. The wheel did not carry them, and every model call failed with
  `Base style guide not found: .../site-packages/style-guides/python.yml`.
  **legesher**: `--full` no longer reports that failure as a success. When the
  model translates none of the names and texts in a file (and the identifier
  map translates none of its names; an entry that maps a name to itself does
  not count), the command exits 1, prints the reason and writes
  neither the translation nor the identifier map. When it translates only some,
  the translation is written and the summary line says how many were kept as
  written. With a legesher-core or legesher-i18n too old for this check, `--full`
  stops and says to upgrade them. **legesher-core**, **legesher-i18n**: a name or
  text the model did not translate (a failed call, an empty answer, or a name
  the Anthropic answer left out) is never stored in the identifier map or the
  translation cache. A map or cache written after a failed run by an earlier
  release can hold names mapped to themselves (`"total": {"ar": "total"}`);
  delete `.legesher/identifier_map.json` and `.legesher/cache.db`, or those
  entries, so those names are translated again. **legesher**: a directory run
  with a failed file saves the identifier map for the files it wrote (none, if
  it wrote none), and its summary line starts with `✗` instead of `✓`, with or
  without `--full`. [CORE-2659]

## [0.31.1] - 2026-12-15

### Fixed

- **legesher-core**: a lazy import (Python 3.15) is read as an import. In
  `lazy import input` the module name was translated as the builtin it is
  spelled like; it is now kept as written, as in a plain `import`, in both
  directions. Outside that statement `lazy` is treated as the other soft
  keywords are, and it is a plain name on a target older than 3.15.
  **legesher-language-server**: the editor's type-checker proxy reads a lazy
  import the same way when `lazy` is typed in English. It loads the Python
  3.10 pack tier, which has no word for `lazy`, so a lazy import written with
  the pack's own word is not read as an import there (the tier the editor
  loads is CORE-2345). [CORE-2931]

## [0.31.0] - 2026-12-14

### Added

- **Language packs**: Python 3.15's five new terms have a word in all 56
  packs, in a new `3.15.yml`: the soft keyword `lazy`, the built-ins
  `frozendict`, `sentinel` and `__lazy_import__`, and the exception
  `ImportCycleError`. On Python 3.15, `lazy import` and the other four now
  translate in both directions. The supported range is Python 3.10 to 3.15.
  The new words are experimental and waiting for native review; no existing
  word changed. [CORE-2833]

## [0.30.1] - 2026-12-14

## [0.30.0] - 2026-12-14

### Added

- **legesher**: `legesher migrate` moves a project's code to another release
  of a language pack's words, reporting every name the new words would read
  as something else; `legesher run`, `translate` and `guard` refuse a project
  whose recorded release has other words than the installed pack, and the git
  filter warns. **legesher-i18n**: each pack's word history, read offline.
- **legesher**: a project records the release of each language's pack its
  code is written in, as `pack_versions` in `.legesher/config.yml`, written
  by `legesher init`. **legesher-i18n**: a loaded pack carries that release as
  `metadata.pack_version`, read from the pack's own `__init__.py`.
- **docs**: every Markdown document says who it is for, in one line under its
  title: users, contributors or maintainers. `CONTRIBUTING.md` ("Who each
  document is for") gives the three lines and the files that carry none, and
  `scripts/tests/test_doc_audience.py` fails on a document whose line is
  missing, misplaced or not one of the three.

## [0.29.1] - 2026-12-13

### Changed

- **i18n**: the contribution repository is `legesher/in-your-language`. It was
  renamed from `legesher/language-packs`, and the old address redirects, so
  links in reviews already submitted keep working. Every pack's `REFERENCE.md`
  review template now links to the new name, and its "How to submit" steps
  match the reviewing guide: a suggested word adds an option and never
  replaces the current one, and only the Required boxes must be ticked. The
  Hugging Face dataset `legesher/language-packs` keeps its name.

### Fixed

- **legesher**: requires `legesher-core` 0.29.0 or later. 0.29.0 accepted
  `legesher-core` 0.28.3, which lacks `legesher_core.keyword_names` and the
  `round_trip` names its CLI imports, so an environment that kept core 0.28.3
  could not start `legesher`. A new check in `scripts/tests` installs each
  published package against the lowest `legesher-*` versions its metadata
  allows, imports its modules and resolves every sibling import in its files.
- **ci**: each release train sends its release commits and its tag in one
  atomic push. When GitHub refused a train's tag push, the version commit was
  already on `main` with no tag, and the train could not run again until the
  tag was made by hand. A refused push now leaves `main` and the tags as they
  were, and the train can run again. Each train builds its packages before the
  push and creates its GitHub release after it. The release checklist says
  what to do when a run stops partway.

## [0.29.0] - 2026-12-07

### Added

- **packs**: `legesher-packs`, a new package in `libs/packs/` holding every
  language pack, `version-index.yml` and each language's own release number,
  built from `libs/i18n/language-packs/` with the pack files byte for byte. It
  has its own version line from 0.1.0, declares Apache-2.0, names the Hugging
  Face dataset `legesher/language-packs`, and carries a manifest with a
  checksum for every file. **i18n**: the pack loader finds an installed
  `legesher-packs` ahead of the copy bundled in `legesher-i18n`; the monorepo
  tree still comes first.

- **legesher**: a localized script that uses a keyword's word as a name now
  says which word. A pack's word for a keyword is as reserved as the keyword
  is in English, so Swedish `för i i omfattning(3):` does not compile; until
  now `legesher run` printed only Python's "invalid syntax". It now names the
  file, line and column, the word and the keyword it stands for, after
  Python's error. `legesher translate` into English names it in a warning.

- **i18n**: `libs/i18n/scripts/collision_exposure.py`, an advisory report of
  how many names in real code a pack's words take. For each pack it localizes
  every file of the corpus (the running interpreter's standard library by
  default) and reads it back, then gives the share of files that no longer
  compile or that compile but differ, and the words responsible. With
  `--changed-since origin/main` it reports the packs a change touches beside
  their words where the branch left `origin/main`. It never blocks. Taking a
  pack from a revision always goes through tarfile's `data` filter; a Python
  without extraction filters (before 3.10.12 and 3.11.4) refuses instead of
  extracting unfiltered.

- **docs**: a Legesher Bridge API section on docs.legesher.io. Five guide pages
  (overview and first request, keys and sign-in, errors and limits, languages,
  versioning) and an endpoint reference that `starlight-openapi` generates at
  build time from `docs/public/api/openapi.json`, which is also served as-is at
  `/api/openapi.json`. The document is copied in from the API service and not
  edited here. `tests/api-docs.spec.ts` fails when an operation in the
  document has no id or no reference page, when the reference links a page the
  document does not back, or when the served document differs from the source.

- **legesher**: on Python 3.10 and 3.11, `legesher translate` and
  `legesher run` print a note for each language-pack word inside an
  f-string's braces that was left as written. Code inside f-string braces is
  localized on Python 3.12 and later.

- **legesher**: `legesher translate` warns when a name in English source is
  also a word of the target language pack and so does not survive the trip
  back (a loop variable `i` in Swedish, where `i` is the word for `in`).
  `--fail-on-collision` makes it an error and writes nothing for that file.

### Changed

- **docs**: the READMEs state the rule for a name spelled like a word of a
  language pack: the word is exactly as reserved as the English word it
  stands for, so a hard keyword's word (Swedish `i` for `in`) cannot be a
  name. The round-trip claim now says so, and what differs on Python 3.10
  and 3.11, instead of promising a byte-identical trip for every file.
  `libs/core/docs/names-and-pack-words.md` holds the rule and where the
  engine does not yet follow it, and a test across every pack holds the page
  to the engine.
- **install**: the one-line installers install `legesher` 0.28.3 and
  `legesher-language-server` 0.3.1, with `legesher-core` and `legesher-i18n`
  0.28.3. Running one again over an earlier install upgrades it.
- **legesher**: requires `legesher-core` and `legesher-i18n` 0.28.3 or later,
  so `pip install -U legesher` brings them forward too.

### Removed

- **docs**: the privacy page is removed. Its address, in every language,
  redirects to the Privacy Policy on legesher.io, and the getting-started pages
  link there. The old claim about translation corrections goes with it.
- **ci**: the `Monitor Python Releases` workflow. It could only be started by
  hand, it called a script that no longer exists, and it would have written
  pack files without going through the translations database.
  `libs/i18n/scripts/README.md` now describes the scripts that exist.

## [0.28.3] - 2026-11-24

### Fixed

- **i18n**: the review check, the intake report, the pack exporter and the
  corpus repair script read the identifier tables of every Python release
  that has one (3.13, 3.14 and 3.15), not only 3.13's. A word that needs
  Python 3.14 or 3.15 is reported with the release it needs wherever it
  turns up, and the review check no longer raises on a pinned Python that is
  not a version. Nothing changes for a shipped pack.

## [0.28.2] - 2026-11-23

### Changed

- **core**, **i18n**, **legesher**, **runtime**, **language-server**,
  **mcp**: the packages declare Python 3.14 and 3.15 in their classifiers.
  On 3.15 the CLI works since 0.28.0, which serves each language pack's
  newest file to a newer Python. The words Python 3.15 added (`lazy`,
  `frozendict`, `sentinel`, `__lazy_import__`, `ImportCycleError`) are not
  translated yet and stay in English.
- **install**: the one-line installers install `legesher` 0.28.1, with
  `legesher-core` and `legesher-i18n` 0.28.1. Running one again over an
  earlier install upgrades it.

## [0.28.1] - 2026-11-19

### Fixed

- **legesher**, **core**: upgrading from 0.27.0 with `pip install -U legesher`
  or `pipx upgrade legesher` installed the 0.28.0 CLI but kept `legesher-core`
  and `legesher-i18n` at 0.27.0, and every `legesher` command then failed with
  `ImportError: cannot import name 'continues_identifier' from
  'legesher_core.utils'`. The CLI now requires `legesher-core` and
  `legesher-i18n` 0.28.0 or later, and `legesher-core` requires
  `legesher-i18n` 0.28.0 or later, so an upgrade brings all three up together.

## [0.28.0] - 2026-11-19

### Added

- **i18n**: a language pack can carry the translations of Python's error
  messages and traceback lines, in a `messages` section exported from the
  translations database. The Spanish and Arabic packs carry theirs, and
  tracebacks render from the pack with no change in output. The CPython
  catalog that ships in `legesher-i18n` now holds only the English side. [CORE-2630]
- **i18n**: the language registry records the digits each language writes:
  `numeral_system`, the CLDR identifier of its native numbering system (`arab`,
  `arabext`, `deva`, `beng`, `thai`, `mymr` and others; `latn` for ASCII), and
  `decimal_separator`. The ten digits derive from the identifier. Urdu's
  numbering system is corrected to Extended Arabic-Indic, and Persian, Burmese
  and Kannada gain theirs.
- **core**: a numeric literal typed in the language's own digits (Arabic
  `٠١٢٣`, Persian and Urdu `۰۱۲۳`, Hindi `०१२३`, Bengali, Thai, Burmese and
  others) is read as ASCII, so `x = ١٢٣ + 456` translates and runs. Strings,
  comments and identifiers keep their digits, prefixed literals stay ASCII,
  and the engine never writes native digits: display and the return leg of a
  round trip carry ASCII digits, git stores the file as typed, and the
  round-trip check reports such source under the new layer `digits`.
- **docs**: the playground offers the right-to-left pack languages (Arabic,
  Hebrew, Persian and Urdu). Picking one lays out the editor, the output and
  the controls from right to left; a left-to-right language stays left to
  right, including on the Arabic pages. The engine the playground runs in the
  browser moves from 0.23.0 to 0.27.0.
- **vs-code**: the extension installs its own language server. When no
  `legesher-lsp` is found it offers an Install button (and the
  `Legesher: Install Language Server` command), downloads a pinned,
  checksum-verified uv into its own storage, and installs Python 3.12 and the
  server from a hash-locked requirements file that ships with the extension. A
  new extension release that ships a new lock updates the server on its own.
  `legesher.serverCommand` is never written: the setting, then `legesher-lsp`
  on `PATH`, then the extension's install, are tried in that order.
- **install**: one-line installers, `install/install.sh` for macOS and Linux
  and `install/install.ps1` for Windows. Each finds or installs a pinned,
  checksum-verified uv, installs the `legesher` CLI and the `legesher-lsp`
  language server as uv tools with every package pinned to an exact version,
  puts uv's tool folder on PATH, and installs the VS Code extension when `code`
  is on PATH. Neither asks a question; both refuse ARM64 Alpine and Windows on
  ARM, which lack ready-made builds of a dependency.

### Changed

- **mcp**: the `libs/mcp/Dockerfile` image installs `legesher-mcp` 0.3.1.
- **docs**: the header has one language selector, for the page language. The
  code-language picker moves onto the localized code sample, in a title bar
  with the programming language and a copy button. The code language is still
  a separate, saved choice, and the playground still starts from it.
  [CORE-2761]

### Fixed

- **mcp**, **core**: the MCP server's output schema, its localized-code skill
  and its AGENTS template name the round-trip layers `punctuation` and
  `digits` and say they are by design: git keeps the file as typed, and an
  agent changes nothing when the canonical form compiles, at least one
  divergence is listed, none is hidden or in another layer, and no name
  finding is counted. The MCP
  `round_trip` result gains `finding_count` for that check. The round-trip
  report's schema version is 1.2.0.
- **i18n**, **legesher**: `legesher run`, `translate`, the git filter and
  localized tracebacks work on Python 3.15. A Python newer than every tier of a
  language pack is served the pack's newest tier, so words that 3.15 added stay
  in English until the packs carry a 3.15 tier.
- **legesher**: on Windows, `legesher init`, `legesher config set` and
  `legesher git setup` write `.legesher/config.yml` with LF line endings, as on
  macOS and Linux. They wrote CRLF, so a config shared between Windows and other
  systems showed as a whole-file diff.
- **docs**: in the playground editor, a click puts the caret on the line under
  the pointer, and the caret and selection are drawn on their own line; the
  site's prose spacing had pushed them down a line or more.
- **docs**: Cmd+Enter (Ctrl+Enter on Windows and Linux) runs the playground
  program, as the page says, instead of inserting a blank line.
- **docs**: playground errors, standard error and the empty-run note get their
  own colour and weight; the styles never reached output written at run time.
- **docs**: the playground editor has a dark theme that follows the site's, so
  code stays readable in dark mode.
- **docs**: review badges in the sidebar sit a word space after their label
  again. Astro 7's default HTML compression had dropped the space and put each
  badge against its label; the docs build now collapses whitespace to one
  space, as it did on Astro 6.
- **docs**: code on the docs site shares one palette, the one the ordinary
  code blocks use (light and dark). The localized sample takes it in full; its
  yellow and green had fallen below 2:1 in light mode. The playground editor
  takes it too, in both themes, and leaves builtin and call names in the text
  colour. Every token stays at 4.5:1 or more at rest and on the selection,
  word and search matches and bracket highlights, and the search panel
  follows the theme. The sidebar review badges are one soft amber label in
  the text font, so Arabic letters join.

## [0.27.0] - 2026-11-18

### Added

- **docs**: the docs site links to the Legesher account app: a sign-up link for
  everyone, and a link to the reader's account when they are signed in at
  app.legesher.io. The site reads the account app's sign-in cookie in the
  browser to choose; it loads no sign-in code, makes no request and sets no
  cookie for this, and the privacy page says so. The link is in the header in
  a wide window and under the sidebar in a narrower one. [CORE-2732]

### Fixed

- **legesher**: `legesher run`, `legesher config`, `legesher git status` and
  the git clean filter work straight after `legesher init`, in a git
  repository or outside one. `init` wrote a config the other commands could
  not read, so the language fell back to English and `run` failed with a
  `SyntaxError`. `init` and `git setup` now write one shape in one place (the
  repository's root inside a git repository), `init` also records every
  language chosen as `languages`, a config written by an earlier `init` keeps
  working as it is, and `git setup` no longer resets the settings it was not
  given. A setting the project config does not name comes from the user
  config, a config file that cannot be used is reported by name instead of
  silently ignored, and a home directory kept in git is no longer treated as
  a project's repository. When a script does not compile, `run` says which
  language it was read as.

## [0.26.0] - 2026-11-18

### Added

- **mcp**: `libs/mcp/Dockerfile` builds the published `legesher-mcp` into a
  container image, with the images pinned by digest, the tools by version and
  their dependencies by date. `make test-mcp-docker` builds it and drives a
  session against the image. The README links the server's Glama listing.
- **core**: the Arabic comma and semicolon (`،` `؛`) and the fullwidth comma,
  semicolon, colon and parentheses (`，` `；` `：` `（` `）`) are read as their
  ASCII marks in code position, so a program typed on an Arabic keyboard or
  with a fullwidth input method translates and runs. Strings and comments keep
  their marks. The engine never writes these marks: display and the return leg
  of a round trip carry ASCII punctuation, git stores the file as typed, and
  the round-trip check reports such source under the new layer `punctuation`.
  `legesher guard` still refuses the fullwidth marks in code position.

### Changed

- **release**: the foundation release on GitHub carries only the `legesher`,
  `legesher-core` and `legesher-i18n` wheels and sdists, and each package's
  version counts only the commits that change that package. [CORE-2604]
  [CORE-2627]
- **docs**: the README, the VS Code extension README and the getting-started
  page install the extension from the VS Code Marketplace and the language
  server from PyPI with `pipx` or `uv tool`. On the English, Spanish and
  Arabic getting-started pages, step 2 describes the walkthrough the extension
  opens on first run, button and command names are in bold, and the supported
  languages section is a short summary that links to the full list. [CORE-2217]

### Fixed

- **docs**: on the Spanish and Arabic pages, code samples start in the page's
  language when the reader has not picked a code language. A pick made with
  the code-language picker still wins on every page. [CORE-2760]
- **legesher-vscode**: 0.1.8. The extension icon is 512 by 512 pixels, within the
  Visual Studio Marketplace's 1024 by 1024 limit, so the package can be published.
- **core**: an implicit parameter (`self`, `cls`) typed in another Unicode form
  of the pack's word (decomposed, fullwidth, a presentation form or a ligature)
  translates as that word, as keywords and builtins already do.

### Security

- **mcp**: `legesher-mcp` requires the MCP Python SDK (`mcp`) 1.30.0 or later,
  the first 1.x release outside every security advisory published for the SDK.
  Installing or upgrading the server moves an older SDK already in the
  environment to 1.30.0 or later.

## [0.25.1] - 2026-11-03

### Fixed

- **i18n/runtime**: tracebacks localize their structure and messages from an
  installed package, with no translations database present. [CORE-1679]
- **cli**: `legesher run` reports an error in the script from the script's first
  frame, as `python script.py` does. [CORE-2552]

## [0.25.0] - 2026-11-03

### Added

- **mcp**: `glama.json` at the repository root names the maintainer who can
  claim and edit the `legesher-mcp` listing on Glama. [CORE-1424]

### Changed

- **ci**: the core, i18n, legesher, language-server and mcp suites run on one
  worker per CPU, in CI and in `make test`.
- **ci**: the push-to-main test matrix's Windows job runs the same suites
  green as the other legs, with a longer time budget.

### Fixed

- **cli**: `legesher git setup` writes the filter-process launcher and the
  guard hook with LF line endings on every platform; on Windows they were
  written with CRLF, which `sh` does not run.
- **i18n**: the export manifest names its files with forward slashes on
  every platform; an export run on Windows filed them under backslash keys.
- **legesher-vscode**: 0.1.6. The README packaged into the `.vsix` links the
  language server's README and the extension's LICENSE by absolute URL, so the
  Marketplace rendering resolves them; its install steps name the Marketplace
  and keep the `.vsix` as the fallback.
- **core/language-server**: a name after a dot, a keyword-argument name and a
  module path keep their spelling in both directions when they are spelled
  like a builtin, so `mismo.rango` becomes `self.rango` and `os.open` stays
  `os.open`. The language server's proxy follows the engine. [CORE-2237]
- **core/mcp**: the round-trip check no longer reports VERIFIED for code it
  cannot vouch for; such a trip reads `round-trip NOT VERIFIED`. [CORE-2237]

### Security

- **legesher-vscode**: 0.1.7. The packaged extension bundles `js-yaml` 4.3.2
  and `brace-expansion` 5.0.12, releases with published security fixes.

## [0.24.0] - 2026-11-03

### Moved

- **core/cli**: the map family — the register map, mapping log, map-driven
  prose replay, `translate_code_with_map`, and the `legesher map` CLI —
  moved to the commercial map engine. Building, persisting, sharing, and
  verifying the map is a paid capability; the authoring toolchain in this
  repository is unchanged and never required the map. The artifact
  normalization/hash contract stays open in `legesher_core.text_identity`.

### Changed

- **ci**: the foundation, mcp and language-server release trains run in the
  `release` environment and wait for a maintainer's approval before they
  version anything.
- **mcp**: the no-telemetry promise in the `legesher-mcp` README, package
  docstring and MCP instructions is withdrawn ahead of an opt-in usage
  report; the server still sends nothing. [CORE-2252]
- **core/cli**: the clean filter runs as git's long-running filter process,
  so a git command starts it once instead of once per file. `git status`
  over a Django checkout with all 2,932 `.py` files stat-dirty took 1,548.7 s
  with a Python start per file and takes 12.2 to 13.6 s through the process
  (17.8 to 22.6 s on the same machine under heavy load).
  `legesher git setup` configures `filter.legesher.process` and keeps the
  single-file `clean` command for git older than 2.11. Git fails a whole
  command when a filter process ends before its handshake (a missing
  single-file command is only a passthrough), so the process runs through a
  launcher in `.git/legesher/filter-process` that answers the handshake
  itself and only then starts the `legesher-filter` which ran setup, or the
  one on `PATH`. A filter that is missing, broken or too old then costs only
  that file's filtering, and git stores it as written. [CORE-2297]
- **core/cli**: git stores each file in its author's language. The clean
  filter no longer translates to English. It rewrites a stray keyword to the
  language its block is stored in and changes nothing else: an English hard
  keyword such as `if` typed into a Spanish file is stored as `si`, and your
  own language's keyword typed into a file stored in another language is
  rewritten only when a parse confirms it is a keyword. Names, builtins,
  strings, comments, whitespace and line endings are returned byte for byte,
  and the filter never fails. A file's language is read from its committed
  version, or from a new file's own text, among English and your configured
  language: a reading counts only when the file parses under it, and the
  language with the most keywords wins, so one slip never converts a file. A
  file in a third language is left as written unless every keyword it uses is
  spelled the same in your language, which closely related languages can do;
  in-file region markers will make each block's language explicit.
  `legesher git setup` configures the clean filter only
  (`legesher-filter --clean --path %f`). Smudge is off by default;
  `--keyword-smudge` opts in to rendering an English file's hard keywords in
  your language on checkout, and only when the clean filter can store the
  rendering back exactly. Running setup again without the flag removes a
  smudge configured earlier in the same scope, and says so when one is still
  active in another, such as the global config. [CORE-1841]
- **cli**: the runtime import hook claims only files it will translate.
  It claimed every `.py` on the path, the standard library and installed
  packages included, and recompiled each from source with no bytecode
  cache, so a standard-library-heavy import cost 7 to 18 times its stock
  cost. Modules in the standard library and installed-package directories
  (including any site-packages or dist-packages directory) now load through
  the stock machinery, and a project file is claimed only when its first 16 KiB
  contain one of the pack's native keywords as a whole word; nothing is
  parsed to decide. Measured with a fresh process per sample, the
  standard-library imports from the ticket now cost 1.05 to 1.21 times
  the unhooked import. A native file whose first native keyword sits past
  that bound is not claimed; per-file language headers (CORE-1539) will
  remove the bound. Files the hook does translate are no longer recompiled
  on every run: their compiled code is cached in `__pycache__` under a
  Legesher-specific name (`<module>.<tag>.legesher-<lang>.pyc`, with the
  usual `.opt-N` tag under `-O`) that the stock loader never opens. The
  cache is keyed by a hash of the source bytes, the pack's language,
  versions and vocabulary, the engine's own code and version, the CLI
  version, the optimization level and the interpreter's bytecode magic
  number, never by modification time. It is written atomically with the
  source file's permissions, skipped under `PYTHONDONTWRITEBYTECODE`, and
  never replaces or removes a stock `.pyc`. `get_bytecode_cache_stats()`
  reports its hits, misses, writes and write errors. [CORE-2205]
- **legesher-vscode**: the `legesher.telemetry.contributeToMLTraining` setting
  no longer describes data collection that does not happen. The setting's
  `markdownDescription` and the Marketplace README both said that turning it on
  sends translation corrections and their code context; no telemetry event is
  gated on the setting, `telemetry.ts` has no correction event, and
  `promptMLConsentOnFirstCorrection` is never called. Both now say what is true
  today: the setting records consent, and no correction events are sent. The
  docs-site privacy page still states the old claim and is corrected
  separately. [CORE-1347]
- **legesher-vscode**: the `legesher.telemetry.contributeToMLTraining` setting
  description no longer calls the feedback "anonymous": events carry a
  pseudonymous machine id added by the bundled VS Code telemetry library, and
  the description now says so. The Marketplace README and the docs-site privacy
  page state the same precise claim (no code content, no file paths, no
  identifiers we collect) established for `legesher.telemetry.enabled`.
  [CORE-2077]

### Added

- **i18n**: Four languages join, completing the partial languages the
  translations database already held: Swahili (`sw`), Nepali (`ne`),
  Filipino (`tl`, BCP 47 `fil`) and Xhosa (`xh`), for 56 in all. Each pack
  covers all 184 terms, ships `experimental` and unreviewed by a native
  speaker, and follows its own new style guide. Their values are written the
  way Python writes its own reserved words, lowercase with the words of a
  multi-word name run together (`hitilafuyathamani`, `मानत्रुटि`,
  `pagkakamalisahalaga`, `impazamoyexabiso` for `ValueError`); capitals and
  underscores are left to the programmer's code, and the database keeps each
  value's word boundaries. The Swahili script policy refuses `q` and `x`,
  which Standard Swahili never uses, so an untranslated English value cannot
  ship. [CORE-2181] [CORE-2477] [CORE-2478] [CORE-2479] [CORE-2480]

- **i18n**: Ukrainian (`uk`) is the 52nd language. The pack covers all 184
  terms (39 keywords, 73 builtins, 70 exceptions, `self` and `cls`), ships
  `experimental` and unreviewed by a native speaker, and follows a new
  `style-guides/uk.yml`: infinitive verbs, CapWords exceptions
  (`ПомилкаЗначення`), and words spelled with an apostrophe written without
  it (`обєкт`), since the keyboard apostrophe cannot appear in an
  identifier. [CORE-1644]

- **cli**: `legesher guard` refuses what must not be committed: bidi
  reordering controls, invisible characters outside string and comment
  prose, Arabic tatweel, identifier characters outside every supported
  script, content that is not UTF-8 or declares another encoding, and
  keywords out of their block's stored form. `--staged` checks
  the staged Legesher files; paths check files on disk. Findings print as
  `path:line:column: check: message`, and the exit status is 0, 1 with
  findings, or 2 when the guard cannot run. `legesher git setup` and
  `legesher init` install a pre-commit hook that runs it, honoring
  `core.hooksPath` and naming the `legesher` that installed it; an existing
  pre-commit hook is never overwritten, and `--no-hook` skips or removes
  it. [CORE-1841]
- **cli**: `legesher guard --diff BASE` checks only what changed from `BASE`
  to `HEAD`, read at `HEAD` and judged against each file's version at `BASE`,
  for a pull-request check; it compares the two trees, so a shallow clone
  needs only the base commit. A file counts as Legesher's when the base's or
  the head's `.gitattributes` marks it, and the language comes from the
  base's `.legesher/config.yml` (English when the base names none, never
  the pull request's own), so nothing a pull request changes in its tree
  relaxes what it is judged by. The workflow that runs the check is another
  matter: on `pull_request` it is read from the pull request itself, so
  `.github/workflows/` needs its own protection. A symlink marked for
  Legesher is refused in both modes, since the guard cannot check what it
  points to. Diff mode refuses every such symlink in the tree, and every
  symlink or submodule under `.legesher/`, changed or not, since a change
  elsewhere can use a link already there. `--format github` prints each
  finding as a GitHub Actions annotation. Both modes also check `.legesher`
  and everything under it, in any letter case: no symlinks or submodules;
  `config.yml`, `metadata/*.yml`, `translation_memory.json` and
  `identifier_map.json` parse and match their rules, with
  `metadata.directory` kept under `.legesher/` (no `..`) and no recorded
  path leaving the repository. Any other file there is never loaded. Text
  output quotes a path holding a control character. Upgrading: a custom
  `metadata.directory` outside `.legesher/` is now a finding, and a
  repository that already holds a marked symlink fails every pull request
  until the link is replaced with the file it points to. [CORE-1323]
- **i18n**: the translations schema v2 has a generated reference,
  `libs/i18n/docs/schema-v2-reference.md`, covering every table, column,
  index, trigger and view. Structure is parsed from `schema_v2.sql` and the
  descriptions live in `schema_v2.descriptions.yml`; the generator refuses
  when the two disagree, and `make check-generated` now also fails when the
  page is stale. Regenerate with `make generate-schema-reference`. [CORE-2232]
- **legesher-vscode**: a translated file no longer opens covered in Unicode
  warnings. VS Code's ambiguous-character check reports Arabic Alef (U+0627)
  as a likely impersonation of Latin `l`, Cyrillic small a (U+0430) of `a`
  and Turkish dotless i (U+0131) of `i`, so it fired on nearly every
  identifier in a Legesher file. When such a file is on screen the extension
  now offers, once, to add `editor.unicodeHighlight.allowedCharacters` to
  that workspace's settings, carrying only the characters that file's own
  language pack uses that VS Code would otherwise flag: two for Arabic, one
  for Amharic, twelve for Russian. Nothing is read from or written to the
  user's own settings and no `configurationDefaults` ship, so the check is
  untouched on every other repository. Invisible- and bidi-character
  detection stays on and every other script's confusables stay flagged. The
  offer is gated on workspace trust: VS Code registers the setting
  `restricted: true`, so an untrusted repository's allowance is ignored
  outright, and Legesher neither prompts nor writes in one. Legesher's own
  guards are narrower than the check being relaxed and do not replace it: the
  git clean filter rejects bidi controls, `Cf` and `Default_Ignorable`
  invisibles, tatweel and unsupported-script identifier characters on commit,
  but nothing at the Legesher layer looks for confusables.
  `editor.unicodeHighlight.allowedLocales` cannot do this job: VS
  Code's locale table holds only its own display languages, so `{"ar": true}`
  is discarded silently, and its per-locale maps cannot reach the shared
  table that holds Arabic Alef in any case. This repository's own
  `.vscode/settings.json` now carries the same allowance, derived from all 51
  packs, so the language-pack files read cleanly on checkout. [CORE-1978]
- **i18n**: error-message renderings can now be generated, and every one
  carries provenance. Messages are sentences with grammar and `{slot}`
  placeholders, not identifiers, so the term-generation lane never applied
  to them — the catalog's second data class could not take model
  suggestions at all. `scripts/translate/generate_messages.py` is its lane:
  one call per locale, a prompt that states the placeholder contract (slots
  survive byte-for-byte and may move as the grammar requires — they are
  substituted by name, so order is free), and every suggestion written
  through the locale-addition gate, where placeholder preservation is a
  mechanical check per rendering, not a review item. A locale with any
  invalid rendering writes nothing. The run takes a cost ceiling and
  refuses to enforce one it cannot measure. `message_translations` gains
  `source` / `model_version` / `created_by`; fresh activations include
  them, `scripts/add_message_provenance.py` retrofits existing databases,
  and both write paths refuse an un-migrated database rather than silently
  dropping provenance. [CORE-1881]
- **i18n**: localized error messages can now gain languages. The message
  catalog's seeder is append-once by design — templates and their
  translations enter together, and revisions land as a new version — which
  left no path to add a locale to templates that already exist: the catalog
  was frozen at Arabic and Spanish. `scripts/add_message_locale.py` is that
  path. It writes only `message_translations`, against the template rows
  already present, with the seeder's own validation: every `{placeholder}`
  in a translation must match its template's declared set exactly (a
  translated placeholder breaks substitution silently, and the failure would
  only surface in a learner's traceback), stored strings carry no bidi
  control characters, the locale must already exist in the registry, and a
  locale is added all-or-nothing across an implementation's templates.
  Re-running an addition that is already stored is an explicit no-op, and a
  locale that predates a later-seeded version tier catches up by inserting
  only the missing rows — never a duplicate, never a revision. [CORE-1850]
- **vs-code**, **language-server**: the language roles are named — canonical /
  file / working / known — and carried separately end to end. One
  `legesher.targetLanguage` setting used to mean both the language a file is
  written in and the language its reader wants, which are the same only on
  your own files; hover decoded a Farsi file into English for a Portuguese
  speaker because English was the only thing the model could express. New
  settings `legesher.workingLanguage` (what you read and write in) and
  `legesher.knownLanguages` (what you read comfortably — seeded from the
  working language, so nothing needs configuring to start) replace it;
  `legesher.targetLanguage` keeps working as a deprecated alias. A
  `Legesher: Manage My Languages` command edits the known set, the language
  picker lists known languages first, and a file already in a known language
  raises no mismatch signal. The file and working languages reach the
  language server as separate `initializationOptions` slots, with the old
  slot still honoured for older clients — the protocol groundwork for
  rendering someone else's file in your own language. [CORE-1760]
- **i18n**: the language canon is published as its own HuggingFace dataset,
  `legesher/language-canon` — 9,375 terminology decisions across 51 languages,
  recording which rendering was chosen for each programming concept and how
  much review stands behind it. It completes the three-artifact split the names
  had been blurring: the corpus is the evidence, the canon is the decision, the
  packs are what ships. Two configs, `canon` and `locales`, joined on `locale`.

  It is published early and says so on the card: every rendering sits at
  `machine` or `experimental`, nothing has reached `reviewed`, and 32
  renderings have had input from a single native speaker — which shows up as
  the reviewer's role rather than as a promotion, because one voice is not a
  consensus. What moves a rendering up the ladder is still being defined, and
  the card says that rather than implying a threshold exists.

  Contributor identities are never published: where a native speaker made a
  selection, the artifact records the role and not the person. [CORE-1985]

- **language-server**: releases on its own version and tag
  (`language-server-vX.Y.Z`), the model `legesher-mcp` uses, and the manual
  PyPI publish workflow has a `language-server` target, so editors other than
  VS Code can install the server by name once it is published. [CORE-2203]

### Fixed

- **cli**: packages that ship data files now work under the runtime import
  hook. The hook's loader had no resource reader, so `importlib.resources`
  raised "Can't open orphan path" for any package it claimed, and
  `import requests` failed inside certifi. The loader now returns the same
  file reader the stock loader uses. Its `get_data` also translated every
  path it was handed, so `pkgutil.get_data` returned a rewritten text file
  and raised on a binary one; files other than the module's own source now
  come back byte for byte. Module paths are now absolute, as the stock
  finder makes them, so package data found through a relative `sys.path`
  entry still resolves after the working directory changes. The hook still
  reads and writes no bytecode
  cache, so it never runs a stock `.pyc` in place of the source it
  translates. [CORE-2204]
- **cli**: The runtime import hook now honors PEP 263 coding
  declarations. It read every module as UTF-8, so a module declaring
  `# -*- coding: latin-1 -*-` with non-ASCII latin-1 bytes imported without
  the hook and raised `UnicodeDecodeError` from inside it. Source is now
  decoded the way the stock loader decodes it, and bytes that are invalid
  in the declared encoding raise the same `SyntaxError` stock Python
  raises, naming the file; a file the stock compiler accepts but cannot be
  decoded as text (possible on Python 3.10 to 3.13) is imported untranslated,
  as stock Python imports it. The hook also now resolves module names
  exactly as stock Python does. It leaves names owned by built-in and frozen
  modules alone, so a user's `math.py` no longer replaces the built-in
  `math`, and for everything else it asks the standard path finder which
  file would load and claims only a source file. A compiled extension therefore wins
  over a same-named `.py` file again (mypyc and aiohttp ship such pairs),
  an earlier `sys.path` entry wins over a later one, a lone `.pyc` is left
  to the stock loader, and on a case-insensitive filesystem a name that
  differs only in case no longer loads the wrong file. The path check that
  claimed to prevent traversal is removed: module names are already
  limited to identifiers, which rules out every traversal shape, and the
  check made a symlinked package directory skip translation. [CORE-2206]
- **core**: the tree-sitter backend now translates `except*` (PEP 654, Python
  3.11+) and `type` statements (PEP 695, Python 3.12+). It previously left
  both in English while translating everything around them, silently
  under-translating the file. The token backend already handled them, so the
  same source translated differently depending on which backend ran, and
  because Legesher's clean and smudge filters must be exact inverses, a team
  split across the two backends could produce round-trip asymmetries.
  `except*` reaches the grammar as an `except` token followed by `*`, so the
  backend now consults the pack's compound `except*` entry in both
  directions instead of the bare `except` one, which matters for every pack
  whose two renderings differ. The PEP 695 keyword is matched only on the
  anonymous `type` token that introduces a type alias, so type annotations
  and the `type()` builtin are untouched. The two backends are now
  byte-identical on both constructs across all 51 shipped packs, on the
  pack versions where each construct exists: 3.11+ for `except*`, 3.12+ for
  the `type` statement.
  [CORE-1345]
- **language-server**: the output channel is readable again. Every line the
  server logged went to stderr, which an editor renders undifferentiated as
  `[error]`, so a healthy startup produced roughly forty red lines and a
  genuine crash sat among them unnoticed. Log records now travel over the
  LSP's own `window/logMessage` notification carrying the level they were
  written at, so information reads as information and an error stands out;
  stderr is kept for what happens before a client connects, and what was held
  waiting for a connection that never came is written there rather than
  dropped. Ten lines of leftover `DEBUG:` instrumentation are gone from the
  initialize path, and the languages in effect are reported once, after they
  settle, rather than slot by slot. [CORE-1979]
- **language-server**: JSON-RPC payloads are no longer dumped into the log by
  default. pygls logs every message it sends and receives at INFO, including an
  8KB client-capabilities blob and every hover and diagnostic response, which
  put text from the file being edited into a log nobody asked to keep. Payload
  logging now rides the client's trace setting (`legesher.trace.server` in VS
  Code): `off` logs the server's own messages, `messages` adds its debug
  detail, and only `verbose` includes payloads. No text out of the open file is
  logged at `off`, though an error can still name the document's path; the
  debug detail that `messages` unmutes does name identifiers read out of it.
  The setting is honoured both at
  initialize and through `$/setTrace`, so it can be turned on and back off
  without restarting the server. [CORE-1979]
- **language-server**: diagnostics forwarded from the Pyright backend crashed
  at serialization time and put a red error notification on screen.
  `forward_diagnostic` built each `Diagnostic` with the backend's raw integer
  severity (and defaulted to the integer `1`), but `lsprotocol` wants the
  `DiagnosticSeverity` enum — cattrs calls `.value` on the field when the
  response is sent, so no input made this path serialize. Wire severities are
  now converted at the proxy boundary; absent or out-of-range values fall
  back to Error rather than crashing the response. [CORE-1977]
- **language-server**: hover and diagnostics from the Pyright backend reach
  the editor for files written with translated keywords, when
  `pyright-langserver` is installed. Every such request failed with `'<=' not
  supported between instances of 'Position' and 'Position'`, logged at ERROR
  in the output channel, and fell back to Legesher's own answer, because the
  proxy handed its source map a position type that cannot be compared.
  Positions are now converted where they enter the map. Gaps the error hid
  now show on localized files until their own fixes land: the backend's
  hover for a localized builtin takes precedence over the localized one
  (CORE-2179); and a hover between an edit and the next diagnostics request
  is answered from the text before the edit (CORE-2160). [CORE-2227]
- **language-server**: hover and diagnostic ranges from the Pyright backend
  land on the right characters of a localized file when a translated keyword
  follows other code on its line, starts any line of an indented block but
  the first, or sits below a multi-line string (such as a docstring) or a
  backslash continuation. The source map placed those keywords too far
  left, and below a docstring too many lines up, so a range there came back
  on the wrong characters. Each translated word is now mapped at its own
  line, shifted by the width change of the words translated before it on
  that line. [CORE-2343]
- **language-server**: the Pyright backend no longer reports localized
  builtins, exceptions or annotation types (`imprimir`, `errordevalor`,
  `entero`) as undefined, or a localized `self` as a misnamed parameter. The
  proxy now translates them with the keywords, the way `legesher run` does,
  so Pyright checks the program that runs; like the engine, it also renames a
  user's variable spelled like a builtin (CORE-1107). Two differences from
  the run remain: a word typed in another Unicode form than the pack's is not
  matched (CORE-2352), and `NotImplemented` and `Ellipsis` keep Python's
  spelling, which the engine does not yet (CORE-2219). Hovering a localized
  builtin now shows Pyright's English description of it in place of
  `Unknown`, still ahead of the localized hover (CORE-2179). [CORE-2342]
- **language-server**: every request is answered in the language of the
  document it is about. The server read one language at initialize, so with
  files in several languages open, only files in that language (and English)
  were highlighted, explained on hover, completed or checked; the rest came
  back as successful, empty answers, and diagnostics reported their keywords
  as syntax errors. Clients now name each document's language with a
  `legesher/documentLanguage` notification (`{uri, language}`); a document
  the client has not named is served in the configured file language, as
  before. A document whose language has no loadable pack is reported rather
  than answered as an ordinary file: a one-time warning names the language,
  `legesher/status` lists the document, semantic tokens and hover return no
  result, and completion and diagnostics return empty lists instead of
  answers read in the wrong language. [CORE-1976]
- **legesher-vscode**: files written in different languages work side by
  side in one window. The extension restarted the language server whenever
  focus moved to a file detected in another language, and a file the server
  had not been restarted for got no highlighting or hover. It now tells the
  server each file's language as the file opens and whenever that changes,
  and restarts the server only when the configured languages change.
  [CORE-1976]
- **legesher-vscode**: a language server that stops unexpectedly is no
  longer started again by the language client, outside the extension's
  control. The client's close handler returned vscode-languageclient's value
  for "restart" while its comment said "do not restart", so a server binary
  that died during startup, such as a broken install, was relaunched in a
  tight loop for as long as the window stayed open. A closed connection now
  stays closed, and only the extension starts the server: once for each
  change to the configured languages, each
  `Legesher: Restart Language Server` or Retry on a failure notice, and,
  after a failed start, the next switch to a Python file or edit to a
  Legesher language setting. A server that crashes after it has started
  stays stopped until the user restarts it or changes the configured
  languages. vscode-languageclient says so in a notice, but the status bar
  does not show the stop yet (CORE-2322). [CORE-2316]
- **core**: en-target translation no longer emits broken except clauses. The
  en pack ships its exception entries as lowercase identity mappings
  (`typeerror: typeerror`), and `merge_exception_translations` PascalCased
  only the keys, so the en-target translator rendered `except TypeError:` as
  `except typeerror:` — invalid Python through a public API. The engine now
  canonicalizes identity values to the Python builtin exception name, so
  `except TypeError:` round-trips unchanged and any future pack with the same
  quirk cannot emit broken code. The pack data itself still ships the
  lowercase values; correcting it rides the gated pack-correction path.
  [CORE-1570]
- **legesher/runtime**: the import hook broke dotted stdlib imports —
  `import http.client` raised `ModuleNotFoundError` whenever the hook was
  installed. The finder claimed packages such as `http` with an empty
  submodule search path, so no finder could locate their submodules, and it
  resolved a dotted name by joining the full dotted path onto the parent
  package's search entries, so submodules of translated packages were never
  found either. Package specs now carry the package directory as their
  submodule search path and submodule lookups resolve only the final name
  component, so stdlib imports delegate to the normal import machinery and
  translated submodules load through the hook. The hook also now actually
  translates: its native-source detection probed an attribute the translator
  never had, so every native-language module previously reached the Python
  compiler untranslated and failed with `SyntaxError`. Detection is now
  parse-first: source that already parses as valid Python imports as-is,
  and only source that fails `ast.parse` (native keywords in keyword
  position) is translated, so plain-English modules that merely share a
  word with the pack's native vocabulary are left untouched. Source that
  fails to parse can also be plain English with a genuine syntax error, and
  translating it rewrites unrelated identifiers and usually plants an
  earlier error, so a translation that does not itself parse is now
  discarded: the compiler reports the user's own error on the user's own
  line. A leading UTF-8 BOM is stripped once when the source is read, ahead
  of both the parse probe and the translator, so a UTF-8-with-BOM native
  module no longer keeps its first keyword untranslated and fails to
  import. A native-language module that happens to parse as valid Python is
  still imported untranslated, as before this fix; header-driven detection
  (CORE-1539) is the durable answer. Modules loaded through the hook also
  now get `__file__`: their specs never declared a location, so the import
  system left it unset. [CORE-1209]
- **cli**: `legesher init` no longer prints an unqualified "✅ Legesher setup
  complete!" when its git step failed. Git integration is deliberately
  soft-fail — outside a git repository, or when the filters cannot be
  configured, init warns and continues — but the closing banner then
  contradicted the warning the user had just read. The git step now reports
  its outcome: on failure the banner notes that git integration was skipped
  and points to `legesher git setup`, and the created-files list stops
  claiming `.gitattributes` and `.git/config` were updated when they were
  not. [CORE-1401]
- **vs-code**: the translation panel sent the document's full filesystem path
  to its webview, exposing the OS username and directory structure to the
  webview context; the panel header only ever showed the filename. Only the
  basename crosses the boundary now. [CORE-597]
- **i18n**: the Japanese pack's `divmod` did not compile on the interpreters it
  claimed to support. Its rendering, `ディビジョン・モジュール`, separates the two
  halves of the compound with `U+30FB KATAKANA MIDDLE DOT` — ordinary Japanese
  orthography, and a valid Python identifier character only from CPython 3.13
  (Unicode 15.1). On 3.10, 3.11 and 3.12 it is a `SyntaxError`, so any file
  using it failed to parse. The 3.10 base pack now carries the dot-free
  `ディビジョンモジュール` — the same reading with the separator removed — and the
  3.13 overlay restores the canonical spelling, the same version tiering
  Sinhala already uses for its ZWJ conjuncts. The gate that should have caught
  this checked a two-character denylist (ZWJ, ZWNJ) against a 5,674-codepoint
  difference between the two interpreters' identifier rules; it now checks the
  whole measured difference. [CORE-1905]
- **i18n**: five English packs declared `community_reviewed: true` while no
  native-speaker review exists for any pack in the release. The field is now
  `false` on all five, which is what the maturity ladder and the published
  dataset card have said all along. [CORE-1905]
- **i18n**: the published language-packs dataset card left four things for a
  reader to discover on their own. It now states them: that a small class of
  Thai renderings is NFKC-unstable and why that is harmless (Python normalises
  identifiers when it parses them, so the typed spelling and the bound name
  differ in bytes but name the same identifier); that the vocabulary is
  machine-drafted and maintainer-curated with no native-speaker sign-off on any
  pack; that the companion corpus holds Arabic renderings of JavaScript
  concepts this dataset does not cover; and that joining the two datasets needs
  the `bcp47` column, because a pack id is not a locale tag (`no` here is `nb`
  there). The NFKC figure is measured during the export rather than written
  into the template, so it cannot outlive the packs it counts. [CORE-1905]
- **core**: saving metadata or any `.legesher/` artifact could fail on Windows
  for a reason that had nothing to do with the write. `os.replace` raises
  `PermissionError: Access is denied` while *any* handle is open on the
  destination — including one held for a few milliseconds by Defender, the
  search indexer or a backup agent. The file was written correctly; the rename
  lost a race with a scanner. No amount of in-process locking helps, because
  the conflicting handle belongs to another process. The rename is now retried
  with a doubling backoff over roughly 0.75s, in one shared helper used by both
  the metadata writer and `atomic_write_text`, so every artifact in the family
  is covered rather than just the one where it was noticed. A genuine
  permission error still surfaces as itself, unchanged, once the attempts are
  spent. [CORE-1931]
- **i18n**, **cli**: both shipped CLIs and the language-pack validator crashed
  on Windows while reporting their own results. Windows Python does not default
  `sys.stdout` to UTF-8; piped — which is what a pre-commit hook, a subprocess
  and a CI step all hand it — it falls back to the machine's ANSI code page,
  where the status markers these tools print (`✅`, `❌`, `→`) have no mapping.
  `legesher-i18n validate` and the pack validator therefore ran every check,
  passed, then died on the line that says so. A valid pack exited 1 with an
  empty stdout, so the commit hook reported it invalid; an invalid one printed
  no errors at all, because the same crash landed on the line that prints them
  — leaving a contributor with a traceback about a code page instead of the
  collision they needed to fix. Entry points now reconfigure stdio to UTF-8
  with `errors="replace"`, so a console that genuinely cannot render a glyph
  degrades to `?` rather than aborting: no output statement should ever be the
  thing that kills the process. [CORE-1927]

- **language-server**: `legesher-lsp --version`, the `serverInfo` in the
  `initialize` response and the `clientInfo` sent to the type-checking backend
  report the package's real version. They said 0.1.0 while the package was
  0.1.3. [CORE-2203]
- **legesher-vscode**: when `legesher-lsp` cannot be found, the status bar
  tooltip and the output log name the `legesher-language-server` Python
  package and the `legesher.serverCommand` setting, and point to the
  language-server section of the extension README, instead of saying the
  server package was planned. [CORE-2203]

### Security

- **core/cli**: Trojan Source and invisible-character refusals now block a
  commit where the pre-commit hook is installed. The clean filter refused
  such a file by exiting non-zero, which git treats as a passthrough, so the
  file was committed unchanged (CORE-2109). The refusal moved to
  `legesher guard`, run by the pre-commit hook, and the clean filter no
  longer refuses anything. The hook is a client-side check that
  `git commit --no-verify`, merges and rebases skip; the pull-request check
  (CORE-1323) is the layer that sees changes made anywhere. The guard also refuses
  a file that is not UTF-8 or declares another encoding, which Python would
  honor (a pure-ASCII file declared `utf-7` runs code that reads as a
  string). [CORE-1841]
- **core**: the identifier-map collision check now compares under the
  store-NFC / compare-NFKC+fold contract instead of raw strings. A proposed
  identifier translation that was NFKC-equal to a pack's reserved rendering —
  a fullwidth or ligature spelling of a keyword, builtin, exception, or
  implicit-parameter value, or a mere case variant — slipped past the check
  and could coexist with the reserved term as a visually interchangeable
  coinage, breaking round-trip translation. Such collisions are now
  correctly rejected. [CORE-1408]
- **vs-code**: `legesher.serverCommand` is now `machine-overridable` scoped
  and restricted in untrusted workspaces. The setting names an executable the
  extension spawns on activation, and the manifest declared no scope and no
  `capabilities.untrustedWorkspaces` support, so a cloned repository's
  `.vscode/settings.json` could point the extension at an arbitrary binary
  once the workspace was trusted. A project can still pin its own server
  binary in a trusted workspace; in an untrusted one, only the user-level
  value or the bundled default is used. [CORE-2030]
- **core**: identifiers are now checked against a positive, script-aware
  allowlist, and the git clean filter rejects source that fails it.
  The guard's earlier layers reject characters by Unicode *property* — bidi
  controls, format characters, the default-ignorable set — and that stops
  wherever an invisible character shares a property with a visible one a
  language needs. `U+2D7F TIFINAGH CONSONANT JOINER` is the case in point: a
  nonspacing mark that is a valid identifier character and NFKC-stable, so
  nothing upstream flagged it, yet it renders as nothing. Spliced into a name,
  it produced two bindings a reviewer reads as one — the same "what you see is
  what runs" break the guard exists to prevent. It cannot be closed by
  rejecting nonspacing marks, because the Arabic harakat are nonspacing marks
  and Arabic cannot be written without them, and it cannot be closed by naming
  the character, because the next Unicode release brings more.

  So the question asked of each identifier character changed from "is this one
  of the characters we refuse" to "is this a character some shipped language
  actually needs". The supported-script set is derived from the per-language
  script policy rather than written down twice, so a language's script becomes
  writable when its pack ships and not before; today that is 19 scripts.
  Strings and comments are untouched — prose is legitimately written in any
  script, and only code position produces a runtime binding. Every existing
  bidi, invisible, tatweel and BOM check still runs first.

  Two things the same pass corrects. An invisible character that appeared
  anywhere in a file — a variation selector inside an emoji in a string, say —
  was licensed everywhere in that file, including inside a name, which is the
  one place it must never be; the code-position scan now licenses only the
  format characters the language's own policy declares. And the format
  characters an orthography genuinely requires now reach that policy: Sinhala
  `විද්‍යා` and Persian `می‌رود` were being refused as invisible under their
  own languages, and are accepted. [CORE-1558]

- **mcp**: `validate_identifier_translations` applies the same allowlist. It
  was checking proposed renderings with the text-level scan, which is the right
  check for prose and the wrong one for a value about to become a glossary key
  — a proposal carrying an invisible mark from an unsupported script satisfied
  `str.isidentifier()`, survived the collision check, and merged. Proposals
  that are not identifiers at all are still reported as malformed and nothing
  else, so the new layer never buries the real problem. [CORE-1558]

- **vs-code**: the error telemetry scrubber no longer forwards a home
  directory. The `errorOccurred` event carries one free-text property, the error
  message the extension did not write, and it was scrubbed by two regexes that
  recognised only `/`-rooted paths. A Windows path (`C:\Users\jane\...`), a UNC
  share, an IP address, a URL and a bare hostname all went through intact. The
  scrubber is now an allowlist: the message is split into tokens and only shapes
  recognised as safe survive, which are words in any script, numbers, version
  numbers, our own `legesher.*` setting names, and `key:value` pairs whose
  halves are themselves safe. Everything else is replaced with `<path>`,
  `<email>`, `<url>`, `<ip>` or `<redacted>`. A drive-relative path (`C:jane`,
  which is a real Windows path with no separator in it), a drive marker in the
  value half of a `key:value` token (`cwd:C:jsmith`), and a percent-encoded path
  (`C%3A%5CUsers%5Cjane`) are covered, and a *quoted* path containing spaces is
  collapsed whole, which is the shape Node's errno messages use. The rule lives
  in one exported function that the unit tests now call directly, rather than
  being re-implemented inside the test that was meant to check it.

  What it does not do: an **unquoted** path containing a space still loses only
  its interior. `C:\Users\Jane Smith` becomes `<path> Smith`, because the last
  segment carries no separator and there is no marker saying where the path
  stops and the sentence resumes. Bare-word personal data (`jane-macbook`,
  `JANE-PC`, `user:jsmith`, a person's name written as prose) is likewise kept
  by design, since nothing in its shape distinguishes it from the diagnostic
  text around it. Both are listed in the module's "Known residue" comment and
  pinned to their exact output in the unit tests. [CORE-596]

## [0.23.0] - 2026-08-16

> **On the version number.** This release carries breaking changes and is
> still a minor bump. The foundation is pre-1.0 and stays there until 1.0 is
> declared deliberately — `major_on_zero = false` on the foundation and on
> `libs/mcp`, though not on the packs, which version independently. A 1.0
> foundation is a coordinated 56-package change: all 51 language packs pin
> `legesher-i18n<1.0.0`, and so do `core`, `legesher`, `mcp`,
> `language-server` and `runtime`. Never an incidental consequence of a
> commit marker. Breaking items are called out in place below.

### Added

- **mcp**: `libs/mcp/evals/grounding_eval.py` measures whether a model
  *relays* the server's engine facts or *invents* them. Tool selection alone
  is not enough to judge a client: a model can call every tool correctly and
  then narrate its own mappings, which breaks the server's division of labour
  while looking like it honoured it — and the failure is invisible, because a
  fabricated mapping reads exactly like a real one. The harness scores `hit`
  (called the expected tool), `fidelity` (the engine's facts survived into the
  prose) and `envelope` (arguments needed unwrapping), extracting facts from
  what the tool returned on the run rather than from a snapshot, so it stays
  correct as packs change. High hit with low fidelity is reported as the
  dangerous result it is, low fidelity prints the prose so a human can
  adjudicate, and transport failures are marked inconclusive instead of
  counted as a refusal to call. [CORE-1843]
- **mcp**: `legesher-mcp` releases on its own train — own semantic-release
  config, `mcp-v{version}` tags, and `release-mcp.yml` on `libs/mcp/**` —
  instead of having no versioning at all. Pre-1.0 breaking changes bump the
  minor rather than jumping to 1.0.0. The release-tier suites gate the
  version step, so the clean-environment wheel spawn test now blocks a
  release rather than living in a checklist. `libs/mcp` tests also join the
  CI test job, which had never run them. [CORE-1851]
- **core**: `legesher map compact` garbage-collects translation-memory
  segments whose register-map node is gone. Such segments could never be
  returned by an exact lookup (node IDs are never reused) but stayed in the
  artifact forever, surfacing in fuzzy suggestions and growing the committed
  file over a repo's life. They are now demoted to history rather than
  deleted — a deleted docstring often returns, and its old translation is
  then the best suggestion available — and the history is capped
  (`--keep-history`, default 200), which is what actually bounds the file.
  Live segments are untouched, so replay output is unchanged. `--dry-run`
  reports without writing. [CORE-1708]
- **core**: `legesher map edit --dry-run` prints the full would-edit report
  and writes nothing. Bulk-by-name is the default — passing an identifier
  edits every entry with that source text across every file — so there is
  now a way to see the blast radius first. [CORE-1771]
- **core**: the mapping log emits `deprecate` when a node dies. Reconcile
  dropped nodes silently, so the lineage changelog recorded every birth and
  no ending; `lineage()` now shows a node's full life. `lineage_for_term`
  also follows rename chains end-to-end, so a term's history is reachable
  from any name it has held. [CORE-1770]
- **mcp**: pre-remote hardening of the stdio server. Pack availability is
  refreshable (TTL plus an explicit `refresh_packs()`) instead of computed
  once per process; the `python_version` enum published in every tool schema
  is derived from the installed packs' version index rather than
  hand-maintained; the English pivot is computed once per file in
  `explain_in_language` and `map_existing_codebase` instead of twice on
  non-English input; and `legesher://languages/{lang}/terms/{python_version}`
  exposes a dictionary at a chosen grammar [CORE-1806]. All five tools now
  declare `readOnlyHint` / `idempotentHint` / `openWorldHint: false`
  annotations matching their actual posture, locked by a surface test
  [CORE-1814].
- **mcp**: argument-validation failures speak in the server's own voice
  (`invalid_arguments: <field> — <constraint>`) rather than the SDK's raw
  pydantic dump, which quoted the rejected value back — for the `source`
  fields that meant a prefix of the caller's code appeared in the error.
  Unexpected failures collapse to a generic `internal_error` instead of an
  exception message that can carry filesystem paths. [CORE-1744]
- **mcp**: release-tier test suites behind `make test-mcp-scheduled` — an
  all-packs round-trip sweep through an MCP session [CORE-1745] and a
  clean-environment spawn test that installs locally built wheels into a
  fresh virtualenv and drives a stdio session with a stripped environment,
  which is the publish gate for the artifact [CORE-1746]. Also direct
  `LocalEngine` unit tests covering the defensive and sanitization branches,
  plus concurrency coverage for the translator cache and the engine
  singleton [CORE-1815], and a protocol edge sweep [CORE-1744].
- **i18n**: style guides can declare how terms are *coined*, not just how
  they are cased. The new optional `naming.word_formation` list carries
  word-formation rules (compounding, clipping, which roots stay distinct)
  and renders into the translation prompt's Naming Conventions section.
  First user is the Sinhala guide at 0.2.0, harvested from the first
  native-speaker review of the si pack: four word-formation rules plus two
  script-profile lines covering spaceless-compound garden-path risk and
  Sinhala's SOV/postpositional word order. Rules only — vocabulary stays in
  the packs. [CORE-1706]
- **docs**: shareable playground — playground state now lives in the URL
  (`?code=<base64url>&src=en&tgt=<lang>&sample=<slug>`, with a Copy link
  button), so any language × example combination is a pasteable link,
  sample context included; a Show English toggle
  renders the canonical view with true two-way translation (untouched round
  trips restore the localized source byte-for-byte); six curated samples on
  a difficulty ladder (hello world → async/await) generated from canonical
  sources, with localized identifiers for es/fr/de/pt/it/tr/id pending
  native review (other languages keep English identifiers); localized
  buffers now highlight exactly like English — keywords, builtins and
  definition names take the same colors via pack-driven decoration, all 51
  packs, no per-language theming. [CORE-1696]

- **mcp**: agent-session artifacts for localized code — the
  `AGENTS-template.md` language-policy declaration (copy into a repo as
  `AGENTS.md`; read by Codex, Cursor, Claude Code, Antigravity, Windsurf)
  and the `legesher-localized-code` skill (Agent Skills format, portable
  across Claude surfaces) carrying the stable playbook: canonical ↔ native
  mental model, tool selection, write → round-trip → validate workflow,
  and one-concept-one-term naming backed by a project glossary. The policy
  file and skill are the declaration/playbook half; the server's
  deterministic tools remain the guarantee.
- **mcp**: new `legesher-mcp` package (`libs/mcp`, Apache-2.0) — the engine's
  translation capability as a Model Context Protocol stdio server, per the
  CORE-1165 architecture design. Five coarse tools (`translate_to_native`,
  `translate_to_source`, `explain_in_language`, `lookup_keyword_mapping`,
  `map_existing_codebase`), `legesher://` resources for the language catalog
  and per-language dictionaries, and three prompt templates. Runs entirely
  against the local engine: no network calls, no account, no telemetry.
  X→Y translation pivots through English and reports `pivoted`; validation
  is `compile()`-only; tool errors are machine-coded and content-free.
  `uvx legesher-mcp` / `uv run legesher-mcp` start it; official `mcp` SDK
  pinned; 36 tests through the MCP layer. [CORE-1175]
- **i18n**: client-shape pack emitter — `scripts/emit_js_client_pack.py`
  renders a locale's canonical selections into the `@legesher/core`
  `LanguagePack` TypeScript artifact for vendoring into the JavaScript engine repository.
  Registry-driven metadata, fail-loud completeness (partial packs are never
  emitted), deterministic byte-identical output with the source commit
  pinned in the generated header. [CORE-1371]
- **i18n**: Arabic translations for the full 62-term JavaScript (JEJ)
  surface — 17 keywords, 16 builtins, 29 members — recorded in
  `translations.db` with per-term rationale and selected through the
  publish gate. Bare-form convention; 11 keywords pre-seeded from the
  shipped Python `ar` pack for cross-target consistency; the curation
  table and its pre-write gates live in `scripts/record_js_ar_terms.py`.
  Includes one cross-target correction: Python `ar` `while` becomes
  `طالما` ("as long as", was `حتى` "until"). [CORE-1371]
- **i18n**: the translation pipeline is target-aware and the JavaScript
  inventory is seedable. `scripts/seed_js_terms.py` materializes the 62-term
  JEJ surface from the context-corpus index into `translations.db`
  (`programming_language='javascript'`, target-neutral `keyword`/`builtin`/
  `member` categories; validates the 17/16/29 split before writing, refuses
  re-seeding, `--dry-run`). `run_pipeline.py --target javascript` sources
  its inventory from the seeded DB (python keeps the term_classifier path
  byte-for-byte), threads the target into the PromptBuilder so the
  CORE-1608 Target Guide fires, and writes term rows only for pre-seeded
  terms — the pipeline never invents a term for a non-python target.
  `TERM_TYPE_YAML_SECTIONS` maps the new categories (`member` → the
  CORE-1582 `members` partition). [CORE-1371]
- **i18n**: the pack schema gains a first-class `members` partition (MLCP
  extended field) — member/property-name translations, labels bounded by
  their receiver, for member-bearing targets such as JavaScript. Members
  ride every safety check (they joined `_TRANSLATION_SECTIONS`), enforce
  in-partition uniqueness in the duplicate audit, and are deliberately
  EXCLUDED from the cross-section collision pass: a member value matching a
  keyword value is a legal homonym (the receiver disambiguates), not a
  reversibility break. The loader carries `members` through construction and
  `extends` inheritance; Python packs load with an empty mapping, behavior
  unchanged (full suite 1516 green). Unblocks populating the Arabic
  JavaScript pack's members in generation. [CORE-1582]
- **i18n**: `of` and `log` join the JavaScript/JEJ context corpus — 60 → 62
  Tier-1 briefs, following the engine-side surface widening to 17 keywords /
  29 members (in the JavaScript engine repository) now that the key-set is Legesher-owned.
  Each brief encodes its term's load-bearing constraint: `of` must stay
  distinct from `in` (Python spells value-iteration with "in," while
  JavaScript's `in` is key presence, and both live in the collision-gated
  keywords partition), and `log` is the record/write verb, never the
  logarithm (`Math.log` shares the spelling; the receiver disambiguates,
  mirroring English). `index.json` and the corpus README move to the
  Legesher-owned 17/16/29 accounting with the remaining `console.*` methods
  documented as held pending the trial module's confirmed usage (CORE-1609).
  [CORE-1571]
- **i18n**: generation prompts are target-aware. `spec/targets/javascript/`
  ships the first per-programming-language profile — `profile.json` (version
  grammar `^es\d{4}$`, the keywords/builtins/members partitions, identifier
  grammar including Arabic script, contextual keywords) plus a `GUIDE.md`
  rendered into prompts as a "Target Guide" section — loaded by the new
  `TargetProfileLoader` and consumed by `PromptBuilder` through an optional
  `target=` parameter. Substitution is pure data (display name, identifier
  rule, casing rule); no `if target ==` branch exists anywhere, and a target
  without a spec directory keeps the historical wording byte-for-byte —
  verified empirically at 154/154 prompt pairs across all 51 languages for
  the default python target. Unblocks Arabic JavaScript pack generation from
  inheriting Python-flavoured guidance (snake_case instincts, Python's
  exception taxonomy, no notion of members). [CORE-1608]
- **i18n**: concept-centric v2 translations schema. The unit of translation
  becomes a concept rather than a spelling in one language, so a new
  programming language maps its words onto existing concepts and inherits every
  reviewed translation across all 56 locales instead of re-running translation
  and review from scratch. `db/schema_v2.sql` / `schema_v2.py` add a corpus
  layer — every term a native speaker offers, one row per endorsement, counts
  derived — held structurally apart from the canon, which may only ratify an
  option the corpus already carries. Identity is content-addressed rather than
  autoincrement: `option_uid` is a truncated SHA-256 over concept, locale, PL
  scope, and the NFC surface form, so rebuilding the database from files cannot
  re-key the endorsements a speaker attached to a published dataset.
  `contributor_id` is `c_` + HMAC-SHA256(salt, GitHub username); the username
  lives only in the never-exported `contributor_identities` table, and
  `--publish` refuses a missing, short, or dev salt before it builds anything.
  `connect()` enables `PRAGMA foreign_keys` and `PRAGMA recursive_triggers`,
  the latter being what stops `INSERT OR REPLACE` slipping past the
  append-only triggers. `scripts/migrate_to_v2.py` reads v1 read-only: 16,710
  translations become 11,335 options plus 16,710 provenance rows, with
  `translations.db` unchanged (MD5 verified). [CORE-1501]
- **i18n**: HF corpus exporter. `scripts/export_corpus.py` renders a v2
  database into the five Parquet configs of the `legesher/language-corpus`
  dataset — `concepts`, `terms`, `options`, `endorsements`, `contributors` —
  plus a dataset card and a `reconciliation.json` ledger. It reads the corpus
  layer only: `canon_selections` and `contributor_identities` are excluded
  structurally, with a `NEVER_EXPORT` gate asserted against every config's SQL
  and a post-write audit that reopens each Parquet file and unlinks it if a
  `source_detail`, `source_key`, `display_name`, or `comment` column shipped.
  `options` carries its validation findings as columns, turning the audit into
  per-row review data. Arrow schemas are pinned per config so an all-NULL
  column cannot export as type `null` and change type on a later revision.
  Endorsement counts stay derived, never stored, and the ledger cross-checks
  per-config row counts against the `endorsement_counts` view, exiting nonzero
  on mismatch. Nothing is pushed here or in CI: `--push` requires both
  `--governance-signoff CORE-1502` and `LEGESHER_HF_PUSH_APPROVED=1`, and
  creates the repo with `private=True`, never flipping visibility. [CORE-1505]
- **i18n**: JavaScript/JEJ term-context corpus — one Tier-1 translation brief
  per term of the JEJ teaching surface at `context/javascript/`, mirroring the
  existing `context/python/` corpus: 60 briefs (16 keywords, 16 builtins, 28
  members, matching the upstream courseware surface at `0fca239`), plus
  `index.json` and a corpus README. Each brief records the uniqueness rule that
  governs its term — standalone for the 32 keywords and builtins, qualified for
  the 28 members — and every member brief carries the term's full receiver set
  with an AST-decided definition (non-computed `MemberExpression.property`, not
  dot-adjacency), so a chosen word survives String→Array widening. `toString`
  and `valueOf` are pre-flagged for native review (English hides the
  radix-conversion vs date-text gap); `log` and `of` are deliberately absent,
  held pending the partner decision. [CORE-1370]
- **i18n**: JEJ message-template seed and append-once seeder — the v2
  `message_templates` / `message_translations` tables shipped empty, and this
  is their fill path. `db/seeds/v8_jej_messages.json` carries a 35-template JEJ
  learner-facing catalog across 10 consistency clusters, with generic
  `jej.<id>` keys (English is never the key), the DDL's full identity tuple,
  declared placeholder contracts, and draft Arabic entering at
  `status='machine'` pending native review. `scripts/seed_message_templates.py`
  validates before any write — placeholder parity on every surface, zero stored
  bidi controls (isolation is render-time), locales must pre-exist rather than
  being created as a side effect — and refuses to re-seed an existing
  (`implementation`, `version_added`) set, so a reworded template lands as a new
  `version_added` instead of invalidating shipped translations. [CORE-1378]
- **docs**: localized documentation site — Spanish (`/es/`) and Arabic (`/ar/`)
  locales with translated prose, RTL layout for `ar`, and a language picker.
  Code samples are generated from the language packs at build time via
  span-driven highlighting, so every snippet shows the reader's own keywords
  instead of a hand-maintained copy. [CORE-1548, CORE-1549, CORE-1553]
- **docs**: in-browser Python playground — edit and run localized code from the
  docs, via a Pyodide web worker with a CodeMirror editor island. [CORE-1551]
- **i18n**: a contributor consent notice, and the withdrawal path that makes it
  true. The published dataset card already promised a right to withdraw, and
  nothing implemented it — withdrawal was not merely undocumented, it was not
  possible. Identities resolve from a map the v2 database is rebuilt from on
  every run, so editing a built database was undone by the next rebuild,
  dropping a map entry made the build refuse, and flagging one left the
  username in source. Withdrawing now replaces a person's identity with a
  marker carrying the opaque contributor id instead of their username: the id
  is already public and leads nowhere alone, while the username it was minted
  from is gone. Endorsements survive, because the id is what those rows key on;
  the identity cannot come back, because a rebuild has no username to mint
  from. A tombstone row lets a later import tell a withdrawal from a stranger.
  [CORE-1780]
- **i18n**: `import-review-bundle --recovered-history` accepts bundles
  reconstructed from pre-intake GitHub review history. Such bundles honestly
  attest original work but cannot attest Code of Conduct agreement or DCO
  sign-off, because neither was collected in that era. The flag relaxes which
  attestations are *required* and never changes what a bundle asserts.
  [CORE-1868]
- **i18n**: showcase examples are gated on transpiling. Every
  `hello_world.py` in the preview repository must reverse-translate to canonical
  English through its own pack and survive `ast.parse`. Shipped warn-only
  against a 40/51 baseline, then flipped blocking once a real run reported
  51/51. [CORE-1403, CORE-1779]
- **i18n**: identity translations are marked and surfaced rather than
  silently counted as coverage. A term whose translation equals its English
  form under NFKC and casefolding is a cognate, not a gap — 208 of 9,443 canon
  selections. `canon_coverage` splits the two, `find-untranslated` reports the
  cognate class, and `--check-db` blocks on drift between the allowlist and the
  database. [CORE-1355]
- **i18n**: a term-screening sweep and release gate across 50 languages —
  9,217 terms screened for offensive or unfortunate renderings, with
  per-language reports and coverage digests. `screen_terms.py --gate` is
  mechanical and blocking: an unscreened language, a stale digest or an
  untriaged flag all fail it. All 24 flags were verified against the shipped
  surface and triaged. [CORE-401]

### Changed

- **language-server**: enhanced Python intelligence no longer calls itself
  Pylance. The proxy has never launched Microsoft's Pylance and never will —
  its licence grants use only with Microsoft products and forbids standalone
  redistribution, and its bundled server does not speak plain `--stdio` in any
  case. The backend is `pyright-langserver` (Apache-2.0). Naming it after a
  product we deliberately do not run was misleading to anyone reading the code
  or the settings, so the configuration is renamed to say what it does:
  `pylance_enabled` becomes `enhanced_intelligence_enabled`, `pylance_path`
  becomes `language_server_path`, and the environment variables
  `LEGESHER_PYLANCE_ENABLED` / `LEGESHER_PYLANCE_PATH` become
  `LEGESHER_ENHANCED_INTELLIGENCE_ENABLED` / `LEGESHER_LANGUAGE_SERVER_PATH`.
  `PylanceProxy` is now `EnhancedIntelligenceProxy`, in
  `legesher_language_server.enhanced_intelligence`. Diagnostics produced by the
  backend are now sourced as `pyright` rather than `pylance`, which is what
  actually produced them. **These are breaking renames with no aliases**: the
  package has not been published, so nothing external can depend on the old
  names and carrying a deprecation layer for them would be debt with no
  debtor. [CORE-1890]

- **i18n**: the Hugging Face corpus dataset publishes to
  `legesher/language-corpus`. It was `legesher/translations`, and briefly
  `legesher/language-packs` before that name was reserved for the other
  artifact: the corpus is the *evidence* — every term a speaker offered, with
  endorsements and provenance, including the ones that were not chosen — while
  the canon dataset is the *decision*, the words that actually ship. Someone
  fetching `legesher/language-packs` should get shipped vocabulary, not the
  11,335 candidate options the corpus carries, so the pair now reads
  `language-corpus` / `language-packs`. **A breaking rename with nothing to
  migrate**: no artifact was ever pushed under any prior name. Scoped to the
  `legesher/` prefix, so the `libs/i18n/language-packs/` source directory and
  the local `~/.legesher/translations.db` path are untouched. [CORE-1312]
- **i18n**: `options.sources` is cut on **obligation** rather than pipeline
  origin. It is the only provenance column the corpus publishes —
  `source_detail` stays private — so its vocabulary is a public promise, and
  the old cut put 13,650 rows in an `import` grab-bag holding our own packs,
  curated corrections, superseded pack words *and* two other projects' work.
  Nothing in the published data said "someone else's licence applies here",
  which is how UniversalPython (24 rows) and Latino (11 rows) sat unattributed.
  Each bucket now answers what we owe for a row: `legesher` (our own work —
  nothing beyond the licence), `upstream` (another open-source project — retain
  their notice, credit them), `community` (an individual via native review —
  credit and withdrawal on request), `model` (machine-generated — disclose
  which model). Two reassignments worth knowing: `machine-composed` rows go to
  `legesher`, not `model`, because a human assembled them from existing pack
  material; and 2,169 legacy `community` rows become `upstream`, because what
  is owed there is a repository's notice rather than a person's credit — and a
  licence notice is not ours to drop on request. **A breaking change to the
  published `sources` vocabulary, with nothing yet published to break.**
  Per-bucket row counts are deliberately omitted: they are a snapshot of an
  uncommitted build and drift between rebuilds, and a changelog is permanent.
  [CORE-1720]
- **i18n**: provider prices are now **operator-configured, never shipped**.
  Every provider carried a hardcoded rate — `$3`/`$15` per million tokens for
  Anthropic, `$20` per million characters for Google and DeepL, and so on —
  which is wrong the moment a provider updates a price list, quietly and by a
  ratio nobody notices. Prices also differ by contract and region, so there is
  no figure that is right for everyone. Rates now come from
  `LEGESHER_RATES_FILE` or `LEGESHER_RATE_<PROVIDER>_<UNIT>` environment
  variables, and **an unconfigured rate reports `None`, not `0.0`** — a
  confident wrong number is worse than an absent one, because absent invites
  you to go look. A half-configured rate (input price but no output price)
  also reports unknown rather than under-reporting, which is the failure a
  budget guard can least afford. Usage itself — requests, characters, tokens —
  is measured exactly as before; only the price is withheld.
  `UsageStats.cost_estimate_usd` and `UsageRecord.cost_usd` are now optional,
  and the usage table's `cost_usd` column is nullable. [CORE-1863]

- **core**: `.legesher/` artifacts normalize text to **LF line endings, then
  NFC** at extraction (contract change). Previously NFC alone was applied,
  and since it does not touch line endings, `content_hash("a\nb")` differed
  from `content_hash("a\r\nb")` — so a Windows checkout with
  `core.autocrlf=true` missed every multi-line translation-memory segment
  and re-anchored every multi-line map node, silently, on files nobody had
  edited. Node identity is now a property of content rather than of the
  checkout, and the committed artifact is byte-identical whoever wrote it.
  Artifacts holding CRLF text re-anchor once on the next reconcile, keeping
  their IDs and translations, and are stable after. U+2028/U+2029/U+0085 are
  treated as content and survive verbatim. [CORE-1710]
- **core**: artifact writes are atomic (temp file + `os.replace`). Every
  writer previously truncated the destination before writing, so a crash
  mid-write left a truncated, unparseable artifact where a valid one had
  been. [CORE-1710]
- **core**: the deterministic emission path decides whether a stored
  translation is its own stale leftover from **entry-level provenance**
  (`written_by`) rather than by inspecting the value. The previous heuristic
  held only while every identifier-layer translation was pack-validated,
  which is not guaranteed: it could delete an identifier translation that
  merely resembled a reserved word, and could leave a genuinely stale one in
  place when re-emitting through a translator with no reserved-word map.
  Register-map schema `1.1.0 → 1.2.0` (additive; older artifacts migrate on
  load). [CORE-1767]
- **core**: `suggest()` is ~12.5× faster at 10k segments (495 ms → 40 ms per
  call) via a length-band and `quick_ratio()` cascade. Both gates are exact
  upper bounds on the similarity score, so results are unchanged. Very short
  segments now need a higher score to be suggested, which drops noise like
  `# step 1` vs `# step 2` while keeping genuine typo fixes. [CORE-1709]
- **core**: `legesher map edit --lang` is validated — an unknown code is
  rejected instead of minting a rendering for a language that does not
  exist. Editing a comment/docstring/string entry now requires `--prose`,
  making the weaker prose validation explicit rather than silently inherited
  from the node's class. Pack `members` joined the collision domain. [CORE-1771]

- **i18n**: the tooling that could silently corrupt translated terms is retired.
  Two orphaned "fixer" scripts rewrote pack values in place with *contradictory*
  conventions — one deleted spaces, the other replaced them with underscores —
  and both had run, which is the mechanical origin of the mixed joining
  convention still visible in the packs (`ar` 3 underscore / 67 bare in
  exceptions; `he` 18 / 52). Neither was referenced by CI, pre-commit, or any
  Makefile; both are deleted rather than deprecated. The guidance that
  reproduced the damage is corrected in the same pass: the space error in
  `scripts/translate/validators.py` interpolated `translation.replace(' ', '')`
  and handed the caller a finished concatenated string, so anyone following it
  recreated the corruption exactly — it now states the constraint and points at
  the language's declared convention without prescribing a remedy, and the test
  that asserted on the concatenated output (pinning the destructive behavior) is
  inverted to reject it. `validate_language_pack_yaml.py` no longer claims that
  "RTL scripts (ar, he): Concatenate without separators (Arabic/Hebrew naturally
  connect)" — Arabic and Hebrew letters join *within* a word as a rendering
  property, which says nothing about deleting boundaries *between* words, and
  the false premise had been used to justify destroying word separation in the
  two worst-affected languages. Validation *behavior* is unchanged; no pack
  value is touched. Five standing constraints on agent-run data migrations are
  recorded in `libs/i18n/CLAUDE.md`. [CORE-1713]

- **i18n**: every `languages.bcp47` row now carries a registry-canonical tag.
  The reviewed backfill is applied — three corrections (`sr` → `sr-Cyrl`,
  `uz` → `uz-Latn`, `mn` → `mn-Cyrl`, each matching the script the pack
  actually uses) and five NULL-fills (`ne`, `sw`, `uk`, `xh` bare tags,
  `tl` → `fil`) — leaving zero NULLs across the 56 rows. It lands before the
  publish-grade corpus build because the v2 migration derives each option's
  locale from this column, so a wrong tag would freeze into the published
  dataset. Applied by `scripts/apply_bcp47_backfill.py`: dry-run unless
  `--apply`, re-validates every TSV tag against the vendored IANA registry,
  refuses `needs_review=yes` rows, writes in one transaction, and audits the DB
  against the TSV afterwards; a full `.dump` diff confirms exactly 8 `bcp47`
  cells changed and nothing else. `languages.json` and the VS Code
  `languages.ts` are regenerated, the `mn`/`sr`/`uz` pack `REFERENCE.md`
  language tables are corrected to match, and new `TestBackfillApplied` guards
  pin DB against TSV and every pack's "BCP 47 Tag" row against the DB column.
  The language key (`code`) is unchanged. [CORE-1512]
- **i18n**: the pack audit gates are target-aware. `audit_packs.py` and
  `audit_collisions.py` take a `--target` flag (`python`/`javascript`, default
  `python`) and no longer hard-code `language-packs/python` — packs root,
  discovery glob, and package-dir name all follow the target. The two
  Python-only checks are switched off for other targets: the cross-partition
  collision pass (CPython's `tokenize` dispatches flat, so a value shared across
  partitions round-trips to the wrong token) and the CPython-XID
  `check_min_interpreter_identifier`. `validate_pack_strict` takes neutral
  `run_min_interpreter` / `run_cross_section` toggles and never branches on the
  target itself — the caller supplies them. Intra-partition reversibility still
  runs for every target, and the Python audit is unchanged (255 packs, 0 errors;
  51 packs, 0 collisions). Keyword and identifier profiles stay Python-shaped
  until CORE-1503. [CORE-1372]
- **i18n**: the Sinhala packs are re-tiered so `si` runs on Python 3.10–3.12.
  Sinhala conjuncts are written `consonant + virama + ZWJ (U+200D) +
  consonant`, and ZWJ is a valid identifier character only on CPython 3.13+
  (Unicode 15.1) — on 3.10–3.12 it is a hard `SyntaxError` at parse time, which
  held `si` at a 3.13 floor. The base `3.10.yml` now carries the 17 affected
  values as a no-ZWJ variant (non-conjunct spelling) with its floor back at
  3.10, `3.11.yml` / `3.12.yml` likewise, and the `3.13.yml` overlay restores
  the ZWJ conjunct spellings at the 3.13 floor. `translations.db` keeps the
  canonical conjunct forms; the lower-tier variant is a pack-layer
  compatibility downgrade that renders the virama visibly instead of the fused
  ligature, and stays pending Sinhala native review. A new general guard test
  rejects any pack value carrying a 3.13-only identifier character below its
  declared floor. [CORE-1521]
- **docs**: legal and policy pages ship in English only. A translated legal
  document is a second legal document: it can drift from the English, and a
  reader who acts on the drifted version has a claim on it. This project argues
  that people should read in their own language, which makes policy the one
  place that argument has to lose — and makes it easy to do the wrong thing by
  reflex. The Arabic and Spanish privacy pages had already drifted, last
  touched in July against an English page last touched in April. Both are
  removed; `/ar/privacy` and `/es/privacy` still resolve and now serve the
  English policy inside localized navigation, so there are no dead links and
  exactly one authoritative text. `CONTRIBUTING.md` previously invited
  contributors to translate any documentation page without exception, which is
  how a well-meaning contribution would have recreated the problem; the
  carve-out is stated there, where someone about to translate a page will read
  it.

### Fixed

- **language-server**: enhanced Python intelligence has never actually run.
  The proxy searched for `pyright` — the command-line type checker, which does
  not speak LSP and closes the stream — rather than `pyright-langserver`, the
  language server that ships beside it in the same npm package. Pointed at a
  correct server it then hung anyway: the response reader performed blocking
  reads from inside an async task, pinning the event loop thread, so the
  handshake completed but its answer could never be delivered and the timeout
  meant to rescue it could never fire. The transport is rebuilt on asyncio
  streams, `Content-Length` now counts encoded bytes rather than characters
  (localized code and translated diagnostics are exactly the non-ASCII payloads
  that desynchronised the stream), and the server's stderr is drained so a
  chatty language server cannot stall behind a full pipe. Discovery prefers
  `pyright-langserver`, searches Homebrew's Apple Silicon prefix, and treats a
  CLI-only installation as nothing found rather than launching a process that
  exits on contact. **If you relied on this feature, install it with
  `npm install -g pyright` — the `pyright` binary alone is not enough.**
  [CORE-1886]
- **language-server**: a failure to start enhanced intelligence is no longer
  silent. The feature defaults to enabled, so a failed start used to leave you
  with plain Legesher features and no indication the richer ones were meant to
  be there. The server now says so once through a client notification, and
  answers a `legesher/status` request reporting whether enhanced intelligence
  is enabled, whether it is actually running, and which language server is in
  use — enabled and running are reported separately, because a feature turned
  off deliberately and one that tried and failed call for different responses.
  The status stays honest if the language server exits or its stream breaks
  mid-session, rather than continuing to report a transport that can no longer
  carry anything. A reconnecting client also no longer starts a second language
  server and orphans the first. [CORE-1886]
- **cli**: `--llm-model` had no effect on the `anthropic` and `cohere-aya`
  backends — it was forwarded only to `openai-compat`, so the other two were
  pinned to their provider defaults no matter what you passed. It now applies
  to every backend, which is what makes models like `tiny-aya-global`
  reachable: `cohere-aya` was fixed to `c4ai-aya-expanse-32b`, whose 23
  languages exclude Amharic. The flag is still optional — omitting it leaves
  each provider's own default in place rather than the CLI asserting one.
  `--llm-base-url` remains `openai-compat`-only, which it genuinely is.
  [CORE-1858]
- **i18n**: `except*` reverse-translated to `except**` in nine language packs
  (`da`, `de`, `fi`, `hi`, `mk`, `pt`, `ru`, `te`, `th`), producing output
  that does not parse. Their stored translation omitted the trailing `*` the
  compound-keyword path re-emits, so reverse translation appended a second
  one. Fixed at the selection layer and re-exported — the translated word is
  unchanged, only the syntax marker was added — and the identifier check now
  requires the mirror instead of merely allowing it — in both directions and
  exactly once — rejecting an unmirrored value at schema construction. Found by the all-packs round-trip sweep
  added in CORE-1745. Note the failure mode changed: an unmirrored value now
  fails the whole pack load rather than one entry, so a new engine paired
  with an old independently-versioned pack disables that language outright
  instead of mistranslating one keyword. [CORE-1839]

- **core**: a mapping-log append could destroy a concurrent writer's event. The
  torn-tail repair used a byte count measured when the log was *read*, which is
  stale as soon as another process appends — applying it later truncated from
  the new end, cutting that process's record in half and leaving mid-file
  corruption that then failed every subsequent load. The tail is now repaired
  from the file's state at write time, under an exclusive advisory lock that
  covers the whole repair-and-write sequence. A tail that still parses is
  recognized as a complete record that merely lost its newline and is kept
  rather than cut. [CORE-1770]
- **core**: mapping-log events are written in batches — one append and one
  fsync for a whole build instead of one of each per node (~5× faster on a
  3000-node file). [CORE-1770]
- **core**: an unknown mapping-log event kind from a newer client no longer
  fails the whole log load. The per-record `"v"` now dispatches: unknown
  kinds from a higher version are preserved and skipped, so a newer client's
  history cannot brick an older one. Rebuilding a map into an existing log
  no longer duplicates `mint` events. [CORE-1770]
- **core**: `legesher map edit` is all-or-nothing across entries — a failure
  part-way through a multi-file edit previously left the in-memory document
  half-mutated for library callers. A corrupt `identifier_map.json` now
  surfaces as an actionable error instead of a bare traceback. [CORE-1771]

- **mcp**: the stdio server now identifies itself truthfully and quietly —
  the MCP `initialize` handshake reports `legesher-mcp`'s own package version
  instead of the SDK's [CORE-1737], and the default log level is WARNING so a
  normal session writes nothing to stderr; set `LEGESHER_MCP_LOG_LEVEL`
  (DEBUG…CRITICAL) to restore verbose logging for troubleshooting [CORE-1738].
- **i18n**: the v2 canon gate was wrong in both directions — it refused 25
  legitimate Thai SARA-AM selections and every locale's `except*`, while
  passing 12 of 15 mixed-script confusables. Three corrections in
  `schema_v2.sql` and `migrate_to_v2.py`: `option_validations` now records a
  `nfkc_delta_class` fact (`sara-am-only` when the only NFKC-unstable character
  is U+0E33, which CPython itself normalizes per PEP 3131; `other` stays a hard
  block); identifier validation is term-aware, so `except*` validates its stem
  and requires the mirrored `*`, with no blanket `*` allowance elsewhere; and
  script consistency is a real per-character check against the shared
  `script_policy` allowlist instead of a `len(scripts) <= 1` heuristic, so the
  pack audit and the canon gate agree on what "foreign script" means.
  Re-running the migration lifts the 25 SARA-AM selections and `am except*`
  into canon and newly refuses 46 cross-script values that had already shipped
  — real corruptions, untranslated English, and loanwords (canon refusals
  26 → 49, selections 5,110 → 5,087); the validator version bumps
  `py-identifier-v1` → `py-identifier-v2`. [CORE-1514]
- **i18n**: all 609 pack-audit findings across 23 languages (166 distinct once
  collapsed across version packs) are corrected at the generation layer, and the
  pack-audit gate flips from report-mode to blocking. 87 target-script
  corrections land surgically in `translations.db` and in the pack YAMLs in
  lockstep — no regeneration, which stays unsafe until CORE-1400 — replacing
  corruptions (`pl bool` `布尔` → `logiczny`), untranslated English
  (`de ValueError` → `Wertfehler`), and embedded-Latin renderings (`th for`
  `เทคนิคfor` → `วนรอบ`); the old values stay as non-selected corpus options.
  Two systemic fixes clear the rest: `except*` carries its mirrored `*` in 14
  locales, resolving every `except`/`except*` duplicate-target and collision,
  and the Sinhala packs declare `python_version_min: '3.13'`, clearing all 51
  min-interpreter findings — a floor `LanguagePackLoader.load()` now enforces
  with `UnsupportedInterpreterError` rather than serving a pack the running
  interpreter cannot parse. `check_normalization` accepts the same
  `sara-am-only` NFKC class as the canon gate, a new `check_term_length` rule
  warns on sentence-length values (≥40 code points), and `audit_packs.py`
  separates blocking errors from advisory warnings, so `validate-packs.yml`
  drops `continue-on-error` and fails CI on errors only. The canon gate now
  refuses 0 selections (was 49); 22 `REFERENCE.md` files regenerated.
  [CORE-1318, CORE-1517]
- **core**: `import legesher_core` required the `tree_sitter` /
  `tree_sitter_python` C extensions. `legesher_core/__init__.py` re-exported
  `LLMTranslator` and `TreeSitterTranslator` eagerly, so the pure-stdlib
  `TokenTranslator` path could not import at all in environments without the
  extensions (minimal installs, browser Python runtimes). Those two exports, and
  the five parser-backed exports in `legesher_core.tree_sitter`, now resolve
  lazily through module-level `__getattr__` (PEP 562); `__all__` and `dir()` are
  unchanged, and the pure components (`IdentifierMap`, `IdentifierValidator`,
  `TranslationLogger`) stay eager. The tree-sitter dependencies move to an
  optional `treesitter` extra: accessing a guarded export or calling
  `create_translator(..., use_tree_sitter=True)` without it raises an
  `ImportError` naming `pip install legesher-core[treesitter]`, and only
  ImportErrors whose root cause is `tree_sitter` / `tree_sitter_python` are
  re-labelled. The monorepo root and the `legesher` CLI depend on
  `legesher-core[treesitter]`, so CI and dev environments keep the backend under
  a plain `uv sync`. [CORE-1555]
- **legesher-vscode**: RTL code panes used the pre-Unicode-6.3
  `unicode-bidi: embed`. `.pane.rtl pre` / `.pane.rtl code` in the webview
  stylesheet now use `unicode-bidi: isolate`, which prevents bidi from bleeding
  across the pane boundary. Container direction only — the per-placeholder
  message isolation governed by the bidi display-prose policy is unchanged.
  [CORE-1537]
- **docs**: the docs site could not deploy. Snippet generation ran inside the
  Astro build, which needs a Python 3.10+ interpreter with the pack deps that
  Vercel's Node-only build image does not provide, so production stayed frozen
  on the pre-localization deploy with `/es/` and `/ar/` returning 404. The
  generated artifacts are now committed under `docs/generated/` and copied in by
  a pure-Node integration; the Python generator runs only on demand via
  `pnpm generate:snippets`, and reports an actionable error naming
  `LEGESHER_PYTHON` and `docs/scripts/requirements.txt` when the interpreter it
  needs is missing. All generator file I/O is explicitly utf-8, so non-ASCII
  pack values no longer depend on the build machine's locale.
  [CORE-1574, CORE-1577]
- **vs-code**: language detection scored prose as if it were code. Detection
  tokenized the whole document, so comments and string literals counted as
  keyword evidence — and a Legesher user writes comments in their own language,
  which makes this ordinary input rather than an edge case. English source with
  Spanish comments scored `es=14` against the real packs and switched the
  language server to Spanish for a file containing no Spanish code. Comments
  and string literals are now stripped before tokenizing, in a single scan
  rather than by regex, so a `#` inside a string is not read as a comment and a
  quote inside a comment does not open a string. String prefixes are dropped
  with their literal instead of being left as stray single-character tokens,
  which packs do contain. [CORE-1765]
- **vs-code**: every surface now agrees on the language in effect. An explicit
  language pick could be silently discarded: `selectLanguage` writes to user
  scope and detection outranks user scope, so choosing a language while a file
  that detected otherwise was focused did nothing visible. Detection beating a
  global *preference* is right — a default is not a claim about the file on
  screen — but a deliberate choice is different. `legesher.languageDetection`
  (`auto` | `off`, default `auto`) makes the distinction explicit: the picker
  offers "Auto — detect from file contents" as a first-class entry, picking a
  concrete language pins it and turns detection off, and picking Auto restores
  it. Persisted and visible rather than hidden session state, so choosing a
  language is no longer a one-way door. [CORE-1754, CORE-1776]

### Security

- **core**: an interior U+FEFF slipped through the git clean filter into
  canonical storage. `scan_text` short-circuited every U+FEFF to the advisory
  `bom` kind, but the filter blocks only `bidi` / `invisible` / `tatweel` — and
  because a leading BOM is stripped before the scan, any U+FEFF still present at
  scan time is an interior zero-width invisible (category `Cf`) that desyncs
  offsets and can smuggle a hidden identifier distinction. The short-circuit is
  now gated on `offset == 0`: a leading BOM stays advisory, an interior U+FEFF
  is reported as a blocking `invisible` and honors the per-call allowlist for
  parity with the general `Cf` branch, so the clean filter rejects the input
  (exit 1, nothing written). [CORE-1557]

## [0.22.0] - 2026-07-15

## [0.21.3] - 2026-07-12

### Fixed

- **i18n**: four small `pkg:i18n` quick wins from the 2026-07-12 Phase C
  review. `TranslationDatabase.close()` now closes connections opened from
  every thread (tracked under a lock), and the class supports
  `with TranslationDatabase() as db:` [CORE-610]; `get_stats()` count queries
  are written out per table, eliminating the f-string-table-name SQL pattern
  [CORE-609]; the default `db_path` now detects the install location — a
  source checkout / editable install keeps the in-repo db, while installed
  environments (site-packages/dist-packages) get `~/.legesher/translations.db`
  seeded once from the bundled copy (CLI defaults resolve at command time,
  `--db-path` override unchanged) [CORE-601]; and
  `api/providers/anthropic.py` is mypy-clean — 10 `union-attr` /
  `call-overload` / `no-any-return` errors fixed via proper `None` narrowing,
  no `type: ignore` [CORE-816].

## [0.21.2] - 2026-07-12

### Fixed

- **i18n**: three garbled pack translations — `de` `str` was
  `diestrTypKonvertierung` (a mashed-together "die str Typ Konvertierung",
  also the longest token across all 51 packs), now `Zeichenkette`; `de` and
  `da` `repr` both carried the French `représentation` (copy-paste leak), now
  `repräsentation` (de) / `repræsentation` (da). Applied surgically to the
  `3.10.yml` packs, `REFERENCE.md`, and `translations.db`
  (candidates + selected, tagged pending native review). [CORE-1303]

## [0.21.1] - 2026-07-12

### Fixed

- **core**: metadata writes raced under concurrency — every writer staged
  through the same shared temp file (`.<name>.tmp`) before the atomic rename,
  so parallel writers could rename each other's half-written file or crash
  with `FileNotFoundError`, and the unserialized read-modify-write in
  `record_translation`/`add_history_entry`/`update_metadata` silently dropped
  concurrent history entries. Temp names are now unique per process and
  thread (removed on any write failure), and a per-path `threading.Lock`
  serializes each metadata file's read-modify-write cycle, so concurrent
  appends all land. Root cause of the `test_concurrent_tracking` CI
  flake. [CORE-1319]

## [0.21.0] - 2026-07-11

### Added

- **legesher**: `--global` flag for `legesher config set`, writing values to
  the user-level config (`~/.legesher/config.yml`) instead of the project
  config; `config get`/`list` now read the user-level config merged with the
  project config (top-level merge matching runtime precedence: a project
  section replaces the user section of the same name), `config set` reports
  which config file it wrote, and a config file whose YAML root is not a
  mapping produces a clear CLI error instead of a crash. [CORE-574]
- **i18n**: selected translations for 5 under-covered core terms (`__import__`,
  `type`, `encodingwarning`, `exceptiongroup`, `baseexceptiongroup`) across all
  51 Python language packs — reconciling `selected_translations` to the shipped
  packs and filling the missing `__import__`/`type` builtins (`__import__`
  generated dunder-wrapped, experimental pending native review). [CORE-606]

### Fixed

- **i18n**: two pre-existing pack translation bugs — `fi` `exceptiongroup`
  collision (`ohje` → `poikkeusryhmä`) and `de` `baseexceptiongroup` identity
  (`BaseExceptionGroup` → `Basisausnahmegruppe`). [CORE-606]

## [0.20.0] - 2026-07-09

## [0.19.0] - 2026-07-09

## [0.18.1] - 2026-07-09

## [0.18.0] - 2026-07-09

### Changed

- **i18n**: `PromptBuilder` renders the resolved style guide's rules/profile
  into the translation system prompt — the naming case-substitute strategy and
  the conventions the script can express, the script identity + constraints, and
  the formatting rules. It no longer emits a vocabulary / translation-conventions
  block (word choices live in the language packs), activating the previously
  inert guides.

## [0.17.1] - 2026-07-09

### Fixed

- **legesher**: `legesher init --git` configured git filters as the nonexistent
  `legesher git clean/smudge` subcommands, so repos onboarded through `init`
  looked configured but silently never translated. It now delegates to the same
  helpers as `legesher git setup`, wiring the real `legesher-filter` console
  script (`--clean`/`--smudge`) plus `filter.legesher.required=false` — both
  entry points configure identically and can no longer drift. The README's
  matching phantom `legesher git clean/smudge` reference is corrected to
  `legesher-filter`. (CORE-1344, #1)

## [0.17.0] - 2026-07-09

### Changed

- **i18n**: `StyleGuideLoader` resolves the full script-family `extends` chain
  (base → direction → family → language) with cycle detection, so overlays are
  merged into member languages; parsed files are cached and unsafe `extends`
  targets (path separators / `..`) are rejected. The pack validation gate gained
  an ASCII-digit check and stays safety-only — identifier length and other
  stylistic preferences are guidance for the translation prompt (CORE-1395),
  not pack warnings.

## [0.16.0] - 2026-07-09

### Added

- **i18n**: Per-language Python style guides for all 51 languages on the
  rules/profile schema — capability flags, script constraints, and a
  native-digit profile per language; rules only (vocabulary lives in the packs),
  validated against the schema and `languages.json`.
- **i18n**: Base and family style-guide overlays reduced to minimal structural
  nodes on the rules/profile schema, so legacy vocabulary no longer leaks into a
  merged guide through the `extends` chain.

## [0.15.0] - 2026-07-09

### Added

- **i18n**: Style-guide schema + template + validator + README — the canonical,
  documented format for per-language Python style guides (capability flags, a
  script profile, and a validator that checks consistency with `languages.json`).

## [0.14.0] - 2026-07-05

### Added

- **i18n**: Script-family style-guide overlays (CJK, Brahmic, Arabic-script,
  Cyrillic, Ethiopic, and Southeast-Asian spaceless scripts) encoding naming
  rules for caseless scripts, per-language symbol vocabulary (what `_`, `:`,
  parentheses are called), and Noto font rendering hints for the editor.
  See `libs/i18n/CHANGELOG.md` (#4).

## [0.13.1] - 2026-07-05

### Changed

- **i18n**: Translation context briefs now cover every database term (183
  briefs — 61 new, spanning the exception families plus `except*`, `self`,
  `cls`) and describe only the English term: per-language translation samples
  and language-family prescription tables are removed from the canonical
  briefs, with live pack context injected at prompt-assembly time instead.
  See `libs/i18n/CHANGELOG.md` for full details (#2).

### Fixed

- **i18n**: The fabricated `basegeneratorexit` "exception" (never a real
  Python name) is removed from the translations database, the term
  definitions, and all 51 language packs. See `libs/i18n/CHANGELOG.md` (#3).

## [0.13.0] - 2026-06-11

### Added

- **i18n**: Unicode/script safety validation layer for language packs, ahead of
  the 51 → 103 expansion. A per-language `script_policy.py` plus new
  `SchemaValidator` checks (NFKC stability, foreign-script bleed-through,
  bidi/format controls, live-keyword collisions, the Sinhala-ZWJ
  min-interpreter trap) aggregated by `validate_pack_strict`, an
  `audit_packs.py` CLI, a non-blocking `validate-packs` CI job, and 8 new test
  suites. See `libs/i18n/CHANGELOG.md` for full details (PR #256).

### Fixed

- **i18n**: Path-traversal guard in `LanguagePackLoader.load` — the `version`
  argument is validated against `^(\d+\.\d+|default)$` before any filesystem
  access. See `libs/i18n/CHANGELOG.md` (PR #256).

### Security

- **i18n**: Pack validation gate detects Unicode/script attack classes across
  all packs in report mode — Trojan-source bidi controls (CVE-2021-42574),
  invisible-character / fullwidth keyword spoofs, and NFKC round-trip
  corruption. See `libs/i18n/CHANGELOG.md` (PR #256).

## [0.12.0] - 2026-06-11

## [0.11.3] - 2026-06-11

## [0.11.2] - 2026-05-14

### Changed

- **i18n**: `CohereAyaProvider` error logs and raised `TranslationError`
  bodies now include the exception class name, fall back to `repr(e)`
  when `str(e)` is empty, and surface `status_code` / `code` /
  `x-debug-trace-id` when the SDK exception carries them ([CORE-870]).
  Observability fix — does not change API success rate, request volume,
  or cost. Surfaced 429s that had been masked as empty error messages
  during AYA-213 cond5 diagnostic work. See `libs/i18n/CHANGELOG.md` for
  full details.

## [0.11.1] - 2026-05-07

## [0.11.0] - 2026-05-03

### Added

- **PromptBuilder no-structured-format rule** ([CORE-1048]): Second,
  narrower bullet appended to `_CRITICAL_RULES` that forbids wrapping a
  translation in any structured key/value, label, JSON, or paired format,
  and forbids joining the original identifier to the translation with
  separators like `original_name_X_translated_name_Y`. Follow-up to
  CORE-950: smaller models (`tiny-aya-global` 3.35B, observed on cond5 ur)
  follow the "no explanation" rule but still emit labeled mappings — a
  distinct prompt-following failure that the prior wording buried in a
  single multi-clause bullet. Two distinct list items in the rendered
  Markdown system prompt materially improve prompt-following salience for
  small models. Universal rule (no per-model override). Touches
  `libs/i18n/legesher_i18n/prompt_builder.py` plus a new
  `libs/i18n/tests/test_prompt_builder_no_structured_format.py`.

## [0.10.1] - 2026-05-01

### Fixed

- **Stale CI tests** ([CORE-1126]): re-aligned two integration test
  classes that had drifted from the features they were testing. The
  legesher CLI test for class translation was asserting the
  pre-CORE-710 contract (`self` preserved verbatim); tightened to the
  post-CORE-710 contract (Spanish pack translates `self -> mismo` via
  `reserved_words`). The i18n cross-section collision
  gate tests were silently failing on Windows because
  `pack_yml.write_text(...)` defaulted to the system codepage
  (cp1252) and couldn't encode Arabic/Urdu pack content; added
  explicit `encoding="utf-8"` to all three writes. No product
  behavior change.

## [0.10.0] - 2026-05-01

### Added

- **Reserved Words category** ([CORE-710]): Python conventions like `self`
  and `cls` are now translated deterministically per language pack via a new
  `reserved_words:` YAML section. Closes the AYA-213 Cycle-4 Urdu collision
  failure mode (`self → میں` colliding with keyword `in → میں`).
  - Touches: `term_definitions.py`, `schema_validator.py`, `pack_loader.py`,
    `token_mapper.py`, `transformer.py`, `tree_sitter/translator.py`,
    `tree_sitter/extractor.py`, `tree_sitter/identifier_map.py`,
    `language_interface.py`, `semantic_tokens.py`, all 51 pack `3.10.yml`
    files, plus 80+ new tests.
  - Performance: <5% regression on translator hot path (gated by
    `--benchmark-compare-fail=median:5%` in CI).
- **Prompt-builder hardening + collision audit** ([CORE-950]): Closes the
  systemic LLM trace-format pollution surfaced during the AYA-213 Cond-5
  backend pilot (gemma3:12b emitted
  `__original_X_translation_Y_Explanation_<essay>` markers on zh+ur; Tiny
  Aya GGUF emitted `____translated_identifier_X____` residue). Also wires
  the deferred CORE-710 pack-aware-collision plumbing end-to-end.
  - **PromptBuilder API extensions**: new `forbidden_values` and `examples`
    kwargs on `build_identifier_prompt` / `build_text_prompt`; new
    `preserve_module_names` flag on `__init__`; new
    `_CRITICAL_RULES.script_aware` substitute rule for non-cased scripts
    (Arabic family, CJK, Brahmic, SE-Asian, Ge'ez — 17 supported languages).
  - **`languages.json` schema**: `has_case_distinction: bool` field added
    next to `rtl` for all 51 supported languages; canonical source of
    truth for language script properties.
  - **LLMTranslator collision recovery**: pack-aware `IdentifierMap` raises
    `ValueError` on reserved-value collisions; `_translate_identifiers`
    catches and applies numeric-suffix recovery, falling back to
    SHA-256-derived suffixes (deterministic across runs). Empirically
    fired in production on `ValueError → قدرغلطی → قدرغلطی_2` during
    end-to-end gemma3:12b validation.
  - **Cross-section collision guardrail**: extends pre-commit
    `validate-language-pack-yaml` hook with
    `SchemaValidator.check_duplicates()['cross_section_collisions']` (also
    deduplicates intra-section findings); new
    `libs/i18n/scripts/audit_collisions.py` runs both DB-level and
    pack-level audits across the canonical pack list derived from
    `languages.json`; new `lint`-job step in `.github/workflows/ci.yml`.
  - **Hidden bug fix**: `LLMTranslator.__init__` previously silently
    discarded caller-provided empty `IdentifierMap`s because
    `IdentifierMap.__len__` evaluates to 0 for fresh instances and the
    `or IdentifierMap()` fallback fired. Replaced with `is None` check.
  - **Cohere V2 SDK token-count fix**: defensive multi-path read covers
    SDK build variants; fixes `tokens_in/tokens_out=0` regression.
  - Touches: `prompt_builder.py`, `style_guides.py`, `languages.json`,
    `languages.schema.json`, `_rtl.yml`, `zh.yml`, three i18n providers
    (`anthropic`, `cohere_aya`, `openai_compat`),
    `tree_sitter/llm_translator.py`, `validate_language_pack_yaml.py`,
    new `audit_collisions.py`, `.github/workflows/ci.yml`, plus 50+ new
    tests across i18n + core.
  - Empirical validation: end-to-end `gemma3:12b` translation of a
    sample file to `ur` produces zero trace markers, 59.5% native-script
    ratio, layer-2 collision recovery firing as designed.

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.33.1  | Yes      |
| legesher-i18n            | 0.33.1  | Yes      |
| legesher (CLI)           | 0.33.1  | —        |
| legesher-language-server | 0.5.0   | Yes      |
| legesher-vscode          | 0.1.8   | —        |

### Removed

- **home**: Delete the empty `legesher-home` package scaffold (`libs/home/`) and
  its license-boundary enforcement machinery from the monorepo. The package was
  originally renamed from `legesher-pride` (CORE-515) as a placeholder for a
  future "digital home and community platform," but never received an
  implementation beyond a `__version__` string. Any future commercial or
  community-platform work will be built outside this open-core monorepo so the
  main repo stays cleanly Apache-2.0. Removes `libs/home/`,
  `scripts/check_license_boundary.py`, the `[tool.importlinter]` contract, the
  `check-license-boundary` pre-commit hook, the `home` commitizen scope, the
  Tier 4 tier and License Boundary sections in `CLAUDE.md`, the proprietary
  license section in `LICENSING.md` and `README.md`, and the `home` option in
  `.github/workflows/publish-pypi.yml`. (CORE-1189)

### Changed

- **core + i18n**: `mypy --strict` now passes on the public API surface (19 files
  across `legesher_core`, `legesher_i18n`, and `legesher-language-server`). Closed
  ANN201/ANN001 gaps on public signatures, added precise `dict[str, Any]` /
  `list[tuple[str, str]]` annotations, and typed the lazy-import factory helpers
  in `language_interface.py` via `TYPE_CHECKING` imports. Tightened
  `create_translator`'s and `create_translator_from_config`'s `builtin_map`
  parameter from `BuiltinMap | None = None` to required `BuiltinMap` — the
  previous Optional annotation was a lie, since `TokenMapper` explicitly
  rejects both `None` and `{}`, so every caller would eventually raise at
  runtime. Added `py.typed` markers to `legesher_core` and `legesher_i18n`
  (plus the required `[tool.pdm.build]` config in `libs/core/pyproject.toml`
  so the marker ships in the wheel) for PEP 561 support. Internal helpers
  (`tree_sitter/` extractor/parser/identifier_validator) and body-level
  `translator.py` issues remain out of scope per the issue description.
  (CORE-1183)
- **core**: Declare `pyyaml>=6.0` as a direct dependency of `legesher-core`.
  `legesher_core.metadata` imports `yaml` but `pyyaml` was only reaching the
  installed environment transitively via `legesher-i18n`. Making the
  dependency direct tightens the declared contract so `legesher-core`
  doesn't break if that transitive path ever changes. No lockfile
  additions. (CORE-1183, PR #226 review)
- **language-server**: Loosen the 1.2× threshold in
  `TestCompletionProviderPerformance::test_completion_caching_performance` to
  2.0×. The test measures microsecond-scale durations where `perf_counter()`
  resolution and GC jitter dominate on shared CI runners; the tighter
  threshold flaked intermittently on GitHub Actions. 2.0× still captures the
  intent ("caching does not make things slower") without the noise.
  (CORE-1183, PR #226 CI unblock)
- **docs**: Google-style docstrings filled in for the public API surface that PyPI
  consumers encounter via `help(symbol)` and IDE hover — `legesher_core` classes
  (`TranslationScope`, `TranslatorBackend` type alias), `legesher_i18n` classes
  (`LanguagePackLoader`, `PromptBuilder`, `StyleGuideLoader`, `LanguagePackMetadata`,
  `LanguagePackSchema`, `SchemaValidator`, `PythonVersionDetector`, `PythonVersionInfo`,
  `VersionIndex`), and the `legesher-language-server` module docstring. Each public
  symbol now has structured `Args`, `Returns`, `Raises`, `Attributes`, and `Example`
  sections where applicable, with translation-ready prose suitable for the future
  multilingual API reference pipeline. Docstring-only — no behavior changes.
  (CORE-1173, #225)

## [0.9.2] - 2026-04-20

### Fixed

- **i18n**: Collapse duplicate `__all__` assignment in `legesher_i18n/__init__.py`.
  Python was re-binding on the second assignment so the first list was dead code, and
  the two lists had silently drifted — `PromptBuilder` and `StyleGuideLoader` were
  missing from the live `__all__`, and `load_language_pack` was missing from the dead
  one. `from legesher_i18n import *` now correctly includes all 30 exported names.
  Direct imports (`from legesher_i18n import PromptBuilder`) were unaffected.
  (CORE-1174, #224)

## [0.9.1] - 2026-04-17

### Changed

- **ci**: Split lint and test jobs out of `release-foundation.yml` and
  `release-language-packs.yml` into a new unified `.github/workflows/ci.yml`
  (CORE-1122). The new workflow runs on `pull_request` and `push` to main, giving
  contributors fast automated feedback on PRs for the first time. Release
  workflows now only handle the release pipeline. PR runs use a tiered matrix
  (ubuntu-only) to save credits; push-to-main keeps the full matrix as a
  pre-merge safety net. Concurrency control cancels stale PR runs on new pushes
  but never cancels main runs. Unblocks PR #207 (CORE-388/389/390) — its
  Codecov integration can activate once rebased on new main.

### Fixed

- **legesher**: `ruff format` drift on `libs/legesher/tests/unit/test_cli_translate.py`
  cleared to keep the new PR-triggered CI green on its first run (CORE-1122).

## [0.9.0] - 2026-04-10

### Added

- **language-server**: Context-aware semantic tokens for class names, function names, and
  first parameter (self/cls) in translated code — adds a state machine to the tokenizer
  that colors `ListaCompleta` as a class name after `clase`, `__init__` as a function name
  after `definir`, and `propio` as a parameter after `(` (CORE-895, #199)

### Security

- **repo**: Pre-open-source security audit remediations (CORE-721, #206) — harden
  `.gitignore` with crypto/credential file patterns (`*.key`, `*.pem`, `*.p12`, `*.pfx`,
  `credentials.json`, `secrets/`), re-enable CodeQL workflow with push/PR/weekly triggers
  (was `workflow_dispatch` only), and remove private Linear workspace URLs from source
  code and documentation. Full audit found no secrets in git history, clean OWASP review,
  and license boundary intact.

## [0.8.1] - 2026-04-03

## [0.8.0] - 2026-04-02

### Added

- **language-server**: Extend semantic tokens to highlight translated builtins and exceptions —
  builtin types (`int`/`str`/`float`) colored as teal, builtin functions (`print`/`input`/`len`)
  as yellow, exceptions (`ValueError`/`errordevalor`) as green (CORE-709, #194)
- **i18n**: Per-language style guides and PromptBuilder for context-aware LLM translation
  prompts (CORE-706, #193)
- **core**: Full LLM-powered code translation — translate identifiers, comments, docstrings,
  and string literals via pluggable LLM backends (AYA-191, #189)
  - `LLMTranslator`: composes TreeSitterTranslator (keywords/builtins) with LLM backend
  - `TranslatableExtractor`: AST walker extracting all translatable elements with context
  - `IdentifierMap`: cross-file/cross-language translation glossary with JSON persistence
  - `IdentifierValidator`: Python identifier validation with RTL/Unicode support
  - `TranslationLogger`: JSONL training data collection for future model fine-tuning
  - `TextTranslationBackend` protocol: dependency inversion for LLM backends
  - `TranslationScope`: toggle translation of identifiers/comments/docstrings/strings
- **i18n**: Cohere Aya API translation provider for hosted Aya models (AYA-191)
- **i18n**: OpenAI-compatible translation provider for local models — works with vLLM,
  Ollama, llama.cpp, LocalAI, or any `/v1/chat/completions` endpoint (AYA-191)
- **i18n**: `ProviderBackendAdapter` bridging async TranslationCoordinator to sync
  TextTranslationBackend protocol (AYA-191)
- **cli**: `--full` flag for `legesher translate` enabling LLM translation (AYA-191)
- **cli**: `--llm-backend` option (anthropic, cohere-aya, openai-compat) (AYA-191)
- **cli**: `--llm-base-url` for custom OpenAI-compatible endpoints (AYA-191)
- **cli**: `--identifier-map` for cross-file translation consistency (AYA-191)
- **cli**: `--checkpoint` for resuming interrupted batch translation jobs (AYA-191)

### Fixed

- **core**: Escape closing quote sequences in LLM string/docstring translations to prevent
  breaking out of string literals (AYA-191)
- **core**: Handle multi-line LLM comment responses by prefixing each line with `#` (AYA-191)
- **core**: F-string `string_content` nodes reconstructed as raw text instead of
  re-wrapping in quotes (AYA-191, #191)
- **core**: Comment text sent to LLM without `#` prefix, preventing double `##` in output (AYA-191, #191)
- **i18n**: Cohere/OpenAI-compat provider exceptions wrapped in `TranslationError` for
  coordinator fallback handling (AYA-191)
- **i18n**: OpenAI-compat provider handles `base_url` with or without `/v1` suffix (AYA-191)
- **i18n**: Batch adapter returns original text for failed translations, preventing
  IdentifierMap poisoning with empty strings (AYA-191)
- **cli**: `--full` mode enforces English source (`--from en`) with clear error (AYA-191)
- **cli**: Provider name mapping for `--llm-backend` CLI values (AYA-191)

## [0.7.3] - 2026-03-19

### Language Pack Versions

| Pack           | Version | Changed? |
| -------------- | ------- | -------- |
| i18n-python-zh | 0.0.4   | Yes      |
| i18n-python-es | 0.0.3   | Yes      |
| i18n-python-ur | 0.0.2   | Yes      |

### Fixed

- **i18n-python-zh**: 33 translation corrections from native speaker review
  ([@NextME14](https://github.com/NextME14)) — removed
  English words (`elseif`, `ValueError`, `Nosuchfileordirectory`), fixed meaningless characters
  (`玪抑` for lambda), standardized Unicode exceptions to use `统一码` (AYA-160)
- **i18n-python-es**: 5 quality fixes — replaced placeholder text (`eltérminotraducido`),
  non-words (`ipsislo`), and verbose descriptions with proper Spanish translations (AYA-160)
- **i18n-python-ur**: Applied 2 native speaker ([@rafaym1](https://github.com/rafaym1))
  suggestions — `type` and `userwarning` translations updated (AYA-160)

### Added

- Community review translation suggestions added to translations.db for zh, ur, and es
  with source `community_review` ([@NextME14](https://github.com/NextME14) zh review,
  [@sarr266](https://github.com/sarr266)/[@rafaym1](https://github.com/rafaym1)
  ur reviews, Universal Python ur alternatives, Latino es alternatives)

## [0.7.2] - 2026-03-18

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.9.2   | Yes      |
| legesher-i18n            | 0.9.2   | —        |
| legesher (CLI)           | 0.9.2   | —        |
| legesher-language-server | 0.1.2   | —        |
| legesher-vscode          | 0.1.5   | —        |
| legesher-home            | 0.1.0   | —        |

### Fixed

- **legesher-core**: Fix TreeSitterTranslator crashing on ~0.6% of Python files with
  non-UTF-8 bytes in string literals when translating to multi-byte languages (CORE-799)

## [0.7.1] - 2026-03-16

## [0.7.0] - 2026-03-16

### Added

- **legesher-i18n**: 22 new language packs — expanding Legesher from 29 → 51
  supported languages (CORE-675, CORE-707)
  - Bengali, Bosnian, Catalan, Croatian, Czech, Galician, Gujarati, Irish,
    Kannada, Latvian, Macedonian, Malayalam, Mongolian, Burmese, Persian,
    Romanian, Scottish Gaelic, Serbian, Sundanese, Telugu, Uzbek, Welsh
  - 3,850 new translations with zero collisions across all 51 languages
  - Each pack: 37 keywords, 72 builtins, 66 exceptions (Python 3.10–3.14)
  - Translation sources: Aya-101 AI Model (21 packs), Claude AI (Bosnian)
  - Persian (fa) is the 4th RTL language; 3 Celtic languages added (ga, gd, cy)

### Changed

- Updated all documentation, tests, and configuration references from 29 → 51
  languages across root CLAUDE.md, README.md, libs/i18n, libs/legesher,
  libs/vs-code, and docs site

## [0.6.0] - 2026-03-11

### Added

- **legesher-i18n**: 3 new language packs — Amharic (am), Sinhala (si), and Urdu (ur),
  expanding Legesher from 26 → 29 supported languages (CORE-687)
  - **Amharic (አማርኛ)**: First Ge'ez-script language in Legesher — 37 keywords,
    72 builtins, 66 exceptions across Python 3.10–3.14 (CORE-690)
  - **Sinhala (සිංහල)**: First South Asian script language — 37 keywords,
    72 builtins, 66 exceptions across Python 3.10–3.14 (CORE-1128)
  - **Urdu (اردو)**: Third RTL language (joining Arabic and Hebrew) — 37 keywords,
    72 builtins, 66 exceptions across Python 3.10–3.14 (CORE-1071)
  - Zero translation collisions across all 29 languages
  - 540 new translations added to the translation database
- **legesher-i18n**: Generic HuggingFace translation engine with pluggable model profiles,
  enabling new AI translation models to be added with ~10 lines of config (CORE-686)
  - Local inference engine with lazy model loading and device auto-detection
    (CUDA/MPS/CPU)
  - HF Inference API engine with rate limiting for cloud-based translation
  - 4 pre-registered Tiny Aya (3.35B) profiles for underserved languages
  - New CLI flags: `--models hf|hf-api|tiny-aya|tiny-aya-api`,
    `--hf-profile <name>`, `--tiny-aya-variant earth|fire|water|global`
- **docs**: Vercel deployment for docs.legesher.io with Astro adapter (CORE-1194)

## [0.5.1] - 2026-03-01

> Includes changes from individually-released packages since v0.5.0:
> vs-code 0.1.2–0.1.5, language-server 0.1.2.

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.7.1   | Yes      |
| legesher-i18n            | 0.7.1   | Yes      |
| legesher (CLI)           | 0.7.1   | —        |
| legesher-language-server | 0.1.2   | Yes      |
| legesher-vscode          | 0.1.5   | Yes      |
| legesher-home            | 0.1.0   | —        |

### Added

- **legesher-i18n**: Consolidate 3 translation databases into normalized
  4-table schema with `selected_translations` tracking (CORE-594)
- **legesher-language-server**: Bilingual hover format showing English docs
  first, then target language translation

### Fixed

- **legesher-core**: Replace `datetime.UTC` with `timezone.utc` for
  Python 3.10 compatibility (CORE-662)
- **legesher-i18n**: Resolve 41 translation collisions across 17 languages
  where the same translated word mapped to 2+ Python terms, breaking
  round-trip translation (CORE-605)
  - Add `find_collisions()` API and `db collisions` CLI command
  - Add collision guard to `set_selected()` preventing future collisions
  - Upgrade pre-commit YAML validator from warnings to errors for duplicates
  - Bump affected language packs to v0.0.3: ar, el, fi, he, hi, hu, it,
    ko, no, pl, pt, ru, sv, th, tr, vi, zh
- **legesher-language-server**: Add MIT LICENSE file (CORE-622)
- **legesher-language-server**: Fix invalid author email domain (CORE-665)
- **legesher-vscode**: Fix Translation View showing English on both
  panels — bundle language pack YAML files in VSIX (CORE-602)
- **legesher-vscode**: Fix telemetry pipeline — zero events reaching
  Azure Application Insights (CORE-590)
  - Bundle `@vscode/extension-telemetry` instead of externalizing it
  - Add try/catch error handling to all 11 telemetry methods, PII
    sanitization, type-safe union types
  - Add missing telemetry to LSP errors, translation failures, feedback
    responses, server-not-installed path
  - Remove `/tmp/env-debug.log` security artifact, filesystem paths from
    log messages
  - Add feedback `Logger.info` calls, telemetry diagnostic logging,
    build validation in preview script
  - Remove dead code (`trackWalkthroughStep`, unused feature values) —
    tracked in CORE-591, CORE-592

### Changed

- **CI**: Auto-stamp changelogs on foundation release (CORE-608)
  - Add `scripts/stamp-changelog-release.py` to stamp `[Unreleased]`
    headings and update Package Versions table
  - Add stamp step to `release-foundation.yml` workflow
- **legesher-vscode**: Release v0.1.2 with marketplace improvements
  (CORE-558)
  - Add extension icon for better visibility
  - Inject telemetry connection string at build time
  - Fix security issue: remove connection string from logs
  - Update README and marketplace metadata
- **legesher-vscode**: Update dependencies — `@vscode/extension-telemetry`
  1.5.0 → 1.5.1, `@vscode/vsce` 2.32.0 → 3.7.1, eslint 8 → 10
- **legesher-language-server**: Consolidate hover provider
  `LanguagePackLoader.load()` calls (4 → 1)

## [0.5.0] - 2026-02-01

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.5.0   | Yes      |
| legesher-i18n            | 0.5.0   | Yes      |
| legesher (CLI)           | 0.5.0   | Yes      |
| legesher-language-server | 0.1.1   | Yes      |
| legesher-vscode          | 0.1.1   | —        |
| legesher-home            | 0.1.0   | —        |

### Fixed

- **legesher-i18n**: Fix 33 mixed-script translations across Greek,
  Hebrew, Russian, Arabic, Finnish packs (CORE-531)
- **legesher-i18n**: Fix Japanese `in` keyword invalid identifier, add
  missing `type` builtin to es/ar (CORE-531)
- **legesher-core**: Fix `TokenTranslator` compound keyword (`except*`)
  lookahead handling (CORE-531)

### Changed

- **legesher-language-server**: Bump to 0.1.1 for pygls 2.0 migration
  (CORE-448)
- **legesher-i18n**: Bundle all 26 language pack YAML files directly in
  the i18n wheel (CORE-559)
- **legesher CLI**: Add `legesher config` command (CORE-563),
  non-interactive `legesher init` (CORE-562), fix `--version`
  (CORE-560), dynamic language help text (CORE-561)
- **Docs**: Fix CLI flags `--from`/`--to`, remove non-existent commands,
  update config references (CORE-564–566)
- **CI**: Add cross-platform lint and test workflows

## [0.4.0] - 2026-01-27

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.4.0   | —        |
| legesher-i18n            | 0.4.0   | —        |
| legesher (CLI)           | 0.4.0   | —        |
| legesher-language-server | 0.1.0   | —        |
| legesher-vscode          | 0.1.1   | —        |
| legesher-home            | 0.1.0   | Yes      |

### Changed

- **legesher-home**: Renamed from `legesher-pride` to `legesher-home` (CORE-515)
- Version bump across all foundation packages to 0.4.0

## [0.3.0] - 2026-01-26

### Package Versions

| Package                  | Version       | Changed? |
| ------------------------ | ------------- | -------- |
| legesher-core            | 0.3.0         | —        |
| legesher-i18n            | 0.3.0 (0.2.1) | Yes      |
| legesher (CLI)           | 0.3.0         | —        |
| legesher-language-server | 0.1.0         | —        |
| legesher-vscode          | 0.1.1         | —        |
| legesher-home            | 0.1.0         | —        |

### Added

- **legesher-i18n**: Keyword Registry CLI Tool with export, validate, and REFERENCE.md auto-generation (CORE-555)

## [0.2.0] - 2026-01-26

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.2.0   | —        |
| legesher-i18n            | 0.2.0   | Yes      |
| legesher (CLI)           | 0.2.0   | —        |
| legesher-language-server | 0.1.0   | —        |
| legesher-vscode          | 0.1.1   | —        |
| legesher-home            | 0.1.0   | —        |

### Added

- **legesher-i18n**: Complete all 26 language translations via Aya AI Model pipeline (CORE-530)
- **legesher-i18n**: Python 3.14 language pack support, Spanish YAML boolean fix

## [0.1.1] - 2026-01-23

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.1.1   | —        |
| legesher-i18n            | 0.1.1   | Yes      |
| legesher (CLI)           | 0.1.1   | —        |
| legesher-language-server | 0.1.0   | —        |
| legesher-vscode          | 0.1.1   | Yes      |
| legesher-home            | 0.1.0   | —        |

### Fixed

- **legesher-i18n**: Fix YAML exporter term_type from database (CORE-460)

### Added

- **legesher-i18n**: REFERENCE.md quick guides for all 25 language packs
- **legesher-vscode**: Onboarding dialog, translation panel, language selection, telemetry, feedback system (CORE-477)
- **legesher-vscode**: CI build pipeline with esbuild

### Removed

- **legesher-i18n**: Legacy language pack archives

## [0.1.0] - 2025-11-07

### First Public Release

The inaugural release of Legesher as a unified monorepo, enabling developers to code
in their native language instead of English.

### Package Versions

| Package                  | Version | Changed? |
| ------------------------ | ------- | -------- |
| legesher-core            | 0.1.0   | Yes      |
| legesher-i18n            | 0.1.0   | Yes      |
| legesher (CLI)           | 0.1.0   | Yes      |
| legesher-language-server | 0.1.0   | Yes      |
| legesher-vscode          | 0.1.0   | Yes      |

See individual package changelogs for full details:

- [legesher-core](libs/core/CHANGELOG.md) — Translation engine, git filters, metadata tracking
- [legesher-i18n](libs/i18n/CHANGELOG.md) — Language pack system, translation API, validation CLI
- [legesher (CLI)](libs/legesher/CHANGELOG.md) — translate, git, metadata commands
- [legesher-language-server](libs/language-server/CHANGELOG.md) — LSP with hover, completion, diagnostics
- [legesher-vscode](libs/vs-code/CHANGELOG.md) — VS Code extension with LSP client

---

## Project Overview

### Language Support

- **29 Languages**: am, ar, da, de, el, en, es, fi, fr, he, hi, hu, id, it,
  ja, ko, ms, nl, no, pl, pt, ru, si, sv, th, tr, ur, vi, zh
- **RTL Support**: Full right-to-left text handling for Arabic, Hebrew, and Urdu
- **Version-Aware**: Python 3.10, 3.11, 3.12, 3.13, 3.14 with pack inheritance

### Translation Engine

- **Token-Based Translator**: Preserves all formatting and comments (<2ms per file)
- **Tree-sitter Translator**: AST-based, production-ready (~160us for medium files)
- **Round-Trip Fidelity**: 100% (EN to ES to EN is byte-identical)
- **Git Filters**: Canonical English storage with automatic translation on checkout

### IDE Integration

- **Language Server**: Full LSP with hover, completion, diagnostics, semantic tokens
- **VS Code Extension**: Onboarding, translation panel, language selection, telemetry
- **Editor-Agnostic**: LSP design supports any compatible editor

### CLI Tools

- `legesher translate` — file, directory, and stdin/stdout translation
- `legesher run` — execute native-language Python directly
- `legesher git setup/status` — configure git filter integration
- `legesher config` — project configuration management
- `legesher init` — interactive and non-interactive project setup
- `legesher metadata` — translation history and audit trail

### Infrastructure

- **Monorepo**: UV workspace with 6 packages and pdm-backend builds
- **CI/CD**: Cross-platform lint and test workflows, semantic release
- **Pre-commit**: ruff, markdownlint, YAML validation, changelog enforcement
- **Testing**: 1,686+ automated tests across all packages

---

## Contributors

- **Madison Edgar** ([@madiedgar](https://github.com/madiedgar)) — Lead developer
- **Historical Contributors**: All contributors from the original
  Legesher repositories (2019-2024)

---

## Links

- [GitHub Repository](https://github.com/legesher/legesher)
- [Issue Tracker](https://github.com/legesher/legesher/issues)
- [Documentation](https://docs.legesher.io)

---

**Format**: [Keep a Changelog](https://keepachangelog.com/)
**Versioning**: [Semantic Versioning](https://semver.org/)
**License**: Multi-license (MIT for core packages, see [LICENSE](LICENSE))
