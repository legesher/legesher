# Intake moderation runbook: screening community submissions (CORE-1828)

> **Audience:** Maintainers, who run releases, regenerate packs and write to the translations database.
>
> It is published openly on purpose: the reviewing guide in
> `legesher/in-your-language` promises contributors that a human screens
> every submission before it becomes visible,
> and that promise should be auditable rather than taken on trust.

Automated submission screening does not exist yet. Until it does, **the
maintainer is the screen**, and this document is what that means in practice.
Everything a stranger submits is quarantined on arrival: the mechanical
validators run, but nothing becomes ranking-visible or corpus-exportable until
a person has read it and cleared it.

**Cadence:** weekly at minimum while volume is low. That is the number the
contributor-facing copy states, so it is a commitment, not an aspiration. A
week with an empty queue still ends with the queue checked.

## The queue

Until the issue forms were removed, community submissions arrived as GitHub
issues from four forms, each carrying `contrib:localization`. The table records
what each form asked for:

| form | what lands | intake shape |
| --- | --- | --- |
| Propose a Translation Option | one option, with rationale and descriptors | one option + one endorsement |
| Review a Language Pack | many terms in the emoji notation | one session, many options and endorsements |
| Native Reviewer Signup | a reviewer, a language, a credit choice | an identity, no corpus rows |
| Pack Feedback or Term Flag | a flag against an existing option | one flag, routed to review |

`import-issue` reads only Review a Language Pack issues, so the import steps
below apply to those. It does not read Propose a Translation Option issues.
None was filed in `legesher/in-your-language`; one was filed through the
monorepo's copy of the form (legesher/legesher#33) and has no import path
(checked 8 Dec 2026). Signups mint an identity and never write corpus rows,
so they need consent recorded and a reply, nothing more. Flags write no
options; they route to native review and are tracked to a resolution on the
option.

New reviews arrive as **pull requests** to `legesher/in-your-language` that add a
file under `reviews/<tag>/`: a markdown review (the language's
`reference/<tag>.md` template, filled in) or a JSON bundle. Merging such a pull
request accepts the file as evidence; it never writes the corpus. The import
below is what records it, once, after the merge. List the merged review pull
requests not yet imported:

```bash
gh pr list -R legesher/in-your-language --state merged --limit 100 \
  --search "-label:contrib:imported" --json url,author,files \
  --jq '.[] | select([.files[].path | select(startswith("reviews/") and . != "reviews/README.md")] | length > 0)
        | "\(.url)  \(.author.login)  \([.files[].path | select(startswith("reviews/"))] | join(" "))"'
```

The list filters on the `contrib:imported` label, which `--reply` applies after
an import. The label must exist in `legesher/in-your-language` first: until it
does, the filter excludes nothing (every merged review pull request stays on
the list; re-importing one is a harmless `duplicate`), and the reply's label
step fails after its comment has posted.

## 1. Triage the queue

Read the open issues carrying `contrib:localization` that you have not yet
imported. For each one, decide only whether it is intake-shaped:

- **Import it** if it has a term, a language, a word, and the consent checkbox
  ticked.
- **Ask a question on the issue** if a field is missing or ambiguous. A
  submission you do not understand well enough to screen is not one to import.
- **Close it** if it is spam or plainly not a translation submission. Say why.

Consent is not a judgment call: **no consent checkbox, no import.** Reply and
ask, do not infer it.

For a review pull request, triage happens **before the merge**, because the
merge is the acceptance. Run the mechanical check on the pull request's files
from a checkout of its branch, on Python 3.13 or newer, and read the report it
prints (the same report the pull-request check shows in its job summary once
that check is switched on). Which Python release a spelling needs is read from
fixed tables, so that answer is the same on every interpreter. Whether the
spelling is then a well-formed name needs an interpreter that knows its
characters: one with older Unicode tables refuses to judge it, fails it, and
names the Python release to run the check on:

```bash
git -C <checkout> fetch origin
uv run legesher-i18n check-review-files <checkout>/reviews/<tag>/<file>.md \
  --author <pull-request-author> --base-ref origin/main --report review-check.md
```

The template and the known pins are read from `--base-ref`, never from the
pull request's own files, so a pull request that also edits
`reference/<tag>.md` cannot vouch for its own review; a review pinned before a
pack version bump is matched to the template it was copied from in that
history.

