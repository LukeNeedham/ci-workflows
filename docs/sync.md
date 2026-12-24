# Syncing the apps

The apps in [`apps.json`](../apps.json) are kept in line with this repo by CI, not by hand and not by
Claude: nothing needs to remember to copy anything.

## What is synced

| What | Where in the app | How |
|---|---|---|
| The Claude skills | `.claude/skills/<name>/` for the skills of the app's stack: `kmp` gets the conventions and the optional ones ([skill.md](skill.md)), `webview` gets `webview-conventions`, `next-js` gets `next-js-conventions`, `web-toy` gets `web-toy-conventions` | Mirrored exactly: files that no longer exist here are deleted |
| The callers | `.github/workflows/`: the callers of the app's stack, the files of [`callers/`](../callers) for `kmp`, the same four for `webview` except its own `trigger_on_pull_request.yml` from [`callers/webview/`](../callers/webview), [`callers/next-js/`](../callers/next-js) for `next-js`, [`callers/web-toy/`](../callers/web-toy) for `web-toy` | Copied **byte for byte**, **all of the stack's callers to every app of the stack**. They hold no settings, so every app of a stack has identical files. The release caller fails with a clear message in an app that is not set up for releases. `pr_conflicts.yml` puts a red `conflicts` status on a PR that conflicts with its base ([pr-conflicts.md](pr-conflicts.md)) |
| The AppHub id | `kmp` and `webview` only: `app/src/androidMain/assets/apphub-id.txt`, or `app/src/main/assets/` in an app without an `androidMain` source set | Written from `id` of the entry in `apps.json`; the library's debug page reads it for its AppHub button, so no app configures anything |
| The wishlist | `wishlist/.gitkeep` ([wishlist.md](wishlist.md)) | Created only when the app has no `wishlist/` directory, or it is empty. Never touched once it has items |
| The Claude hooks and their checks | `.claude/hooks/*.py` (from [`hooks/`](../hooks)), `.claude/checks/` (from [`checks/`](../checks)) and the hooks' entries in `.claude/settings.json` | Both folders are mirrored exactly. The entries of `settings.json` that run the hooks are replaced and the rest of the app's settings is left alone (an app may add hooks of its own). **The logic is in `checks/`** ([hooks-and-checks.md](hooks-and-checks.md)), plain functions that the CI jobs and the hooks both call, so a rule is written once: `conventions.py` (the `conventions` job), `pr_json.py` (what the `description` job and `automerge` run on `PRs/<branch>/pr.json`), `generated.py` and `skill_read.py`. Each hook is a few lines that read the event from stdin, call one function and exit 0, or 2 to block; they fail open. **`require_conventions.py`** blocks `Edit`/`Write` of source files until the session has read the conventions skill. **`block_generated.py`** refuses edits of what CI generates or syncs and of a PR description by `gh pr edit` or the API, and says where the change belongs. Closing or reopening a PR through the API (a `PATCH` that sets `state` and no `body`, `title` or `base`) is allowed. **`check_pr_json.py`** blocks a `git push`, and sends a turn that ends on a branch with commits back once, while `PRs/<branch>/pr.json` is not one CI would accept. **`check_app_icon.py`** (`kmp` and `webview`) blocks a `git push` while the app's launcher icon foreground or background is still the template's, so a session cannot ship a PR for an app with no icon of its own; the template's files are copied to `.claude/icon-template/` for it ([app-icon.md](app-icon.md#a-new-apps-icon)). **`check_conventions.py`** (`kmp` only; a `web-toy` has no `require_conventions.py` either, and its `block_generated.py` leaves `README.md` alone) checks the `.kt` file just edited ([conventions-check.md](conventions-check.md)) |
| A note for Claude | A block in the app's `CLAUDE.md`, between `ci-workflows:begin` and `ci-workflows:end` | Replaced each time. Also tells Claude to always paste the PR's AppHub link into the chat when work completes, and to check at the start of every session whether the launcher icon is still the template's placeholder and design the real one if so ([app-icon.md](app-icon.md#a-new-apps-icon)), and to answer the Stop hook's git warnings with `git fetch origin` and nothing else (`CLAUDE.md` is always loaded, unlike the skill). The old "copy the skill by hand" line is replaced by it. The rest of `CLAUDE.md` is the app's |

The bump of `common` ([bump-common.md](bump-common.md)) uses the same token, tag and merge job, from its own branch `bump/common`.

Not synced: the app's `readme.yml`, which is handwritten, and its `README.md`, which the PR build generates from it
([readme.md](readme.md)); the sync only reports, in its run summary, which apps have no valid `readme.yml`. Also not
synced: the library version, and anything else in the app.

**The callers hold no settings.** Every app is built the same way ([app-config.md](app-config.md)), so there is
nothing to configure per app. The sync overwrites whatever the app has in a caller file, so an edit made in an app is lost.

