# ci-workflows

Shared GitHub Actions workflows for Android projects (Android only for now). A project keeps only thin "caller" workflows;
the real logic lives here, so a fix made once reaches every project.

| Workflow | What it does | Runs when |
|---|---|---|
| [`android_pr.yml`](.github/workflows/android_pr.yml) | **The whole PR flow in one call**: runs the build and the generated PR description while the PR is open and the cleanup of its build releases when it closes | PR opened, pushed to, or closed |
| [`android_pr_build.yml`](.github/workflows/android_pr_build.yml) | *Building block.* Builds the debug APK, publishes it as a pre-release, keeps the generated PR description up to date | PR opened or pushed to |
| [`android_main_build.yml`](.github/workflows/android_main_build.yml) | On every push to **main**, builds the debug APK (kept as the rolling pre-release `main-build`) and renders the previews | Push to main, or by hand, from the caller |
| [`android_release.yml`](.github/workflows/android_release.yml) | Publishes a **permanent, signed release** (tag + APK) | Run by hand, from the caller |
| [`sync_apps.yml`](.github/workflows/sync_apps.yml) | Opens a PR in every app of [`apps.json`](apps.json) that keeps its skill, its callers (the ones of its `stack`: `kmp`, `webview`, `next-js` or `web-toy`) and `CLAUDE.md` block in line with this repo ([docs/sync.md](docs/sync.md)) | Change here, weekly, or by hand |
| [`bump_common.yml`](.github/workflows/bump_common.yml) | Opens (or updates) one auto-merge PR per `kmp` app that bumps `common` to a release, when the update is non-breaking ([docs/bump-common.md](docs/bump-common.md)) | After a Library Release, or by hand |
| [`new_app.yml`](.github/workflows/new_app.yml) | Sets up a new app repo (made by the caller, with its own token): a first commit with a project that builds, the secret and the `apps.json` entry ([docs/create-app.md](docs/create-app.md)) | By hand, or the New app button of AppHub |
| [`delete_prereleases.yml`](.github/workflows/delete_prereleases.yml) | Deletes **all** pre-releases and tags in the repo | Run by hand |

`android_pr.yml` just chooses between the build and the cleanup workflow from the event. It is the
one to call: it owns the input defaults, and the build and cleanup workflows are its building
blocks (the build takes every input as required, with no defaults of its own; the cleanup takes
none). `delete_prereleases.yml` is a separate manual job.

