# Required checks

CI runs the unit tests of every app ([app-config.md](app-config.md#unit-tests)), and a failing test fails the PR. That alone does not
stop a merge: GitHub merges a red PR when asked to. What does is a **required check**: a rule of the repo that says a PR cannot be merged
until a check has passed. [Repo Admin](repo-admin.md) sets that rule in every repo of
[`apps.json`](../apps.json) in one run, so nobody has to do it by hand in each repo.

## What it sets

One repository ruleset in each app, named *Required checks (ci-workflows)*, on the **default branch**, with the rule *Require status checks to
pass*:

| Stack | Required check | Job |
|---|---|---|
| `kmp`, `webview` | `android / test` | the unit tests, `testDebugUnitTest` |
| `kmp`, `webview` | `android / common-version` | fails a PR to the default branch that uses a pre-release of `common` ([library-prereleases.md](library-prereleases.md#it-can-never-reach-main)); not in the `needs` of `automerge` |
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

It is the task `required-checks` of [repo-admin.md](repo-admin.md): the workflow *Repo Admin* does it, only when you start it, with a token that is
made for the run and thrown away after it ([the token](repo-admin.md#the-token)). It is safe to run again: a rule that is right is left alone, a missing one is
made, one that was switched off or changed is put back. Run it again after adding an app to `apps.json`: a new app has no rule until then, and its PRs can be
merged without the tests passing. The logic is [`scripts/required_checks.py`](../scripts/required_checks.py).

## Promoting the UI test job

The emulator job of a PR (`ui-tests`, [ui-tests.md](ui-tests.md#what-ci-does)) is **not required**: it does nothing for an app without UI tests, it is slower than the unit tests, and an emulator can be flaky on a shared runner. Once an app has
UI tests and they have been green for a while, promote it: add its check to `CHECKS` (the name of a job that calls a reusable workflow is `<caller job> / ui-tests / <job>` when it runs and `<caller job> / ui-tests` when it is skipped, so
require the job `suite` of the workflow only for an app that always has UI tests, never for a stack as a whole), and add the job to the `needs` of `automerge` in `android_pr.yml`. Until then a red `ui-tests` does not stop a merge.

## Adding a stack

Add its check to `CHECKS` in `scripts/required_checks.py`, with the name of the job as GitHub shows it on a PR, and a test in
`tests/test_required_checks.py`.
