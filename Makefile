# Legesher Monorepo Makefile
# ===========================
# Common commands for development, testing, and code generation.

.PHONY: help install generate generate-languages generate-docs generate-schema-reference check-generated check-generated-languages check-generated-docs check-generated-schema-reference check-generated-reference check-generated-messages-review test test-all test-i18n test-core test-legesher test-legesher-scheduled test-language-server test-language-server-scheduled test-mcp test-mcp-scheduled test-mcp-docker test-runtime bench lint format typecheck clean vscode-compile vscode-package

# Default target
help:
	@echo "Legesher Monorepo Commands"
	@echo "=========================="
	@echo ""
	@echo "Setup:"
	@echo "  make install              Install all dependencies (uv sync)"
	@echo ""
	@echo "Code Generation:"
	@echo "  make generate             Generate all derived files"
	@echo "  make generate-languages   Generate TypeScript from languages.json"
	@echo "  make generate-docs        Generate docs snippet/highlight artifacts (docs/generated)"
	@echo "  make generate-schema-reference  Generate the i18n schema v2 reference from the SQL"
	@echo "  make check-generated      Verify generated files match source (for CI): language registry,"
	@echo "                            docs/generated, schema v2 reference, pack REFERENCE.md and"
	@echo "                            MESSAGES.md files"
	@echo ""
	@echo "Testing:"
	@echo "  make test                 Run all tests"
	@echo "  make test-i18n            Run i18n package tests"
	@echo "  make test-core            Run core package tests"
	@echo "  make test-legesher        Run legesher package tests"
	@echo "  make test-legesher-scheduled  Release-tier CLI suite (wheel install, translate --full)"
	@echo "  make test-language-server Run language-server tests"
	@echo "  make test-language-server-scheduled  Release-tier language-server suite (wheel install)"
	@echo "  make test-mcp             Run MCP server tests"
	@echo "  make test-mcp-scheduled   Run release-tier MCP suites (all packs, wheel spawn)"
	@echo "  make test-mcp-docker      Build libs/mcp/Dockerfile and drive the image (needs Docker)"
	@echo "  make test-runtime         Run runtime package tests"
	@echo "  make bench                Run the benchmark and timing suites with timing on"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint                 Run linters (ruff)"
	@echo "  make format               Format code (ruff)"
	@echo "  make typecheck            Run type checking (mypy)"
	@echo ""
	@echo "VS Code Extension:"
	@echo "  make vscode-compile       Compile VS Code extension"
	@echo "  make vscode-package       Package VS Code extension (.vsix)"
	@echo ""
	@echo "Utilities:"
	@echo "  make clean                Clean build artifacts"

# ============================================================================
# Setup
# ============================================================================

install:
	uv sync --all-extras

# ============================================================================
# Code Generation
# ============================================================================

# Generate all derived files from source of truth
generate: generate-languages generate-docs generate-schema-reference
	@echo "All code generation complete!"

# Generate TypeScript language definitions from languages.json
# Source: libs/i18n/legesher_i18n/languages.json
# Output: libs/vs-code/src/generated/languages.ts
generate-languages:
	@echo "Generating TypeScript from languages.json..."
	uv run python libs/i18n/legesher_i18n/scripts/generate_languages.py
	@echo "Done! Don't forget to rebuild the VS Code extension: make vscode-compile"

# Generate the docs site's snippet/highlight artifacts
# Source: docs/snippets/*.py + shipped packs + languages.json (no translations.db needed)
# Output: docs/generated/
generate-docs:
	@echo "Generating docs snippet artifacts..."
	uv run python docs/scripts/generate_snippets.py --snippets docs/snippets --out docs/generated
	@echo "Done!"

# Generate the translations schema v2 reference (CORE-2232)
# Source: libs/i18n/legesher_i18n/db/schema_v2.sql (structure, parsed as text)
#       + libs/i18n/legesher_i18n/db/schema_v2.descriptions.yml (prose)
# Output: libs/i18n/docs/schema-v2-reference.md (no translations.db needed)
# Refuses, naming the offender, when the SQL and the descriptions disagree.
generate-schema-reference:
	@echo "Generating the schema v2 reference..."
	uv run python libs/i18n/scripts/generate_schema_reference.py
	@echo "Done!"

# ============================================================================
# Testing
# ============================================================================

# Run all tests across the monorepo
test: test-i18n test-core test-legesher test-language-server test-mcp test-runtime test-packs
	@echo "All tests complete!"

