# Using the shared library in an app

How to add [`common/`](../common) (logger, crash handler, logs/crashes/debug pages, debug button,
animation speed) to a **new** app and to an **existing** one. What the library is and how it works
is in [library.md](library.md); this page is the step-by-step.

- [Before you start](#before-you-start)
- [The steps, in short](#the-steps-in-short)
- [A new app](#a-new-app)
- [An existing app](#an-existing-app)
- [Wrap the UI in `DebugRoot`](#wrap-the-ui-in-debugroot) (optional)
- [Notes in a debug build](#notes-in-a-debug-build)
- [Wiring the pages into your navigation](#wiring-the-pages-into-your-navigation)
- [Turning it off in release builds](#turning-it-off-in-release-builds)
- [Check that it works](#check-that-it-works)
- [Updating the library](#updating-the-library)
- [Troubleshooting](#troubleshooting)

## Before you start

| Needs | Why |
|---|---|
| A published version of the library | Run **Library Release** once (see [library.md](library.md#releasing)) and turn on GitHub Pages for the `gh-pages` branch. The examples below use `0.1.0`: use the version you released |
| Jetpack Compose | The pages are composables. A View-based app cannot show them. The pages use no Material theme and read no app theme: the app passes its own colours and typeface in as a `DebugTheme` ([below](#the-theme-of-the-pages)) |
| Android `minSdk` 23 or higher | Jetpack Compose 1.10, which the library is built on, needs 23; the library's own code needs less. A lower app `minSdk` fails the manifest merge |
| Kotlin 2.2 or newer | The library is compiled with 2.2.21, and a compiler more than a minor version older may not be able to read it. This matters most for Kotlin Multiplatform apps and their klibs |
| `compileSdk` 36 | The library is built against 36 and brings Compose 1.10. If AGP stops with a `checkAarMetadata` error, raise `compileSdk` to the number it names |

The library brings its own Compose Multiplatform 1.10 (foundation, no Material). If your app is on an older
Compose, Gradle upgrades it to match, so test the app's screens after adding the library.

## The steps, in short

**Every app uses the library**, Compose or not. What every app does:

1. **Add the repository** to `settings.gradle.kts`.
2. **Add the dependency** to the app module.
3. **Call `DebugKit.init(...)` once, as early as possible** (before anything can crash or log).
4. **Use `Logger`** instead of `Log`/`println`, and log the failures the app catches instead of swallowing them.

That gives every app the logger and the crash handler. **The debug pages are optional**; an app that wants them also does:

5. **Wrap the UI in `DebugRoot`**, and place a `DebugButton` on a settings page ([Wrap the UI](#wrap-the-ui-in-debugroot), [A settings page](#a-settings-page)).
6. **Add the pages** (`DebugPage`, `LogsPage`, `CrashesPage`, and `NetworkPage` if the app makes network calls) to your navigation.

## A new app

### 1. The repository and the dependency

`settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
        maven("https://lukeneedham.github.io/ci-workflows/maven") {
            content { includeGroup("com.lukeneedham") }   // only ask it for this library
        }
    }
}
```

`gradle/libs.versions.toml`:

```toml
[versions]
common = "0.1.0"

[libraries]
common = { module = "com.lukeneedham:common", version.ref = "common" }
```

### 2a. A plain Android app

In `app/build.gradle.kts`:

```kotlin
android {
    compileSdk = 36
    defaultConfig { minSdk = 23 }
    buildFeatures { buildConfig = true }   // for BuildConfig.DEBUG, used below
}

dependencies {
    implementation(libs.common)
}
```

Gradle picks the Android variant of the library by itself.

An `Application` class, registered with `android:name=".App"` on `<application>` in the manifest:

```kotlin
class App : Application() {
    override fun onCreate() {
        super.onCreate()
        DebugKit.init(DebugKitConfig(enabled = BuildConfig.DEBUG))
    }
}
```

Then jump to [Wiring the pages into your navigation](#wiring-the-pages-into-your-navigation).

### 2b. A Kotlin Multiplatform app (Android, iOS, web)

In the shared module's `build.gradle.kts`, add it once to `commonMain`:

```kotlin
kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(libs.common)
        }
    }
}
```

Write one shared function that every platform calls from its entry point:

```kotlin
// commonMain
fun initDebugKit(isDebug: Boolean) {
    DebugKit.init(DebugKitConfig(enabled = isDebug))
}
```

`isDebug` differs per platform, so each platform passes its own (see
[Turning it off in release builds](#turning-it-off-in-release-builds)):

```kotlin
// Android: App.onCreate()
initDebugKit(BuildConfig.DEBUG)

// iOS: the top of MainViewController(), before ComposeUIViewController { ... }
initDebugKit(Platform.isDebugBinary)          // @OptIn(ExperimentalNativeApi::class)

// Web: the top of main(), before ComposeViewport { ... }
initDebugKit(isDebugBuild)                    // however your web build says it is a debug build
```

## An existing app

### 1. Add it, and make it start

Do steps 1 and 2 of [A new app](#a-new-app), and call `DebugKit.init` from the app's start-up.
If the app already has an `Application` class, add the call at the top of its `onCreate()`.

**Raise `minSdk` to 23 and `compileSdk` to 36 if the app is below.** Do that on its own first and
check the app still builds and runs, so a Compose upgrade is not mixed with the library.

### 2. Remove the old crash handler

Only one crash handler should be installed. The library's chains to whatever was installed before
it, so two handlers still work, but every crash is then saved twice, in two places. Delete the old
one and its storage once the new one runs. Old saved crashes are not migrated: they stay in the old
store and the new Crashes page starts empty.

### 3. Replace the old logger

`Logger` has four levels. If the app has its own logger, replace the calls, using `tag` where you
used an origin or tag:

| Old | New |
|---|---|
| `Logger.debug(msg)` | `Logger.d(msg)` |
| `Logger.warning(msg, throwable)` | `Logger.w(msg, throwable)` |
| `Logger.error(msg, throwable)` | `Logger.e(msg, throwable)` |
| `Log.i(tag, msg)` | `Logger.i(msg, tag = tag)` |
| `println(msg)` (Kotlin Multiplatform) | `Logger.i(msg)` |

`Logger` also prints to Logcat or the console, so nothing is lost there. To keep a rule such as
"debug logs only in debug builds", set `minLogLevel`:

```kotlin
DebugKit.init(
    DebugKitConfig(
        enabled = BuildConfig.DEBUG,
        minLogLevel = if (BuildConfig.DEBUG) LogLevel.Debug else LogLevel.Info,
    ),
)
```

`Logger` does nothing until `DebugKit.init` has run, so lines logged before it are dropped. Call `init`
first thing in `Application.onCreate`, before anything else logs. The same goes for plain JVM unit tests,
which never start the app: there `Logger` is a harmless no-op that needs no Android context, so tests
of code that logs need no setup.

### 4. Replace the old debug pages

Delete the app's own logs and crashes pages, and point their navigation entries at the library's.

The library's `DebugPage` shows only the library's own things (animation speed, and links to Logs and
Crashes). It has no slot for anything else, so **an app with debug tools of its own keeps its own debug
page for them, and gives it a button that opens the library's page** (a countries overview, say):

```kotlin
// the app's own debug page, which stays the entry point
@Composable
fun AppDebugPage(onBack: () -> Unit, onOpenSdkDebug: () -> Unit, onOpenCountries: () -> Unit) {
    // ... the app's own scaffold and tools ...
    OutlinedButton(onClick = onOpenSdkDebug) { Text("SDK debug") }   // opens the library's DebugPage
    OutlinedButton(onClick = onOpenCountries) { Text("Countries") }
}
```

So there are four routes: the app's debug page, and under it the library's `DebugPage`, `LogsPage` and
`CrashesPage`. An app with no debug tools of its own has no page of its own and opens the library's
`DebugPage` directly.

## A settings page

An app that shows the debug pages (optional, see above) puts the `DebugButton` on a **settings page**, reachable
from the app's normal navigation (a settings icon in the top bar, a drawer or tab entry, whichever fits the app).
The page may have nothing else on it. An app with no UI for it, such as a single `WebView`, can skip the debug
pages altogether and still has the logger and the crash handler.

The **`DebugButton`** is a normal item on the page (a row or button in the page's column). It opens
the debug page, and shows nothing unless debugging is enabled. It is never a floating action button
or overlay on the main page.

```kotlin
@Composable
fun SettingsPage(onBack: () -> Unit, onOpenDebug: () -> Unit) {
    Scaffold(topBar = { /* title "Settings" and a back arrow calling onBack */ }) { padding ->
        Column(Modifier.padding(padding).padding(16.dp)) {
            // ... the app's own settings, if it has any ...
            DebugButton(onClick = onOpenDebug)
        }
    }
}
```

**The app's package and current version are not shown on the settings page.** They are shown by the
library's `DebugPage`, so they look the same in every consuming app and apps do not each read them
from the build. The app does nothing for this.

If the app already has a settings page, add the `DebugButton` to it. If it already has a settings
entry that opens its own debug page, keep that.

## Wrap the UI in `DebugRoot`

`DebugRoot` is the single call that the library needs at the root of an app: it hands the composition locals to the app
(a local for each setting that has its own, today `LocalAnimationSpeed`; it calls `ProvideDebugSettings` inside, which apps no longer call themselves), and in a debug build it
shows **what is being tested** on every page: the PR's title and a button that opens the PR in AppHub. A release build
shows only the app's content.

How that is shown (today a 50 dp bar above the content) is the library's to change and **not part of the API**: the content gets
the space that is left, so an app never assumes it is the whole screen, and applies the system bars and the keyboard as always
(`Scaffold`, `safeDrawingPadding`; the top inset that the bar takes up is already consumed). The title (the branch name where the file has none) and the PR number come from
the asset `pr-info.json` (`{"number": 42, "branch": "…", "title": "…"}`) that the PR build of CI writes before it builds the APK ([`scripts/pr_info.py`](../scripts/pr_info.py)), and the
button needs the AppHub id asset that the sync writes; a build without them (a local build) shows "main" and no button.

**An app that shows the debug pages wraps its content in it once, near the root, even if it reads no setting yet.**
An app with no animation to scale today may need another debug setting tomorrow. If the app is
already wrapped, a setting added to the library later reaches every screen with a library version
bump and nothing else, instead of a change to every consuming app.

```kotlin
// Root.kt: the one composable `MainActivity` calls (`setContent { Root() }`)
@Composable
fun Root() {
    AppTheme {
        DebugRoot(theme = AppTheme.current.toDebugTheme()) {
            AppNavigation()
        }
    }
}
```

It goes inside the app's own theme (it takes the theme as a parameter) and outside the navigation, so
everything below can read the locals. Outside debugging (`enabled = false`) it provides the neutral
defaults, so a setting saved while debugging never changes a release build.

### The theme of the pages

The library does not use Material and reads no theme of the app's. The app hands it a `DebugTheme`:
plain colours and a font family, all with defaults, so an app that passes nothing gets a plain light
page. Pass the app's own values so the pages match the app. Keep the mapping in one function next to
the app's theme (`DebugTheme` uses Material-style slot names, because the library has no theme of the app's; the app's own colours are
named for their use, so this function is where they are translated):

```kotlin
fun AppThemeValues.toDebugTheme() = DebugTheme(
    background = colors.background,
    onBackground = colors.text,
    surface = colors.card,
    onSurface = colors.text,
    primary = colors.accent.background,
    onPrimary = colors.accent.text,
    outline = colors.border,
    error = colors.status.failed,
    warning = colors.status.warning,
    fontFamily = typefaces.body,
)
```

| `DebugTheme` | Used for |
|---|---|
| `background`, `onBackground` | The page and its text, top bar and back arrow |
| `surface`, `onSurface` | Cards (crashes) and unselected chips, and the text on them |
| `primary`, `onPrimary` | Selected chips, the `DebugButton`, and the text buttons |
| `outline` | Dividers and button outlines |
| `error`, `warning` | Crash types and error log lines; warning log lines |
| `fontFamily` | All text on the pages (log text is monospace regardless) |

**For the library's maintainers:** any composition local that the library offers to an app must be
provided inside `ProvideDebugSettings`, which `DebugRoot` calls, and nowhere else, so that an app only ever makes the one
`DebugRoot` call. The steps for adding one are in the KDoc of `ProvideDebugSettings`.

## Notes in a debug build

In a debug build `DebugRoot` also gives the tester a **Notes** button in its bar, so that feedback is written where it is found. The contract of the
feature, shared by the library, AppHub and the feedback items Claude receives, is [feedback-notes.md](feedback-notes.md); this is what the library and an app do.

- The **Notes** button opens the notes of the PR build and a form for a new one. A new note turns the debug bar itself into a text field with icon buttons (the app stays usable below it, so the tester can move
  around and write at the same time), and the tester can switch on **select mode** from the components sheet: tapping the app then picks the component under the finger, from the unmerged
  semantics tree (no test tags, the app adds nothing to its composables), and the note holds its path, role, text, bounds and two screenshots (the component, and the screen with the component outlined).
- A note is stored by AppHub (a `ContentProvider` that only AppHub-installed builds may use), or kept in the app's local queue until it can be. A release build has none of this.
- **What an app must do:** wrap its UI in `DebugRoot` as above, and nothing else. The one thing it can add is the name of the **current route**, so that a note says which screen
  it was written on: call `ReportCurrentRoute(name)` once per screen in the `Router` (it sets the route while the screen is composed and clears it when it leaves). Without it the note's `route` is `unknown`.
- The tester sends notes from AppHub as **feedback items**: one directory per note, `PRs/<branch>/feedback/<noteId>/` (`note.md` and its images), committed to the PR's branch. Claude fixes each item and deletes its directory in
  the same PR ([feedback-notes.md](feedback-notes.md#a-feedback-item-the-files), [wishlist.md](wishlist.md#feedback-items)).

## Wiring the pages into your navigation

The pages never navigate themselves: they call the lambdas you pass, so they fit any navigation
library. Three routes are needed (Debug, Logs, Crashes), plus a way to open Debug.

**Opening the debug page.** Put a `DebugButton` on the app's settings page, see
[Every app has a settings page](#every-app-has-a-settings-page). **Never place it over the main page as a
floating action button** (or any other overlay): the debug entry point is part of settings, not of the
app's main UI. The button draws nothing when debugging is off, so it can stay in the code for release
builds.

**Navigation 3** (every app: the shell is in [app-shell.md](app-shell.md)). Add three members to `Route` and three
branches to the `Router`; the `when` is exhaustive, so the compiler reminds you:

```kotlin
// Route.kt
@Serializable data object Debug : Route
@Serializable data object Logs : Route
@Serializable data object Crashes : Route

// Router.kt (navigateTo and onBack are the Router's own functions)
Route.Debug -> DebugPage(
    onBack = ::onBack,
    onOpenLogs = { navigateTo(Route.Logs) },
    onOpenCrashes = { navigateTo(Route.Crashes) },
)
Route.Logs -> LogsPage(onBack = ::onBack)
Route.Crashes -> CrashesPage(onBack = ::onBack)
```

**The network page** is optional: an app that makes HTTP calls adds a fourth route, passes `onOpenNetwork` to
`DebugPage` (the button is hidden without it), and adds `NetworkLogInterceptor()` to its OkHttp client (also the engine of a Ktor client):

```kotlin
// Route.kt
@Serializable data object Network : Route

// Router.kt: add onOpenNetwork = { navigateTo(Route.Network) } to DebugPage, and
Route.Network -> NetworkPage(onBack = ::onBack)

// where the client is built: Ktor on the OkHttp engine
val client = HttpClient(OkHttp) {
    engine { addInterceptor(NetworkLogInterceptor()) }
}

// or a plain OkHttp client
val okHttp = OkHttpClient.Builder().addInterceptor(NetworkLogInterceptor()).build()
```


It lists every call with its request and response (headers, bodies, status, duration), in memory only and only in
debug builds. Clients on another engine call `DebugKit.networkLog.record(NetworkEntry(...))` from a plugin of their own.

On a Kotlin Multiplatform app, also register the three routes in the back stack's serialization config
([app-shell.md](app-shell.md#exceptions)).

**Anything else** (a hand-rolled page router, a sealed `Page` class): add three cases and pass
`onBack` your existing back action. Nothing about the pages depends on the navigation library.

**On the web**, if the app syncs routes with the browser address (FlagTutor does), register the
three routes there too, and only when debugging is on.

The pages draw with the `DebugTheme` given to `DebugRoot` ([above](#the-theme-of-the-pages)). Each has its
own top bar with a back arrow. A variant without the bar is not provided yet.

## Turning it off in release builds

`enabled` controls the debug UI: the button, and whether the saved animation speed applies. The
logger and the crash handler run whatever it is, so release builds still save crashes (the pages
are what you hide).

Pages should be unreachable in release too, so gate the navigation to them like this:

| Platform | A debug flag |
|---|---|
| Android | `BuildConfig.DEBUG`, always from the build config field (turn on `buildFeatures { buildConfig = true }`). |
| iOS | `Platform.isDebugBinary` from `kotlin.native`, with `@OptIn(ExperimentalNativeApi::class)` |
| Web | whatever the page sets, e.g. FlagTutor's `globalThis.appDebug === true` |

A common shape for Kotlin Multiplatform:

```kotlin
// commonMain
expect val isDebugBuild: Boolean
// androidMain: actual val isDebugBuild: Boolean = BuildConfig.DEBUG
// iosMain:     actual val isDebugBuild: Boolean = Platform.isDebugBinary
```

and then `DebugKit.init(DebugKitConfig(enabled = isDebugBuild))`, plus `if (isDebugBuild)` around the
routes.

## Check that it works

Add a throwaway "crash" button somewhere reachable in a debug build (the app's own debug page is the
natural place; the library's page has no slot for one), then go through this once per platform:

```kotlin
OutlinedButton(onClick = { error("Test crash") }) { Text("Crash the app") }
```

1. Put a `Logger.i("hello from the app")` somewhere that runs at launch.
2. Open **Settings > Debug > Logs**: the line is there, with a timestamp.
3. Tap **Crash the app**. The app closes as it normally would on a crash.
4. Reopen it, then **Settings > Debug > Crashes**: the crash is listed. Tap it for the stack trace and the log
   lines from just before it.
5. Back on Debug, choose **0.5x** animation speed, close the app from the app switcher, reopen it:
   0.5x is still selected, and animations are slower.
6. Open **Settings**: the Debug button is there (not floating over the main page). On the Debug page,
   the app's package and current version are shown.
7. Build a **release** build: no Debug button, no route to the pages, and animations at normal
   speed even though 0.5x was saved. (Crashes are still saved in release; there is just no page to
   read them on.)

Delete the crash button afterwards.

## Updating the library

Change `common` in `gradle/libs.versions.toml` and sync: that entry is the only place the version lives, in every
app, and the dependency is `implementation(libs.common)`, never a version written in a build file or in `buildSrc`.
New versions come from running **Library Release**; a non-breaking one is bumped in every app by an auto-merge PR
([bump-common.md](bump-common.md)), and only a major one needs you. A version is never overwritten, so an app's build
is the same tomorrow as today.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Could not find com.lukeneedham:common:0.1.0` | The version has not been released yet, GitHub Pages is not turned on for the `gh-pages` branch, or the `maven(...)` repository is missing from `dependencyResolutionManagement`. Open `https://lukeneedham.github.io/ci-workflows/maven/com/lukeneedham/common/maven-metadata.xml` in a browser: it should list the versions |
| `uses-sdk:minSdkVersion 21 cannot be smaller than version 23 declared in library` | Raise the app's `minSdk` to 23 |
| `checkAarMetadata` fails, asking for a higher `compileSdk` | Raise `compileSdk` to the number it names (36) |
| Kotlin: `Class 'X' was compiled with an incompatible version of Kotlin` or an unreadable klib | The app's Kotlin is older than 2.2. Upgrade Kotlin |
| The Logs page is empty although the app logs | Check `DebugKit.init` runs before the lines are logged (earlier calls are dropped), and that the lines go through `Logger`, not `Log`/`println`. Also check `minLogLevel` is not above the level you log at |
| Unit tests fail with `UninitializedPropertyAccessException` in `CommonInitProvider` | Fixed in 0.2.1 (use that or newer). From 0.3.0, `Logger` is also a no-op until `DebugKit.init` runs, so plain JVM unit tests never reach the context or `android.util.Log` |
| Crashes are not saved | `DebugKit.init` runs too late, or never. It must run before the crash. A crash during `Application` construction itself cannot be caught |
| Crashes are saved twice | Another crash handler is also installed. Remove it |
| The animation speed does not change anything | `DebugRoot` is missing at the root, `enabled` is `false`, or the app's animations use fixed numbers. Every duration must go through `scale(...)` |
| Logs or crashes are blank in a minified build | The library has not been tested with R8. Check **Logs** and **Crashes** in a minified build before relying on it. If serialization breaks there, add a `-keep` rule for `com.lukeneedham.common.logger.LogEntry` and `com.lukeneedham.common.crash.CrashEntry` |