These are [reusable workflows](https://docs.github.com/en/actions/using-workflows/reusing-workflows):
a project calls them with `uses:`.

A matching Gradle script, [`gradle/android-release.gradle`](gradle/android-release.gradle),
reads the app's version from the git tag and sets up release signing. A project applies it by URL
from `main`, like the workflows.

## The shared library

This repo also holds a Kotlin Multiplatform library, [`common/`](common), with the logger, crash
handler and debug pages that the apps share. See **[docs/library.md](docs/library.md)** for what it
does, and **[docs/using-the-library.md](docs/using-the-library.md)** to add it to a new or existing app.

## Consuming apps and the Claude skill

[`apps.json`](apps.json) (see [docs/consuming-apps.md](docs/consuming-apps.md)) lists every project that uses this repo (workflows, library or skill), so "all consuming
apps" is unambiguous. [docs/skill.md](docs/skill.md) explains the Claude skill that carries these
conventions into each app's repo.

## Starting a new app

**See [docs/new-app.md](docs/new-app.md)** for the full checklist: project setup, the committed debug
keystore, these CI workflows, and the standard architecture (single activity, Compose, Navigation 3,
MVVM). Read it first when starting any new app. The repo itself is made by [docs/create-app.md](docs/create-app.md).

## README standard

Every app keeps its README content in a handwritten `readme.yml`; CI renders `README.md` from it in one layout
(icon, name, description, links, getting started as a user and as a developer, license and so on), so the layout is
enforced from here: **[docs/readme.md](docs/readme.md)**, skeleton in [docs/readme-template.yml](docs/readme-template.yml). A website
has the same, with a smaller layout of its own ([skeleton](docs/readme-template-web.yml)).

## Pages

Every page of every app is an `XPage` (gets the ViewModel and the navigation, no UI) plus an `internal`, stateless
`XPageContent` (all the UI, with the previews): **[docs/pages.md](docs/pages.md)**, including how to migrate an existing
app. The activity, `Root` and the navigation around them are in **[docs/app-shell.md](docs/app-shell.md)**, for new apps
and for migrating existing ones. The README screenshots are rendered from them by CI: [docs/screenshots.md](docs/screenshots.md). The generated PR description shows the previews it changed: [docs/previews.md](docs/previews.md).

The architecture and naming rules (Koin modules only wire, no `AndroidViewModel`, no androidx `viewModel()`, acronyms are ordinary words in camel case) and the page, ViewModel, UiState, sheet, preview, top-level function and screenshot rules are all checked by the one `conventions` job of every PR: [docs/conventions-check.md](docs/conventions-check.md).

## Setting up a project

**See [docs/setup.md](docs/setup.md)** for the caller files to copy (they need no editing), how a project's settings
are set in [`apps.json`](apps.json) ([docs/app-config.md](docs/app-config.md)), and how to migrate an existing project.

In short: a project keeps small caller files that own the **triggers** (`on:`) and the **permissions**; the
steps live here, and there are no per-project settings: every project is built the same way. A reusable workflow cannot decide when it
runs, and it can never be granted more permissions than the caller gives it, so those cannot be
moved here.

## Reference

### `android_pr.yml`

**Settings.** The caller has none: every app is built the same way ([docs/app-config.md](docs/app-config.md)), and
the `config` job provides the values to the build. The same job skips the whole run for a PR that does not go to
`main`, and for a PR that changes no Android source file (only `docs/`, `.claude/` or Markdown outside a `src/` folder).

The `app-icon` job renders `app-icon.png` (a 512x512 circle on a transparent background) from the app's
adaptive launcher icon on every PR and commits it to the PR branch when it differs
([app-icon.md](docs/app-icon.md)). The path is fixed, not an input. The `screenshots` and `readme` jobs do the same for
`docs/screenshots/` (rendered by the build job, in the same Gradle run as the APK, and committed by the `screenshots`
job) and `README.md`. Each of the three is a composite action in [`.github/actions/`](.github/actions) that runs the
Python scripts of [`scripts/`](scripts); the jobs of `android_pr.yml` only call them. Each cancels its own older run for the
PR when you push again, so a run that a newer push replaced cannot commit files made from the old code. The commits are made
with the workflow token, so they start no workflow run: an app that requires checks on the head commit of its PRs would
find none on the bot's commit, and a Dependabot PR (read-only token) fails the job when a generated file is out of date.

`closed` has to be among the caller's `pull_request` types: that is the event that triggers the
cleanup. Everything else (`opened`, `reopened`, `synchronize`) runs the build. A manual run
(`workflow_dispatch`) builds.

**What the PR sees.** First a comment with the AppHub link, posted once as soon as the job starts and never
edited (`### 📲 AppHub`, then a link to `https://www.lukeneedham.com/applink/apphub/pr/<id>/<number>`, the PR's
page in the AppHub app). Then one build comment, edited in place as the build progresses, always with the same
layout (a heading with the state's emoji, then a bullet list):

```
### ⏳ Build in progress
- Commit: `be7d718`            (linked to the commit)
- Started: 09/10/2026 12:56:20
- Run: #210                    (linked to the run)
- Previous APK: download ⚠️ stale, does not include this commit

### ✅ Build succeeded
- APK: 📦 Download
- Commit / Built / Run

### ❌ Build failed  /  ### 🚫 Build cancelled
- Commit / Started / Run / Previous APK (stale)
```

- The comment switches to "in progress" as the first step of the job, before the build starts. The
  previous APK link is kept, flagged stale, so reviewers still have something to install.
- If a build fails, or is cancelled by hand, the comment says so instead of claiming it is still
  running.
- A newer push to the same PR **cancels** the running build (see [Concurrency](#things-to-know)).
- On a manual run (`workflow_dispatch`) there is no PR, so nothing is commented. The release is
  still created.

**What is published.** A pre-release tagged `<branch>-<run number>-<attempt>` (the branch is
lower-cased and anything other than letters, digits, `.`, `_`, `-` becomes `-`), with the APK as its
asset. The APK link in the comment points at that asset.

**What the cleanup does.** Whenever the PR closes, merged or not, it finds that PR's releases by the
tag scheme above and deletes them with their tags. This is not configurable. It only touches **pre-releases**, so real releases are never
deleted. Builds from a manual run have no PR, so nothing ever cleans them up; use
`delete_prereleases.yml` for those.

### `android_main_build.yml`

On every push to `main` (and by hand, from the *Actions* tab) it builds the debug APK and renders every `@Preview`, and publishes both:

- **The APK** as the asset `app-debug.apk` of the rolling pre-release `main-build`, replaced by every run, so there is always an
  up-to-date main APK to test: this is what AppHub offers as the main build. The release notes start with a `commit: <sha>`
  line and the tag `main-build` is moved to that commit. Release assets, unlike artifacts, need no token to download.
- **The previews** as the assets of the pre-release `previews-main`, which PRs compare theirs with ([docs/previews.md](docs/previews.md)).

No inputs: every app is built the same way ([docs/app-config.md](docs/app-config.md)).

- **The caller is `build_main.yml`** ([`callers/build_main.yml`](callers/build_main.yml)). It needs `contents: write` and
  `pull-requests: write` (the previews comment on the open PRs).
- **Independent halves.** A failing preview does not stop the APK from being published, nor the other way round; the run still
  fails if either failed.
- **One build at a time.** A second run on the same branch cancels the first: only the newest main is of interest.
- Runs on the default branch write the Gradle cache that PR builds read.

### `android_release.yml`

Publishes a permanent release from a manual run. Inputs: `version` (required, `major.minor.patch`,
used as the tag with no `v`) and `notes` (empty lists the merged PRs). The build settings are the standard
([docs/app-config.md](docs/app-config.md)); the asset is named after the repository, e.g. `Android-Dock.apk`. Secrets: `RELEASE_KEYSTORE_BASE64`,
`RELEASE_KEYSTORE_PASSWORD`, `RELEASE_KEY_ALIAS`, `RELEASE_KEY_PASSWORD`; pass them with
`secrets: inherit`.

It tags the commit first (the Gradle script reads the version from the tag), builds the signed
release APK, checks the signature with `apksigner`, and publishes a normal release marked latest,
titled `<version>`. If a later step fails, the tag is removed again. Releases are not
pre-releases, so the PR cleanup and `delete_prereleases.yml` never touch them, and
`https://github.com/<owner>/<repo>/releases/latest/download/<asset>` is a fixed link to the newest.

### `gradle/android-release.gradle`

A Groovy script plugin for the app module (Groovy because a Kotlin script applied by URL cannot see the Android Gradle Plugin's types). It sets `versionName` and `versionCode` from the git tags (a
tagged commit gives its tag; otherwise `git describe`, e.g. `0.3.0-5-gabc1234`, or `0.0.0-dev`
where no tags are fetched, as on the shallow PR builds; the code is `major*10000 + minor*100 +
patch` of the nearest tag, 1 with none) and configures the `release` signing config from the
`RELEASE_KEYSTORE_FILE`, `RELEASE_KEYSTORE_PASSWORD`, `RELEASE_KEY_ALIAS` and `RELEASE_KEY_PASSWORD`
environment variables when they are set. Without them the release APK is left unsigned.

### `delete_prereleases.yml`

Deletes every pre-release and its tag in the repository, whatever created it, and leaves full
releases alone. Use it to clear old builds from before the automatic cleanup existed, or builds
from manual runs.

## Things to know

- **Permissions.** `contents: write` and (for the build) `pull-requests: write` must be granted in
  the **caller**. If the shared workflow needs more than the caller allows, the run fails at start.
- **Access.** The calling repo must be allowed to use this repo's workflows: automatic if this repo
  is public; if it is private, enable *Settings → Actions → General → Access*.
- **Pull requests from forks** get a read-only token, so publishing the release and commenting
  fail. The shared workflows do not work around that.
- **Concurrency.** The build job cancels the in-progress build for the same PR when a new push
  arrives, so an older build can never finish last and overwrite the newer build's comment. A run
  cancelled this way stays silent; one cancelled by hand reports "cancelled". Builds for different
  PRs do not affect each other. The cleanup shares the same group, so closing a PR also cancels a
  build still running for it; otherwise that build could publish a release after the cleanup ran.
- **Check names.** Through `android_pr.yml` the jobs show up in PR checks as `android / build / build`
  (caller job / wrapper job / build job) instead of `build / build`. If branch protection requires a
  specific check name, update it after switching.
- **Input defaults.** They are defined once, in `android_pr.yml`. The build workflow takes every
  input as required, so calling it directly means passing all of them.
- **Gradle caching.** The build uses `gradle/actions/setup-gradle` and `--build-cache`, so build
  outputs are cached as well as dependencies. Runs for a PR into the default branch only read the
  cache; it is written by runs on the default branch, such as a manual run there. If nothing runs on
  the default branch, the cache stays empty and builds are not sped up.
- **Versions.** `@main` always runs the latest version, so a fix here reaches every project
  immediately, and so does a mistake. To get stability, call a tag (`@v1`) instead and move the tag
  forward deliberately.
- **Status checks in expressions.** `success()`, `failure()`, `cancelled()` and `always()` only work
  in `if:`. Use `job.status` anywhere else (for example inside a step's `with:`), otherwise GitHub
  rejects the whole workflow and every caller fails at start with no jobs.

## Changing these workflows

Changes to `main` affect every project at once, so:

1. Make the change on a branch and open a PR.
2. To try it before merging, point a test PR in a consuming repo at the branch
   (`...android_pr_build.yml@my-branch`), then switch it back to `@main`. A composite action that a workflow calls
   (`.github/actions/...@main`) has its own `@main` in the workflow: point it at the branch too while you try it.
3. Merge, then watch the next real run in a consuming repo.

When a consuming project's CI behaves oddly, the project's own caller files are usually fine; look
here first.
