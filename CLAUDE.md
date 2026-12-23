# Instructions for Claude

- **Starting a new app or project**: before creating anything, read
  [`docs/new-app.md`](docs/new-app.md) and follow it. It covers the project setup, the committed debug
  keystore, the CI workflows and the standard architecture. **It is for the `kmp` stack**; the other kinds of project have a page
  of their own, which you read instead: an Android app that is only a `WebView` around a web page is [`docs/webview-app.md`](docs/webview-app.md)
  (`webview`), a disposable web app is [`docs/web-toy-app.md`](docs/web-toy-app.md) (`web-toy`), a real website is
  [`docs/next-js-app.md`](docs/next-js-app.md) (`next-js`). Ask which kind it is if the request does not say.
- This repo is the shared home for the CI workflows and the `common` library. Docs live in `docs/`.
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
- **PR descriptions are generated** from `PRs/<branch>/pr.json` of the app by CI: [`docs/pr-description.md`](docs/pr-description.md).