test-all: test

# Individual package tests
test-i18n:
	@echo "Running i18n tests..."
	cd libs/i18n && uv run pytest tests/ -v -n auto

test-core:
	@echo "Running core tests..."
	cd libs/core && uv run pytest tests/ -v -n auto

test-legesher:
	@echo "Running legesher tests..."
	cd libs/legesher && uv run pytest tests/ -v -n auto

test-legesher-scheduled:
	@echo "Running scheduled (release-tier) CLI suite..."
	cd libs/legesher && uv run pytest tests/ -v -m scheduled

test-language-server:
	@echo "Running language-server tests..."
	cd libs/language-server && uv run pytest tests/ -v -n auto

# Release-tier language-server suite: the clean-environment wheel install
# (CORE-2203). Builds the wheels, installs them into an empty venv and drives
# an LSP session through the installed `legesher-lsp`. Excluded from
# `test-language-server` because it builds wheels. release-language-server.yml
# runs it as the release gate; run it green before publishing the package.
# --no-cov: the session runs in a subprocess, so in-process coverage is empty.
test-language-server-scheduled:
	@echo "Running scheduled (release-tier) language-server suite..."
	cd libs/language-server && uv run pytest tests/ -v -m scheduled --no-cov

test-mcp:
	@echo "Running MCP server tests..."
	cd libs/mcp && uv run pytest tests/ -v -n auto

# Release-tier MCP suites: the all-packs round-trip sweep (CORE-1745) and the
# clean-environment wheel spawn test (CORE-1746). Excluded from `test-mcp`
# because they build wheels and sweep every pack. release-mcp.yml runs them
# as the release gate (CORE-626); this target is the local equivalent, so run
# it green before cutting a legesher-mcp release.
test-mcp-scheduled:
	@echo "Running scheduled (release-tier) MCP suites..."
	cd libs/mcp && uv run pytest tests/ -v -m scheduled

# Builds libs/mcp/Dockerfile and drives a session against the image, over
# stdio and through mcp-proxy over HTTP. Needs a running Docker daemon and the
# network, and fails without them, so it is in neither `test-mcp` nor the
# release gate. Run it after changing the Dockerfile and before changing a
# directory's build settings. It tests the published package the Dockerfile
# names, not this checkout.
test-mcp-docker:
	@echo "Building the MCP server image and driving a session against it..."
	cd libs/mcp && uv run pytest tests/ -v -m docker

test-runtime:
	@echo "Running runtime tests..."
	cd libs/runtime && uv run pytest tests/ -v

# legesher-packs (CORE-3101). Run from the root: libs/packs is not a workspace
# member, so `uv run` inside it would make a separate environment. Serial on
# purpose: the suite builds its wheel, sdist and clean environment once.
test-packs:
	@echo "Running legesher-packs tests..."
	uv run pytest libs/packs/tests -v

# Test with coverage
test-coverage:
	@echo "Running tests with coverage..."
	uv run pytest libs/ --benchmark-disable --cov --cov-report=term-missing --cov-report=html

# Benchmarks are opt-in (CORE-2129). `--benchmark-disable` in the core and
# legesher pytest addopts runs each benchmark once as a plain test, so the
# per-commit suites stay fast and assert behaviour rather than timing. This
# target turns the timing back on, runs only the benchmarks, and autosaves
# the results under .benchmarks/ (gitignored) for `pytest-benchmark compare`.
# One invocation per package: both suites live in a `tests` package, and a
# single pytest run would import the second `tests.benchmarks` as the first.
# The core and language-server timing tests are plain tests, not benchmark fixtures:
# they run in its default suite with their wall-clock bounds off, and
# `--timing` turns the bounds on (CORE-2321). `-m timing` selects them, and
# --no-cov because that subset is not a coverage run.
bench:
	@echo "Running benchmarks (timing on, autosave to .benchmarks/)..."
	cd libs/core && uv run pytest tests/benchmarks/ --benchmark-enable --benchmark-only --benchmark-autosave
	cd libs/legesher && uv run pytest tests/benchmarks/ --benchmark-enable --benchmark-only --benchmark-autosave
	cd libs/core && uv run pytest tests/ -m timing --timing --no-cov
	cd libs/language-server && uv run pytest tests/ -m timing --timing --no-cov

# ============================================================================
# Code Quality
# ============================================================================

lint:
	@echo "Running linters..."
	uv run ruff check libs/

