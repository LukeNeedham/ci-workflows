# The shared library (`common/`)

A Kotlin Multiplatform library (Android, iOS, web/wasm) holding the logger and crash handler that every app
uses, and the optional debug pages, so they are written once instead of copied between apps.

| Part | What it does |
|---|---|
| `Logger` | Logs to Logcat/the console **and** to a file on disk, so logs persist across restarts and crashes |
| Crash handler | Catches every uncaught exception, writes it to disk with the last 50 log lines, then lets the app crash as normal |
| `LogsPage`, `CrashesPage` | Read the saved logs and crashes back. On the logs page, long press a line and drag to select whole lines (a tap then moves the end), and Copy copies them (or every line shown when none is selected); there is no text selection over the list, which crashed. Crash text is selectable |
| `NetworkPage`, `NetworkLog` | Every HTTP call the app made since it started (method, URL, status, duration, request and response headers and bodies), newest first, each an expandable card. Kept in memory only (never written to disk, as headers and bodies can hold tokens), the newest 100 calls, bodies cut at 100,000 characters, and only recorded in debug builds. On Android an OkHttp interceptor, `NetworkLogInterceptor`, fills it (add it to the OkHttp client, or to the `engine { }` of a Ktor client on the OkHttp engine); other clients call `DebugKit.networkLog.record(NetworkEntry(...))` |
| `WebViewHost`, `applyAppSettings`, `LayoutReport` (Android only) | The `WebView` of every WebView wrapper app ([webview-app.md](webview-app.md)): the standard settings, the `AdBlockingWebViewClient`, a retry screen, cookies, Back, and in debug builds the Eruda inspector and the layout report. Views only |
| `WebViewScreen` (Android only) | The Compose screen of a wrapper: draws the host's page, and in debug builds a debug button with a sheet that opens the debug pages (logs, crashes, network), the inspector and the layout report. The button is the app's: its look, size, icon and position are the required `debugButton` slot, and the library has no button of its own; only what a click does is the library's. `setContent { WebViewScreen(host) }` is a wrapper's whole UI |
| `AdBlockingWebViewClient`, `AdBlocker` (Android only) | The `WebViewClient` of every WebView wrapper app ([webview-app.md](webview-app.md)): keeps the site's pages in the app, opens other links in the browser, answers requests to known ad hosts with nothing and hides the usual ad containers and the empty bar left by a blocked slot. A site's own ad slots are the `siteCss` the app passes. A new ad host is added here once for every wrapper |
| `StaticTag`, `TagGroup`, `Modifier.testTag(StaticTag)` | The test tags of the UI tests ([ui-tests.md](ui-tests.md#tags)): a tag has a unique value and a description, which is the caption of the demo video. An `object XPageTags : TagGroup()` next to each page makes them |
| `common-uitest` (a second artifact, `com.lukeneedham:common-uitest`, same version) | The test API of the apps' Compose UI tests on an emulator: `UiTestRule`, the scenario DSL, `Routine`, `ExternalTags` ([ui-tests.md](ui-tests.md)). An app uses it as `androidTestImplementation(libs.common.uitest)`; its test libraries never reach `common` or the app's main code. Released with `common` in the same run |
| `DebugPage` | The library's own debug page: the app's package and current version (the application id and version name and code on Android, the bundle id and version on iOS, the page host on web), debug settings (animation speed, saved), an "Open in AppHub" button (with the AppHub icon, a copy of AppHub's `app-icon.png` that must be replaced when that changes: [app-icon.md](app-icon.md#the-apphub-icon-in-the-library)) (the app's AppHub page, `https://www.lukeneedham.com/applink/apphub/app/<id>`; the app's AppHub `id` comes from `apps.json` and is written into the app by the sync as the asset `apphub-id.txt`, so there is nothing to configure, and the button is hidden without it; see [consuming-apps.md](consuming-apps.md#the-apphub-id)) and links to the logs, crashes and network pages. It shows only those; an app's own debug tools go on the app's own debug page, which links to this one |
| `DebugButton` | A button that opens the debug page. Shows nothing unless debugging is enabled. Placed on the app's settings page, never as a floating button over the main page |
| Animation speed | A debug setting (0.25x to 2x), saved to disk, that scales every animation duration |
| `navForwardTransition()`, `navBackTransition()`, `navPredictiveBackTransition()` | The page transition of every app: a slide (new page in from the right, the old one a third of the width to the left; back is the reverse), 300 ms, scaled by the animation speed. Passed to the `NavDisplay`'s `transitionSpec`, `popTransitionSpec` and `predictivePopTransitionSpec`; generic in the scope type, so the library has no navigation dependency. Never a fade |
| `DebugRoot` | The one composable that every app wraps its whole UI in, once, at its root, inside its theme. It provides every debug setting to the UI as composition locals (`LocalAnimationSpeed`, ...) and the `DebugTheme` the pages are drawn with (it calls `ProvideDebugSettings`, which an app does not call itself), and in a debug build **that AppHub installed** (the installer of the app is the package of AppHub's provider; a debug build run from the IDE shows only the content) it shows what is being tested on every page: the title of the PR and a button that opens the PR in AppHub (`https://www.lukeneedham.com/applink/apphub/pr/<id>/<number>`), opened in AppHub's own task, never inside the tested app's: on Android a `FLAG_ACTIVITY_NEW_TASK` start, so the tested app is left unchanged and an existing AppHub task is reused; every AppHub button of the library uses `rememberAppHubOpener`, never `LocalUriHandler`). The title (the branch where there is none) and number are the asset `pr-info.json` (`{"number": 42, "branch": "…", "title": "…"}`), written by the PR build before it builds the APK ([`scripts/pr_info.py`](../scripts/pr_info.py)), the id is `apphub-id.txt`. Without a PR it says "main" and the button opens the app's AppHub page (`https://www.lukeneedham.com/applink/apphub/app/<id>`); without an id there is no button. A release build, or a debug build AppHub did not install, shows only the content. **How the information is shown is not part of the API** (today a 50 dp bar above the content; it may become a floating button), so an app never relies on its size or place |
| Feedback notes | In a debug build the debug bar has a Notes button that turns the bar (same height) into the note's text field and icon buttons, with a components sheet that opens from the top and a select mode bar; the draft is kept in memory when the tester leaves writing (the app is not resized by the keyboard while it is typed in). The tester writes a note, adds components with select mode, and Save keeps it in a local queue until AppHub's provider accepts it (contract: [feedback-notes.md](feedback-notes.md)). Android only. The note says which screen it was written on if the app calls `ReportCurrentRoute(name)` once per screen in its `Router`; without it the route is `unknown` |
| `ProvideDebugSettings` | What `DebugRoot` provides the settings with. Still public so an app that has not moved to `DebugRoot` keeps working; new code calls `DebugRoot` |
| `DebugTheme` | The colours and font family of the library's pages and button, passed by the app to `DebugRoot`. The library uses no Material and reads no app theme |

There is no Room, DataStore or navigation library inside it: it keeps plain files (`localStorage`
on the web), and the pages do not navigate by themselves, so any app can adopt it.

## Using it in an app

**See [using-the-library.md](using-the-library.md)** for the step-by-step: adding it to a new app and
to an existing one, wiring the pages into the app's navigation (Navigation 3, Voyager or anything
else), removing the old logger and crash handler, and a checklist to verify it works.

**Every app uses the library**: add the repository, add the dependency, call `DebugKit.init(...)` once and
early, and log with `Logger.i(...)`, `Logger.e(...)` and so on. The debug pages are optional: an app that shows
them also wraps the UI in `DebugRoot`, puts a `DebugButton` on a settings page and adds the three
pages to the navigation.

## How the pieces work

- **Files.** Logs are one JSON object per line in `log.jsonl`; when the file passes 512,000 characters
  its oldest half is dropped. Crashes are in `crashes.jsonl` (newest 20). Debug settings are in
  `debug_settings.json`. On Android they live in `filesDir/common`, on iOS in Application Support,
  on the web in `localStorage` under keys starting `common:`.
- **The logger is a no-op until `DebugKit.init` runs.** `Logger` writes to a sink that does nothing and
  needs nothing (no application context, no `android.util.Log`, no files), and `DebugKit.init` swaps in
  the real one. So code that runs without the app having started, such as plain JVM unit tests,
  can call `Logger` freely: the calls are dropped and the Logs page is empty. The cost is that
  anything logged before `init` is lost, so call it first thing in `Application.onCreate`.
- **Storage without an application context.** In a running app the context is set before
  `Application.onCreate`. Where `init` runs without it (a Robolectric test that starts the app's
  `Application`, say) the file store keeps things in memory until the context is known, so that
  does not throw either.
- **Logging is synchronous.** Each call appends to the file on the calling thread. That is fine for
  a debug log; do not log inside a tight loop.
- **The crash handler** chains to the handler that was installed before it, so Android's own crash
  dialog and any other crash reporter still run. On iOS it uses Kotlin's unhandled-exception hook
  (a Kotlin exception never reaches `NSSetUncaughtExceptionHandler`) plus that handler for
  Objective-C exceptions. On the web it listens for `error` and `unhandledrejection` events and does
  not stop them, so the browser still reports them.
- **Not covered:** native crashes and ANRs on Android (`ApplicationExitInfo` could add them), and
  sharing logs as a file.

## The public API is small and deliberate

Everything in `common/` is **`internal` unless an app has to call it**. A public class, function or property is a promise to every app: changing its shape (a new field on a data class, a new parameter, a renamed member) is a breaking change and
CI releases it as a `major` ([library-auto-release.md](library-auto-release.md)), which stops the apps from updating by themselves. Internal code can change shape in any release.

- **Models, state holders, stores, mappers and every helper are `internal`**, including the feedback notes' `Note`, `NoteComponent`, `NoteBounds`, `NoteStatus`, `NoteDevice` and `SelectedComponent`. A type that a public function takes or returns has to be public, so keep
  public functions to simple parameters and results.
- **The compiler enforces it**: `common/build.gradle.kts` turns on Kotlin's `explicitApi()`, so a declaration with no `public` or `internal` is a compile error and nothing becomes public by accident. A public function or property
  also has to name its type. Write `internal` first and `public` only for what an app calls.
- What apps use today is small: `TagGroup`, `StaticTag`, `DynamicTag` and the `testTag(StaticTag)` overload (the only public additions for UI tests; the rest of that is in `common-uitest`), `DebugKit` and `DebugKitConfig`, `Logger` (`d`, `i`, `w`, `e`) and `LogLevel`, `DebugRoot`, `DebugPage`, `DebugButton`, `DebugTheme`, the `LogsPage`, `CrashesPage` and `NetworkPage`,
  `LocalAnimationSpeed` with `scale`, the navigation transitions, `NetworkLogInterceptor` (and `NetworkLog` and `NetworkEntry`, for a client on another engine, [using-the-library.md](using-the-library.md)), and the web view pieces. The log, crash and
  settings models (`LogEntry`, `CrashEntry`, `DebugSettings`, `AppliedDebugSettings`) and the readers of them (`Logger.entries()`, `DebugKit.crashes()`, ...) are `internal`.
- The public declarations are in several packages (`debug`, `ui`, `logger`, `network`, `crash`, `webview` and the root). Gathering them in **one package made for it** would be tidier, and is a breaking change of its own for every app's imports, so it is
  done once, on purpose, not as a side effect of another change. A public `data class` is the fragile kind (a new field changes its constructor and `copy`): prefer a class with defaults, or keep it `internal`.
  every app's imports, so it is done once, on purpose, not as a side effect of another change.
- Before a PR that touches `common/` is opened, ask whether each new declaration has to be public. The **Library API** check of the PR shows the release the merge will make; a `major` that nobody meant is a declaration that should have been `internal`.

## Trying a change before it is released

You cannot build an app from a library PR, and you do not have to. Every PR that changes `common/` or `common-uitest/` publishes a pre-release and opens a **draft PR in the guinea-pig app** (Bar), which builds it: unit tests, the APK, every preview and the demos of its UI tests, in AppHub
([library-prereleases.md](library-prereleases.md)). A Claude session on the library PR **follows that draft by itself** ([`library-preview-fix`](../.claude/skills/library-preview-fix/SKILL.md)): it waits for the sticky comment on the PR, attaches the app, watches the draft until its CI has finished, checks that
it is green and that the previews and demos show what the change should do, and fixes the app on the draft's branch when it is red. That is how a library change is tested; the PR here shows no app change on purpose.

## Releasing

**A merge to `main` that changes the library is released by CI**, with the kind worked out from the public API ([library-auto-release.md](library-auto-release.md)). To release by hand instead, run **Library Release** (Actions tab) and choose `patch`, `minor` or `major` ([semver](bump-common.md#versions)). It
tests, publishes the artifacts to the `gh-pages` branch, and creates the release `common-<version>`; for a
non-breaking release it then opens the [auto-merge PRs that bump the apps](bump-common.md). Pull requests that
touch `common/` are checked by **Library CI**. A published version cannot be overwritten.

**Before it is released**, a PR that changes the library is tried in an app: every push publishes a pre-release (`<next minor>-pr<N>.<build>`) and moves a draft PR in the guinea-pig app to it, which builds the APK ([library-prereleases.md](library-prereleases.md)). Pre-releases live in the same `maven/` folder and are deleted when the PR closes.

One-time setup: Settings > Pages > Source "Deploy from a branch", branch `gh-pages`, folder `/ (root)`.
The first release creates the branch.

### Releases run on Ubuntu

Every workflow of this repo runs on `ubuntu-latest`, **Library Release** included: no job needs a Mac. The iOS targets of the library
(`iosArm64`, `iosSimulatorArm64`, `iosX64`) are compiled to `.klib` files, and Kotlin can do that on Linux as long as the library has no
cinterop or CocoaPods dependency (this one has none; `platform.Foundation` comes with the compiler). So a release published from Ubuntu has the
same files as one from a Mac: `common-2.1.0` (Mac) and `common-2.2.2` (Ubuntu) have the same set, and **Library CI** compiles all three iOS targets
on every PR. Kotlin's general advice to publish from a Mac is for libraries that do depend on Xcode. A Mac runner was used at first, and it was
often not available, so the release job was cancelled after 15 minutes.

What does need a Mac is *linking* an iOS app (an `.ipa`, a framework, a simulator run), and no CI job does that. Nothing runs the library's iOS
tests either. If either is added, that job is the one to put on `macos-latest`, and the library needs a Mac again only if it gains a cinterop or CocoaPods
dependency.

### Why not use the release assets as the repository?

A Kotlin Multiplatform library publishes one set of files per target (`common`, `common-android`,
`common-iosarm64`, `common-wasm-js`, ...), and Gradle's module metadata finds them by relative paths like
`../../common-android/0.1.0/common-android-0.1.0.module`. A GitHub release is a flat list of files, so
those paths cannot resolve. A static Maven repository on GitHub Pages has the folder layout Gradle
expects, needs no login (unlike GitHub Packages), and is free. Publishing to Maven Central later
needs only a change of repository.
