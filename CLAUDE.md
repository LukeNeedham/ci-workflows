# Instructions for Claude

- **Starting a new app or project**: before creating anything, read
  [`docs/new-app.md`](docs/new-app.md) and follow it. It covers the project setup, the committed debug
  keystore, the CI workflows and the standard architecture. **It is for the `kmp` stack**; the other kinds of project have a page
  of their own, which you read instead: an Android app that is only a `WebView` around a web page is [`docs/webview-app.md`](docs/webview-app.md)
  (`webview`), a disposable web app is [`docs/web-toy-app.md`](docs/web-toy-app.md) (`web-toy`), a real website is
  [`docs/next-js-app.md`](docs/next-js-app.md) (`next-js`). Ask which kind it is if the request does not say.
- This repo is the shared home for the CI workflows and the `common` library. Docs live in `docs/`.
- **Working on `common/` or `common-uitest/`: you cannot build or run an app here, and you do not need to.** Every library PR gets a pre-release and an auto-opened **draft PR in the guinea-pig app** (the entry of
  [`apps.json`](apps.json) with `"libraryPreview": true`, Bar), whose CI builds the APK with your change, runs its tests and renders its previews and demos
  ([`docs/library-prereleases.md`](docs/library-prereleases.md)). So do not worry that the PR here shows no app change, and never say that the change is untested for that reason: **follow that draft PR**.
  Once your PR is open, **do this without being asked**, by reading and following
  [`.claude/skills/library-preview-fix/SKILL.md`](.claude/skills/library-preview-fix/SKILL.md): wait for the sticky comment of *Library Pre-release* on your PR, paste its AppHub link, attach the app (`add_repo`, push: the user approves),
  `subscribe_pr_activity` on the draft, and when its CI has finished check that it is **green**, that its **previews** and **demos** look right, and fix the app on its branch if it is red. Report the result in your closing message.
- **A change to `common/` is released by CI when it is merged to `main`** (`library_auto_release.yml`: the kind, `major`, `minor` or `patch`, is worked out from the public API,
  [`docs/library-auto-release.md`](docs/library-auto-release.md)), and the apps are then bumped by auto-merge PRs. Do not dispatch a release for it. When you have changed `common/` for the user, say at the end, in a
  paragraph of its own, what release it will be (the **Library API** check of the PR shows it) and that the apps update themselves; if the change is one that apps must adapt to but keeps the signatures, add the line
  `Library-Release: major` to a commit message before it is merged. After the merge, or when asked to "update all apps with common", read and follow
  [`.claude/skills/update-apps-common/SKILL.md`](.claude/skills/update-apps-common/SKILL.md): it finds the release, checks the bump PRs of every app, and fixes breaking changes and conflicts for any that did not merge.
- **"All consuming apps"** means the apps in [`apps.json`](apps.json) ([`docs/consuming-apps.md`](docs/consuming-apps.md)). Any
  project that starts consuming this repo (workflows, library or skill) must be added to that file, with its `stack`
  (`kmp` or `next-js`, always written, no default; [`docs/next-js-app.md`](docs/next-js-app.md) for a website).
- When you change a convention in `docs/`, update `skills/lukeneedham-conventions/SKILL.md` too
  ([`docs/skill.md`](docs/skill.md)).
- Apps get the skill, the workflow callers and a `CLAUDE.md` block from CI (`sync_apps.yml`), as a "Sync from
  ci-workflows" PR: never copy them by hand and never edit an app's copy. See [`docs/sync.md`](docs/sync.md).
  A new caller or a change to one in `callers/` reaches the apps this way too. The callers hold no settings and an app
  has no options: every project of a stack follows the same standard ([`docs/app-config.md`](docs/app-config.md), or
  [`docs/next-js-app.md`](docs/next-js-app.md)), so `apps.json` lists only `name`, `repo`, `id` (the stable AppHub id, [`docs/consuming-apps.md`](docs/consuming-apps.md#the-apphub-id)) and `stack`, and for a website its `productionUrl` once it has one.
- **AppHub link**: this repo is not an app and is not listed in AppHub, so do not paste an AppHub link for PRs here.
  The rule belongs to the consuming apps: when work on an app completes (a PR is open), Claude pastes the PR's AppHub
  link (`https://www.lukeneedham.com/applink/apphub/pr/<id>/<number>`, `<id>` being the app's AppHub id, written in its managed block) into the chat straight away, as a markdown link
  on a line of its own starting with 📦 (`📦 [Open in AppHub](<link>)`). CI puts it at the top of the PR description; Claude never writes or edits the description by hand. It
  reaches the apps through the managed `CLAUDE.md` block of `sync_apps.py`.
- **The Stop hook's git warnings** ("unpushed commit(s)", or commits "Unverified" with a `github-actions[bot]` email): run
  `git fetch origin` and check again, and do nothing else. CI pushes commits of its own to a PR branch after you push (the README,
  the screenshots), so your local copy of the remote branch is out of date and Git thinks commits are local only. Never amend, rebase or force-push to silence
  the hook, never edit the hook, and do not write about it at length. It reaches the apps through the managed `CLAUDE.md` block.
- **Admin work on the app repos themselves** (settings, rulesets, branch protection, anything that changes the repo and not its code, for all apps or
  some): when it needs a permission that this session cannot use (the proxy refuses writes to settings and rulesets, and the session's token has no
  Administration), **do not ask the user to do it in each repo, and never widen `SYNC_TOKEN`** (it must not be able to change settings or delete repos).
  Make it a **task** of [`scripts/repo_admin.py`](scripts/repo_admin.py) ([`docs/repo-admin.md`](docs/repo-admin.md#adding-a-task)): a module with `NAME`,
  `PERMISSION` and an idempotent `task(call, app, dry_run)`, added to `TASKS`, with tests and a row in the table of the doc. Every run of the workflow *Repo Admin*
  applies **every** task to **every** app, so keep the old tasks working and only ever make things true. Open the PR, and when it is merged **prompt the user to set up
  the token**: a fine-grained token for the run, with the permission the task names in `PERMISSION` (Administration for rulesets), a one-day expiry and all repositories,
  stored as the secret `ADMIN_TOKEN` of this repo ([the steps](docs/repo-admin.md#the-token)). Once they say it is there, you may start the workflow yourself
  (`gh api -X POST repos/LukeNeedham/ci-workflows/actions/workflows/repo_admin.yml/dispatches -f ref=main -F 'inputs[dry-run]=true'`), read the summary in the log of
  the run, then run it for real, and tell them what changed. Afterwards **remind them to delete the secret and the token**: you cannot.
- **Never pick up a feedback item on your own.** A tester's note arrives as a directory `PRs/<branch>/feedback/<noteId>/` committed to a branch ([`docs/feedback-notes.md`](docs/feedback-notes.md#only-a-prompt-starts-work-on-an-item)). A session that did not get
  AppHub's prompt for it, including one that watches or works on that branch, does not fix, answer, delete or comment on it, and does not mention it in a PR comment or a status message: a push, a commit "Add N feedback items" or a PR event is not a request.
  The rule reaches the apps in the managed `CLAUDE.md` block (`sync_apps.py`) and the skill.
- **PR descriptions are generated** from `PRs/<branch>/pr.json` of the app by CI: [`docs/pr-description.md`](docs/pr-description.md).