format:
	@echo "Formatting code..."
	uv run ruff check --fix libs/
	uv run ruff format libs/

typecheck:
	@echo "Running type checker..."
	uv run mypy libs/core libs/i18n libs/legesher libs/language-server libs/mcp

# ============================================================================
# VS Code Extension
# ============================================================================

vscode-compile:
	@echo "Compiling VS Code extension..."
	cd libs/vs-code && npm run compile

vscode-compile-prod:
	@echo "Compiling VS Code extension (production)..."
	cd libs/vs-code && npm run compile:prod

vscode-package:
	@echo "Packaging VS Code extension..."
	cd libs/vs-code && npm run package

vscode-watch:
	@echo "Starting VS Code extension watch mode..."
	cd libs/vs-code && npm run watch

# ============================================================================
# Utilities
# ============================================================================

clean:
	@echo "Cleaning build artifacts..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf libs/vs-code/out 2>/dev/null || true
	rm -rf htmlcov 2>/dev/null || true
	@echo "Clean complete!"

# Verify generated files are up-to-date (for CI)
# This regenerates from source and compares to committed version.
# Five parts: the language-registry artifacts (needs the local
# translations.db), the docs/generated artifacts (DB-free), the schema
# v2 reference (DB-free), the pack REFERENCE.md files (DB-free) and the pack
# MESSAGES.md files (DB-free).
check-generated: check-generated-languages check-generated-docs check-generated-schema-reference check-generated-reference check-generated-messages-review

# The control-plane DB is git-ignored (maintainer checkouts only), and the
# generator refuses to run without it (CORE-1887) — so in a DB-less clone
# this half skips cleanly instead of failing before the docs half runs.
TRANSLATIONS_DB := libs/i18n/legesher_i18n/db/translations.db

check-generated-languages:
ifeq ($(wildcard $(TRANSLATIONS_DB)),)
	@echo "SKIP: $(TRANSLATIONS_DB) not present (DB-less clone) — cannot regenerate the language registry (CORE-1887); skipping its drift check."
else
	@echo "Checking if generated files are up-to-date..."
	@cp libs/vs-code/src/generated/languages.ts /tmp/languages.ts.committed
	@$(MAKE) generate-languages > /dev/null 2>&1
	@if diff -q libs/vs-code/src/generated/languages.ts /tmp/languages.ts.committed > /dev/null 2>&1; then \
		echo "Generated files are up-to-date!"; \
		cp /tmp/languages.ts.committed libs/vs-code/src/generated/languages.ts; \
	else \
		echo "ERROR: Generated files are out of date!"; \
		echo "  Source: libs/i18n/legesher_i18n/languages.json"; \
		echo "  Generated: libs/vs-code/src/generated/languages.ts"; \
		echo ""; \
		echo "Run 'make generate' and commit the changes."; \
		cp /tmp/languages.ts.committed libs/vs-code/src/generated/languages.ts; \
		exit 1; \
	fi
endif

# Drift gate for docs/generated (CORE-2044): the docs site's snippet and
# highlight artifacts are derived from docs/snippets/*.py plus the shipped
# packs and languages.json, but nothing failed when the source moved and the
# committed artifacts did not (the PR #151 highlight-terms drift was caught
# by eye). Regenerates into a temp dir and diffs — read-only on the tree,
# and DB-free (unlike the registry half above), so it runs in a fresh clone.
check-generated-docs:
	@echo "Checking if docs/generated is up-to-date..."
	@tmp=$$(mktemp -d); \
	if ! uv run python docs/scripts/generate_snippets.py --snippets docs/snippets --out "$$tmp/out" > "$$tmp/regen.log" 2>&1; then \
		echo "ERROR: docs snippet regeneration failed:"; \
		cat "$$tmp/regen.log"; \
		rm -rf "$$tmp"; \
		exit 1; \
	fi; \
	if diff -r "$$tmp/out" docs/generated > /dev/null 2>&1; then \
		echo "docs/generated is up-to-date!"; \
		rm -rf "$$tmp"; \
	else \
		echo "ERROR: docs/generated is out of date!"; \
		echo "  Source: docs/snippets/ + shipped language packs + languages.json"; \
		echo "  Generated: docs/generated/"; \
		diff -r -q "$$tmp/out" docs/generated || true; \
		echo ""; \
		echo "Run 'make generate-docs' and commit the changes."; \
		rm -rf "$$tmp"; \
		exit 1; \
	fi

