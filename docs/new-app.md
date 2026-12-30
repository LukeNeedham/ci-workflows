# Starting a new app

The checklist for starting a new Android app. **Read this whole page before creating a project**,
then follow it, and tell the user about anything you skipped and why.

> **Which kind of project is it?** This page is the standard for an app with screens (`kmp`). Two kinds of project have a standard of
> their own, and most of this page does not apply to them: an Android app that is **one `WebView` around one web page** is
> [webview-app.md](webview-app.md) (`webview`), and a **cheap, disposable web app** is [web-toy-app.md](web-toy-app.md) (`web-toy`). A real
> website is [next-js-app.md](next-js-app.md) (`next-js`). A project that is **not code**, such as a set of documents, is `blank`: a repo with
> only a README, and nothing on this page applies ([create-app.md](create-app.md)). Ask the user when the request does not say.

- [Before you write code](#before-you-write-code)
- [1. The project](#1-the-project)
- [2. Debug keystore](#2-debug-keystore)
- [3. CI workflows](#3-ci-workflows)
- [4. App icon](#4-app-icon)
- [5. README](#5-readme)
- [6. App architecture](#6-app-architecture)
- [7. The shared library](#7-the-shared-library)
- [Apps that are not Compose](#apps-that-are-not-compose)
- [Done checklist](#done-checklist)

## Before you write code

> This guide is also available as a Claude skill, `lukeneedham-conventions`, which each app keeps a copy
> of (see [skill.md](skill.md)).

- **Ask for what you do not know**, in one go: app name, package name (`com.lukeneedham.<app>`), what
  the app does, and anything unusual (orientation, minimum Android version, login).
- **The repo.** Claude cannot create GitHub repos (the integration gets a 403). The user sets it up with the *New App*
  workflow ([create-app.md](create-app.md)): a caller creates the repo with a README and starts the workflow, which gives it a
  first commit with the first sync and **a Kotlin Multiplatform project that builds** (Android target only: the Gradle wrapper,
  the dependencies of this architecture, the debug keystore, `App`, `MainActivity`, the app shell, `AppTheme`, a `SettingsPage`
  with the library's `DebugButton`, its screenshot and a test), then the secret and the `apps.json` entry. Then **steps 1 to 3, the
  app shell and the library (6 and 7) are done**: look at what is there and carry on from it (the `readme.yml` placeholders, the
  real icon, the pages of the app). Without it, ask the user to create an empty repo named after the app, **with a README** so
  `main` exists. Either way the user gives the Claude GitHub App access to it
  (<https://github.com/apps/claude/installations/select_target>) unless its installation covers all repositories. Until
  they have, pushing fails with a 403.
- **Work on a branch and open a PR to `main`.** The PR build (step 3) only runs on PRs.
- **Claude can never build or run the app**: the sandbox has no access to Gradle, Maven or the Android SDK. Builds
  and compile checks happen only on CI. Do not try to download Gradle or set up the SDK (a waste of tokens): write
  carefully, push, then read the PR build comment and fix what the build log says.

## 1. The project

| Thing | Use |
|---|---|
| Language | Kotlin, no Java |
| Build | Gradle Kotlin DSL, Gradle wrapper, and **every** dependency and plugin in the version catalog `gradle/libs.versions.toml` (used as `libs.…`, never an inline version or `buildSrc`, see [app-conventions.md](app-conventions.md#every-dependency-is-in-the-version-catalog)) |
| Versions | Match this repo: AGP `8.13.2`, Kotlin `2.2.21`, Gradle `8.14.3` (see `gradle/libs.versions.toml`, `gradle/wrapper/gradle-wrapper.properties`). Bump all three together |
| `compileSdk` / `targetSdk` | 36 (the shared library needs 36) |
| `minSdk` | 23 or higher (the shared library needs 23) |
| JDK | 17 (the CI default) |
| Package | `com.lukeneedham.<app>`, used for both `namespace` and `applicationId` |

Copy the Gradle wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/`) from this repo. Copy
`settings.gradle.kts` too: it restricts which repositories may serve which groups. Add a
`.gitignore` with `.gradle/`, `build/`, `.kotlin/`, `local.properties`, `.idea/`.

The app module is `:app`. Do **not** ignore `*.keystore` (see the next step).

## 2. Debug keystore

**Every app commits a debug keystore.** Without one, each CI run signs the debug APK with a freshly
generated random key, and Android refuses to install a build over one signed with a different key
("package conflicts with an existing package"), so testers must uninstall between builds, and lose
the app's data each time.

Debug keystores are not secrets (these are the standard Android debug credentials), so committing
one is fine. Do not reuse a *release* key this way.

Generate it (any JDK has `keytool`) and put it in the app module:

```
keytool -genkeypair -keystore app/debug.keystore -storepass android \
  -alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 36500 \
  -dname "CN=Android Debug,O=Android,C=US"
```

Use it in `app/build.gradle.kts`:

```kotlin
android {
    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }
}
```

Commit `app/debug.keystore`. Every build signed with it, on CI or on a developer's machine, can
update any other. Anyone who installed an earlier build signed with a different key must uninstall
once.

Permanent, signed **release** builds are separate (own key, kept in repo secrets): see
[setup.md](setup.md#3-permanent-releases-optional).

## 3. CI workflows

Every app uses the shared workflows in this repo. Follow **[setup.md](setup.md)**, which has the
details. In short, for a new app:

1. Copy every file of [`callers/`](../callers) to `.github/workflows/`, unchanged ([setup.md](setup.md) documents each). The
   callers have no settings. The release caller fails at once, with a clear message, until the app has the release key and the
   Gradle script ([setup.md](setup.md#3-permanent-releases-optional)); only do that when the user wants installable releases (the
   four repo secrets are for the user to add).
2. Add the app to [`apps.json`](../apps.json) ([consuming-apps.md](consuming-apps.md)), **in the same change as
   the callers**: just its `name` and `repo`, there is nothing else to configure ([app-config.md](app-config.md)). The
   app has to follow the standard: module `:app`, so the debug APK is
   `app/build/outputs/apk/debug/app-debug.apk`, and the default branch `main`. CI then gives it the Claude skill and
   the `CLAUDE.md` block and keeps the callers in line, through a "Sync from ci-workflows" PR
   ([sync.md](sync.md)): the callers are copied by hand only this once, so that the app's first PR has CI.
3. `ci-workflows` is a public repo, so don't worry about access.

Open a PR (with any short body: **never write or edit the description by hand**, CI generates it from `PRs/<branch>/pr.json`, which you commit with the `session` link, the `description` and the `testing` steps (a list of strings), see [pr-description.md](pr-description.md)): CI puts an **AppHub** link at the top of the description (`https://www.lukeneedham.com/applink/apphub/pr/<id>/<number>`,
the PR's page in the AppHub app, where the build can be downloaded and installed), then builds the debug APK and
adds the APK link to it. The AppHub link depends only on the app's AppHub id (`apps.json`; written in the app's `CLAUDE.md` block) and the PR number, so **paste it into the
chat as soon as the PR is open** on a line of its own as `📦 [Open in AppHub](<link>)`, without waiting for the build, and not the APK link. If the build fails, read the log, fix it, push.

## 4. App icon

The template ships a placeholder icon (a white diamond). Design the real one now from what the app is about; every later session checks for the placeholder again and designs it if it is still there ([app-icon.md](app-icon.md#a-new-apps-icon)).

Give the app an adaptive launcher icon (`android:icon` pointing to a `mipmap-anydpi*` adaptive icon). The
`app-icon.png` at the repo root, which the app hub reads, is then **generated by CI**: the PR workflow renders
it from the adaptive icon and commits it to the PR branch, and keeps it in step whenever the launcher icon
changes. Do not create or edit it by hand. See [app-icon.md](app-icon.md).

## 5. README

Write the app's **`readme.yml`** by hand, from [readme-template.yml](readme-template.yml): name, tagline,
description (with the highlights of what the app does; no feature list), plus `links` (Play Store, F-Droid, the production
web deploy) if it has any and anything specific to developing the app. **Not the minimum Android version, the license, the
setup or the architecture**: the generator reads the minimum Android version from `minSdk` of the project and the license from
the **`LICENSE` file, which every app has** (an app without a license gets `Copyright (c) <year> Luke Needham. All rights
reserved.`), supplies the generic setup, and the architecture is the same in every app (below). CI renders
`README.md` from it in the standard layout ([readme.md](readme.md)) and commits it to the PR branch, so never edit
`README.md`. The icon in it is the CI-generated `app-icon.png`, so there is nothing to add for it.

**Every app has screenshots**: add a
`screenshot` package in `src/debug` (`src/androidDebug` in a Kotlin Multiplatform app), with a file for each page that has screenshots (a page can have several, or none;
each screenshot is a `@Preview` that owns its mock data and renders the page's content), an `order.txt` listing the
screenshots in README order ([screenshots.md](screenshots.md); the package README is generated by CI). CI then renders every preview of the package
into `docs/screenshots/` (numbered by the order) and the README shows them. The app holds no screenshot dependencies or test: those live in
ci-workflows.

## 6. App architecture

Defaults for a normal app. If the user asks for something else, do that instead.

- **Pages are `XPage` + `XPageContent`, always, each in its own file with its `XViewModel` and `XUiState`** ([pages.md](pages.md)). Each screen is a thin, public `XPage`
  composable that gets its `XViewModel` (always named after the page), collects the state and handles navigation as
  lambdas (its route is always `Route.X`), and delegates all UI to an
  `internal`, stateless `XPageContent` (state down, events up) that has the previews. Never `XScreen`, `XContent` or a
  screen that mixes the two. Any README screenshots of a page are previews in the `screenshot` package
  ([screenshots.md](screenshots.md)).
- **The app shell: single activity, `Root`, `AppNavigation`, `Router`.** One `MainActivity` (extending `ComponentActivity`)
  hosts the whole UI and only calls `setContent { Root() }`; screens are composables, never extra activities or fragments.
  The names, the code and the rules are defined in one place, **[app-shell.md](app-shell.md)**: follow it for every new
  app (existing apps are migrated to it by the same doc).
- **Jetpack Compose, themed by the app's own `AppTheme`** (a hand-made composition local, never
  `MaterialTheme`; see [app-conventions.md](app-conventions.md#theme)). No XML layouts.
- **Navigation 3** (`androidx.navigation3`) for navigation: destinations are `@Serializable` members of one
  `sealed interface Route : NavKey`, the back stack is state the app owns, and the entry provider is type exhaustive
  (an exhaustive `when` in `Router`, never the `entryProvider { entry<...> }` DSL). All of it is in
  **[app-shell.md](app-shell.md)**. The route of `XPage` is always `Route.X` ([pages.md](pages.md)): `Route.Home` is
  `HomePage`. Check the current stable versions and API before using them; Navigation 3 is newer than most
  documentation.
- **MVVM with unidirectional data flow.** Each screen has a `ViewModel` exposing one immutable
  `UiState` as a `StateFlow`; the composable collects it with `collectAsStateWithLifecycle()` and
  sends user actions as plain function calls up to the ViewModel. State goes down, events go up.
  Composables hold no business logic. **One ViewModel per screen, never shared between screens** ([pages.md](pages.md#names-and-files)):
  state that several screens need lives in a repository (a Koin `single`), not in a ViewModel they have in common.
- **Never `AndroidViewModel`.** It is banned in every app: a ViewModel extends `ViewModel`, never `AndroidViewModel`, and
  never takes an `Application` (or any `Context`) to build its own dependencies. It takes what it needs as constructor
  parameters (repositories, data sources, a small wrapper around the `Context` thing it needs) from Koin
  (`viewModelOf(::XViewModel)`, `koinViewModel()`). Nothing calls `viewModel()` with a factory by hand or an
  `appViewModel { }` helper either.
- **Always `koinViewModel<XViewModel>()` (`org.koin.compose.viewmodel.koinViewModel`), never the plain androidx `viewModel<XViewModel>()`**
  (`androidx.lifecycle.viewmodel.compose.viewModel`), `ViewModelProvider`, `by viewModels()` or `hiltViewModel()`. The androidx call
  builds the ViewModel with a no-arg constructor, which a ViewModel with constructor parameters does not have, so the app **crashes
  on launch** (it has happened in more than one app). This holds for every place that gets a ViewModel, the page that
  shows the onboarding or the navigation host included, and an unused `viewModel` import is just as banned: the `koin-view-model` rule of CI fails on it.
- **Coroutines and Flow** for async work; `viewModelScope` for work tied to a screen.
- **Networking** (only for apps that make network calls; a new app has no Ktor and no `INTERNET` permission, the optional skill
  `networking-setup` adds them when a feature needs the network): Ktor + OkHttp, every network model a defensive `XDto` mapped to a
  domain model at the edge, and the debug kit network log linked up: all in **[networking.md](networking.md)**.
- **Layers.** UI (composables + ViewModels) → domain/data (repositories). Keep Android types out of
  the lower layer so it can be unit-tested on the JVM.
- **Dependency injection: Koin, in every app without exception.** Use [Koin](https://insert-koin.io) for DI in every app, however small (one screen, one ViewModel, a service or keyboard app: still Koin). Declare
  modules with `module { }` (`singleOf`, `viewModelOf`, `factoryOf`), start it in `Application.onCreate`
  with `startKoin { androidContext(this@App); modules(...) }`, and get ViewModels in composables with
  `koinViewModel()` (`koin-androidx-compose`). Classes take their dependencies as constructor
  parameters and never call Koin themselves, so they stay unit-testable. Check the current Koin version
  and the BOM (`koin-bom`) before adding it.
  **All the app's Koin modules live in one Kotlin `object` named `KoinModules`** (file `KoinModules.kt`, package
  `<app package>.di`), which exposes `val modules: List<Module>`; `App` starts Koin with `modules(KoinModules.modules)` and
  nothing else declares a `module { }` outside it. `KoinModules` may delegate to other Kotlin objects specific to a feature or use
  case (`object NetworkModule { val bindings = module { ... } }`), and a platform module of a Kotlin Multiplatform app is
  one of those. Declare the private module `val`s above `modules`, because object properties initialise in order.
  **`KoinModules.kt` holds the `object KoinModules` and nothing else**: no other top-level declaration (no `const val`, no
  helper, no second class). The qualifier names, when a binding needs one, are `const val`s of the `object KoinQualifier` in
  `KoinQualifier.kt` (also in the `<app package>.di` package, next to `KoinModules.kt`), used as `named(KoinQualifier.REPO_CREATION_TOKEN)`: always this name, never a string
  literal in a module, and related names may be grouped in nested objects (`KoinQualifier.Dispatcher.io`). Every feature object,
  factory or config object is in its own file too. The fixed names are in [app-shell.md](app-shell.md#the-names).
  **Koin modules only wire; they do not configure.** A module's body is a list of one-line bindings
  (`singleOf(::X)`, `single<Api> { KtorApi(get()) }`, `viewModelOf(::XViewModel)`). The only arguments of a binding are
  `get()` (with a qualifier if needed), `androidContext()`, the runtime parameters of a `viewModel { (id: String) -> ... }`
  and named constants. Everything else is configuration, and goes into a dedicated class or Kotlin `object` that the
  module just calls: a builder or a DSL (`HttpClient(OkHttp) { ... }`, `Room.databaseBuilder(...).addMigrations(...)`,
  `OkHttpClient.Builder()...`), timeouts, cache sizes, file names, keys, a `File` or a `CoroutineScope(...)` built inline, a
  value read from a global (`DebugKit.enabled`), or two factory calls chained. `single { HttpClientFactory.create() }`, not the
  builder inside the lambda. A `File`, a scope or the like that other bindings need is bound under a qualifier constant,
  `single(named(KoinQualifier.apkDirectory)) { AppDirectories.apks(androidContext()) }`, and read back with `get(named(KoinQualifier.apkDirectory))`.
  No other lambdas, branches, literals or comments explaining settings in a module: the comment goes on the factory. The
  factories are plain code, so they stay unit-testable and findable without opening a DI file. Name the module of a
  feature object `bindings` (`object NetworkModule { val bindings = module { ... } }`), not `module`, which would shadow the
  `module { }` function.
- **Image loading: Coil 3.** Use [Coil](https://coil-kt.github.io/coil/) **version 3** (group
  `io.coil-kt.coil3`, not the older `io.coil-kt:coil-compose` 2.x) for every image that is not a bundled
  drawable: files, content URIs, and URLs. Add `coil-compose`, plus `coil-network-okhttp` only if the app
  loads images over the network (Coil 3 has no network layer by default). Show images with `AsyncImage`
  (or `rememberAsyncImagePainter` when a `Painter` is needed). Do not use Glide, Picasso, or hand-rolled
  `BitmapFactory` loading. Provide a `contentDescription` (or `null` if decorative), and give it a size so
  Coil can downsample. Check the current stable Coil 3 version before adding it.
- **Tests.** Unit tests for ViewModels and repositories (JUnit, `kotlinx-coroutines-test`).
- **More conventions** (serialization, Room, DataStore, Ktor, kotlinx-datetime, Media3, strings, theme,
  previews, one-off events, touch targets, minified release builds): see
  **[app-conventions.md](app-conventions.md)** and follow it.

## 7. The shared library

**Every app uses the shared library** (`common/`), Compose or not: logger and crash handler, and the optional debug,
logs and crashes pages. Follow **[using-the-library.md](using-the-library.md)** to add it, and use
`Logger` rather than `Log` or `println`.

**An app that makes network calls must link its HTTP client to the library's network log**: add
`NetworkLogInterceptor()` to the OkHttp engine of the Ktor client, so every call is recorded (debug builds only, in memory).
This is not optional, even for an app that shows no debug pages; an app that shows them also adds the `NetworkPage`
([networking.md](networking.md#the-debug-kit-network-log)).

The debug pages are optional. An app that shows them puts the library's `DebugButton` on a settings page (never a
floating button on the main page); see [A settings page](using-the-library.md#a-settings-page).

## Apps that are not Compose

> **A thin wrapper around a web page is its own stack, `webview`**: read [webview-app.md](webview-app.md) instead of this page, as most of it does not apply. What follows is for the apps of the `kmp` stack that are small.

Some apps are too small for the above, such as the Krillion web-game wrapper: one `WebView` in one
activity. Still do steps 1 to 5 (project, **debug keystore**, **CI workflows**, **app icon**, **README**) and the **shared
library** (logger and crash handler, debug pages), the **app shell** ([app-shell.md](app-shell.md), the same as for every app), and skip the rest. Say which
sections you skipped and why. Such an app has no `screenshot` package (no Compose of its own, no `@Preview`): it sets `screenshots: manual` in `readme.yml` and commits at least one screenshot into `docs/screenshots/` by hand, and CI leaves it alone.

## Done checklist

- [ ] Package is `com.lukeneedham.<app>`; versions match this repo
- [ ] `app/debug.keystore` committed and used by the `debug` signing config
- [ ] All callers copied unchanged, module `:app`, default branch `main`
- [ ] Adaptive launcher icon in place (CI then generates `app-icon.png` at the repo root on the first PR)
- [ ] Every page is an `XPage` + `XPageContent`, named and split as in [pages.md](pages.md); a `screenshot` package with the screenshots worth showing (any number per page, none for some pages, at least one in all), and its `order.txt` ([screenshots.md](screenshots.md)), or, for an app that cannot render previews, `screenshots: manual` and at least one hand-committed screenshot in `docs/screenshots/`
- [ ] Handwritten `readme.yml` ([readme.md](readme.md)); CI generates `README.md` from it
- [ ] The app shell as in [app-shell.md](app-shell.md) (`MainActivity` calling only `Root`, `AppNavigation`, an exhaustive `Router`); Compose, Navigation 3, MVVM, Koin for DI, Coil 3 for images, or a stated reason for each departure
- [ ] Koin for DI, no `AndroidViewModel` anywhere (ViewModels extend `ViewModel` and get dependencies as constructor parameters), and every ViewModel fetched with `koinViewModel()`, never the androidx `viewModel()`
- [ ] The `conventions` job of the PR passes ([conventions-check.md](conventions-check.md)): it checks the rules of this list that are about the code (Koin, `AndroidViewModel`, `viewModel()`, names, pages, ViewModels, previews, top-level functions)
- [ ] `KoinModules.kt` contains only `object KoinModules`; qualifier names (if any) are in `object KoinQualifier` (`KoinQualifier.kt`), never string literals; every other object is in its own file
- [ ] All Koin modules are in the `object KoinModules` (it may delegate to feature objects); `App` starts Koin with `KoinModules.modules`
- [ ] Koin modules only wire: configuration (builders, timeouts, file names, many arguments) is in a dedicated class or `object` the module calls
- [ ] [app-conventions.md](app-conventions.md) followed: strings in `strings.xml`, own `AppTheme` (no `MaterialTheme`), a preview per composable, 48dp touch targets
- [ ] Shared library added, `DebugKit.init` called first, `Logger` used (debug pages optional); if the app makes network calls, it follows [networking.md](networking.md) (`XDto` models mapped to domain models, `NetworkLogInterceptor()` on its client)
- [ ] If the app opens links: they are `https://www.lukeneedham.com/applink/<app>/...`, with an `autoVerify` filter, and the app (package and SHA-256 of its debug keystore) is in `public/.well-known/assetlinks.json` of the `PersonalWebsite` repo ([app-conventions.md](app-conventions.md#deep-links))
- [ ] A new feature has UI tests and its PR lists the tests to record in `pr.json` `demos` ([ui-tests.md](ui-tests.md)); a first app needs none until it has a feature worth recording
- [ ] PR opened, CI green, AppHub link pasted to the user
