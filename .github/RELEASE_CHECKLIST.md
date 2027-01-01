# Release Checklist

> **Audience:** Maintainers, who run releases, regenerate packs and write to the translations database.

Quick reference checklist for releasing Legesher packages.

## Pre-Release Checklist

Before triggering a release:

- [ ] All tests passing in CI
- [ ] All PRs for the milestone merged
- [ ] On latest `main` branch (`git pull origin main`)
- [ ] Working directory is clean (`git status`)
- [ ] CHANGELOG reviewed (semantic-release will generate)
- [ ] No known critical bugs

## Release Methods

### 1. Automatic Release (Recommended)

Releases happen automatically when you merge to `main`:

The foundation, MCP and language-server trains run in the GitHub environment
`release`: a run waits for a maintainer's approval before it versions anything,
only runs from `main` can enter it, and the train pushes with a short-lived token
minted in that environment. Every train makes its release commits and its tag in
the runner and sends them in one atomic push: either all of it reaches `main` or
none of it does.

**Foundation Suite** (core, i18n, legesher):

```bash
# Merge PR that touches foundation packages
# GitHub Actions automatically:
# - Runs semantic-release
# - Creates git tag (v0.X.Y)
# - Updates CHANGELOGs
# - Creates GitHub Release
# - Builds packages
```