# Drift gate for the schema v2 reference (CORE-2232): the last hand-written
# schema reference rotted because nothing failed when schema_v2.sql moved and
# the prose did not. Regenerates into a temp dir and diffs, read-only on the
# tree and DB-free (the SQL is parsed as text), so it runs in a fresh clone.
# A regeneration failure is the other half of the gate: the generator refuses
# when the SQL and its descriptions disagree, and names the offender. The
# EXIT trap removes the temp dir on every path, including an interrupt.
SCHEMA_REFERENCE := libs/i18n/docs/schema-v2-reference.md

check-generated-schema-reference:
	@echo "Checking if $(SCHEMA_REFERENCE) is up-to-date..."
	@tmp=$$(mktemp -d); \
	trap 'rm -rf "$$tmp"' EXIT; \
	if ! uv run python libs/i18n/scripts/generate_schema_reference.py --out "$$tmp" > "$$tmp/regen.log" 2>&1; then \
		echo "ERROR: schema reference regeneration failed:"; \
		cat "$$tmp/regen.log"; \
		exit 1; \
	fi; \
	if diff -q "$$tmp/schema-v2-reference.md" $(SCHEMA_REFERENCE) > /dev/null 2>&1; then \
		echo "$(SCHEMA_REFERENCE) is up-to-date!"; \
	else \
		echo "ERROR: $(SCHEMA_REFERENCE) is out of date!"; \
		echo "  Source: libs/i18n/legesher_i18n/db/schema_v2.sql + schema_v2.descriptions.yml"; \
		echo "  Generated: $(SCHEMA_REFERENCE)"; \
		diff -u $(SCHEMA_REFERENCE) "$$tmp/schema-v2-reference.md" || true; \
		echo ""; \
		echo "Run 'make generate-schema-reference' and commit the changes."; \
		exit 1; \
	fi

# Drift gate for the pack REFERENCE.md files (CORE-2415): the files under
# libs/i18n/language-packs/python/*/REFERENCE.md (one per non-English pack) are generated by
# scripts/generate_reference_docs.py, but the regenerate-reference-docs
# pre-commit hook fires only when a pack YAML changes, so a generator-only
# change (c2c14c6 reworded the implicit-parameter note) left every file one
# line stale for six weeks until pre-commit --all-files tripped in CI.
# Regenerates into a temp dir and diffs each file against its committed twin,
# read-only on the tree and DB-free, so it runs in a fresh clone. A committed
# file with no regenerated twin (the generator skipped or errored on that
# language) and a regenerated file with no committed twin both count as
# drift. The generator exits 0 on a per-language error, so the file check is
# what catches that case, and the generator's error block is echoed so the
# cause is visible. The EXIT trap removes the temp dir on every path,
# including an interrupt.
PACK_REFERENCE_DIR := libs/i18n/language-packs/python

check-generated-reference:
	@echo "Checking if the pack REFERENCE.md files are up-to-date..."
	@tmp=$$(mktemp -d); \
	trap 'rm -rf "$$tmp"' EXIT; \
	if ! uv run python scripts/generate_reference_docs.py --out "$$tmp/out" > "$$tmp/regen.log" 2>&1; then \
		echo "ERROR: REFERENCE.md regeneration failed:"; \
		cat "$$tmp/regen.log"; \
		exit 1; \
	fi; \
	: > "$$tmp/stale"; : > "$$tmp/diff"; \
	for committed in $(PACK_REFERENCE_DIR)/*/REFERENCE.md; do \
		[ -e "$$committed" ] || continue; \
		lang=$$(basename "$$(dirname "$$committed")"); \
		if [ ! -e "$$tmp/out/$$lang/REFERENCE.md" ]; then \
			echo "  $$committed (committed but not regenerated)" >> "$$tmp/stale"; \
		elif ! diff -u "$$committed" "$$tmp/out/$$lang/REFERENCE.md" >> "$$tmp/diff"; then \
			echo "  $$committed" >> "$$tmp/stale"; \
		fi; \
	done; \
	for regenerated in "$$tmp"/out/*/REFERENCE.md; do \
		[ -e "$$regenerated" ] || continue; \
		lang=$$(basename "$$(dirname "$$regenerated")"); \
		[ -e "$(PACK_REFERENCE_DIR)/$$lang/REFERENCE.md" ] || echo "  $(PACK_REFERENCE_DIR)/$$lang/REFERENCE.md (regenerated but not committed)" >> "$$tmp/stale"; \
	done; \
	if [ ! -s "$$tmp/stale" ]; then \
		echo "Pack REFERENCE.md files are up-to-date!"; \
	else \
		echo "ERROR: pack REFERENCE.md files are out of date!"; \
		echo "  Source: scripts/generate_reference_docs.py + $(PACK_REFERENCE_DIR)/*/*/packs/*.yml + languages.json"; \
		echo "  Stale:"; \
		cat "$$tmp/stale"; \
		if grep -q '^Errors (' "$$tmp/regen.log"; then errors=1; else errors=0; fi; \
		if [ "$$errors" -eq 1 ]; then \
			echo ""; \
			echo "The generator reported errors (each file it could not produce is listed above as not regenerated):"; \
			sed -n '/^Errors (/,$$p' "$$tmp/regen.log"; \
		fi; \
		if [ -s "$$tmp/diff" ]; then \
			echo ""; \
			echo "First 40 lines of the diff (committed vs regenerated):"; \
			head -n 40 "$$tmp/diff"; \
		fi; \
		echo ""; \
		if [ "$$errors" -eq 1 ]; then \
			echo "Fix the generator errors, then run 'uv run python scripts/generate_reference_docs.py' and commit the changes."; \
		else \
			echo "Run 'uv run python scripts/generate_reference_docs.py' and commit the changes."; \
		fi; \
		exit 1; \
	fi

