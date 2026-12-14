# legesher

> **Audience:** Users, who install and use Legesher.
>
> Command-line interface for coding in any language

**Status**: Pre-Beta | **Languages**: 56 | **Version**: see `pyproject.toml`

The legesher CLI is your gateway to programming in your native language. Translate Python code between languages,
manage git integration for collaborative workflows, and configure your multilingual development environment.

## About

The `legesher` package provides command-line tools for developers who want to write code in their native language
instead of English. It handles:

- **Project Setup**: `legesher init` scaffolds configuration, git integration, and AI context
- **Code Translation**: Convert Python files between languages using language packs
- **Execution**: `legesher run` executes a native-language file directly
- **Git Integration**: a clean filter that keeps each file in the language its author wrote it in
- **Configuration**: Manage project and user settings for language preferences
- **Metadata**: Inspect and validate the translation history recorded for your files

This is the main user-facing package in the Legesher ecosystem, built on top of `legesher-core` and `legesher-i18n`.

## Installation

```bash
pip install legesher
```

Or install from source in the monorepo:

```bash
cd libs/legesher
pip install -e .
```

## Quick Start

```bash
# Initialize a new project with Spanish language pack
legesher init --language es

# Translate a Python file to Spanish
legesher translate mi_codigo.py --to es

# Set up git integration for collaborative development
legesher git setup

# View available language packs
legesher-i18n registry list
```

## Commands

### `legesher init`

Scaffold Legesher in a Python project: write `.legesher/config.yml`, optionally wire the git filters, and
optionally generate AI context files.

```bash
# Interactive setup
legesher init

# Pre-select languages and skip the prompts
legesher init --language es --language fr --git --no-ai-context
```

