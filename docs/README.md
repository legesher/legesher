# Legesher Documentation

> **Audience:** Contributors, who change the code, tests and docs, or offer and review the words in a language pack.

[![Built with Starlight](https://astro.badg.es/v2/built-with-starlight/tiny.svg)](https://starlight.astro.build)

**Site**: [docs.legesher.io](https://docs.legesher.io)
**Deployed via**: Vercel (static adapter)

This directory contains the official Legesher documentation site built with [Astro](https://astro.build) and [Starlight](https://starlight.astro.build).

## Project Structure

```text
docs/
├── public/                     # Static assets (favicon, CNAME)
├── src/
│   ├── assets/                 # Images (Peggy branding, screenshots)
│   └── content/
│       └── docs/               # Starlight site pages (.md / .mdx)
│           ├── index.mdx       # Homepage
│           ├── getting-started.md
│           ├── why-legesher.md
│           └── reference/
│               └── supported-languages.mdx
├── astro.config.mjs            # Astro + Starlight configuration
├── package.json
└── tsconfig.json
```

**Site pages** live in `src/content/docs/` — each `.md` or `.mdx` file becomes a route.

**Developer reference docs** — see CORE-577 for the plan to add more pages to this site.

## Commands

All commands are run from the `docs/` directory:

| Command          | Action                                      |
| :--------------- | :------------------------------------------ |
| `pnpm install`   | Install dependencies                        |
| `pnpm dev`       | Start local dev server at `localhost:4321`   |
| `pnpm build`     | Build production site to `./dist/`           |
| `pnpm preview`   | Preview production build locally             |

## Account link

The site shows one link to the account app: "Create an account" for everyone, and "Your account" for a
reader who is signed in at app.legesher.io.

- Both links are in every page's static HTML (`src/components/AccountLink.astro`) and the sign-up link
  shows by default, so the page works without JavaScript and on preview deployments.
- An inline head script (`src/account/marker-script.mjs`) reads the sign-in marker cookie the account
  app leaves on legesher.io and marks `<html data-account="signed-in">`. The site loads no sign-in
  code, makes no request and sets no cookie for this.
- Labels per locale live in `src/account/labels.json`. A locale without labels fails the build.
- The link is in the header bar in a wide window (77rem and up) and under the sidebar in anything
  narrower, which is the menu on a phone. Pages without a sidebar (the home page and the 404 page)
  show it only in a wide window.
- A preview deployment or `localhost` cannot see the legesher.io cookie, so it always shows the sign-up
  link. To see the signed-in state locally, set a cookie named `__client_uat` to `1` for `localhost` in
  the browser's developer tools. `tests/account-link.spec.ts` covers both states.

## Pack reference pages

The Supported Languages list and each language's page (`/reference/language-packs/python-<code>/`) are built from
one release of `legesher-packs`: the one pinned in `scripts/requirements.txt`. None of them reads the pack tree in
this repository. The code samples on the other pages still do (`scripts/generate_snippets.py`).

- `scripts/generate_pack_reference.py` reads the package installed in the interpreter that runs it and writes
  `pack-reference/`: `index.json` (the package release, the dataset revision and one row per language) and
  `languages/<code>.json` (one language's tables, one row per line). The data is committed, because the
  deployed build runs without Python.
- `integrations/pack-reference.mjs` copies that data into Astro's codegen directory at build time. With
  `LEGESHER_GENERATE_PACK_REFERENCE=1` it runs the generator instead, with the interpreter `LEGESHER_PYTHON`
  names (`python3` by default). The docs workflow builds this way, so its pages come from the package it
  installed.
- To move to a new release, change the pin, run `make generate-pack-reference` from the repository root and
  commit both. `make check-generated-pack-reference` and `scripts/tests/test_pack_reference.py` fail while the
  committed data differs from the pinned release. The make targets install the pinned release in an environment of
  their own: the repository's `.venv` holds this checkout's `libs/packs`, which the generator refuses.
- A page leads with the language's own release number and its stage. The package release and the dataset
  revision are shown once, under "Release details" (`src/components/PackReleaseDetails.astro`).
- A language's page is at `python-<code>`, never the bare code. Astro reads a path segment equal to a site
  locale (`ar`, `es`) as that locale, and the page's menus would follow it.
- The "Python" column is Python's own spelling. The packs key built-in names in lowercase (`valueerror`), and
  the generator refuses a name it cannot spell: add a new one to `NEWER_NAMES`.
- Every language's page repeats the same Python names, so they are left out of the docs search and the rest of
  the page has a low weight in it (`data-pagefind-ignore`, `data-pagefind-weight`). A search for `import` finds
  the guides first; a search for a language finds its page.
- Labels per locale live in `src/pack-reference/labels.json`. A locale without labels fails the build.
  `needsReview` is the badge of a locale whose labels no speaker has reviewed: empty it once one has.
  `src/pack-reference/language-names.json` holds the Spanish and Arabic names of the languages.
- `tests/pack-reference.spec.ts` checks the built pages against the data, row by row, that no table is cut off
  on a phone or in a desktop window, and what the docs search finds.
- `scripts/tests/` tests the generators. One test builds the site, so it needs `pnpm install` first. Run them
  from the repository root, on the pinned release:

  ```sh
  uv run --isolated --no-project --with-requirements docs/scripts/requirements.txt python -m pytest docs/scripts/tests
  ```

## Adding Content

- Add new pages as `.md` or `.mdx` files in `src/content/docs/`
- Update the sidebar in `astro.config.mjs` to include new pages
- Images go in `src/assets/` and are referenced with relative imports
- Run `pnpm build` to verify — Starlight will fail if any sidebar slug references a missing file
