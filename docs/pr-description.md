# The PR description is generated

**Nobody writes the description of a PR by hand.** CI builds it, on every push and whenever the build starts or ends
([`scripts/pr_description.py`](../scripts/pr_description.py), run by `android_pr_build.yml`). A description that is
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

## Transition

The sticky comments (the AppHub link, the build and the preview comparison) are still posted. They go once AppHub reads the
description.
