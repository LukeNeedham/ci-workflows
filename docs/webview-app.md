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
| Has | The shared library (the logger, the crash handler and the **ad-blocking `WebViewClient`**), the debug keystore, the PR build with the APK and AppHub link, releases, the adaptive icon (and the generated `app-icon.png`), a generated README with a screenshot, the wishlist, the Claude skill |
| Does not have | `XPage` / `XPageContent`, Navigation 3, MVVM, Koin, Coil, a Compose theme, the `Root` / `AppNavigation` / `Router` shell, a screenshot package or rendered previews, the conventions check |

**If the wish is something the web page can do, it belongs in the web page.** A wrapper that grows screens of its own is not a
wrapper any more: move it to the `kmp` stack, which is a change of `apps.json` and of its code, not a flag.

A wrapper has **Compose for one reason**: the library's debug pages (logs, crashes, network) are Compose, and `WebViewScreen` draws them over
the page in debug builds. The app itself writes no Compose. Koin, navigation and a theme are not in it: a wrapper may add them when it really
needs them, and then follows [app-conventions.md](app-conventions.md) for what it added. The conventions check does not run on it either way.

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

The scaffold is three small files; this is the whole standard.

```
app/src/main/kotlin/com/lukeneedham/<name>/
  WebAppConfig.kt    the URL and the few settings: the one place that makes the app this page's
  App.kt             DebugKit.init, first, so the logger and the crash handler are there
  MainActivity.kt    a WebViewHost, full screen: insets, back, saved state, pause and resume
```

- **`WebAppConfig`** is a Kotlin `object` of `const val`s: `URL`, the settings (`KEEP_SCREEN_ON`) and `SITE_CSS` (the CSS rules of this site for
  the ad blocker, empty at first). The host is taken from the URL, never written twice. Orientation, and other things Android wants in the
  manifest, are manifest attributes.
- **`WebViewHost`** is the `WebView` of **every wrapper**, and it is the shared library's, not the app's
  ([`common/.../webview/`](../common/src/androidMain/kotlin/com/lukeneedham/common/webview)). It makes the `WebView` with the standard settings
  (`applyAppSettings`: scripts, DOM storage, audio without a tap, no file access, no zoom), gives it the `AdBlockingWebViewClient`, puts a
  retry screen over it when the page does not load (the app passes the two strings and the colours), keeps the cookies (flushed on pause),
  handles Back (`handleBack`: the inspector, then the page's history), and keeps the activity out of the `WebView` (a `MutableContextWrapper`:
  `attach` and `detach`). It reports its `state` (`errorShown`, `canGoBack`, `inspectorOpen`) to `onStateChanged`, for an app that draws more
  than the page. In a debug build (`debug = true`) it also has the Eruda inspector (`toggleInspector`, fetched when first used, so no app carries
  its 450 KB), `LayoutReport` (`showLayoutReport`) and Chrome's remote debugging. `view` is what the app draws.
- **`WebViewScreen`** is the screen of **every wrapper**, also the library's: `setContent { WebViewScreen(host) }`. It draws `host.view` clear of the
  system bars and the keyboard, follows the activity's lifecycle and Back (the sheet, the debug pages, the inspector, then the page's history,
  then the app), and, **only when the host is made with `debug = true`**, a debug button over the page. The button opens a sheet with the
  library's debug pages (`DebugPage` and the logs, crashes and network pages, drawn over the page, which keeps running under them), the
  inspector and the layout report. Release builds draw the page and nothing else. The debug pages take the app's colours as `theme`
  (a `DebugTheme`); `layoutSelectors` and `layoutScript` add a site's own values to the layout report.
  **The button is the app's, and the library has none of its own**: `debugButton` is a required argument of `WebViewScreen`, a
  `@Composable BoxScope.(onClick) -> Unit` that draws the whole button (look, size, icon and position, with `Modifier.align(...)` and padding
  over the page, clear of the system bars). The library only decides what a click does, and hands it over as `onClick`. Every wrapper has its
  own `DebugButton.kt` (`AppDebugButton`; the scaffold has a small translucent gear in the top left corner to start from), put where the page has
  nothing or over a quiet part of its header; say in a comment which part of the page it is placed against, as the offsets are tuned to one phone.