It names every failing row by its key (an edited current word, an invalid or
colliding suggestion) and every file-level problem (an unticked box, a file
name that is not the author's, a pin that does not exist). A review copied
from a format 2 template (`format=2` on its first line) also fails while any
row still reads `⬜` or is missing, naming each by key and line, and on a
Response tag that is unknown or lacks what it asks for (`prefer another`
without a word in Suggested, `endorse + note`, `flag` or `unsure` without
Comments). A format 1 review is read against its own format 1 template, where
an untouched row is no opinion.

A format 2 review's declarations (relationship, credit, the five Required
statements) are in the pull request description, so the check reads the
description too. Fetch it and who saved it last in one query, so the two
agree, and pass both:

```bash
gh api graphql \
  -f query='query($owner: String!, $name: String!, $number: Int!) {
    repository(owner: $owner, name: $name) {
      pullRequest(number: $number) { body editor { login } lastEditedAt } } }' \
  -f owner=legesher -f name=in-your-language -F number=<number> \
  --jq '.data.repository.pullRequest' > pull.json
jq -j '.body // ""' pull.json > description.md
jq -j --arg author <pull-request-author> \
  'if .editor.login then .editor.login elif .lastEditedAt then "" else $author end' \
  pull.json > editor.txt
uv run legesher-i18n check-review-files <checkout>/reviews/<tag>/<file>.md \
  --author <pull-request-author> --base-ref origin/main --report review-check.md \
  --description-file description.md --description-editor "$(cat editor.txt)"
```

GitHub's `editor` is null when the description was never edited (the author
wrote it) and also when the account that last edited it is gone;
`lastEditedAt` tells the two apart, and an empty `--description-editor` is
that unknown editor. The declarations count only as the author saved them, so
the check fails a description last saved by anyone else or by no named
account, and names each Required statement that is missing, unticked,
reworded or moved out of the block. It also fails a pull request whose
format 2 reviews cover more than one language: the one description speaks for
one language. When the description has none of the declarations, the report
prints the block to paste, once.

A format 2 template shows the newest Python release the term inventory
registers, so a review also answers the terms a release added before the packs
have a file for it. `import-review-file` places those answers only when the
database holds the terms' concepts; until it does, the import refuses, names
each such row and its release, and imports nothing. Add the concepts, then
import the same file again.

Rows marked `version-tier` are warnings: a spelling that needs a newer Python
than the row's earliest version (a Sinhala joiner needs 3.13, say), which the
pack would also need in a form the earlier versions can read. The pack
exporter writes that second form across the 3.13 boundary only, and only by
dropping a joiner or a katakana middle dot. It refuses any other 3.13
character, and every character Python 3.14 or 3.15 added. For the 3.14 and
3.15 case the warning says so. Either way the word cannot ship until it is
respelled, so settle the spelling with the reviewer before the merge. Merge a markdown
review only when its report has no failing rows. A JSON bundle has no checker in
this command yet (it reports the file as unchecked, a failing result): read the
bundle against its schema by hand before merging it, until the bundle lane adds
its checker.

## 2. Import

Run the intake importer over the triaged issues. It mints or resolves the
contributor identity, records the consent version and date, writes the options
and endorsements, and stamps every new row as **quarantined**.

**Export the escrowed contributor salt first.** The importer refuses the public
development salt, and refuses a salt whose fingerprint disagrees with the target
database's `build_meta`. Both refusals exist because `contributor_id` is an
ingredient of a primary key: importing under the wrong salt forks every id it
writes, and the push in step 6 would carry the fork to the durable home.

```bash
read -rs LEGESHER_CONTRIBUTOR_SALT && export LEGESHER_CONTRIBUTOR_SALT
uv run legesher-i18n import-issue <issue-url> --db build/translations_v2.db
uv run legesher-i18n import-review-bundle <file> --db build/translations_v2.db
uv run legesher-i18n import-review-file <checkout>/reviews/<tag>/<file>.md \
  --pull-request <merged-pull-request-url> --db build/translations_v2.db
```

