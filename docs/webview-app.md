# WebView wrappers (stack `webview`)

A project in [`apps.json`](../apps.json) with `"stack": "webview"` is an **Android app that is one `WebView` around one web page**, and
nothing more: the page is the product, the app is its frame. The Krillion wrapper
([`LukeNeedham/krillion-wrapper`](https://github.com/LukeNeedham/krillion-wrapper)) is the first and the reference;
[`templates/webview/`](../templates/webview) is the scaffold a new one starts from. More are planned, which is why they are a stack
of their own: most of what [the Kotlin Multiplatform apps](app-config.md) (`"stack": "kmp"`) follow is about an app with screens, and
does not apply to a frame around a page.

Nothing is configured per project: every `webview` project follows the standard below, so its callers hold no settings.

## What it is, and what it is not

| | A WebView wrapper |
|---|---|
| Is | One `MainActivity` with a full-screen `WebView` that loads one https URL; its links to the same site stay in the app, others open in the browser; back goes back in the page; the page's cookies and saves stay between launches |
| Has | The debug keystore, the PR build with the APK and AppHub link, releases, the adaptive icon (and the generated `app-icon.png`), a generated README with a screenshot, the wishlist, the Claude skill |
| Does not have | `XPage` / `XPageContent`, Navigation 3, MVVM, Koin, Coil, a Compose theme, the `Root` / `AppNavigation` / `Router` shell, a screenshot package or rendered previews, the conventions check, the shared library |

**If the wish is something the web page can do, it belongs in the web page.** A wrapper that grows screens of its own is not a
wrapper any more: move it to the `kmp` stack, which is a change of `apps.json` and of its code, not a flag.

The Krillion wrapper has more than the standard (a settings sheet, the debug pages of the shared library, an ad blocker, a page
inspector). Those are **its own**: a wrapper may add Compose, Koin or the library when it really needs them, and then follows
[app-conventions.md](app-conventions.md) for what it added. The conventions check does not run on it either way.

## What a project has to be

| | |
|---|---|
| Module, package | `:app`, `com.lukeneedham.<name>` for `namespace` and `applicationId`, debug APK at `app/build/outputs/apk/debug/app-debug.apk` |
| Versions | As [new-app.md](new-app.md#1-the-project): AGP, Kotlin and Gradle of this repo, every dependency in `gradle/libs.versions.toml`, `compileSdk` / `targetSdk` 36, JDK 17 |
| Debug keystore | `app/debug.keystore` committed and used by the `debug` signing config ([new-app.md](new-app.md#2-debug-keystore)) |
| Branch | PRs go to `main` |
| URL | One `https` URL, `WebAppConfig.URL`. A wrapper never loads plain `http` (`network_security_config.xml` forbids cleartext) |
| Icon | An adaptive launcher icon. CI renders `app-icon.png` from it ([app-icon.md](app-icon.md)) |
| README | A handwritten `readme.yml` with **`screenshots: manual`**, and at least one screenshot in `docs/screenshots/`, committed by hand ([readme.md](readme.md)) |
| License | A `LICENSE` file |

**The screenshot.** A wrapper has no `@Preview` to render, so its screenshot is of the page. Take it with Playwright (a phone
viewport, `deviceScaleFactor` 2) and commit it as `docs/screenshots/01-Home.png`; CI never touches `docs/screenshots/` for an app with
`screenshots: manual`. Claude cannot run the app, so this is also what stands in for a screenshot of the app.

## The code

The scaffold is four small files; this is the whole standard.

```
app/src/main/kotlin/com/lukeneedham/<name>/
  WebAppConfig.kt    the URL and the few settings: the one place that makes the app this page's
  WebAppClient.kt    stays on the site's host over https, hands every other link to the browser
  MainActivity.kt    the WebView, full screen: insets, back, saved state, pause and resume
```

- **`WebAppConfig`** is a Kotlin `object` of `const val`s: `URL` and the settings (`KEEP_SCREEN_ON`). The host is taken from the URL, never
  written twice. Orientation, and other things Android wants in the manifest, are manifest attributes.
- **No architecture**: `MainActivity` builds the `WebView` itself. There is no ViewModel because there is no state of the app's own;
  the page's state is the page's, saved and restored by the `WebView` across a rotation (`configChanges` keep the page alive, too).
- **Strings** are in `strings.xml`, the window has the page's background colour (no white flash), and the page is drawn edge to edge
  with the system bars as padding.
- **No offline or error page.** A wrapper shows what the `WebView` shows. A page that needs one adds it in itself.

## What the sync gives it

| What | Where in the project |
|---|---|
| The skill [`webview-conventions`](../skills/webview-conventions/SKILL.md) | `.claude/skills/webview-conventions/` |
| The callers `trigger_on_pull_request.yml` ([`callers/webview/`](../callers/webview), the one that says `stack: webview`), `build_main.yml`, `delete_prereleases.yml`, `release.yml` ([`callers/`](../callers), as for every Android app) | `.github/workflows/` |
| The AppHub id | `app/src/main/assets/apphub-id.txt` |
| The hooks | As [sync.md](sync.md#what-is-synced), without the Kotlin conventions check |
| A block in `CLAUDE.md` | Says the same, and to always give the user the AppHub link |

## The PR flow

[`android_pr.yml`](../.github/workflows/android_pr.yml), as for every Android app ([app-config.md](app-config.md)), with the input
`stack: webview` that the caller sets. The difference is one job: **`conventions` does not run**. It checks Koin modules, ViewModels
and page names, none of which a wrapper has. Everything else does: the debug build, the app icon, the README, the description
generated from `PRs/<branch>/pr.json`, and the auto-merge of the sync PR. The screenshot job has nothing to render, so it is skipped.

## The shared library

Optional. A wrapper that wants the debug pages or the logger adds `common` as [using-the-library.md](using-the-library.md) says, and
[bump-common.md](bump-common.md) then keeps it current like in a `kmp` app (an app without the dependency is skipped, not an error).
The scaffold does not have it: the debug keystore, the logger and the crash pages are more than a frame around a page needs.

## A new project

From *Actions → New App → Run workflow* with `stack` set to `webview`
(or AppHub's New project, once it offers the stack; [create-app.md](create-app.md)): it makes the repo, pushes the first commit (the sync of this stack and
[`templates/webview/`](../templates/webview): the Gradle wrapper, the debug keystore, `WebAppConfig`, the client, the activity, the
manifest, a placeholder icon, a `readme.yml` to fill in) and adds the entry to `apps.json`. What is left is the session on the repo:

1. Set `WebAppConfig.URL` (and the settings), the name in `strings.xml`, the icon, and write `readme.yml`.
2. Take the screenshot of the page into `docs/screenshots/` ([above](#what-a-project-has-to-be)).
3. Open a PR; CI builds the APK; paste the AppHub link.

The scaffold has **not been built by CI before its first project**: the first wrapper made from it is its test, so read the build log
of that PR, and fix the template here when it fails.

To bring an **existing** wrapper (Krillion): change its `stack` in [`apps.json`](../apps.json) to `webview` and run *Sync Apps*. Its
sync PR swaps the skill and the callers; the code stays the project's own.

## Changing the standard

Change the template, the workflow, the caller or the skill here and merge: the sync opens the PRs. When a convention changes, update
this page and [`skills/webview-conventions/SKILL.md`](../skills/webview-conventions/SKILL.md) together.