**Language packs** (`legesher-packs` and the dataset `legesher/language-packs`): not
automatic. One dispatched run publishes both; see
[legesher-packs and the dataset](#legesher-packs-and-the-dataset). No pack is
released or published on its own.

**Applications** (vs-code):

```bash
# Merge PR that touches app
# GitHub Actions automatically releases changed apps
```

### 2. Manual Release

Trigger release manually via GitHub Actions:

1. Go to **Actions** tab
2. Select workflow:
   - **Release Foundation Suite**
   - **Release Applications**
3. Click **Run workflow**
4. Select `main` branch
5. Click **Run workflow** button

**For apps:**

- Select the app name
- Click **Run workflow**

## Post-Release Verification

After release completes:

- [ ] Check **Actions** tab - workflow completed successfully
- [ ] Verify git tag created: `git fetch --tags && git tag -l | tail -5`
- [ ] Check **Releases** page - GitHub Release created
- [ ] Verify CHANGELOG.md updated in package directory
- [ ] Check build artifacts uploaded (Actions → Workflow → Artifacts)
- [ ] Version numbers match across packages (for foundation)

## Version Verification

```bash
# Check what version was released
git tag -l | tail -5

# View release commit
git log -1

# Check package versions (foundation)
cat pyproject.toml | grep version
cat libs/core/pyproject.toml | grep version
cat libs/i18n/pyproject.toml | grep version
cat libs/legesher/pyproject.toml | grep version
```

## PyPI Publishing (manual dispatch)

Publishing is a manual run of **Publish to PyPI** (`publish-pypi.yml`). A PyPI upload is
public and permanent: a version number can never be re-uploaded, and deleting a release
does not free the file name (CORE-626).

### Credentials: Trusted Publishers, not API tokens

The workflow authenticates with OpenID Connect (`id-token: write`) through a
[Trusted Publisher](https://docs.pypi.org/trusted-publishers/) registration. There is no
`PYPI_API_TOKEN` or `TEST_PYPI_API_TOKEN` secret, and the workflow reads none. A package's
first upload to an index needs a pending publisher. On PyPI, register it from the
`Legesher` organization's Publishing page, so the project is created organization-owned.
PyPI and TestPyPI are separate instances, with separate accounts and separate
registrations.

An index holds only one pending publisher per repository, workflow and environment, and
all six packages share those, so register them one at a time: register a package's
pending publisher, dispatch that package alone (see "First publish to an index"), and
register the next once its project exists. From then on the registration is an ordinary
publisher, and every later run of the same workflow and environment uses it.

| Field | Value |
| --- | --- |
| Project name | one registration each for `legesher-i18n`, `legesher-core`, `legesher-runtime`, `legesher`, `legesher-mcp`, `legesher-language-server` |
| Owner | `legesher` |
| Repository | the repository name in use at publish time (a registration does not follow a rename) |
| Workflow | `publish-pypi.yml` |
| Environment | `pypi` on PyPI, `testpypi` on TestPyPI |

The job runs in the GitHub environment named by the `environment` input. Neither exists
yet. Create and protect `pypi` and `testpypi` before the first dispatch: a dispatch into
a missing environment creates it with no protection rules.

| Setting | `pypi` | `testpypi` |
| --- | --- | --- |
| Required reviewers | the release maintainer | none |
| Prevent self-review | off | n/a |
| Allow administrators to bypass | off | off |
| Deployment branches and tags | selected: `main` | selected: `rehearsal/*` |

Prevent self-review stays off because the maintainer who dispatches the run is also the
one who approves it. Administrator bypass is on by default; with it on, any repository
admin can skip the review. `testpypi` refuses `main`, where the real version numbers
live, so that no TestPyPI upload uses one up (see "TestPyPI first").

### Order of dispatch

PyPI checks requirements at install time, not at upload. An upload out of order succeeds,
then fails to install, and the version number is consumed. Dispatch in this order and
confirm each upload before the next:

1. `legesher-packs`, through its own workflow ("legesher-packs and the dataset" below),
   only when `legesher-i18n`'s range on it names a minor the index does not hold yet. It
   goes before `foundation` so that no published `legesher-i18n` requires a
   `legesher-packs` the index lacks.
2. `runtime`, only when `legesher-runtime` has a new version (see "Versioning" in
   `libs/runtime/README.md`). It goes before `foundation` so that a failed runtime upload
   leaves no published CLI requiring a runtime the index lacks. After the upload, tag
   `runtime-vX.Y.Z`, annotated, on the commit the run built from.
3. `foundation`: `legesher-core`, `legesher-i18n` and `legesher` in one run.
4. `mcp`: `legesher-mcp`.
5. `language-server`: `legesher-language-server`.

On the first publish, check installs once the whole set is up: `legesher-runtime` requires
`legesher-i18n>=0.23.0`, which is on the index only after `foundation` has uploaded. On
later publishes, a package can be checked as soon as its own requirements are on the index.

### First publish to an index

A pending publisher creates exactly one project, so a run that uploads several new
packages creates one of them and has the rest refused. On an index where the packages
do not exist yet, `foundation` is replaced by its three packages one at a time, and every
dispatch carries one package:

1. `runtime`
2. `i18n`
3. `core`
4. `cli` (the `legesher` distribution)
5. `mcp`
6. `language-server`

Before each dispatch, register that package's pending publisher; after it, confirm the
project exists before registering the next. Once all six exist, later releases follow
"Order of dispatch", with `foundation`, and never the `i18n`, `core` or `cli` targets:
the three share one version, and a file uploaded by one of them makes the next
`foundation` run fail to re-upload it.

If a run in this sequence is refused at the token exchange after the first project
exists, nothing was uploaded: stop and record it on the release ticket before going on.
The TestPyPI rehearsal runs the same sequence first, so it would surface there.

Do not dispatch the `vs-code` target, although the dropdown still offers it:
`legesher-vs-code` is not published to PyPI. The language packs have no target here.
They publish as one package, `legesher-packs`, from their own workflow (see
[legesher-packs and the dataset](#legesher-packs-and-the-dataset)).

### TestPyPI first

1. Dispatch each target with environment `testpypi` from a commit that sets each
   package's version to a development release of its NEXT version, so the real version
   numbers stay free on both indexes. For example, `0.23.1.dev1` while `0.23.0` is
   current: `0.23.0.dev1` sorts before `0.23.0`, so it does not satisfy an internal floor
   such as `legesher-i18n>=0.23.0`. The workflow has no version override.

   In the same commit, after setting the foundation versions, run
   `uv run python scripts/write_foundation_sibling_floors.py`. It sets the floors the
   three packages place on each other to the rehearsal version, as a release does, so the
   rehearsal installs the packages with the requirements a release would publish.

   When `legesher-i18n`'s range on `legesher-packs` names a minor line PyPI does not hold
   yet, release `legesher-packs` to PyPI before this rehearsal (see "Order of
   dispatch"). The range refuses that package's development releases, so the TestPyPI
   rehearsal of `legesher-packs` cannot satisfy it.

   Make that commit on a short-lived branch named `rehearsal/<name>`, which `testpypi`
   allows and `pypi` refuses, and never merge it. A branch is simpler than a commit on
   `main` that is later reverted: on `main`, the rehearsal's version changes would start
   the foundation, mcp and language-server release workflows, and so would the revert.
2. Install from a clean virtual environment outside the workspace:

   ```bash
   pip install --index-url https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple/ legesher
   ```

   TestPyPI does not mirror PyPI, so the extra index supplies the third-party
   dependencies.
3. Repeat with environment `pypi` from `main`, in the same order, and verify each package
   from a clean virtual environment again.

## legesher-packs and the dataset

The language packs ship twice from the same files: as the package `legesher-packs` and as
the Hugging Face dataset `legesher/language-packs`. One run of **Release legesher-packs**
(`release-packs.yml`) publishes both from the commit it was dispatched on. Each keeps its
own version: the package's is `version` in `libs/packs/pyproject.toml`, the dataset's is
`DATASET_VERSION` in `libs/i18n/scripts/export_packs.py`. Below 1.0 the package's minor
number moves when a word is changed, removed or added, a language is added, or the file
format changes; a patch release changes none of those. The run writes the tags
`legesher-packs-v<version>` and, when the dataset moves, `language-packs-v<version>`.

`legesher-i18n` requires `legesher-packs` on the package's current minor line and carries
no pack file itself: the loader reads the words from the installed package. So a changed
word reaches users through a `legesher-packs` release and `legesher-i18n`'s range moving
to its minor line. A commit that changes only pack files counts for nothing on the
foundation train and starts no foundation run.

### Before the first run

A pending publisher for `legesher-packs` on PyPI and on TestPyPI, from the `Legesher`
organization's Publishing page:

| Field | Value |
| --- | --- |
| Project name | `legesher-packs` |
| Owner | `legesher` |
| Repository | `legesher` |
| Workflow | `release-packs.yml` |
| Environment | `pypi` on PyPI, `testpypi` on TestPyPI |

The dataset push runs in the `release` environment and needs two values there, which the
workflow names: a Hugging Face token that can write to `legesher/language-packs` and
nothing else, and the push's approval key as an environment variable. Without either,
the push refuses.

Since 0.30.0 the `legesher` CLI records each pack's release in a project's
`pack_versions`. The `legesher-i18n` releases from 0.30.0 up to the last one that carried
a copy of the packs served that copy when `legesher-packs` was not installed. So the
first release's word history starts from the packs inside every one of those
`legesher-i18n` releases: final releases and post-releases, yanked ones included (a
yanked release may have been installed before the yank), and no pre-release or development
release. A project set up under one of them names a release the history holds, so
`legesher migrate` can move it. The plan job's summary lists the releases it starts from,
oldest first. A later release starts from the history of the release before: it keeps
those entries, and adds no `legesher-i18n` published since (CORE-3201).

### Cutting a release

1. In a pull request, set the package's new version and add its changelog entry. If any
   pack file changed since the dataset's last release, raise `DATASET_VERSION` in the same
   pull request; the run refuses otherwise. When the version starts a new minor line, move
   `legesher-i18n`'s range on `legesher-packs` to that line in the same pull request
   (`scripts/tests/test_i18n_requires_packs.py` fails otherwise), and release the package
   before the foundation release that carries the moved range (see "Order of dispatch").
2. Rehearse. On a branch `rehearsal/legesher-packs-<version>` from `main`, set the
   package's version to a development release (`0.1.0.dev1`), push the branch, and
   dispatch the workflow on it with index `testpypi`. The run passes every gate, uploads to
   TestPyPI and installs from there. It tags nothing and pushes nothing to the Hub. Delete
   the branch afterwards; never merge it.
3. Release. Dispatch the workflow on `main` with index `pypi`. The plan job's summary
   states the commit, both versions and what will be published. Approve `pypi` (the
   upload), then `release` (the tags and the dataset push).
4. The run installs the package from PyPI in a clean environment, checks it against the
   tree and the Hub, and writes the GitHub release, whose note states both versions and
   each language's own number. It is not marked as the repository's latest release.
5. Show the release where language contributors take part: open
   [the in-your-language pull request](#the-in-your-language-pull-request).
6. Move the docs site to the release. In a pull request, change the `legesher-packs` pin in
   `docs/scripts/requirements.txt`, run `make generate-pack-reference` and commit both.
   Until then the site's language pages show the release before.

### The in-your-language pull request

`legesher/in-your-language` shows each release to language contributors through one pull
request. The run that publishes the package saves what the pull request carries as the
artifact `legesher-packs-in-your-language`: the release note, the reference pages, and the
title and text. A later run of the same version, which moves the dataset or finishes the
first run, saves none: use the artifact of the run that published.

1. Download the artifact and check it:

   ```bash
   gh run download <run id> -n legesher-packs-in-your-language -D <bundle>
   uv run --frozen python scripts/packs_release_bundle.py check --bundle <bundle>
   ```

2. When a word changed, add the reviewer credits from a working copy of the v2 database
   (`libs/i18n/CLAUDE.md`, "Durable home & sync ritual"):

   ```bash
   uv run --frozen python scripts/packs_release_credits.py --bundle <bundle> \
     --db libs/i18n/build/translations_v2.db --out <a folder outside any git checkout>/credits.json
   uv run --frozen python scripts/packs_release_bundle.py credit --bundle <bundle> \
     --credits <the same folder>/credits.json
   ```

   The note names a reviewer only by their own choice (`CONTRIBUTOR_PRIVACY.md`) and counts
   the others. The first command prints how many of the changed languages have a reviewer on
   record; when one you expect is missing, the working copy is behind the store or moderation
   has not cleared the word. It also prints the contributor id of anyone whose name or handle
   cannot be shown, who is counted. Read the names in the note before it goes out. To leave one
   out, move it in the credit list from `credited` to the `anonymous` count, and run the second
   command again. Never commit the credit list.
3. In a checkout of `legesher/in-your-language`, on a new branch, copy the contents of
   `<bundle>/in-your-language/` over the repository root, and delete the pages that
   `<bundle>/PULL_REQUEST.md` lists as deleted. Commit with a sign-off, and open one pull
   request with the title and text from that file.

### What the run refuses

`scripts/release_packs.py` holds the run's refusals and `scripts/tests/test_release_packs.py`
tests them; the dataset push's own are in `export_packs.py` and its tests, and the
in-your-language bundle's in `scripts/packs_release_bundle.py` and its tests.

| Refusal | When |
| --- | --- |
| Branch | `pypi` from anything but `main`; `testpypi` from anything but `rehearsal/*`, or with a version that is not a development release |
| Tags | a version's tag already names another commit, or the version is not after every released one |
| Nothing to release | the package version is on PyPI and the dataset version is on the Hub |
| Patch release | the words of a pack differ from the release before, a language was added or removed, or the file format changed |
| Word change | the words of a pack differ from the release before while `libs/packs/tests/migration_checks.json` does not say `pass`. The first release compares with the packs inside the latest `legesher-i18n` on PyPI |
| Word history | a pack's release number comes again with other words: from the tree, raise that pack's number; from two published `legesher-i18n` releases, which the refusal names, a maintainer decides. On the first release also: a `legesher-i18n` wheel the script names by checksum is not the file PyPI serves or is missing from PyPI's list, PyPI lists a `legesher-i18n` it does not serve, one carries no bundled packs, or a release one bundled is missing from the history the release ships |
| Gates | the pack audit, the collision audit, the every-pack round trip, the package suite, and when the dataset moves, the corpus freshness check |
| Build | the package is not the tree at the commit: a pack file, a release number, the word history, the dataset revision or the licence differs |
| In-your-language bundle | a released language is not in the registry (`libs/i18n/legesher_i18n/languages.json`), has a tag that is not a language tag or is another language's, or has no `REFERENCE.md`; a removed one is not in the registry of the release before; or a changed pack's word history lacks the release before |
| Pairing | the dataset does not move while its pack files changed since its tag, or the Hub's revision does not state this package's fingerprint |
| Dataset push | the push's own refusals, in `libs/i18n/docs/packs-publish-runbook.md` |

Before anything is published, the plan also runs the dataset push's refusals that need no
key (the licence, the pairing, a version the Hub already tagged), so a push that would be
refused stops the run before the upload.

### When a run stops partway

Re-run the run's failed jobs (**Re-run failed jobs** on the run's page). A re-run keeps the
run's commit and its plan: a tag the first attempt pushed to that commit is kept, the
dataset push runs again unless the Hub already holds this revision under its tag, and the
install check and the GitHub release follow. A new dispatch
builds the head of `main` and reads what is already out: a version already on PyPI is not
uploaded again and must be this build, and a dataset version counts as pushed once its
revision carries its tag on the Hub. Once `main` has moved, a new dispatch refuses a
version already published from another commit.

### When only one of the two moves

A release that moves only the package states the pairing in the package and the release
note; the card keeps naming the package release it was pushed with. A release that moves
only the dataset states it in the card and the release note; the package, already on PyPI,
keeps naming the dataset revision it was released with. Both are still built from the
same pack files, and the run checks that.

## Troubleshooting

### "No release needed"

**Cause:** No conventional commits since last release.

**Fix:** Ensure commits follow format:

- `feat:` - New feature (minor bump)
- `fix:` - Bug fix (patch bump)
- `BREAKING CHANGE:` - Breaking change (major bump)

### Workflow didn't trigger

**Cause:** Changes didn't touch watched paths.

**Fix:** Use manual trigger:

1. Actions → Select workflow
2. Run workflow → main branch

### Version mismatch in foundation

**Cause:** Foundation versions out of sync.

**Fix:** Run sync script:

```bash
./scripts/sync-foundation-versions.py
uv run python scripts/write_foundation_sibling_floors.py
git add -A
git commit -m "chore: sync foundation versions"
git push origin main
```

The second line sets the floors the three packages place on each other to that version,
as a release does.

### The foundation release stopped at "Build failed, aborting release"

**Cause:** semantic-release's build command is `scripts/write_foundation_sibling_floors.py`,
which writes the floors the three packages place on each other into the release commit.
It refused to write one. Its `error:` line in the log names the requirement and the
reason, for example an upper bound the new version does not satisfy. Nothing was
committed, tagged or pushed.

**Fix:** Correct that requirement in a pull request, then run the workflow again.
`uv run python scripts/write_foundation_sibling_floors.py --check` reports a requirement
the script cannot rewrite, and `scripts/tests/test_foundation_sibling_floors.py` runs
that check. A release therefore normally stops here only when the new version itself is
what a requirement rules out, such as an upper bound.

### Release commit triggered another release

**Cause:** Release commit has `chore(release):` prefix.

**Fix:** Workflow already skips these via:

```yaml
if: "!contains(github.event.head_commit.message, 'chore(release)')"
```

If loop occurs, check workflow configuration.

### A release run stopped partway

A train pushes once: its release commits and its tag reach `main` together, or none of them do. Where the run
stopped decides what is left to do, so first check whether the tag reached GitHub:
`git ls-remote --tags origin <tag>`.

- **Before or at the push (no tag on GitHub).** A failed gate, version, lock, changelog or build step, or a
  refused push, leaves `main` and the tags as they were, and `project.version` still matches the last tag. Re-run
  the failed run if `main` has not moved since its commit. If it has, run the train again from `main`
  (**Run workflow**), because a run releases the commit that started it.
- **After the push (the tag is on GitHub).** If creating the GitHub release or attaching its files failed, the
  tag and the release commits are already on `main`. Running the train again does not finish the job: it finds
  the version already released, reports "No release needed" and creates nothing. Create the release with the
  notes the train writes, from a checkout of `main`:
  `GH_TOKEN=$(gh auth token) uv run semantic-release -c <the train's config> changelog --post-to-release-tag <tag>`.
  The foundation's config is the root `pyproject.toml`, so it takes no `-c`. Publish to PyPI as described above,
  then attach the wheel and sdist PyPI serves, after checking them against the sha256 the index lists.
- **A version commit on `main` and no tag.** A run made before the trains pushed atomically could stop here: the
  version commit reached `main`, the tag push was refused, and the train refuses to run again until a tag matches
  `project.version`. Create the annotated tag at the version commit and push that tag alone, create the GitHub
  release as above, and publish to PyPI. Then land what the run left undone, the changelog stamp and the
  `uv.lock` refresh if no later release has made it, in a pull request whose commit subject and title both start
  with `docs(changelog): stamp release`, so that merging it starts no release.

## Emergency Rollback

If a release has critical issues:

### Option 1: Release a Fix (Recommended)

```bash
# Fix the issue
git commit -m "fix: critical bug in X"
git push origin main

# Automatic release will create v0.X.Y+1
```

### Option 2: Delete Release and Tag

⚠️ **Use with caution** - Only if release hasn't been distributed.

```bash
# Delete tag locally and remotely
git tag -d v0.2.0
git push origin :refs/tags/v0.2.0

# Delete GitHub Release (via web UI or gh cli)
gh release delete v0.2.0 --yes

# Revert release commit
git revert HEAD
git push origin main
```

## Release Cadence

**Foundation Suite:**

- Quarterly releases
- Or when significant features are ready
- Coordinate with team

**Language packs (`legesher-packs`):**

- As needed for translations
- When new Python versions released
- No release changes a word until `legesher migrate` exists (CORE-1893)

**Applications:**

- Weekly, monthly, or per feature
- Independent of foundation
- Bug fixes can go out immediately

## Related Documentation

- [Package versioning](../README.md#versioning-strategy) in the root README
- [Semantic Versioning](https://semver.org/)
- [Conventional Commits](https://www.conventionalcommits.org/)
- [GitHub Actions Workflows](../. github/workflows/)

---

**Last Updated:** 2026-12-08
**Part of:** CORE-439 - CI/CD Release Workflow
