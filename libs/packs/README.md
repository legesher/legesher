# legesher-packs

> **Audience:** Users, who install and use Legesher.

Legesher's language packs as one package: what each natural language calls Python's keywords, builtins and
exceptions, for every language Legesher supports. `legesher-i18n` finds the installed package and loads its files.
The package holds data only and has no dependencies.

The Hugging Face dataset [`legesher/language-packs`](https://huggingface.co/datasets/legesher/language-packs) is
built from the same pack tree and keeps its own version line. The words in each pack are offered and reviewed by
pull request in the [in-your-language repository](https://github.com/legesher/in-your-language).

## What is inside

| Path under `legesher_packs/`                                | What it is                                                  |
| ----------------------------------------------------------- | ----------------------------------------------------------- |
| `python/version-index.yml`                                  | What each Python version added                              |
| `python/<code>/legesher_i18n_python_<code>/packs/<X.Y>.yml` | One language's tables for one Python version                |
| `python/<code>/legesher_i18n_python_<code>/__init__.py`     | That language's own release number (`__version__`)          |
| `manifest.json`                                             | Each language's number, a checksum per file, the source     |
| `history/`                                                  | The word history, one file per pack, once a release has one |

The pack files are byte for byte the files under `libs/i18n/language-packs/` the build read. The manifest's `source`
names the commit they come from and says `clean` only when every file equals that commit's copy; a build from a changed
or untracked tree says `dirty`, or names no commit.

## Versions

This package has its own version line. Below 1.0 the minor number moves when a word is changed, removed or added, a
language is added, or the file format changes. A patch release changes none of those. Each language also keeps its
own release number, which is the one to read when asking whether a language's words changed.

## Building

> **Audience:** Contributors, who change the code, tests and docs, or offer and review the words in a language pack.

From the repository root:

```bash
uv build libs/packs --out-dir dist/packs
```

The build hook (`pdm_build.py`) maps the pack files from `libs/i18n/language-packs/` into the artifact without copying
them into the source tree, and writes `manifest.json`. A wheel built from the sdist checks every file against that
manifest. Optional build settings, each passed as `-C key=<absolute path>` (the build runs in `libs/packs/`, so a
relative path is refused):

| Setting             | Effect                                                                       |
| ------------------- | ---------------------------------------------------------------------------- |
| `packs-source`      | Build from another pack tree (a directory with one folder per target)        |
| `generation-record` | A JSON object with `database_revision` and `gates`, recorded in the manifest |
| `history-dir`       | Word history files, shipped under `legesher_packs/history/`                  |
| `dataset-revision`  | The dataset revision built from the same files, as its tag (not a path)     |

The tests build the package and a clean environment, so they run serially, from the root:
`uv run pytest libs/packs/tests` (`make test-packs`).

In this repository `uv sync` installs the package as a built wheel, not an editable install (an editable install
holds no pack file), and builds it again when a file under `libs/i18n/language-packs/` is added or changed, and
on a new commit. A pack file removed and not yet committed is not seen:
`uv sync --all-extras --reinstall-package legesher-packs` builds again. That installed package is where the engine and its
tests read every pack from.

## Releasing

> **Audience:** Maintainers, who run releases, regenerate packs and write to the translations database.

One run of `.github/workflows/release-packs.yml` publishes this package and the dataset revision from the same
commit. `.github/RELEASE_CHECKLIST.md` ("legesher-packs and the dataset") walks a release.

## Licence

Apache-2.0. See `LICENSE`.