- **`AdBlockingWebViewClient`** is its `WebViewClient`. It keeps the pages of the URL's host (and
  its subdomains), over https, in the app; opens every other link in the browser; answers requests to known ad hosts with nothing
  (`AdBlocker.isAdHost`); injects the script that hides the usual ad containers and any empty bar left at the bottom where an ad slot was
  (`AdBlocker.hideAdsScript(siteCss)`); and reports page started and finished, a failed main frame (logged) and the history for Back. A wrapper
  does not copy it or the host list: **a new ad network is added once, in the library**, and every wrapper gets it with the next `common`
  bump. What is specific to one site (the selectors of its own ad slots, a layout that reserves room for them) is its `SITE_CSS`.
- **No architecture**: `MainActivity` makes the `WebViewHost` and gives it to `WebViewScreen`. There is no ViewModel because there is no state of the app's own;
  the page's state is the page's, saved and restored by the `WebView` across a rotation (`configChanges` keep the page alive, too).
  An app that grows its own screens keeps the host in a ViewModel, so that the page keeps running under them, and draws it with
  `WebViewScreen` or `AndroidView(host.view)`.
- **Strings** are in `strings.xml`, the window has the page's background colour (no white flash), and the page is drawn edge to edge
  with the system bars as padding.
- **The error page is the host's**: "could not be loaded" and a Retry button, in the colours and strings the app passes. A wrapper adds no offline page.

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

**Every wrapper uses it**, for the ad-blocking client above and for the logger and crash handler (`App` calls `DebugKit.init` first, as in
[using-the-library.md](using-the-library.md)). The scaffold has the dependency in the version catalog and the repository in
`settings.gradle.kts`, and [bump-common.md](bump-common.md) keeps it current by auto-merge PRs like in a `kmp` app. The debug pages
(`DebugButton`, logs, crashes) are optional, as in every app: a wrapper that wants them adds a Compose settings screen of its own, as the
Krillion wrapper has.

## A new project

From *Actions → New App → Run workflow* with `stack` set to `webview`
(or AppHub's New project, once it offers the stack; [create-app.md](create-app.md)): it makes the repo, pushes the first commit (the sync of this stack and
[`templates/webview/`](../templates/webview): the Gradle wrapper, the debug keystore, the latest `common`, `WebAppConfig`, `App`, the activity, the
manifest, a placeholder icon, a `readme.yml` to fill in) and adds the entry to `apps.json`. What is left is the session on the repo:

1. Set `WebAppConfig.URL` (and the settings), the name in `strings.xml`, the icon, and write `readme.yml`.
2. Take the screenshot of the page into `docs/screenshots/` ([above](#what-a-project-has-to-be)).
3. Open a PR; CI builds the APK; paste the AppHub link.

The scaffold has **not been built by CI before its first project**: the first wrapper made from it is its test, so read the build log
of that PR, and fix the template here when it fails.

To bring an **existing** wrapper (Krillion): change its `stack` in [`apps.json`](../apps.json) to `webview` and run *Sync Apps*. Its
sync PR swaps the skill and the callers; the code stays the project's own, until it is moved onto the library's client: delete its own
`AdBlocker`, `WebViewClient`, WebView settings, retry handling and inspector, and use `WebViewHost` (or, if it must make the `WebView` itself,
`applyAppSettings` and `AdBlockingWebViewClient`), with the selectors of its own slots as `siteCss`.
That needs a `common` version that has the client (the first release after it was added).

## Changing the standard

Change the template, the workflow, the caller or the skill here and merge: the sync opens the PRs. When a convention changes, update
this page and [`skills/webview-conventions/SKILL.md`](../skills/webview-conventions/SKILL.md) together.