# Drift gate for the pack MESSAGES.md files (CORE-3232): the messages review
# templates under libs/i18n/language-packs/python/*/MESSAGES.md (one per pack
# that carries messages) are generated by
# scripts/generate_messages_review_docs.py. Same shape as
# check-generated-reference: regenerate into a temp dir, diff each file
# against its committed twin, and count a file on only one side as drift.
check-generated-messages-review:
	@echo "Checking if the pack MESSAGES.md files are up-to-date..."
	@tmp=$$(mktemp -d); \
	trap 'rm -rf "$$tmp"' EXIT; \
	if ! uv run python scripts/generate_messages_review_docs.py --out "$$tmp/out" > "$$tmp/regen.log" 2>&1; then \
		echo "ERROR: MESSAGES.md regeneration failed:"; \
		cat "$$tmp/regen.log"; \
		exit 1; \
	fi; \
	: > "$$tmp/stale"; : > "$$tmp/diff"; \
	for committed in $(PACK_REFERENCE_DIR)/*/MESSAGES.md; do \
		[ -e "$$committed" ] || continue; \
		lang=$$(basename "$$(dirname "$$committed")"); \
		if [ ! -e "$$tmp/out/$$lang/MESSAGES.md" ]; then \
			echo "  $$committed (committed but not regenerated)" >> "$$tmp/stale"; \
		elif ! diff -u "$$committed" "$$tmp/out/$$lang/MESSAGES.md" >> "$$tmp/diff"; then \
			echo "  $$committed" >> "$$tmp/stale"; \
		fi; \
	done; \
	for regenerated in "$$tmp"/out/*/MESSAGES.md; do \
		[ -e "$$regenerated" ] || continue; \
		lang=$$(basename "$$(dirname "$$regenerated")"); \
		[ -e "$(PACK_REFERENCE_DIR)/$$lang/MESSAGES.md" ] || echo "  $(PACK_REFERENCE_DIR)/$$lang/MESSAGES.md (regenerated but not committed)" >> "$$tmp/stale"; \
	done; \
	if [ ! -s "$$tmp/stale" ]; then \
		echo "Pack MESSAGES.md files are up-to-date!"; \
	else \
		echo "ERROR: pack MESSAGES.md files are out of date!"; \
		echo "  Source: scripts/generate_messages_review_docs.py + libs/i18n/legesher_i18n/intake/messages_template.py + messages_review.json + the English message catalog + $(PACK_REFERENCE_DIR)/*/*/packs/*.yml"; \
		echo "  Stale:"; \
		cat "$$tmp/stale"; \
		if [ -s "$$tmp/diff" ]; then \
			echo ""; \
			echo "First 40 lines of the diff (committed vs regenerated):"; \
			head -n 40 "$$tmp/diff"; \
		fi; \
		echo ""; \
		echo "Run 'uv run python scripts/generate_messages_review_docs.py' and commit the changes."; \
		exit 1; \
	fi