## When it runs

[`sync_apps.yml`](../.github/workflows/sync_apps.yml) runs when `skills/`, `callers/`, `apps.json` or the script
change on `main`, every Monday, and by hand (*Actions → Sync Apps → Run workflow*, optionally for some apps).
For each app that differs it pushes the branch `sync/ci-workflows` and opens a PR, **Sync from
ci-workflows**; if that PR is already open it is updated, title included (the branch is force-pushed: it belongs to
the sync). Nothing is pushed to an app's default branch, and an app that is already in line gets no PR.
CI does run on the PRs, because they are opened with a token and not with `GITHUB_TOKEN`.

## Merging the PRs

Nobody merges them. Their `PRs/sync/ci-workflows/pr.json` (committed by the sync, type `ci`) says `"automerge": true`, and the `automerge` job of
[`android_pr.yml`](../.github/workflows/android_pr.yml) (or [`web_pr.yml`](../.github/workflows/web_pr.yml) for a `next-js` project, [`web_toy_pr.yml`](../.github/workflows/web_toy_pr.yml) for a `web-toy`) merges such a PR with a merge commit once every other job of
its run has passed or been skipped. A failed or cancelled job leaves the PR open for you. The job is in the shared
workflow, which the callers use at `@main`, so it needs nothing in the apps and no setting in them.