The first language is the one in use, written as `language:`; every language chosen is recorded beside it
as `languages:`, and the release of each one's installed language pack as `pack_versions:`. Choosing several
at the interactive prompt asks which one you write in. The file is in the one shape every command reads (see
[Configuration](#configuration)), so `legesher run`, `legesher config` and the git filter work straight after
`init`, in a git repository or outside one.

Inside a git repository `init` writes the file at the repository's root, whichever directory it is run
from: that is where `legesher git setup` writes it and where git runs the filter. Outside one it writes in
the current directory. It does not run in your home directory, where `.legesher/config.yml` is your
user-level config; set a default there with `legesher config set --global language <code>`. A home
directory kept in git is not a project's repository: `init` writes the config in the directory it is run
from, and does not set up the git filter there (see [Configuration](#configuration)). `--force` replaces an
existing project file with a new one. The Python version is read from a `pyproject.toml` in the current
directory or at the project's root; without one, a non-interactive run needs `--python-version`.

### `legesher translate`

Translate Python source files between languages.

```bash
# Translate a single file to Spanish
legesher translate app.py --to es

# Translate to English, the run form Python executes. --from defaults to en, so name the source
legesher translate mi_app.py --from es --to en

# Between two non-English languages, go through English: direct pairs are not supported yet
legesher translate code.py --from es --to en --output code_en.py
legesher translate code_en.py --to fr --output code_fr.py

# Translate and write to different file
legesher translate input.py --to es --output salida.py

# Translate an entire directory
legesher translate src/ --to es --output traducido/
```

**Full LLM Translation** (translates identifiers, comments, strings, docstrings):

```bash
# Full translation with Anthropic Claude
legesher translate src/ --to es --full --llm-backend anthropic

# Full translation with local model (vLLM, Ollama, llama.cpp)
legesher translate src/ --to ur --full --llm-backend openai-compat \
    --llm-base-url http://localhost:8000

# Batch with cross-file consistency and resume
legesher translate src/ --to zh --full \
    --identifier-map .legesher/identifier_map.json \
    --checkpoint .legesher/checkpoint.txt
```

**Options:**

- `--to LANG`: Target language code (required)
- `--from LANG`: Source language code (default: `en`)
- `--output PATH`: Output file or directory. Omitted, a single file goes to stdout and a directory goes to a
  sibling `<dir>_translated/`. Your input file is never overwritten in place
- `--full`: Enable full LLM translation (identifiers, comments, strings, docstrings)
- `--llm-backend`: LLM backend: `anthropic`, `cohere-aya`, or `openai-compat` (default: anthropic)
- `--llm-base-url`: Base URL for openai-compat backend (e.g., `http://localhost:8000`)
- `--llm-model`: Model name for any backend (default: the backend's own default)
- `--identifier-map PATH`: Load/save identifier glossary for cross-file consistency
  (default: `.legesher/identifier_map.json`); `--no-identifier-map` disables it
- `--checkpoint PATH`: Resume interrupted batch jobs
- `--fail-on-collision`: Exit with an error, and write nothing for that file, when a name in English source is
  also a word of the target language pack (see below). Not used with `--full` or when translating to English

**Names that are also words of the language pack.** A pack word is exactly as reserved as the English word it
stands for. Swedish writes `in` as `i`, so `i` cannot be a name in Swedish code, as `in` cannot be in English: a
loop variable named `i` is left alone on the way out and read as `in` on the way back. The rule for keywords,
soft keywords and builtins, and where the engine does not yet follow it, is in
[names-and-pack-words.md](https://github.com/legesher/legesher/blob/main/libs/core/docs/names-and-pack-words.md).
When translating from English, the command runs the round trip and warns on stderr for each such name, with the
file, line and column and what the name reads as, and says whether the English that comes back still compiles.
The translation is still written unless `--fail-on-collision` is set. Rename the name in the source to keep the
two apart. A file that a `--checkpoint` already lists is skipped, so it is not checked again, and source that
Python cannot split into tokens is passed through as written and unchecked.

**Reading a localized file back to English.** When the English written does not compile because the file uses a
keyword's word as a name, the command names the word in a warning on stderr, the same way `legesher run` does
(see below). The English is still written and the exit status does not change.

**Code inside f-strings.** The code inside an f-string's braces, such as `f"{len(items)} items"`, is localized
on Python 3.12 and later. Python 3.10 and 3.11 hand a whole f-string over as one piece of text, so there the code
inside the braces is left as written. On those versions `legesher translate` and `legesher run` print a note
naming each language-pack word inside an f-string's braces that was left alone. A file written on Python 3.12 or
later with such code needs Python 3.12 or later to run. The note does not look inside a format spec that itself
holds braces, or inside an f-string nested in the braces of another.

**Example Output:**

```bash
$ legesher translate hello.py --to es
definir greet():
    imprimir("hi")

$ legesher translate hello.py --to es --output hola.py
✓ Translated hello.py → hola.py
```

### `legesher run`

Execute a native-language Python file.

```bash
legesher run programa.py --lang es

# Pass arguments through to the script
legesher run programa.py --lang es --args "--verbose input.txt"
```

`--lang` wins. Without it the language comes from the `language:` key in the project's
`.legesher/config.yml`, then the user's when the project's names none, falling back to `en` when neither
does (see [Configuration](#configuration)).

An error in the script is reported as `python programa.py` would report it: the traceback starts at the
script's first frame, and the command exits with status 1. A file written in one language and read as
another fails on its first keyword, and Python's `SyntaxError` cannot say so. When the script does not
compile and `--lang` was not given, the error is followed by the language the file was read as and where
that came from:

```text
  File "/path/to/programa.py", line 1
    definir saludar(nombre):
SyntaxError: invalid syntax
legesher: programa.py was read as English (en), because no language is configured here.
legesher: if it is written in another language, pass --lang <code>, or set one with: legesher init
```

A language pack's word for a keyword is as reserved as the keyword is in English, so it cannot be a name (the rule
in full is in
[names-and-pack-words.md](https://github.com/legesher/legesher/blob/main/libs/core/docs/names-and-pack-words.md)).
Swedish writes `in` as `i`: a loop variable named `i` reads as `in`, and the script does not compile. After
Python's error, the command names the word, where it stands and the keyword it stands for:

```text
  File "/path/to/programa.py", line 1
    för i i omfattning(3):
syntaxfel: invalid syntax
legesher: programa.py:1:5: 'i' is the Swedish word for the keyword 'in', so it cannot be used as a name.
  A keyword's word is reserved everywhere, as 'in' is in English Python. Rename the name.
```

It looks at the line Python's error points to and names each word there that, read as a name instead, lets the
script parse, or moves the error on to a later line (never only to the next line's indentation). When more than one
reading would, it lists them all and you choose. Python stops at the first error, so a later line with the same
problem is named once this one is fixed. A line with an ordinary syntax error, such as a missing colon, gets
Python's error alone, and so does an error Python finds in a script that parses, such as `break` outside a loop.
One kind of error cannot be told apart from a name: a keyword's word followed by something that also reads as an
expression after a name, such as an expression cut short right after the word for `not`. That gets the note too.
Modules the script imports keep Python's error as it is.

### `legesher git`

Git stores each file in its author's language. `legesher git setup` configures the clean filter, as one
long-running process per git command, and the guard hook for a repository.

```bash
# Set up for the current repository
legesher git setup

# Set up with a specific language
legesher git setup --language es

# Opt in to the keyword-only smudge (terminal editors)
legesher git setup --language es --keyword-smudge

# Check the configuration
legesher git status
```

**Subcommands:**

- **`setup`**: Configure the clean filter, which only normalizes: a stray keyword, such as an English `if` typed
  into a Spanish file, is stored in its block's language. It never refuses a file, because git stores a file
  unchanged when its filter fails, so setup also installs a pre-commit hook that runs `legesher guard`. An
  existing pre-commit hook is never overwritten; setup prints the line to add to it instead. `--no-hook` skips
  the hook, and removes it if setup installed it.
- **`status`**: Display the filter, smudge and hook configuration and the language settings

Smudge is off by default: a reader's rendering is never written into a file, so views render in the editor and
on GitHub. `--keyword-smudge` is the opt-in for terminal editors. It renders an English file's keywords in your
language on checkout, from the open language pack only (never builtins or library names), and only when the
clean filter can store the result back exactly. Running `setup` again without the flag turns it off in that
scope, and setup says so when a smudge is still configured in another, such as the global git config.

Until in-file region markers land, a file is one block. Its language is read from its committed version or, for a
new file, from the file itself, among English and your configured language. A reading counts only when the file
parses under it, and the language with the most keywords wins, so one slip never converts a file; with no reading
that parses, or a tie, the file is stored as written. A file in a third language is left as written unless every
keyword it uses is spelled the same in your language, which closely related languages can do.

**One process per git command.** Setup configures git's long-running filter process
(`filter.legesher.process`), so a git command starts the filter once instead of once per file; the single-file
`clean` command stays configured for git older than 2.11. The process runs through a small launcher,
`.git/legesher/filter-process` (`~/.legesher/filter-process` with `--global`), which names the `legesher-filter`
that ran setup and falls back to `PATH`. Git fails a whole command when a filter process ends before its handshake,
so the launcher answers the handshake itself and only then starts the filter: a filter that is missing, broken or
too old costs only that file's filtering, and git stores it as written, as it does for a missing single-file
filter. A single-file `smudge` command in any git config is ignored once a process is configured; the process
offers the smudge only when setup ran with `--keyword-smudge`. To take Legesher's filter out of a repository, run
`git config --remove-section filter.legesher`.

**Example Output:**

```bash
$ legesher git setup --language es
✓ Found git repository at: /path/to/repo

Validating language pack 'es'...
✓ Loaded language pack: es (39 keywords, 143 builtins)

Creating configuration...
✓ Saved project config to: /path/to/repo/.legesher/config.yml

Configuring git filters...
✓ Filter process: sh '/path/to/repo/.git/legesher/filter-process'
✓ Clean filter (git before 2.11): legesher-filter --clean --path %f

Configuring .gitattributes...
✓ Updated .gitattributes

Initializing metadata system...
✓ Created metadata directory: /path/to/repo/.legesher/metadata
✓ Metadata will be tracked in git
✓ Metadata system initialized successfully

Configuring the guard hook...
✓ Installed the guard hook (pre-commit: legesher guard --staged)

Verifying setup...
✓ Git filter setup verified

============================================================
✓ Git filter setup complete!
============================================================

Your repository is now configured for multilingual code.
Language: es
Storage: each file in its author's language
```

The trailing "Next steps" list is omitted above. The `143 builtins` in that output is not the pack's
built-in count: the translator merges the pack's 70 exception names into its built-in map before
reporting, so `143` is the pack's 73 built-ins plus its 70 exceptions. That is the output on Python 3.13
and 3.14; on Python 3.15 the pack also carries the five terms that release added, and the line reads
`40 keywords, 147 builtins`. The per-category counts are in
[legesher-i18n](../i18n/README.md#supported-languages).

### `legesher guard`

Refuses what must not be committed. The pre-commit hook runs `legesher guard --staged`; without paths it checks the
staged files, and with paths it checks those files on disk. `--diff BASE` checks only what changed from `BASE` to
`HEAD`, read from `HEAD` and judged against each file's version at `BASE`: the command a pull-request check runs. It
compares the two trees, so with a pull request's merge commit checked out it covers exactly the pull request, and a
shallow clone only needs the base commit itself. `--format github` prints each finding as a GitHub Actions annotation.
A file is checked if `.gitattributes` gives it the `legesher` filter (staged or in the working tree for `--staged`; at
the base or the head for `--diff`); files under `.legesher/` are always checked.

```bash
$ legesher guard --staged
src/app.py:2:11: unicode: U+202E RIGHT-TO-LEFT OVERRIDE: Trojan Source bidi reordering control (CVE-2021-42574)
src/app.py:3:5: keyword: `if` in a block stored in es; its stored form is `si`

legesher guard: 2 finding(s) in 1 file(s).
```

- **`encoding`**: content that is not UTF-8, or a coding declaration other than UTF-8. Python honors the
  declaration, so a pure-ASCII file declared `utf-7` can run code that reads as a string.
- **`unicode`**: bidi reordering controls, invisible characters outside string and comment prose, Arabic tatweel,
  and identifier characters outside every supported script. There is no override.
- **`keyword`**: a keyword not in its block's stored form. The clean filter normalizes these, so a finding means
  the file skipped it; run `legesher git setup`, then `git add --renormalize <path>`.
- **`artifact`**: a symlink marked for Legesher (the guard cannot check what it points to; replace it with the
  file), or a file under `.legesher/` that is a symlink or a submodule, that does not match its format
  (`config.yml`, `metadata/*.yml`, `translation_memory.json`, `identifier_map.json`), or that records a path
  outside the repository; `metadata.directory` must stay under `.legesher/`, with no `..`. The directory's name is
  matched in any letter case. Other files there are never loaded.

Exit status is 0 with no findings, 1 with findings, and 2 when the guard cannot run (outside a repository, or an
unknown language).

The hook is a client-side check: `git commit --no-verify`, merges and rebases skip it, and it lets a commit through
with a notice when it cannot find `legesher`. A pull-request check running `legesher guard --diff` sees changes
made anywhere, edits on github.com included, but it checks a pull request's net change against its base: the
commits inside it land as they are under a merge commit or a rebase merge, and a push that skips pull requests is
not checked unless branch protection requires one.

In diff mode a file counts as Legesher's when the base's or the head's `.gitattributes` marks it, and the language
comes from the base's `.legesher/config.yml` (English when the base names none; the pull request's own configuration
is never read), so nothing a pull request changes in its tree relaxes what it is judged by. Diff mode also refuses
every marked symlink in the tree, and every symlink or submodule under `.legesher/`, not only the changed ones, since
a change elsewhere can use a link already there. A repository that already holds a marked symlink fails every pull
request until the link is replaced with the file it points to.

The check's own workflow file is outside what the guard reads: on `pull_request`, GitHub runs the workflow as the pull
request left it, so a pull request could change the step's inputs or remove it while the check keeps its name.
Protect `.github/workflows/` as well, for example with a code owner and required code-owner review.

### `legesher config`

Manage project and global configuration.

Project configuration is created by `legesher init` or `legesher git setup`, in the same shape; `config`
reads and writes it afterwards. `get` and `list` report what the two files say, found and merged by the
rule the runtime uses (see [Configuration](#configuration)), so `config get language` is the language
`legesher run` and the git filter use whenever a file names one.

```bash
# Set default language for project
legesher config set language es

# Get the key back
legesher config get language

# List all configuration settings (user-level merged with project)
legesher config list

# Set user-level configuration
legesher config set language es --global
```

`config get` exits 1 with `Key '<key>' not found.` when the key is absent from both files: it does not
report the built-in defaults the runtime falls back to. `get` and `list` also exit 1, naming the file and
the reason, when a config file is one the runtime leaves out (see [Configuration](#configuration)), so they
never report settings that are not in effect. `set` reads the file as written, so it can fix a value that
fails validation; a file that is not valid YAML has to be fixed by hand.

**Configuration Locations:**

- **Project**: inside a git repository, `.legesher/config.yml` at the repository's root; outside one, the
  nearest `.legesher/config.yml` at or above the current directory
- **User**: `~/.legesher/config.yml` (user home directory)

**Available Settings:**

- `language`: The language in use (e.g., `es`, `fr`, `ar`)
- `languages`: Every language chosen with `legesher init`, as a record. `language` is the one in use, and
  `config set language` does not change the list. The list decides the language only in a file that has no
  `language`, which is how an earlier `legesher init` wrote it
- `pack_versions`: The release of each language's pack the project's code is written in (`sv: 0.0.5`),
  recorded by `legesher init`. Set one with `legesher config set pack_versions.sv 0.0.5`; the value is a
  release number, never `latest`. Read from the project file only, never from the user file, and never set
  with `--global`. A language with no entry is read as it always was. Write a code that YAML reads as a word
  in quotes (`'no': 0.0.3`); an entry that cannot be read is not used, and the commands say why.
  `legesher migrate` moves the project's code to another release and updates the entry (see
  [`legesher migrate`](#legesher-migrate))
- `python_version`: Target Python version (e.g., `3.12`, `3.11`), or `null` to auto-detect
- `git.canonical_language`: written as `en` by `legesher init` and `legesher git setup` for compatibility; the
  filter does not read it, because each file is stored in its author's language
- `git.filter_enabled`: Whether `legesher init` or `legesher git setup` set up the git filter (boolean)
- `runtime.cache_size`: Translation cache size. Honoured when present; neither command writes it out
- `metadata.enabled`, `metadata.directory`, `metadata.track_in_git`,
  `metadata.verbose_history`, `metadata.max_history_entries`: Metadata tracking

### `legesher migrate`

Move a project's code to another release of a language pack's words. Each file is stored with the words of
the release its project names in `pack_versions`; when a release changes a word, this command reads each
file with the old words and writes it with the new ones.

```bash
# Show what would change, and every conflict; writes nothing
legesher migrate . --lang sv --to 0.0.6

# Write every file, or none, then set pack_versions.sv to the release moved to
legesher migrate . --lang sv --to latest --write
```

- Only the words that changed take a new spelling. Names, strings, comments, docstrings, whitespace, line
  endings, digits and punctuation stay byte for byte, and so does a file written in English. A file written
  in another language is left as it is.
- The English a file reads as is the same before and after. A name that the new words would read as
  something else (a name spelled like the new word for a keyword or a builtin) is a conflict: it is listed
  with its file, line and column, what it would read as, and a name to use instead. The command never
  renames anything itself, writes nothing, and exits 1 while there is a conflict.
- `--to latest` moves to the installed release, and records its number.
- `--write` takes the project's whole directory, the one that holds `.legesher/`, so the entry never names a
  release some of its code is not in. A dry run takes any directory or file.
- The release the code is written in is `--from`, or else the project's `pack_versions` entry, and every
  file must read with it. When neither names one, each file is read with every release the installed packs
  carry, and the release that reads them all is used. When two releases read a file differently, the command
  asks for `--from`.
- Moving back to an earlier release works the same way, with `--to` naming it.
- On Python 3.10 and 3.11, a word inside an f-string's braces cannot be changed, because those
  interpreters read an f-string as text, and a word with combining marks is read in pieces; the command
  names the file and writes nothing. Run it on 3.12 or later.

`legesher run`, `legesher translate` and `legesher guard` refuse a project whose `pack_versions` names a
release whose words differ from the installed pack's, and print the `legesher migrate` line that moves it.
A release with the same words is read as it is. When the installed language packs carry no word history
for the project's release, the commands warn and read the code with the installed words. The git filter
only warns, and only when the words differ.

### `legesher metadata`

Inspect the translation metadata Legesher records for the files in your repository. Every subcommand except
`list` takes a file path, not a language code.

```bash
# Show metadata for one file
legesher metadata show src/calculator.py

# Show the clean/smudge history for a file
legesher metadata history src/calculator.py --limit 20

# List every file with recorded metadata
legesher metadata list

# Show the raw YAML
legesher metadata raw src/calculator.py

# Check a metadata file is present, valid YAML, and complete
legesher metadata validate src/calculator.py
```

Every subcommand takes `--repo PATH` to point at a repository other than the current directory.

To inspect a *language pack* rather than a file's history, use the `legesher-i18n` CLI:

```bash
legesher-i18n registry list
legesher-i18n validate libs/i18n/language-packs/python/es/legesher_i18n_python_es/packs/3.13.yml
```

## Configuration

The legesher CLI uses YAML configuration files for project and user settings: `.legesher/config.yml`
in a project, `~/.legesher/config.yml` for user-wide defaults.

**Which file is the project's.** Inside a git repository it is the one at the repository's root, whichever
directory a command is run from: `legesher init` and `legesher git setup` write it there, and git runs the
filter and the guard hook there, so every command reads one file. A project does not have to be a git
repository: outside one, the project file is the nearest `.legesher/config.yml` at or above the current
directory. It is never `~/.legesher/config.yml`, and the search never goes above a repository's root.

A repository with no config at its root but one in a subdirectory, where an earlier `legesher init` run
there left it, still has that one read by commands run in or below that directory. The git filter does not
see it, and `legesher git status` says so; `legesher git setup` writes the root file. Once the root has a
config, `git status` names any in a subdirectory as not read.

A home directory kept in git (dotfiles) is not a project's repository, because its root holds your
user-level config. Under it, the project file is found as it is outside a repository. Git still runs the
filter and the guard hook at the home directory's root, where they read your user-level config, so a
project there cannot have a filter language of its own: `legesher init` does not set the filter up,
`legesher git setup` refuses (unless `--global`), and `legesher git status` says so. Run `git init` in the
project to give it its own repository.

**A file that cannot be used** (YAML that does not parse or is nested too deeply to read, YAML that is not
a mapping, or a value that fails validation, such as an absolute `metadata.directory`) is left out whole: it
neither sets nor hides anything. `legesher run`, `legesher guard --staged` (the pre-commit hook) and the git
filter warn once and carry on without it, and `run`'s note names it; `legesher git status` lists it;
`legesher config get` and `config list` exit 1 naming it; and `legesher git setup` refuses to write over it
until it is fixed.

`legesher guard --diff` is stricter on purpose. It judges a pull request by the language its base's config
names whenever that file can be parsed, even if another value in it fails validation, so an unrelated bad
value merged earlier cannot switch the check off. Only a base config that cannot be parsed at all is judged
as English, and the guard says so.

### Project configuration

`legesher init` and `legesher git setup` write the same shape, and every command reads it: `legesher run`,
`legesher config`, `legesher git status`, `legesher guard` and the git filter.

```yaml
language: es              # the language in use
languages:                # every language chosen with `legesher init`; a record
  - es
  - fr
pack_versions:            # the release of each language's pack the code is written in
  es: 0.0.7
  fr: 0.0.4
python_version: '3.13'    # null means auto-detect
git:
  canonical_language: en
  filter_enabled: true
metadata:
  enabled: true
  directory: .legesher/metadata
  track_in_git: true
  verbose_history: false
  max_history_entries: 100
```

`legesher git setup` alone writes no `languages` list. Run on an existing file, it sets `language`,
`git.filter_enabled` and `git.canonical_language`, adds its language to the list when the file has one and
it is new, records its language's installed pack release in `pack_versions` when the file has no entry for
it (an entry already there is never changed), and takes `python_version` only when `--python-version` is
given. It and `legesher config set` never remove a key they do not own, so a section you add by hand stays.
`legesher init --force` is the exception: it replaces the file.

### A file written by an earlier `legesher init`

Before the two commands shared a shape, `legesher init` wrote `languages` without `language`, `git.enabled`
without `git.filter_enabled`, and three sections nothing read (`ai_context`, `translation`, `editor`). A
file like that keeps working as it is:

- `language` is read as the first entry of `languages`, and `git.filter_enabled` as `git.enabled`. A
  `language` or `git.filter_enabled` the file names itself wins.
- That is a change for a repository that has such a file at its root: the git filter and the
  `legesher guard` pre-commit hook used English, and now use the first of `languages`. A stray keyword in
  the other language is normalized at `git add`, and the hook refuses one that skipped the filter.
- Nothing rewrites the file for being old. `legesher git setup` and `legesher config set` add the current
  keys beside its extra sections and keep those; like any rewrite by those two commands, that drops the
  file's comments.
- `legesher init --force` replaces the file with a new one in the current shape.

### User Configuration

`~/.legesher/config.yml` holds user-wide defaults and uses the same keys. A setting the project file names
wins; one it does not name comes from the user file. That is decided per top-level key, so a section such
as `git` or `metadata` is taken whole from the project file when it has one. `telemetry` is the exception:
it is read from the user file only. `pack_versions` is the exception the other way: it describes a project's
code, so it is read from the project file only.

### Configuration Precedence

Settings are resolved in this order (highest to lowest priority):

1. Command-line flags (e.g., `--lang es`)
2. Project configuration (`.legesher/config.yml`)
3. User configuration (`~/.legesher/config.yml`)
4. Built-in defaults

## Examples

### Example 1: Starting a New Spanish Project

```bash
# Create project directory
mkdir mi_proyecto
cd mi_proyecto
git init

# Initialize legesher configuration (writes config.yml, git filters, AI context)
legesher init --language es --git --python-version 3.13

# Create a Python file in Spanish. Keywords and builtins are Spanish;
# your own names, and everything inside strings, stay as you write them
cat > hola.py << 'EOF'
definir saludar(nombre):
    """Saluda a una persona por su nombre."""
    imprimir(f"¡Hola, {nombre}!")

saludar("Mundo")
EOF

# Run it; the language comes from the config `init` wrote
legesher run hola.py
# Output: ¡Hola, Mundo!

git add .
git commit -m "Initial commit"

# The file is stored in Spanish, as written; a stray English keyword would be normalized to Spanish
```

### Example 2: Working in an English Project

```bash
# Clone an English Python project
git clone https://github.com/example/python-project.git
cd python-project

# Set up legesher to work in Spanish
legesher git setup --language es

# Translate a throwaway copy into Spanish for reading
legesher translate src/ --to es --output src_es/

# The project's files stay in English, the language their authors wrote them in.
# A Spanish keyword typed into one of them is normalized back to English at git add;
# a new file you write in Spanish is stored in Spanish.
```

### Example 3: Switching Between Languages

```bash
# Currently working in Spanish (config written by `legesher init` or `legesher git setup`)
legesher config get language
# Output: es

# Translate a copy of the codebase to French, through English (direct pairs are not supported yet)
legesher translate src_es/ --from es --to en --output src_en/
legesher translate src_en/ --to fr --output src_fr/

# Update configuration
legesher config set language fr

# Now working in French!
```

### Example 4: Checking a File's Translation Record

```bash
# Show what Legesher has recorded for a file
legesher metadata show src/calculator.py

# Check that record is present and well-formed
legesher metadata validate src/calculator.py
```

## Development

> **Audience:** Contributors, who change the code, tests and docs, or offer and review the words in a language pack.

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=legesher --cov-report=html

# Run specific test file
pytest tests/test_cli.py
```

### Project Structure

```text
libs/legesher/
├── legesher/
│   ├── __init__.py
│   ├── config.py           # Configuration loading and precedence
│   ├── cli/
│   │   ├── main.py         # Main CLI entry point
│   │   ├── init.py         # init command
│   │   ├── translate.py    # translate command
│   │   ├── run.py          # run command
│   │   ├── git.py          # git command group
│   │   ├── config_cmd.py   # config command group
│   │   └── metadata.py     # metadata command group
│   └── runtime/
│       ├── import_hook.py  # Import hook for `legesher run`
│       ├── source_mapper.py
│       └── error_handler.py
├── tests/
├── pyproject.toml
└── README.md
```

## Contributing

We welcome contributions! Please see:

- [CONTRIBUTING.md](../../CONTRIBUTING.md) in the monorepo root
- [Development Guide](../../DEVELOPMENT.md)
- [Open Issues](https://github.com/legesher/legesher/issues)

## License

Apache License 2.0 - see [LICENSE](./LICENSE) for details.

## Links

- **Monorepo**: [legesher/legesher](https://github.com/legesher/legesher)
- **Documentation**: [docs.legesher.io](https://docs.legesher.io)
- **Language Packs**: [legesher-i18n packages](https://pypi.org/search/?q=legesher-i18n)
- **Changelog**: [CHANGELOG.md](./CHANGELOG.md)
- **Issues**: [GitHub Issues](https://github.com/legesher/legesher/issues)
- **Discussions**: [GitHub Discussions](https://github.com/legesher/legesher/discussions)

## Related Packages

- **[legesher-core](../core/README.md)**: Core translation engine and AST utilities
- **[legesher-i18n](../i18n/README.md)**: Language pack registry and translation API
- **[legesher-i18n-python-es](../i18n/language-packs/python/es/README.md)**: Spanish language pack for Python
- **[legesher-language-server](../language-server/README.md)**: LSP implementation for IDE integration
- **[legesher-runtime](../runtime/README.md)**: Localized tracebacks, used by `legesher run`

---

**Part of the Legesher Project** - Empowering developers to code in their native language.
