# Conflicts with the base show up as a red check

GitHub does not run the `pull_request` workflows of a pull request that has a merge conflict with its base: it cannot make the merged
copy of the PR that they build. Such a PR gets **no build and no checks at all**, only a "This branch has conflicts" banner, so it looks
as if nothing is wrong, and the check suite reports "nothing failed". (This happened in Wallet#9: `main` moved, the PR conflicted, three
commits were pushed with only a skipped placeholder check on them, and the APK that was tested was an old one.)

## What marks it

The caller [`callers/pr_conflicts.yml`](../callers/pr_conflicts.yml) (every `kmp` and `webview` app has it, from the sync) calls
[`pr_conflicts.yml`](../.github/workflows/pr_conflicts.yml), which runs [`scripts/pr_conflicts.py`](../scripts/pr_conflicts.py) on two events:

| Event | What it does |
|---|---|
| `pull_request_target` (opened, reopened, synchronize) | Checks that PR. This event, unlike `pull_request`, **does run** for a PR with a conflict, and it runs the workflow of the base branch |
| a push to the default branch | Checks **every open PR**: the push is what makes them conflict |

Each check puts a commit status named **`conflicts`** on the head of the PR: **failed** ("This PR conflicts with its base branch: merge the base
into it") while it conflicts, **passing** once it does not. The script waits up to a minute while GitHub works out whether the PR conflicts.

The workflow checks out nothing and runs no code of the PR (it only reads the PR through the API), which is what makes `pull_request_target`
safe here. Do not add a checkout or a step that runs the PR's code to it.

## What to do about it

Merge the base into the branch (never rebase someone else's PR) and push: the `conflicts` status turns green and the real checks run. **A
PR is only green when `build` and `conventions` have run and passed and the PR is mergeable**; a skipped placeholder check is not a pass.

The status takes effect in an app once the sync PR that adds the caller has merged.