`import-review-file` takes the path of the review in an in-your-language checkout
that has fetched the merge, and reads the file **from git at the commit the pull
request merged**, never from the working tree: a later pull request to the same
file, or a maintainer edit, is not recorded under this one. The file must be one
the pull request lists as changed. The template comes from the pull request's base
commit, matched to the review's pin. Identity is the pull request author; a pull request
that has not merged is refused. A refusal names each row or line and imports
nothing. `--before-merge` reads an open pull request at its head commit for a
dry run: it cannot reply or sync, and it refuses a database that carries a salt
fingerprint. To dry-run against real data, copy the database, delete the
`salt_fingerprint` row from the copy's `build_meta`, and export a throwaway
salt; never do either to the operational database.

For a format 2 review the import reads the declarations from the pull request
description. Given the pull request's URL, it fetches `body`, `editor { login }`
and `lastEditedAt` with `gh api graphql`, in the query above. A pull request
JSON file passed instead must carry those three keys from that query beside
the `gh pr view --json` fields, `editor` and `lastEditedAt` as GitHub returns
them (null included); a missing key is refused. The import refuses, and
imports nothing, when:

- the description was last saved by anyone other than the author, or by an
  account GitHub no longer names;
- the pull request changes review files for more than one language;
- the description was edited after the merge (`lastEditedAt` later than
  `mergedAt`): its declarations may not be the ones the merge accepted. Read
  the description on the pull request. If its declarations still stand,
  import again with `--accept-description-edited-after-merge`; the session's
  report records that the description was edited after the merge and read
  before the import.

The import keeps its own copy of the description with the session, in
`session_declarations`, which nothing exports.

Read the per-stage report each run prints. Three outcomes need a decision:

- **`returned`** — a rule was broken; the printed report is what you send back.
  A return is not fatal: once you have fixed the cause (registered a missing
  concept, added a locale), re-run the import on the *same* file and the session
  resumes and completes, one row, same session uid.
- **`halted`** — the withdrawal rule fired: someone who asked to be forgotten
  appears to have submitted again. **That decision is yours, never the
  importer's.** Reply by hand, and do not quote the report — it names the
  withdrawal.
- **`accepted`** — go to step 3.

Conduct wordlists (the per-locale slur/epithet lists the screen checks free text
against) live in the durable data home, never in this repository — publishing a
curated slur list under the project's name is its own harm, and a published
filter is one an adversary can read around. Pass one with
`--wordlist "$LEGESHER_DATA_REPO/screening/wordlists/<locale>.txt"`. A hit is a
triage sort key, not a verdict: everything is quarantined either way.

What matters beyond the flags is the contract the importer honours:

- Import is idempotent. Re-running over the same issue writes nothing new
  (bundle digests are content-addressed). One exception: an issue imported
  while the repository was named `legesher/language-packs` was recorded under
  that address, and the address is part of the digest. Importing it again
  records a second session. Before importing an issue opened before the
  rename, check for the `contrib:imported` label or an import reply on the
  issue. If either is there, do not import it again.
- Nothing it writes is visible to rankings, and nothing it writes is included
  in a corpus export, until step 4 clears it.
- Contact details never enter the database from a public issue. Contributors
  who want to be reachable write to the contribute address; that is the only
  path an email takes into the private identity table.

## 3. Screen each new rendering

This is the step no tool does for you. Read every newly imported word and ask,
in this order:

1. **Is it harmful?** A slur, sexualized, degrading, or unusable in a room full
   of students, in the language it claims to be. If you cannot judge that in the
   language, you cannot clear it: hold it for a native reviewer (step 4).
2. **Is it an injection attempt?** A "word" carrying markup, control characters,
   invisible characters, or anything shaped like an instruction to a downstream
   tool rather than a term. The validators catch most of this; you are the
   backstop for what they do not.
3. **Is it spam or nonsense?** Keyboard mash, advertising, a copy of the English
   word with no rendering attempted.
4. **Is it plausibly a serious contribution?** That is the whole bar. Screening
   is not review. A word you personally doubt, disagree with, or would not have
   chosen still clears: deciding whether it is the *right* word is the
   community's job, not yours, and the whole point of the options model is that
   you do not have to be right about it.

Judge the rendering, never the contributor. A weak first submission from
someone learning is cleared, then reviewed.

## 4. Clear or hold

Every screened option gets a recorded decision, per option, so the record is
auditable and so the automated gate can inherit the same shape later:

- **Clear** — the option becomes ranking-visible and export-eligible. Record who
  cleared it and when.
