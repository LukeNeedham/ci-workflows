# The PR description is generated

**Nobody writes the description of a PR by hand, and it is forbidden to try** (the `CLAUDE.md` of every app says so, in the block `sync_apps.py` keeps): every push and every build overwrites the whole text, so a hand edit is lost. To change what it says, edit `PRs/<branch>/pr.json`. CI builds it, on every push and whenever the build starts or ends
([`scripts/pr_description.py`](../scripts/pr_description.py), run by the `description` job of `android_pr.yml` and by `android_pr_build.yml`). A description that is
generated cannot lose its build link or its session link to an edit, and a change of state is an edit of the description,
which bumps the PR's `updated_at`: that is what lets AppHub see a build finish from the one search request that lists the
open PRs.

## What you write: `PRs/<branch>/pr.json`

In the app repo, on the PR branch. The branch name is the directory (`claude/fix-it` is `PRs/claude/fix-it/pr.json`):

```json
{
  "type": "llm",
  "session": "https://claude.ai/code/session_...",
  "description": "What this PR does, in Markdown."
}
```

All three fields are required (the `type` is [below](#the-type-of-a-pr)). The file is written by the LLM that makes the change, in the same PR; a change written by a human has no type yet, and is not handled for now. The file is read from the pushed commit, so the description is always that of the pushed code.

## What CI makes of it

1. The AppHub link, from the app's AppHub id (`apps.json`) and the PR number, at the very top.
2. The `description`, then the Claude Code footer and the `session` link.
3. The build: in progress, succeeded (with the APK link, which follows from the release tag of the run), failed or cancelled,
   with the commit and the run.
4. The changed previews (the text of the preview comparison, [previews.md](previews.md)).
5. The README screenshots of `docs/screenshots/`, as images.

## When the file is wrong

Nothing fails. The description says what is wrong in place of the text of the PR: the file is missing, is not JSON, is not
an object, lacks a field, or the `session` is no session link. The AppHub link and the build are still there, and the
placeholder has no session link, and the `description` job fails the PR until the file is right.

## The sections, and who reads them

**AppHub reads nothing from the text a person reads.** Every part of the description sits between two markers, and what AppHub needs
of a block is in a hidden `<!-- name: JSON -->` line inside it, so the wording of the text can change freely:

| Block (markers `<!-- name -->` ... `<!-- /name -->`) | Holds | Hidden data |
|---|---|---|
| `apphub-link` | the AppHub link | |
| `description` | the `description` of the file | |
| `session` | the `session` link of the file (not for a `ci` PR) | |
| `pr-type` | the `type` of the file: `llm` or `ci` | |
| `problem` | what is wrong with the file (instead of the two above) | |
| `build` | the build: in progress, succeeded, failed, cancelled | `build-data`: `state`, `commit`, `apk`, `run`, `time`, `previousApk` |
| `previews-diff` | the preview comparison | `previews-data`: a list of `name`, `kind` (new, modified, removed), `before`, `after` |
| `screenshots` | the README screenshots | |
| `web-preview-link` | a website's preview | `web-data`: `state` (ready, needs-login, not-ready), `url`, `vercel` |

There are **no sticky comments any more**: the AppHub link, the build and the preview comparison are all in the description.
`previews.py` edits only its own block (also when `main` moves and the comparison of every open PR is redone),
`was_built.py` reads the last built commit from the build block.

## The check that fails

`android_pr.yml` and `web_pr.yml` have a job `description` that fails, with the reason as an error annotation, when the file is
missing or wrong. It does not stop the build: the placeholder is in the description, and the job is what shows it in the checks.

## Who writes it, and when

**The description that is there is never an input.** Whoever writes it makes the whole text again from the sources, so the same
sources give the same description, whenever and by whichever job:

| Part | Source |
|---|---|
| text and session link | `PRs/<branch>/pr.json` at the pushed commit |
| AppHub link | `apps.json` (the id) and the PR number |
| screenshots | `docs/screenshots/` at the pushed commit |
| build | the check run `<caller job> / build / build` of the newest commit of the PR that was built (a commit that was not built shows the build before it); its run gives the number and attempt, hence the release tag, hence the APK of that release. A build that is not finished is in progress; the previous APK is the newest older build release of the branch |
| previews | the manifest of that build's release, against the manifest of `previews-main` |
| website | the deployments of Vercel for the commit |

- The **`description` job** runs on every push, built or not, one at a time per PR (`concurrency`, no cancelling). `PRs/` is
  not Android source (`SKIPPED_PATHS`) and a push of only that is not built (`GENERATED_PATHS`), so editing `pr.json` rebuilds
  nothing but still regenerates the description. It then fails if the file is bad.
- The **build** job writes the description when it starts (its own check is then in progress, so it shows the build in progress), and
  the job **`description-final`** writes it when the build is done (its check has then ended, so the description shows the build as it
  ended). No writer passes a state: every writer makes the same text from the same sources, so none of them can undo another.
  `previews.py refresh` writes it again for every open PR when `main`'s previews move; `web_pr.yml` writes it again when the preview is ready.
- The data of the checks, runs and releases is public: it is read with the token of the job, or without it when that is not allowed.
- Two jobs can write at once, so `modify` reads the description after its write and, if another job replaced it, makes it again
  from the sources as they are then (five attempts).
- `PRs/<branch>/` is **kept after the PR is merged**, as a small record (a few hundred bytes) of what each PR was for.

## Hand edits are rewritten at once

The callers also run on `edited`, so editing the description (or the title) by hand starts the `description` job, which writes the
generated text back within a minute. Nothing else runs for an `edited` event (`app_config.py` has nothing to do for it, and the website
jobs skip it). The job writes with the workflow token, which starts no workflow, so there is no loop. A PR that is not open is left alone.
The description is generated for a PR into any branch, `main` or not: only the build and the other jobs are for `main`.

## The type of a PR

**Every PR has a `PRs/<branch>/pr.json`, and its `type` says what kind of PR it is** (a file with no `type` is wrong: there is no default, and nothing is guessed from the branch or the author). The type
decides which fields the file needs and what is made of it, so nothing is excluded by the name of a branch or by who opened the PR, a bot included (a bot commits its `pr.json` too):

| `type` | For | Fields | The description |
|---|---|---|---|
| `llm` | a change written by an LLM (Claude Code), which writes its own `pr.json` | `session`, `description` | the text, the Claude Code footer and the session link |
| `ci` | a PR of CI itself: the sync of the apps (`sync/ci-workflows`) and the bump of `common` (`bump/common`) | `description` | the text only, no session |

`sync_apps.py` and `bump_common.py` commit the file of their PR themselves (`write_ci_file`, with the text of their PR as the `description`),
so those PRs are generated like any other and a missing file fails them like any other. The type is also in the description, in the block
`pr-type`. A `ci` PR may also say `"automerge": true`, and then the `automerge` job of the PR workflows merges it once every job has passed
(`scripts/automerge.py`: no title or branch name is looked at; any other type with `automerge` is a problem). To add a type, add it to `TYPES` in `scripts/pr_description.py` with its fields.

## Where it is in the workflows

One composite action, [`.github/actions/pr-description`](../.github/actions/pr-description/action.yml), writes the description (and, with `check`,
fails when `pr.json` is wrong; the session link is part of that check, and only for the type `llm`). It is called by the job `description`
(every push and edit) and `description-final` (once the build is done) of `android_pr.yml`, by two steps of `android_pr_build.yml`
(the build started, the APK out), and by the jobs `preview` and `description` of `web_pr.yml`. There is no separate workflow for the
session link: `session_link_check.yml` only stays, doing nothing, for the apps that have not yet synced the removal of their caller.