- It merges with `GENERATED_COMMIT_TOKEN` ([below](#the-token-of-the-generated-commits)), which has Contents write
  and so may merge. A merge made with the workflow token starts no workflow, so `build_main.yml` would not run on the
  merged commit. An app without the secret is not merged, and the job says so.
- It runs after the jobs that commit the README, the screenshots and the icon, and merges the branch with those commits.
- [`automerge.py`](../scripts/automerge.py) checks the PR again before merging: it is open, from the branch
  `sync/ci-workflows` of the same repo, with the tag in its title, and the head the run started on is still an ancestor
  of the branch. A new sync force-pushes the branch, so the run of that push merges it, after its own checks.
- The tag is not a security boundary: whoever can write to an app can merge there anyway. Put the tag on another PR
  and, as the branch is not `sync/ci-workflows`, nothing merges.
- It does not wait for required reviews or approvals. An app that requires them keeps the PR open, as the merge is refused.

A run fails (and GitHub emails you) if any app failed, after trying all of them.

## apps.json

```json
{"name": "AppHub", "repo": "LukeNeedham/AppHub", "stack": "kmp"}
```

| Field | Meaning |
|---|---|
| `name`, `repo` | The project's name and its `owner/name`, **spelled exactly as on GitHub** (`LukeNeedham/Stickerboard`, not `stickerboard`): nothing matches names case-insensitively, including `--apps` |
| `id` | **Required.** The app's AppHub id, unique: lowercase letters, digits and single hyphens ([consuming-apps.md](consuming-apps.md#the-apphub-id)). Never changed once chosen. The sync stops, like for a stack, when one is missing, invalid or used twice |
| `stack` | **Required, with no default.** What the project is built with, which decides what it gets from the sync and which workflows run: `kmp` (Kotlin Multiplatform: an Android app that also builds for iOS and the web), `webview` (an Android app that is one `WebView` around a web page, [webview-app.md](webview-app.md)), `next-js` (a Next.js website with no Android app, [next-js-app.md](next-js-app.md)) or `web-toy` (a disposable web app with no architecture and no checks, [web-toy-app.md](web-toy-app.md)). The sync stops before it touches any app when an entry has no stack or an unknown one, and lists them |

These are the only fields: every project of a stack gets the same, and nothing is configured per project.

**A new project:** create it from AppHub's New project, or *New App* ([create-app.md](create-app.md)), which adds the entry; or add it here with its stack (this is also the list "all consuming apps" means), then run *Sync Apps*
for it. Its first sync PR adds the callers, the skill and the `CLAUDE.md` block.

## The token (one-time setup)

The default `GITHUB_TOKEN` of a run cannot write to other repos, nor change workflow files, so the sync uses a
personal access token, kept as the secret `SYNC_TOKEN` of *this* repo.

1. Create a **fine-grained** token at <https://github.com/settings/personal-access-tokens/new>:
   - Resource owner: `LukeNeedham`. Expiration: the longest, 1 year.
   - Repository access: **All repositories** (a new app is then covered without touching the token), or only the apps.
   - Repository permissions: **Contents** read and write, **Pull requests** read and write, **Workflows** read
     and write, **Administration** read and write (for the [required checks](required-checks.md): the rulesets of the apps), **Secrets** read and write (to write the token of the next section into the apps), **Issues** read and write (for the [migration issues](bump-common.md#a-breaking-release) of a breaking release of `common`; without it the bump says so and carries on). (Metadata read is
     added by itself.)
2. In this repo: *Settings → Secrets and variables → Actions → New repository secret*, name `SYNC_TOKEN`,
   value the token.
3. Run *Sync Apps* by hand to check it.

The token expires: put the date in your calendar. When it does, runs fail with a 401 and need a new token in the
same secret. It is only ever sent to `github.com` and `api.github.com`, and is masked in the logs.

## The token of the generated commits

CI commits the screenshots, the icon and the README to the branch of a PR. With the workflow token, GitHub holds the
run that commit starts until someone approves it, so the jobs push with a token of the owner instead when the app has
the secret `GENERATED_COMMIT_TOKEN` ([app-config.md](app-config.md)). A workflow of this repo cannot hand its secrets
to the apps (`secrets: inherit` passes the app's own), and a personal account has no secrets shared by all its
repos, so the sync writes the secret into every app on each run.

1. Create a second **fine-grained** token, so that the one that is in every app can do little: Resource owner
   `LukeNeedham`, Repository access **All repositories**, Repository permissions **Contents** read and write only.
   That lets it push to any branch of the apps (which is all the jobs need) but not change workflows, secrets,
   settings or pull requests.
2. In this repo: *Settings → Secrets and variables → Actions → New repository secret*, name `GENERATED_COMMIT_TOKEN`,
   value the token. Give `SYNC_TOKEN` the **Secrets** permission (read and write) too.
3. Run *Sync Apps* by hand. Its summary says `secret GENERATED_COMMIT_TOKEN set` for each app. Without the secret
   the sync only prints a notice, and the apps push with the workflow token as before.

A renewed token reaches the apps on the next sync. Run it by hand after changing the secret.

## Running it yourself

```
SYNC_TOKEN=github_pat_... python3 scripts/sync_apps.py            # every app
python3 scripts/sync_apps.py --dry-run --apps AppHub              # clone, show the changes, push nothing
python3 -m unittest discover -s tests                  # the tests (needs pyyaml)
python3 scripts/generate_readme.py path/to/app --repo owner/name  # render an app's README.md (needs pyyaml)
```

`--dry-run` needs no token for a public repo.

## What starts a sync

[`sync_apps.yml`](../.github/workflows/sync_apps.yml) runs on a push to `main` that changes `skills/**`, `callers/**`,
`apps.json` or **`scripts/**`** (the whole folder: the scripts that the workflows and actions run on the apps, and the
sync itself), every Monday, and by hand.

**What `scripts/` means: a change here reaches every app's CI.** It is not "the folder of scripts" but the code that
the shared workflows and actions run inside the apps, so any change to it can change an app's build, and starts a sync.
That is why the whole folder is the trigger, with no list of files to keep up to date. Everything else that is only
for this repo, namely the tests in `tests/`, is outside it and starts no sync; a script used only inside this repo does
not belong in `scripts/`. The tests, and a lint of the workflows (actionlint), run in
[`test.yml`](../.github/workflows/test.yml).

## Changing what is synced

Change the file in `skills/` or `callers/` and merge: the next run opens the PRs. To sync something new (another
caller, say), add it to `callers/` (`callers/next-js/` for that stack) and to `CALLERS` or `NEXT_JS_CALLERS` in the script,
and to `docs/setup.md`; a new skill goes into the `skills` of its stack in `STACKS`. A new stack is a new entry of `STACKS`. A new
setting that belongs to an app goes into `DEFAULTS` in `scripts/app_config.py`.

## Workflows only call scripts

The logic of every workflow is in `scripts/`, tested in `tests/`; a `run:` is a call or a few lines. The
workflows that run in an app (`android_pr.yml`, `android_pr_build.yml`, `android_release.yml`) start with the
action [`ci-scripts`](../.github/actions/ci-scripts/action.yml), which sets `CI_SCRIPTS` to the `scripts/` of the same
version of this repo. Values from the event (a branch name, the notes) go in through `env:`, never straight into the
command line.

| Script | Used by |
|---|---|
| `check_conventions.py` (with `checks/`) | the `conventions` job of `android_pr.yml` ([conventions-check.md](conventions-check.md)) |
| `pr_releases.py` | the PR build (metadata, superseded) and the cleanup |
| `release.py` | `android_release.yml` |
| `library_release.py` | `library_release.yml` |
| `library_api.py`, `api_diff.py` | `library_api.yml` and `library_auto_release.yml` ([library-auto-release.md](library-auto-release.md)) |
| `automerge.py` | the `automerge` job of `android_pr.yml` and of `web_pr.yml` |
| `web_preview.py` | the `preview` job of `web_pr.yml` (the Vercel preview of a `next-js` PR) |
| `next_js_project.py` | the `check` job of `web_pr.yml` (the package manager and the scripts of the project) |
| `ghactions.py` | the helpers for step outputs, `GITHUB_ENV` and error annotations |
