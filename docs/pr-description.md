# The PR description is generated

**Nobody writes the description of a PR by hand.** CI builds it, on every push and whenever the build starts or ends
([`scripts/pr_description.py`](../scripts/pr_description.py), run by the `description` job of `android_pr.yml` and by `android_pr_build.yml`). A description that is
generated cannot lose its build link or its session link to an edit, and a change of state is an edit of the description,
which bumps the PR's `updated_at`: that is what lets AppHub see a build finish from the one search request that lists the
open PRs.

## What you write: `PRs/<branch>/pr.json`

In the app repo, on the PR branch. The branch name is the directory (`claude/fix-it` is `PRs/claude/fix-it/pr.json`):

```json
{
  "session": "https://claude.ai/code/session_...",
  "description": "What this PR does, in Markdown."
}
```

Both fields are required. The file is read from the pushed commit, so the description is always that of the pushed code.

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
placeholder has no session link, so the session link check fails the PR until the file is right.

## The sections, and who reads them

**AppHub reads nothing from the text a person reads.** Every part of the description sits between two markers, and what AppHub needs
of a block is in a hidden `<!-- name: JSON -->` line inside it, so the wording of the text can change freely:

| Block (markers `<!-- name -->` ... `<!-- /name -->`) | Holds | Hidden data |
|---|---|---|
| `apphub-link` | the AppHub link | |
| `description` | the `description` of the file | |
| `session` | the `session` link of the file | |
| `problem` | what is wrong with the file (instead of the two above) | |
| `build` | the build: in progress, succeeded, failed, cancelled | `build-data`: `state`, `commit`, `apk`, `run`, `time`, `previousApk` |
| `previews-diff` | the preview comparison | `previews-data`: a list of `name`, `kind` (new, modified, removed), `before`, `after` |
| `screenshots` | the README screenshots | |
| `web-preview-link` | a website's preview | `web-data`: `state` (ready, needs-login, not-ready), `url`, `vercel` |

There are **no sticky comments any more**: the AppHub link, the build and the preview comparison are all in the description.
`previews.py` edits only its own block (also when `main` moves and the comparison of every open PR is redone),
`pr_releases.py stale` reads the last APK link and `was_built.py` the last built commit from the build block.

## The check that fails

`android_pr.yml` and `web_pr.yml` have a job `description` that fails, with the reason as an error annotation, when the file is
missing or wrong. It does not stop the build: the placeholder is in the description, and the job is what shows it in the checks.

## Who writes it, and when

- The **`description` job** runs on every push, built or not: it writes the AppHub link, the text, the session link and the
  screenshots from `PRs/<branch>/pr.json` and keeps the build, the website and the previews as they are (`--state none`).
  `PRs/` is not Android source (`SKIPPED_PATHS`), so a push that only edits `pr.json` builds nothing but still regenerates the
  description. The job runs one at a time per PR (`concurrency`, no cancelling) and then fails if the file is bad.
- The **build** writes the `build` block, `previews.py` the `previews-diff` block, and `web_pr.yml` the `web-preview-link` block.
- Each job writes the whole text, so `modify` reads the description after its write and, if another job replaced it,
  does it again on top of the newer text (five attempts).
- `PRs/<branch>/` is **kept after the PR is merged**, as a small record (a few hundred bytes) of what each PR was for.
