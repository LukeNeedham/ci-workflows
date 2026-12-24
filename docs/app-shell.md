# App shell: `MainActivity`, `Root`, `AppNavigation`, `Router`

**This is the one place that defines how every app is put together around its pages: the activity, the root composable and
the navigation.** A new app is built this way from the start ([new-app.md](new-app.md)), and an existing app is migrated to it
([below](#migrating-an-existing-app)). Other docs link here and never repeat it. The pages themselves (`XPage`,
`XPageContent`, `XViewModel`) are in [pages.md](pages.md).

## The names

**The names are fixed in every app**, each in its own file named after it (`MainActivity.kt`, `Root.kt`, ...), so any app
reads like any other:

| Name | What it is |
|---|---|
| `App` | The `Application` class: starts the library, then Koin with `modules(KoinModules.modules)`. |
| `KoinModules` | The one `object` that holds all the app's Koin modules and exposes `val modules: List<Module>`, in `di/KoinModules.kt` (package `<app package>.di`), which contains nothing else ([new-app.md](new-app.md#6-app-architecture)). Never `KoinModule`, `AppModule`, `DiModule` or a top-level `val appModule`. |
| `KoinQualifier` | The one `object` that holds the names that tell apart Koin bindings of the same type, as `const val`s (`named(KoinQualifier.REPO_CREATION_TOKEN)`), in `di/KoinQualifier.kt` (package `<app package>.di`, the same as `KoinModules`). Only an app that needs a qualifier has it, and no qualifier is ever a string literal in a module. It groups related names in nested objects (`KoinQualifier.Dispatcher.io`). Never `KoinQualifiers`, `Qualifiers` or constants beside `KoinModules`. |
| `MainActivity` | **The one activity that hosts the app's UI, always with this name**: never `HomeActivity`, `SettingsActivity` or `AppActivity`, no second activity for a screen, and no fragments. It only calls `setContent { Root() }`, and hands `Root` only what the activity alone can provide (a deep link from the intent, see [app-conventions.md](app-conventions.md#deep-links), a permission or share callback), as parameters. The one exception is an [overlay activity](#exceptions). |
| `Root` | The root composable of the app and the one composable `MainActivity` calls: `AppTheme`, `DebugRoot` (which also gives the debug build its Notes button, [feedback-notes.md](feedback-notes.md); the app passes it the name of the current route as an optional parameter, placeholder, see [using-the-library.md](using-the-library.md#notes-in-a-debug-build)) and the other app-wide providers, then `AppNavigation()`. It may also be state driven (see [`RootCoordinator`](#a-state-driven-root)). Never `App`, `AppRoot`, `MainScreen` or `MainContent`. |
| `RootCoordinator` | Only in an app whose `Root` is state driven: a plain class (not a ViewModel) that decides what the app shows and holds the state for it. |
| `AppNavigation` | Owns the `backStack` and the `NavDisplay`, with `routeEntryProvider` and the page transitions of the `common` library (`navForwardTransition()`, `navBackTransition()`, `navPredictiveBackTransition()`: a slide, never a fade and never a copy of its own). It is the only composable that calls `NavDisplay`, and `Root` the only one that calls it. |
| `Router` | The exhaustive `when (route)` and the common navigation actions (`navigateTo`, `onBack`); the only place that calls `XPage`s. Not a page: it is never called `RoutePage`, and has no `XPageContent` or ViewModel. |
| `Route` | The one `sealed interface Route : NavKey`, in `Route.kt`; every page has a member of it ([pages.md](pages.md#names-and-files)). |
| `AppTheme` | The app's own theme ([app-conventions.md](app-conventions.md#theme)): the composable is always `AppTheme { }`, and an `object AppTheme` reads its values (`AppTheme.current`, then `.colors` for the colours). Never `<AppName>Theme`, `ProvideAppTheme` or `MaterialTheme`. |

No other composable sets up the theme, the providers or the navigation, and none of these has a variant name (`MainRoot`,
`AppRouter`, `NavHost`).

## The code

```kotlin
// MainActivity.kt
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { Root() }
    }
}

// Root.kt
@Composable
fun Root() {
    AppTheme {
        DebugRoot(theme = AppTheme.current.toDebugTheme()) {
            AppNavigation()
        }
    }
}

// Route.kt
@Serializable
sealed interface Route : NavKey {
    @Serializable data object Home : Route
    @Serializable data class Detail(val id: String) : Route
}

// AppNavigation.kt
@Composable
fun AppNavigation() {
    val backStack = rememberNavBackStack(Route.Home)
    NavDisplay(
        backStack = backStack,
        onBack = { backStack.removeLastOrNull() },
        transitionSpec = navForwardTransition(),
        popTransitionSpec = navBackTransition(),
        predictivePopTransitionSpec = navPredictiveBackTransition(),
        entryProvider = { key -> routeEntryProvider(backStack, key) },
    )
}

private fun routeEntryProvider(backStack: NavBackStack<NavKey>, key: NavKey): NavEntry<NavKey> {
    val route = key as Route
    return NavEntry(route) {
        Router(backStack, route)
    }
}

// Router.kt
@Composable
fun Router(backStack: NavBackStack<NavKey>, route: Route) {
    // The common actions are defined once here, never repeated in each branch
    fun navigateTo(target: Route) { backStack.add(target) }
    fun onBack() { backStack.removeLastOrNull() }

    when (route) { // exhaustive: no `else`
        Route.Home -> HomePage(onOpenDetail = { navigateTo(Route.Detail(it)) })
        is Route.Detail -> DetailPage(id = route.id, onBack = ::onBack)
    }
}
```

## The rules

- **Predictive back.** `AppNavigation` passes `navPredictiveBackTransition()` as `predictivePopTransitionSpec` (it follows the swipe, mirrored for the right edge), and the manifest's `<application>` sets `android:enableOnBackInvokedCallback="true"` (the default for `targetSdk` 36 or newer, set it explicitly below that). A `BackHandler` that is always enabled swallows the gesture: enable it only while it has something to close.
- **`MainActivity` and `Root`.** `MainActivity` has nothing but `setContent { Root() }`. `Root` sets up everything the UI
  sits in, in this order: `AppTheme`, then `DebugRoot`
  ([using-the-library.md](using-the-library.md#wrap-the-ui-in-providedebugsettings)) and the other app-wide providers, then
  `AppNavigation()`. Nothing else is forbidden in it: `Root` is the root composable of the app, so what has to wrap or
  precede the whole UI goes here, and it may be state driven.
- <a id="a-state-driven-root"></a>**A state-driven `Root` holds a `RootCoordinator`, never a ViewModel.** Some apps cannot
  always show their normal UI: the first launch needs a setup, a permission is missing or was revoked, something has to
  load first. `Root` then draws the screen for that state instead of `AppNavigation()`, and **blocks the normal UI until the
  user has dealt with it**. The state, and the logic that decides it, are in the `RootCoordinator` (`RootCoordinator.kt`),
  with the state itself in a sealed `RootState`:

  ```kotlin
  // RootCoordinator.kt: a plain class, registered with `single { }` (it lives as long as the app)
  class RootCoordinator(/* the settings, the permission check, … */ mainDispatcher: CoroutineDispatcher) {
      private val scope = CoroutineScope(SupervisorJob() + mainDispatcher)   // its own scope: it is not a ViewModel
      val state: RootState by derivedStateOf { /* Loading, NeedsPermissions, NeedsSetup or Ready */ }
      fun onResume() { /* check again whether a permission was revoked */ }
  }

  // Root.kt
  @Composable
  fun Root() {
      val coordinator: RootCoordinator = koinInject()      // never koinViewModel
      LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { coordinator.onResume() }
      AppTheme {
          DebugRoot(theme = AppTheme.current.toDebugTheme()) {
              when (coordinator.state) {
                  RootState.Loading -> Spinner()
                  RootState.NeedsPermissions -> RequestPermissionsPage(onContinue = coordinator::onPermissionsAcquired)
                  RootState.NeedsSetup -> SetupPage(onSetupComplete = coordinator::onSetupComplete)
                  RootState.Ready -> AppNavigation()
              }
          }
      }
  }
  ```

  It is a coordinator, not a ViewModel, because it belongs to no screen: `Root` always renders, so there is one for the
  whole life of the app. **Only an `XPage` requests a ViewModel** ([pages.md](pages.md#only-pages-hold-viewmodels));
  `Root` is not a page and has none. The screens it shows are pages, or `AppNavigation()`, with their own.
- **The entry provider is type exhaustive.** Every route is a member of the one `sealed interface Route`, so the entry
  provider is a plain function and `Router` has a `when (route)` over it, **never the `entryProvider { entry<...> { } }`
  DSL**: the DSL does not know the routes are sealed, so a route without an entry only fails at runtime. With the `when`,
  adding a `Route` member without a branch is a compile error. **No `else` branch**, ever, as it would turn that compile
  error back into a runtime one.
- **The common navigation actions are functions of `Router`** (`navigateTo(route)`, `onBack()`, and any other the app
  repeats, e.g. `navigateToAndClear(route)`), so the branches only name them (`onBack = ::onBack`,
  `{ navigateTo(Route.Detail(it)) }`) and no page repeats `backStack.add(...)` or `backStack.removeLastOrNull()`. The
  `backStack` is used only in those functions, and never goes below the `Router`: neither `XPage` nor `XPageContent` gets it.
- **A branch only calls the page**, with the navigation as lambdas. A route that needs its own `NavEntry` options
  (`metadata`, e.g. a dialog scene) cannot share the one `NavEntry` in `routeEntryProvider` and builds its own.
- With a navigation library that has no `NavKey`, `Route` is the same sealed interface with that library's base type, e.g.
  `Parcelable`.

## Exceptions

- **An overlay activity.** An app whose job is to draw over other apps or to be the home screen (Android-Dock's `DockActivity`,
  declared in the manifest as its own window) needs a second activity, because the system must show it as a separate
  window. That is the only reason for a second activity: **a screen is never one**, it is a page of the `MainActivity`.
  The overlay activity is named after its job (`DockActivity`, never `MainActivity2` or `...Screen`), and `MainActivity`
  stays the activity that hosts the pages (a settings app's launcher activity is `MainActivity`, not `SettingsActivity`).
- **A Kotlin Multiplatform app** uses Navigation 3 too, from the JetBrains artifacts
  (`org.jetbrains.androidx.navigation3:navigation3-ui` and `org.jetbrains.androidx.lifecycle:lifecycle-viewmodel-navigation3`;
  Compose Multiplatform 1.10 or newer; Android, iOS, desktop and web). The shell is the same, in `commonMain`, with these
  differences (FlagTutor is the working example):
  1. **Kotlin 2.3 or newer.** The web (wasm) libraries are compiled with Kotlin 2.3 (klib ABI 2.3.0), which a 2.2 compiler
     cannot read: the web build then reports `androidx.navigation3` as an unresolved reference. Move KSP, Room and
     `kotlinx.serialization` to versions built with Kotlin 2.3 or older with it.
  2. **No `iosX64` target.** `navigation3-ui` is not published for the Intel-Mac iOS simulator in any version, and one
     missing target makes the dependency fail to resolve for every target. Keep `iosArm64` and `iosSimulatorArm64`.
  3. **Register every route.** iOS and the web have no reflection to save the back stack, so it is built with
     `rememberNavBackStack(config, Route.Home)`, where `config` is a `SavedStateConfiguration` with a
     `polymorphic(NavKey::class) { subclass(Route.X::class, Route.X.serializer()) ... }` entry per `Route` member (a new
     route is added there too).
  4. **The browser address and history** are not synced by the library. An app that syncs them (FlagTutor on the web)
     keeps its own sync, driven by the back stack, and passes `onBack = {}` to `AppNavigation` so that the browser's back
     button, which the sync handles, does not also pop the stack; or it uses the `navigation3-browser` library.
  5. The `Application`, `MainActivity` and manifest rules apply to the Android target only: they are in `androidMain`, and the
     rest of the shell in `commonMain`. The source folders are `src/commonMain`, `src/androidMain`, `src/androidDebug` and
     `src/commonTest` where this page says `src/main`, `src/debug` and `src/test`. An app made by the [New App workflow](create-app.md)
     is Kotlin Multiplatform with the Android target only, with the code of `commonMain` free of anything Android-only.

## Migrating an existing app

A new app is created with the shell above. **An existing app gets the same shell in its migration PR**, together with its
pages ([pages.md](pages.md#migrating-an-existing-app)). Rename with the IDE (or `git mv` and a project-wide replace), and
update what a rename misses: the `AndroidManifest.xml` (`android:name` of the application and of the activity), shortcuts,
deep links (which are `https://www.lukeneedham.com/applink/<app>/...`, see [app-conventions.md](app-conventions.md#deep-links)), tests, and the lines of the app's `CLAUDE.md` that name files.

1. **One activity, `MainActivity`.** The launcher activity becomes `MainActivity` (`MainActivity.kt`) whatever it is called
   now. Every other activity and every fragment becomes a page with a `Route.X` member (`Route.kt`), reached through the
   `Router` (an [overlay activity](#exceptions) stays). Its `onCreate` ends in `setContent { Root() }` and holds nothing else in it.
2. **`Root`.** Whatever composable `setContent` wraps now (`AppRoot`, `MainScreen`, `MyApp`, `App`) is renamed `Root`
   (`Root.kt`). The theme (`AppTheme`), `DebugRoot` and the other app-wide providers that sit in `MainActivity`
   or in other composables move into it, and it ends in `AppNavigation()`. An app-wide ViewModel that decides what the app
   shows (a `RootViewModel`, `MainViewModel`, `MainActivityViewModel`) becomes the `RootCoordinator` of a [state-driven `Root`](#a-state-driven-root). A theme composable called `<AppName>Theme` or `ProvideAppTheme` is renamed `AppTheme`, and a `MaterialTheme` is replaced by `AppTheme`
   ([app-conventions.md](app-conventions.md#theme)).
3. **`AppNavigation`, `Router`, `Route`.** An app already on Navigation 3 moves the `rememberNavBackStack` and the
   `NavDisplay` into `AppNavigation` (`AppNavigation.kt`); replaces the `entryProvider { entry<...> { } }` DSL with
   `routeEntryProvider` and the exhaustive `Router` (`Router.kt`); and moves the `backStack.add(...)` and
   `removeLastOrNull()` of the branches into `navigateTo` and `onBack`. An app on another library (Navigation Compose
   `NavHost`, a hand-made navigator) migrates to Navigation 3: the destinations become the members of the one
   `sealed interface Route : NavKey`, the `NavHost` becomes `AppNavigation`, and its `composable(...)` entries become the
   branches of the `Router`.
4. **`App`.** The `Application` class becomes `App` (`App.kt`), and the manifest's `android:name` follows.
5. **Check.** The first finds nothing, the other two find only `MainActivity.kt` (and, for the first, an overlay activity):

   ```sh
   grep -rn "NavHost(\|entryProvider {\|MaterialTheme" app/src/main
   grep -rln "ComponentActivity()" app/src/main      # only MainActivity.kt (and an overlay activity)
   grep -rn "setContent" app/src/main                # only MainActivity.kt, and it is `setContent { Root() }`
   ```
