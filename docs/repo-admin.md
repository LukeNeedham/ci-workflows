# Repo admin

Some work is done to the **repos of the apps themselves** and not to their code: a rule that the tests must pass, and whatever comes next. It is the same
for every app, nobody wants to do it by hand in each of them, and it needs a power that CI must not have all the time. The workflow
[`repo_admin.yml`](../.github/workflows/repo_admin.yml) does it for every repo of [`apps.json`](../apps.json) in one run.
The logic is [`scripts/repo_admin.py`](../scripts/repo_admin.py).

## How it works

It is a description of how the repos are set up, not a list of things done once:

- **Every run makes every task true for every app.** A task that is already right changes nothing. When a task is added, the next run applies
  it to every app, and checks the old tasks again at the same time, so the repos end up as the tasks say, whatever was done to them before.
- **A task only makes things true.** It makes what is missing and puts back what was changed, and never removes what it did not make (other rulesets, branch
  protection and so on are left alone). Taking something away is a decision of its own, made by hand or by a new task that says so.
- **One failure stops nothing else.** A task that fails for an app is reported, and the other tasks and apps carry on. The run fails at the end.
- **It only runs when you start it**: *Actions → Repo Admin → Run workflow*. `apps` limits it to some apps, `tasks` to some tasks, and `dry-run` only says what
  would change. Nothing starts it by itself. A new app has none of it until the next run.

## The tasks

| Task | What it makes true | Permission of the token |
|---|---|---|
| `required-checks` | The tests of the app are a required check on its default branch ([required-checks.md](required-checks.md)) | Administration (read and write) |

## The token

It **does not use `SYNC_TOKEN`**. That token keeps Contents, Workflows and Secrets of every app, and must not also be able to change settings or delete repos
([create-app.md](create-app.md#the-tokens-one-time-setup)). Admin work takes permissions that do (Administration), so the token for it is made for the run and
thrown away after it. Most of the time there is none, and the workflow has nothing to run with.

1. Make a **fine-grained** token at <https://github.com/settings/personal-access-tokens/new>: resource owner `LukeNeedham`, **a short expiration (one day)**,
   repository access **All repositories**, and the repository permissions of the tasks that will run (the table above), and nothing else.
2. In this repo: *Settings → Secrets and variables → Actions → New repository secret*, name `ADMIN_TOKEN`, value the token.
3. *Actions → Repo Admin → Run workflow*, with `dry-run` ticked first to read what it will do, then without.
4. **Delete the secret and the token** (*Settings → Developer settings → Personal access tokens*). What the run made stays.

From a machine with the GitHub CLI there is no token to make: `GH_TOKEN=$(gh auth token) python3 scripts/repo_admin.py [--dry-run]` uses your own login,
which has the right to change the settings of your repos. A run that fails with `403` or `404` says which permission the task needed.

## Adding a task

1. A module in `scripts/` with `NAME`, `PERMISSION` (in words, for the table and for the error), and `task(call, app, dry_run)`, which makes
   one app right with `call(method, path, body)` (the GitHub API with the token), changes nothing when it is already right or on a dry run, and
   returns one line about what it did or found. `scripts/required_checks.py` is the model.
2. Add the module to `TASKS` in `scripts/repo_admin.py`, a row to the table above, and its tests (`tests/test_required_checks.py` is the model:
   a fake of the GitHub API, and a second run that writes nothing).
3. Run it with `dry-run` first, then for real. The old tasks run again at the same time.

## For Claude

Admin work that Claude's session cannot do itself (its proxy refuses writes to repo settings, and its token has no Administration) is never done by hand in each
repo and never by giving `SYNC_TOKEN` more power. It becomes a task here, in a PR; after the merge Claude asks the user to make the token for the run (the steps
above, with the permission the task names), and once the secret `ADMIN_TOKEN` is there Claude starts the workflow with `dry-run`, reads the summary of the run in its log, runs
it for real, says what changed, and reminds the user to delete the secret and the token. This is also in `CLAUDE.md`.
