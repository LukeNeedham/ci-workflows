# Required checks

CI runs the unit tests of every app ([app-config.md](app-config.md#unit-tests)), and a failing test fails the PR. That alone does not
stop a merge: GitHub merges a red PR when asked to. What does is a **required check**: a rule of the repo that says a PR cannot be merged
until a check has passed. [`required_checks.yml`](../.github/workflows/required_checks.yml) sets that rule in every repo of
[`apps.json`](../apps.json) in one run, so nobody has to do it by hand in each repo.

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

**Only when you start it**: *Actions → Required Checks → Run workflow*, or from a machine (below). `apps` limits it to some apps, and `dry-run`
only says what it would do. Nothing starts it by itself, because it needs a token that can change the settings of the apps, and no secret of
this repo should be able to do that all the time. Run it once to set up the apps that exist, and again when you add an app (a new app has no rule
until then, and its PRs can be merged without the tests passing).

It is safe to run again: a rule that is right is left alone, a missing one is made, one that was switched off or changed is put back. The
summary of the run has a line per app. The logic is [`scripts/required_checks.py`](../scripts/required_checks.py).

## The token

It **does not use `SYNC_TOKEN`**. That token keeps Contents, Workflows and Secrets of every app, and must not also be able to change settings or
delete repos ([create-app.md](create-app.md#the-tokens-one-time-setup)). Changing a ruleset takes the repository permission **Administration**, read and
write, which does both, so the token for it is made for the run and thrown away after it:

1. Make a **fine-grained** token at <https://github.com/settings/personal-access-tokens/new>: resource owner `LukeNeedham`, **expiration one day**,
   repository access **All repositories**, repository permission **Administration** read and write (and nothing else).
2. In this repo: *Settings → Secrets and variables → Actions → New repository secret*, name `RULESETS_TOKEN`, value the token.
3. *Actions → Required Checks → Run workflow*, with `dry-run` ticked first to read what it will do, then without.
4. **Delete the secret and the token** (*Settings → Developer settings → Personal access tokens*). The rulesets stay.

From a machine with the GitHub CLI there is nothing to make: `GH_TOKEN=$(gh auth token) python3 scripts/required_checks.py [--dry-run]`
uses your own login, which has the right to change the settings of your repos.

## Adding a stack

Add its check to `CHECKS` in `scripts/required_checks.py`, with the name of the job as GitHub shows it on a PR, and a test in
`tests/test_required_checks.py`.
