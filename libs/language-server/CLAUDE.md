# legesher-language-server

The LSP server (pygls 2) behind the VS Code extension and any other editor. Console script `legesher-lsp`
(`legesher_language_server.__main__:main`; `legesher-lsp --help` lists the flags). The root `CLAUDE.md` holds the
repository commands and the testing contract.

## Tests

`make test-language-server` from the root; the expected summary line, the `scheduled` tier and the `timing`
mode are in the root file.

- `addopts` adds coverage and `-m 'not scheduled'`. The deselected tests are `tests/test_clean_environment.py`.
- The report header says whether `assert_within` bounds were enforced. `tests/benchmarks/README.md` explains
  the cache tests and how to add a performance test.
- **Drift check.** The proxy transport is tested against `tests/fixtures/stub_langserver.py`. Tests marked
  `langserver_drift` compare the stub with a real `pyright-langserver` and skip without it; the run then prints
  `STUB DRIFT CHECK DID NOT RUN`. Install it with `npm install -g pyright`, or rely on the weekly
  `langserver-drift.yml` workflow.

## Layout

- `server.py`: the pygls server, provider registration, and the custom methods `legesher/status` (request) and
  `legesher/documentLanguage` (notification, client to server).
- `providers/`: hover, completion, diagnostic, semantic tokens. `utils/`: keyword docs, error templates,
  Python name tables.
- `enhanced_intelligence.py`, `incremental_translator.py`, `source_map.py`, `type_alias_generator.py`: the
  proxy to an external type-aware server. Localized code goes out as English; answers come back mapped to the
  reader's positions.
- `config.py`: `LanguageServerConfig`, from `LEGESHER_*` environment variables, then CLI flags, then the
  client's `initializationOptions`.

## Gotchas

- **No dependency on `legesher-core`.** The proxy keeps its own copy of the engine's renaming rule.
  `tests/test_proxy_engine_parity.py` pins the two together and skips when core is absent (a standalone
  install). Known differences there are strict xfails; change the proxy when the engine changes.
- **The proxy backend is `pyright-langserver`.** `pyright` from the same npm package is a CLI checker that
  closes the stream, so pointing at it leaves the feature silently dead. Pylance is not an option: its licence
  allows use only with Microsoft products and forbids standalone redistribution.
- **Three language roles, never collapsed.** `file_language` (what a document is written in; per document via
  `legesher/documentLanguage`, the server does no detection), `working_language` (what the reader reads), and
  the deprecated `target_language`, kept equal to `file_language`. `LEGESHER_TARGET_LANG` and `--target-lang`
  seed all three through `apply_legacy_target_language()`. The default for all of them is `en`.
- `LEGESHER_PYLANCE_ENABLED` and `LEGESHER_PYLANCE_PATH` are retired and deliberately not honoured; their
  replacements are in `RETIRED_ENV_VARS` in `config.py`.
- Providers load the Python 3.10 pack tier (`_PROVIDER_PACK_VERSION` in `server.py`), whatever interpreter runs
  the server.
- The version lives only in `pyproject.toml`; `__version__` reads the installed metadata, so there is no
  second literal to bump.
- **pygls writes the `initialize` response, not `on_initialize`.** It builds the capabilities from the
  server's constructor arguments (`text_document_sync_kind`) and from the options a feature is registered
  with in `_register_handlers`. The `InitializeResult` the handler returns is not sent, so declare a
  capability where pygls reads it. `tests/test_document_sync.py` checks over a real session that the client
  receives everything the handler declares, and keeps each known exception as a strict xfail.
- **The server asks for whole documents (`TEXT_DOCUMENT_SYNC_KIND` in `server.py`), on purpose.** Asked for
  ranged edits, pygls applies each to its own copy of the document before `on_did_change` runs. A column past
  the end of the line, as that copy has the line, it pulls back inside the line by writing to the edit
  itself, so an edit can arrive moved. One past the end of a last line with no line ending lands a character
  early, for example, and one below a character `str.splitlines` ends a line on and an editor does not
  (U+2028, a form feed) is measured against a different line; both are tests in
  `tests/test_document_sync.py`. Under `Full` pygls leaves the positions alone, so `on_did_change` can still
  apply the ranged edits of a client that sends them anyway. For each one pygls logs "Unsupported
  client-provided TextDocumentContentChangeEvent" to the client; the edit is applied all the same.
- **A document is a new version and a new text on every keystroke.** What is kept by version or by content
  needs a limit: completion keeps the symbols of one version per open document, and the proxy's translator
  its latest `MAX_CACHED_TRANSLATIONS`.
- `ARCHITECTURE.md` predates pygls 2 and the proxy. Trust the code over it.
