# Required checks

CI runs the unit tests of every app ([app-config.md](app-config.md#unit-tests)), and a failing test fails the PR. That alone does not
stop a merge: GitHub merges a red PR when asked to. What does is a **required check**: a rule of the repo that says a PR cannot be merged
until a check has passed. [`required_checks.yml`](../.github/workflows/required_checks.yml) sets that rule in every repo of
[`apps.json`](../apps.json), so nobody has to do it by hand.

## What it sets

One repository ruleset in each app, named *Required checks (ci-workflows)*, on the **default branch**, with the rule *Require status checks to
pass*:

| Stack | Required check | Job |
|---|---|---|
| `kmp`, `webview` | `android / test` | the unit tests, `testDebugUnitTest` |
| `next-js` | `web / check` | lint, typecheck, test and build |
| `web-toy` | `web / test` | the tests of the toy, if it has any |

A check is named `<job of the caller> / <job of the workflow>`: the caller of the Android apps has the job `android`, that of the websites
`web`. Only jobs that are in the workflow itself are required, because their name is the same whether they ran or were skipped. A PR that
changes no source skips them (`android / test` is skipped when only docs change), and a skipped check passes, so such a PR, and the sync PRs
that change only workflow files, are never stuck. A job that calls another workflow (`android / build`) is reported as `android / build / build`
when it runs and as `android / build` when it is skipped: a rule on either would wait for ever in the other case, so the build is not required by name. A
build that does not compile fails the tests too, which compile it.

The rule only asks for the check to pass. A branch does not have to be up to date, and nobody is excused, the owner included, so a change
to the default branch has to come in through a PR whose tests passed. Tags and every other branch are not touched. Other rulesets and branch
protection of an app are never changed: this one is found by its name.

## When it runs

- **When `apps.json` changes**, so a new app gets its rule as soon as *New App* has added it.
- **By hand**: *Actions → Required Checks → Run workflow*. `apps` limits it to some apps, and `dry-run` only says what it would do.
- When the script changes.

It is safe to run again: a rule that is right is left alone, a missing one is made, one that was switched off or changed is put back. The
summary of the run has a line per app. The logic is [`scripts/required_checks.py`](../scripts/required_checks.py).

## The token

It uses the secret `SYNC_TOKEN` ([sync.md](sync.md#the-token-one-time-setup)), which needs one more permission for this: **Administration**,
read and write, because that is what GitHub asks for to change the rules of a repo. Add it to the token in *Settings → Developer settings → Personal
access tokens* and run the workflow once. Without it a run says `403` or `404` for each app, with what is missing.

## Adding a stack

Add its check to `CHECKS` in `scripts/required_checks.py`, with the name of the job as GitHub shows it on a PR, and a test in
`tests/test_required_checks.py`.
