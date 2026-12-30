# Consuming apps

Every project that consumes this repo: the shared **workflows**, the **library** (`common/`) and the Claude **skill**.
A `kmp` app uses all three; a `webview` wrapper uses all three (the library for its ad-blocking `WebViewClient`); a `next-js` or `web-toy` project uses the workflows and the skill, not the library. **When the user says "all consuming apps" or "all my apps", these
are meant**, and "update all consuming apps to the latest library version" is every app in the list.

**The list is [`apps.json`](../apps.json)**, which the [sync](sync.md) also reads: one entry per project, its `name`, its
`repo`, its `id` ([below](#the-apphub-id)) and its `stack`, which is always written out, with no default: `kmp` (Kotlin Multiplatform: an Android app that also
builds for iOS and the web), `webview` (an Android app that is one `WebView` around a web page, [webview-app.md](webview-app.md)), `next-js` (a website only, [next-js-app.md](next-js-app.md)) or `web-toy` (a disposable web app with no architecture, [web-toy-app.md](web-toy-app.md)). A `blank` entry is only a repo with a README ([create-app.md](create-app.md)): it consumes nothing. A `next-js` entry can also have a
`productionUrl`, the address of its production deployment (`https://lukeneedham.com`): AppHub's pill for the website opens it, and nothing
else reads it. It is optional, because a new website has no domain yet: add it when it has one. Nothing else is configured per
project ([app-config.md](app-config.md)): every project of a stack gets that stack's workflow callers and skill by the sync.

Exactly one entry has `"libraryPreview": true`: the **guinea pig** (Bar) whose draft PRs try the pre-releases of the library ([library-prereleases.md](library-prereleases.md)). It is the only other setting an entry can have, it is written here and nowhere else, and `sync_apps.load_apps` refuses a file with none or two.

Every app in this list must have `app-icon.png` at its repo root ([app-icon.md](app-icon.md)); the app hub
reads the icons from these repos. Every app also has a handwritten `readme.yml`, from which CI generates its `README.md` ([readme.md](readme.md)).

## The AppHub id

Every entry has an `id`: a short, stable slug (`android-dock`, lowercase letters, digits and single hyphens, unique) that names
the app in AppHub, `https://www.lukeneedham.com/applink/apphub/app/<id>`. It is independent of the repo name and the package name, so
renaming either never breaks a link. Choose it once and never change it; it defaults to the lowercased repo name for a new app.
AppHub reads `apps.json` to resolve it. For a `kmp` or `webview` app the [sync](sync.md) also writes it into the app as the asset
`apphub-id.txt` (`app/src/androidMain/assets/`, or `app/src/main/assets/` in an app without that source set), which the library's
debug page reads for its "Open in AppHub" button. Pull request links use it too: `/applink/apphub/pr/<id>/<number>`, and so does every other AppHub link: **a link is always built from the id, never from the repo name**, which AppHub no longer opens. A repo that is not in `apps.json` has no id, so the PR build fails at the "Find the AppHub id" step until it is added.

## Keeping this list complete

**Whenever a project starts consuming this repo in any way (workflows, library or skill), add it here
in the same change, or tell the user to**: add its entry to `apps.json`, with its id and its stack. That includes a new app (see
[new-app.md](new-app.md)). Remove an entry only when the project stops consuming everything. When its repo is deleted, the entry is removed by CI, not by hand ([remove-app.md](remove-app.md)).

## "Update all consuming apps to the latest library version"

Claude follows the skill [`.claude/skills/update-apps-common`](../.claude/skills/update-apps-common/SKILL.md) for this (and for the release itself): it holds the steps in order, with the ones that do not work in a cloud session already left out. What follows is the rule it implements.

A non-breaking release (`patch` or `minor`, from `1.0.0`) already updated the apps, by auto-merge PRs ([bump-common.md](bump-common.md)):
check that they merged, and do the rest only for the apps that did not, or for a **major** release. For each `kmp` app in `apps.json` (a `next-js` or `web-toy` project has no `common`), on a branch, set `common` in `gradle/libs.versions.toml` to the latest
`common-<version>` release of this repo (see [library.md](library.md#releasing)), make any change the
release notes need, and open a PR. Paste each PR's AppHub link into the chat as soon as the PR is open.