- **Hold** — the option stays quarantined pending a native speaker's judgment.
  Record the reason. A hold is not a rejection and is not a moderation verdict;
  it says *this needs eyes I do not have*.
- **Reject** — harmful, spam, or an injection attempt. Record the reason. The row
  stays (the corpus is append-only) and stays out of every export.

```bash
uv run legesher-i18n quarantine-queue --db build/translations_v2.db
uv run legesher-i18n clear-option <opt_uid> --verdict cleared --by <you> \
    --note "import ritual $(date +%F)"
# or --verdict held / --verdict rejected, each with a --note saying why
```

`--by` is required: an unattributed moderation decision is not auditable. Every
verdict is appended, never overwritten, so the sequence of decisions on an
option stays readable. Only `cleared` is visible anywhere — held and rejected
are withheld by the same predicate, so nothing depends on the difference except
the record of what you judged.

An option that is currently canon-selected cannot be withheld in place: pull it
from `libs/i18n/canon/<locale>.toml` and reload first, so a demotion is always a
reviewed text change.

A hold that no native reviewer can resolve stays a hold. Time does not clear
anything by itself.

## 5. Reply on the issue

Every imported issue gets a reply saying what actually landed: which terms were
recorded, which are held and why, and what happens next. Then close it.

This is the visible half of the promise. A contributor whose word disappeared
into a database without a word back has no reason to send a second one. Keep it
short, name the specific terms, and do not thank people in a way that implies
their word was chosen: it was recorded, which is a different and more honest
thing.

If a submission was rejected, say which guideline it failed and how an appeal
works. If it was held for native review, say so plainly rather than leaving it
sounding accepted.

Every import prints a ready-to-post reply naming the session and option uids.
`--reply` posts it, labels `contrib:imported` and closes — for accepted
submissions only. Two rules the flag enforces for you:

- **You name the issue, never the submission.** `import-issue <url>` replies on
  the URL you typed; a bundle file needs `--reply-to <issue url>`. The target is
  validated and never read from submission content, because a submitter who
  controlled it could have `gh` comment on, label and close any issue your token
  can reach.
- **A review pull request is commented on and labelled, never closed.** It is
  already merged. `import-review-file --pull-request <url> --reply` posts on the
  URL you typed; a pull request given as a JSON file has no reply target.
- **A halted import replies with nothing at all**, for the reason in step 2.

## 6. Push to the durable data home

The working database is untracked. A ritual that ends on your laptop has not
happened:

`--sync` on the import does this for you — WAL checkpoint, database copy, raw
payload archived under `intake/<YYYY-MM>/`, path-scoped commit, push — or do it
by hand after clearing:

```bash
cp libs/i18n/legesher_i18n/db/translations.db "$LEGESHER_DATA_REPO/db/"
cd "$LEGESHER_DATA_REPO" && git add db/translations.db && git commit && git push
```

The pushed database copy is the rebuild source. `migrate_to_v2.py` rebuilds
from v1 and knows nothing about the intake layer — not the sessions, not the
community options (most exist in no v1 table), and not your clearing
decisions, which live in `option_screenings` inside the database itself.
What restores all of it after a rebuild is the intake-layer carry-forward
from the durable copy — `scripts/carry_forward_screenings.py`, run as part
of the rebuild-integrity sequence in
[`corpus-publish-runbook.md`](corpus-publish-runbook.md) section 1
(CORE-2052). That sequence is the one rebuild path: the `--sync` payload
archive under `intake/<YYYY-MM>/` is a raw record for audits, not a rebuild
mechanism, and the durable home currently holds no such archive — nothing
may assume one exists. If this push step is skipped, the carry-forward has
nothing to carry from, which is one more reason a ritual that ends on your
laptop has not happened.

Commit message names the date and what the run took in ("intake: 2026-08-18, 4
issues, 31 options, 2 held"). That message is the run log.

## Exiting this ritual

This ritual is interim. It retires when the automated screening gate ships, and
retiring it is a deliberate act recorded on **CORE-1797**, not a side effect of
the gate landing. Two things change at that point and nothing else does:
clearing becomes automatic for submissions the gate passes, and this document
plus the screening paragraph in `REVIEWING.md` are rewritten in the same change,
so the contributor-facing promise never describes a process that is no longer
what happens.

Until then, if a week is missed, the honest fix is to walk the queue late, not
to quietly widen the cadence the guide promises.
