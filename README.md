# Legesher

> **Audience:** Users, who install and use Legesher.

**Code in Your Native Language** - Programming tools that break down the English language barrier

[![All Contributors](https://img.shields.io/github/all-contributors/legesher/legesher?color=ee8449&style=flat-square)](#contributors)
[![CI](https://github.com/legesher/legesher/actions/workflows/ci.yml/badge.svg)](https://github.com/legesher/legesher/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/legesher/legesher/branch/main/graph/badge.svg)](https://codecov.io/gh/legesher/legesher)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://www.python.org/downloads/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)
[![PyPI](https://img.shields.io/pypi/v/legesher.svg)](https://pypi.org/project/legesher/)

Every package in this repository is Apache-2.0; see [Licensing](#licensing).

## About Legesher

**Legesher** (pronounced "le-GESH-er") enables developers to write code in their native language instead of English.
Imagine writing Python using Spanish keywords like `definir` instead of `def`, or Arabic keywords translated the
same way any other language is, with the VS Code translation panel applying right-to-left text direction and
alignment - all while collaborating seamlessly with developers who code in English.

### Why Legesher?

**The Problem:** Programming languages require English keywords, creating a barrier for the 82% of the world's
population who don't speak English as their first language. Developers must learn English first before they can code.

**The Solution:** Legesher translates your code in real-time:

- Write code in Spanish, Arabic, or your preferred language
- Keep each file in git in the language it was written in: one stored form, so no keyword merge conflicts
- Collaborate with developers using any language
- Full IDE support with IntelliSense, hover docs, and error messages in your language

### What Makes Legesher Different?

- **Language-Agnostic Git:** Each file is stored in the language its author wrote it in. The clean filter keeps a
  file in that one stored form, so keyword differences never cause merge conflicts, and renderings for a reader come
  from `legesher translate` or, for English files, the editor's Translation Panel, never from a rewrite of the stored
  file.
- **Real-Time Translation:** Bidirectional translation preserves all formatting, comments, and structure.
- **IDE Integration:** A VS Code extension ships today. It talks to a standard Language Server Protocol server, so
  other LSP-capable editors can drive the same server, though we ship no integration for them yet.
- **Local-First:** Keyword translation happens locally - no cloud required, no data collection. Only the opt-in
  `--full` LLM translation calls a model, and it can point at one you host yourself.
- **Version-Aware:** Language packs adapt automatically to Python 3.10, 3.11, 3.12, 3.13, 3.14, and 3.15.

### Current Status

**Pre-beta.** Every package here is pre-1.0. For the version a package is on right now, read its
`pyproject.toml` (or `package.json` for the VS Code extension); for what changed last, read
[CHANGELOG.md](CHANGELOG.md).

- **Languages:** 56 supported languages (all experimental, awaiting community validation):
  - Amharic, Arabic, Bengali, Bosnian, Burmese, Catalan, Chinese, Croatian, Czech, Danish, Dutch, English, Filipino,
    Finnish, French, Galician, German, Greek, Gujarati, Hebrew, Hindi, Hungarian, Indonesian, Irish, Italian, Japanese,
    Kannada, Korean, Latvian, Macedonian, Malay, Malayalam, Mongolian, Nepali, Norwegian, Persian, Polish, Portuguese,
    Romanian, Russian, Scottish Gaelic, Serbian, Sinhala, Spanish, Sundanese, Swahili, Swedish, Telugu, Thai, Turkish,
    Ukrainian, Urdu, Uzbek, Vietnamese, Welsh, Xhosa
- **Target:** Python 3.10-3.15
- **Translation:** Two backends - a pure-stdlib token translator and a Tree-sitter AST translator behind the
  optional `treesitter` extra. Both produce identical output
- **Git:** A clean filter that stores each file in its author's language, and a pre-commit guard
- **IDE:** LSP server with hover, completion, diagnostics, and semantic tokens
- **VS Code:** Extension covering all 56 languages, installed from the VS Code Marketplace
- **Tests:** 200+ test files across the core, i18n, legesher, language-server, mcp, and runtime packages

## Licensing

**Everything in this repository is Apache License 2.0** — the CLI, the translation engine, the
language data, the language server, the MCP server, and the editor integrations:

- **[legesher](libs/legesher/)** - Main CLI and library
- **[legesher-core](libs/core/)** - Core translation engine
- **[legesher-i18n](libs/i18n/)** - Language data and dictionaries
- **[legesher-language-server](libs/language-server/)** - LSP implementation
- **[legesher-mcp](libs/mcp/)** - MCP server
- **[legesher-runtime](libs/runtime/)** - Localized tracebacks
- **[legesher-vscode](libs/vs-code/)** - VS Code extension

Use them, modify them, redistribute them — including commercially. Community contributions welcome!

Legesher rewrites your source code and installs a git filter, so being able to read exactly what
it does before you run it is the point, not a courtesy.

Legesher is open-core: the paid capabilities live in separate, closed-source codebases, where
access is gated by account and API key rather than by a license here. Nothing in this
repository requires an account or a network call to work.

See [LICENSING.md](LICENSING.md) for the per-package breakdown, or the [LICENSE](LICENSE) file for
the Apache 2.0 terms.

## Quick Start in 5 Minutes

### Prerequisites

- Python 3.10 or higher
- [uv](https://docs.astral.sh/uv/) package manager (recommended) or pip

### Installation

```bash
# Clone the repository
git clone https://github.com/legesher/legesher.git
cd legesher

# Install dependencies with uv (recommended)
uv sync --all-extras

# Or with pip
# libs/packs is built, not editable: install it again after a pack file changes
pip install libs/packs -e libs/i18n -e libs/core -e libs/legesher
```

### Try Your First Translation

```bash
# Create a Python file in Spanish
echo 'definir saludar():
    imprimir("¡Hola, mundo!")

saludar()' > hola.py

# Translate to English. --from defaults to en, so name the source language
uv run legesher translate hola.py --from es --to en --output hello.py

# Check the result
cat hello.py
# Output:
# def saludar():
#     print("¡Hola, mundo!")
#
# saludar()
```

Keyword translation renames keywords and builtins only. Your own identifiers, such as `saludar`, stay exactly as
you wrote them. Use `--full` for LLM-powered translation of identifiers, comments, and strings.

### Set Up Git Integration (Optional)

```bash
# Initialize Legesher in your repo
uv run legesher git setup --language es

# Git stores each file in its author's language:
# - git add: an English keyword typed into your Spanish file is stored in Spanish
# - git commit: the pre-commit hook runs `legesher guard` on what you staged
```

### IDE Setup (VS Code)

The Legesher VS Code extension is available in pre-beta:

1. **Install the extension from the VS Code Marketplace:**
   - In VS Code: **Extensions** → search **Legesher** → **Install**
   - Or run `code --install-extension legesher.legesher-vscode`
   - To use a `.vsix` instead, download it from the latest `vscode-v` release on the
     [releases page](https://github.com/legesher/legesher/releases), then **Extensions** → **...** menu →
     **Install from VSIX...**

2. **Install the language server** (hover, completion, diagnostics and keyword highlighting):

   ```bash
   pipx install legesher-language-server
   # or
   uv tool install legesher-language-server
   ```

   If the installer warns that its bin directory is not on your `PATH`, run `pipx ensurepath` or
   `uv tool update-shell`, then restart VS Code. `legesher-lsp` has to be on the `PATH` VS Code sees, or the
   `legesher.serverCommand` setting has to hold its full path.

3. **Features included:**
   - Language selector with 56 languages
   - Translation panel (side-by-side view)
   - Syntax highlighting for translated code
   - Onboarding flow with language selection

See [libs/vs-code/README.md](libs/vs-code/README.md) for full documentation.

### Next Steps

- **[CONTRIBUTING.md](CONTRIBUTING.md)** - How to contribute
- **[CHANGELOG.md](CHANGELOG.md)** - What's new
- **[DEVELOPMENT.md](DEVELOPMENT.md)** - Developer guide for contributors

## Features

### Core Translation Engine

- **40 Python Keywords:** Complete coverage of Python 3.10-3.15 keywords, including `match`/`case`, `except*`,
  `type` and `lazy`
- **76 Built-ins:** Built-in functions, types, and constants
- **71 Exception Classes:** Translated exception hierarchy
- **Two Translation Backends:** Token-based (pure stdlib, the default) and Tree-sitter (AST-based, behind the
  optional `treesitter` extra)
- **Round-Trip:** On Python 3.12 and later, English → another language → English is byte-identical unless a
  name in the source is spelled like one of that language pack's words. A pack word is exactly as reserved as the
  English word it stands for: Swedish writes `in` as `i`, so `i` cannot be a variable in Swedish code, as `in`
  cannot be in English. `legesher translate` warns about each such name. On 3.10 and 3.11 the token backend also
  cannot read back words that carry combining marks (CORE-2192). The rule, where the engine does not yet follow
  it, and the 3.10 and 3.11 differences are in [names-and-pack-words.md](libs/core/docs/names-and-pack-words.md)
- **Format Preservation:** Maintains all indentation, blank lines, comments, docstrings
- **Graceful Degradation:** Handles incomplete code and syntax errors

See [legesher-core](libs/core/README.md) for details.

### Language Pack System

- **56 Languages:** Every language listed under Current Status, all at experimental status
- **Version-Aware:** Automatically adapts to Python 3.10, 3.11, 3.12, 3.13, 3.14, 3.15
- **Pack Inheritance:** Version files inherit from previous versions, minimizing duplication
- **Translation API:** Optional multi-provider translation (Anthropic, Cohere Aya, DeepL, Google, LibreTranslate,
  and any OpenAI-compatible endpoint)
- **Validation:** Pydantic-based schema validation with Unicode and script-policy checks
- **CLI Tools:** Validate packs, list the registry, export to JSON/CSV
- **Caching:** Thread-safe LRU caching for fast pack loading

See [legesher-i18n](libs/i18n/README.md) for details.

### Git Integration

- **The author's form is canonical:** the repository stores each file in the language it was written in; the run
  form Python executes is produced at run time and never replaces the stored file
- **Keyword normalization at `git add`:** a stray keyword in another language is rewritten to the file's stored
  language by the clean filter, which never refuses a file
- **Zero Conflicts:** No merge conflicts from keyword differences
- **Multilingual Teams:** one stored file serves a Spanish author and readers in other languages;
  `legesher translate` renders a copy with keywords, builtins and exceptions in the reader's language (through
  English between two non-English languages), leaving names, comments and strings as written; the opt-in
  keyword-only smudge renders an English file's keywords for terminal editors
- **Metadata Tracking:** Privacy-first translation history with audit trail
- **Atomic Operations:** Crash-safe file operations

See [legesher-core](libs/core/README.md) for git filter documentation.

**Three forms of one program**

- **Original (canonical):** the form a name's author gave it, in the language they wrote in. `calcular_total` is
  canonical in a Spanish file, and `os.open` is canonical because that is what the authors of `os` wrote. Git
  stores this form.
- **Reader view:** a rendering for someone who reads in another language, English included. `legesher translate`
  produces one as a copy; for a file stored in English, the editor's Translation Panel shows a preview-quality one.
  Neither rewrites the stored file. The opt-in keyword-only smudge is the one rendering that replaces a file's
  working-tree copy, for English files only, and only when the result cleans back to what git stores.
- **Run form:** what CPython executes, with keywords and library names in the form Python defines. `legesher run`
  and the import hook produce it at run time; it never replaces the stored file. The import hook caches it, compiled
  and with its English source text, beside stock bytecode (`__pycache__/<module>.<tag>.legesher-<lang>.pyc`).

### IDE Support

- **Language Server Protocol:** LSP implementation built on pygls 2.0
- **Hover Documentation:** Translated keyword info and docstrings
- **Auto-Completion:** Localized keyword and builtin completion
- **Diagnostics:** Syntax error reporting with translated messages for English, Spanish, and Arabic
- **Semantic Tokens:** Proper syntax highlighting for translated keywords
- **VS Code Extension:** Onboarding, translation panel, and opt-in telemetry

See [legesher-language-server](libs/language-server/README.md) for LSP documentation.

### CLI Tools

- **`legesher init`:** Initialize Legesher in a project
- **`legesher translate`:** Translate files or directories (keywords only, or `--full` for LLM-powered full translation)
- **`legesher run`:** Run translated Python files directly
- **`legesher git setup` / `legesher git status`:** Configure git integration and inspect it
- **`legesher guard`:** Refuse Trojan Source characters and keywords out of their stored form (runs on commit)
- **`legesher-filter`:** Git filter (`--process`, `--clean`, and the opt-in `--smudge`), run by git, not by hand
- **`legesher metadata`:** View translation history (`show`, `history`, `list`, `raw`, `validate`)
- **`legesher config`:** Read and write project or user configuration (`list`, `get`, `set`)
- **`legesher-i18n validate`:** Validate a language pack file
- **`legesher-i18n registry list`:** List the shipped packs with their term counts
- **`legesher-i18n export`:** Export packs to JSON or CSV (`json`, `csv`, `all`)

See [legesher](libs/legesher/README.md) for CLI documentation.

## Versioning Strategy

Legesher uses a **hybrid versioning approach** with [Semantic Versioning](https://semver.org/):

### Foundation Suite (Synchronized)

These packages are released together with the same version:

- `legesher-core` - Core translation engine
- `legesher-i18n` - Language pack infrastructure
- `legesher` - Main CLI package

They share one version number, set in each package's `pyproject.toml` and bumped together by
`release-foundation.yml`.

### Application Packages (Independent)

These packages each carry their own version number, independent of the foundation suite. Three of
them have a release workflow; the fourth is versioned by hand and has no automated release yet:

- `legesher-vscode` - VS Code extension (`libs/vs-code/package.json`), released by `release-apps.yml`
- `legesher-mcp` - MCP server, tagged `mcp-v{version}` by `release-mcp.yml`, and a
  `publish-pypi.yml` target
- `legesher-language-server` - LSP server, tagged `language-server-v{version}` by
  `release-language-server.yml`, and a `publish-pypi.yml` target
- `legesher-runtime` - Localized tracebacks, required by the `legesher` CLI. No release workflow;
  a `publish-pypi.yml` target

This lets the apps iterate without waiting on the foundation.

### Language Packs (One Package)

All 56 language packs ship in one package, `legesher-packs`, released together with the Hugging Face dataset
`legesher/language-packs` by `release-packs.yml`. The package has its own version line, and each language keeps its
own release number, the same in the package and in the dataset:

- `legesher-packs` - Every language's pack files for Python
- Supported: am, ar, bn, bs, ca, cs, cy, da, de, el, en, es, fa, fi, fr, ga, gd, gl, gu, he, hi, hr, hu, id, it, ja, kn,
  ko, lv, mk, ml, mn, ms, my, ne, nl, no, pl, pt, ro, ru, si, sr, su, sv, sw, te, th, tl, tr, uk, ur, uz, vi, xh, zh

Installing `legesher` or `legesher-i18n` installs `legesher-packs` with it.

Each pack supports Python 3.10-3.15 with version-aware inheritance. All packs currently have **experimental** status,
awaiting community review before moving up to **reviewed** and **official**.

**For release documentation**, see [.github/RELEASE_CHECKLIST.md](.github/RELEASE_CHECKLIST.md).

## Contributing

We welcome contributions! Every package in this repository is Apache-2.0 and accepts them. Please see
[CONTRIBUTING.md](CONTRIBUTING.md) for:

- Development setup
- Code of Conduct
- Contributor License Agreement

## Contributors

<!-- ALL-CONTRIBUTORS-LIST:START - Do not remove or modify this section -->
<!-- prettier-ignore-start -->
<!-- markdownlint-disable -->

<!-- markdownlint-restore -->
<!-- prettier-ignore-end -->

<!-- ALL-CONTRIBUTORS-LIST:END -->
