# The conventions check

Every pull request of an app runs the **`conventions`** job of [`android_pr.yml`](../.github/workflows/android_pr.yml). It reads the Kotlin
code with [`scripts/check_conventions.py`](../scripts/check_conventions.py), which only runs the rules of [`checks/conventions.py`](../checks/conventions.py) and fails the PR with an annotation (file and line) on every line
that breaks one of the rules below. It builds nothing, so it needs no settings and no setup in the app, and it runs alongside the build.
To run it on your machine: `python3 scripts/check_conventions.py path/to/app`.

It checks the **code** with the rules below, and the **Gradle files and the version catalog** with the `catalog-*`, `no-inline-*`, `no-version-constant` and `no-preview-accessor` rules ([checks/catalog.py](../checks/catalog.py), [below](#the-version-catalog-rules)). It skips `build/`, `.gradle/` and the like. The tests (`test/`, `androidTest/`,
`commonTest/`, ...) are checked for the two rules at the end only, since a test may build a Koin module of its own.

| Rule | What fails | From |
|---|---|---|
| `koin-required` | An app that does not use Koin, or has no `KoinModules.kt` | [new-app.md](new-app.md#6-app-architecture) |
| `koin-modules-file` | `KoinModules.kt` or `KoinQualifier.kt` that holds anything but its `object` (a `const val`, a helper, a second class), is not in a package ending `.di`, or an `object KoinModules` / `KoinQualifier` in a file of another name; the names `KoinModule` and `KoinQualifiers` | [app-shell.md](app-shell.md#the-names) |
| `module-in-object` | A `module { }` at the top level of a file, or in a file that is not in a `di` folder: it is in `KoinModules` or in a feature object it uses | [new-app.md](new-app.md#6-app-architecture) |
| `koin-wiring-only` | A binding with more than wiring in it: a string or a number, a block inside the binding (a builder or a DSL such as `HttpClient(OkHttp) { ... }`), an operator (`+`, `*`), `if` / `when` / `val`, or chained calls (`Builder().cache(...).build()`, `Factory(context).create()`, `androidContext().cacheDir`). Only `get()` (with `named(KoinQualifier.X)`), `androidContext()`, the runtime parameters of a `viewModel { (id: String) -> ... }` and names are allowed; `get<T>().member()` is the one chain that is | [new-app.md](new-app.md#6-app-architecture) |
| `koin-qualifier` | `named("...")`: a qualifier is a constant of `KoinQualifier` (the object itself may build its names) | [app-shell.md](app-shell.md#the-names) |
| `koin-start` | A `modules(...)` call outside `di/` that does not use `KoinModules` | [new-app.md](new-app.md#6-app-architecture) |
| `no-android-view-model` | `AndroidViewModel` in code, in the tests too | [new-app.md](new-app.md#6-app-architecture) |
| `koin-view-model` | The androidx `viewModel()` (its import `androidx.lifecycle.viewmodel.compose.viewModel`), `ViewModelProvider`, `by viewModels()`, `by activityViewModels()` or `hiltViewModel()`, in code and tests: a ViewModel is fetched with `koinViewModel()` only | [new-app.md](new-app.md#6-app-architecture) |
| `clock-in-composable` | A `@Composable` function, its lambdas included, that reads the clock: `LocalDate.now()` (and `LocalDateTime`, `LocalTime`, `Instant`, `ZonedDateTime`, `OffsetDateTime`, `Year`, `YearMonth`, `MonthDay`), `Clock.System`, `System.currentTimeMillis()` / `nanoTime()`, `SystemClock`, `Calendar.getInstance()`, `Date()`, `TimeSource.Monotonic`, `currentTimeMillis()` | [app-conventions.md](app-conventions.md#clocks-and-randomness-in-composables) |
| `unseeded-random-in-preview` | A `@Preview` function (`@PreviewLightDark` and the like too) with randomness that is not seeded: `Random.nextInt()`, `Random.Default`, `Random()`, `list.shuffled()` / `random()` with no argument, `UUID.randomUUID()`, `Math.random()`, `SecureRandom`, `ThreadLocalRandom`. `Random(3)` and `list.shuffled(Random(3))` are fine | [app-conventions.md](app-conventions.md#clocks-and-randomness-in-composables) |
| `preview-naming` | A `@Preview` that is not `private fun Preview()` (`PreviewEmpty`, `PreviewLoading` for more in a file); in the `screenshot` package, not `private fun XScreenshot()`. `// lint:ignore preview-naming: reason` exempts one | the skill, Previews |
| `preview-app-theme` | A `@Preview` whose body does not use `AppTheme`, and does not call a `private` composable of the same file that does (one level: a `PreviewContent` helper that wraps its content in `AppTheme`, so that each preview need not; not in the `screenshot` package, where a helper fails the `screenshots` job). `// lint:ignore preview-app-theme: reason` exempts one | the skill, Pages and screenshots |
| `no-material-theme` | `MaterialTheme` in code: colours and typefaces come from `AppTheme.current`. `// lint:ignore no-material-theme: reason` exempts one line | the skill, Own `AppTheme` |
| `preview-import` | An import of `org.jetbrains.compose.ui.tooling.preview` (`.Preview` or `.*`), in code and tests: `@Preview` is `androidx.compose.ui.tooling.preview.Preview`, which `ui-tooling-preview` provides in `commonMain` too. The JetBrains one is deprecated and a different annotation, which the render of every preview in CI does not find, so its previews are never rendered or compared with `main` ([previews.md](previews.md)). `// lint:ignore preview-import: reason` exempts one | [previews.md](previews.md#the-preview-annotation) |
| `acronym-naming` | A name that a file declares (class, object, interface, typealias, function, property, parameter) or a file name with an acronym in capitals: `iOSSDKManager` for `IosSdkManager`, `userID` for `userId` | [app-conventions.md](app-conventions.md#naming) |

## The version catalog rules

They check what [app-conventions.md](app-conventions.md#every-dependency-is-in-the-version-catalog) says: every dependency and plugin is declared
in `gradle/libs.versions.toml` and used as `libs.x`, so one place holds every version and a script (the `common` bump) reads only that file.
They read the text of the Gradle files (`build.gradle.kts` of the root and of every module; not `settings.gradle.kts`, whose plugins cannot use the catalog).

| Rule | What fails |
|---|---|
| `catalog-missing` | No `gradle/libs.versions.toml`, or one that is not valid TOML |
| `catalog-common` | `common` is not a `[versions]` entry of the form `X.Y.Z`, or there is no library `common = { module = "com.lukeneedham:common", version.ref = "common" }`: [the bump of `common`](bump-common.md) finds the version only there |
| `catalog-version-ref` | A library or plugin of the catalog with its version inline (`version = "1.2.3"`), written as a string (`"group:artifact:1.2.3"`), or with a `version.ref` that is not under `[versions]`. A library with no version (a BOM manages it) passes |
| `no-inline-dependency` | A `"group:artifact[:version]"` string in `implementation`, `api`, `ksp`, `testImplementation`, `classpath` and the like of a build file, also inside `platform("...")` / `enforcedPlatform("...")`, with a version or without one (a BOM-managed `implementation("io.insert-koin:koin-android")` too): it is `implementation(libs.x)`, or `platform(libs.x)` for a BOM |
| `no-inline-plugin` | A plugin of a build file's `plugins {}` block that is not `alias(libs.plugins.x)`: `id("...")` or `kotlin("...")`. Backticked built-ins such as `` `maven-publish` `` pass |
| `no-version-constant` | A `val xVersion = "1.2.3"` at the top of a build file, or a version or coordinate in `buildSrc` |
| `no-preview-accessor` | `compose.components.uiToolingPreview` in a build file: it gives the deprecated JetBrains `@Preview`, which the render of the previews in CI does not find. Write `implementation(libs.compose.ui.tooling.preview)` (the catalog entry `org.jetbrains.compose.ui:ui-tooling-preview`, `version.ref = "compose-plugin"`) ([previews.md](previews.md#the-preview-annotation)) |

The `conventions` job runs them with the Kotlin rules. The Claude Code hook ([below](#the-same-rules-as-a-hook)) checks one `.kt` file after an edit and does not run them.

## The acronym rule, in detail

A run of capitals that ends a name, or comes before a digit, is an acronym (`userID`, `newPP`, `UTF8Decoder`). A run of three or more before
a lower case letter is an acronym followed by a word (`HTTPClient`: `HTTP` and `Client`). A run of **two** before a lower case letter is a
one-letter word and a word (`parsesAUri`, `selectedXOffset`), and passes. All-caps constants pass this rule (we do not write them, see [app-conventions.md](app-conventions.md#naming), but CI does not check that). The names the code only uses
(`JSONArray`, `IOException`, `Dispatchers.IO`) are not looked at, and neither is an `override`, whose name the supertype fixed. For the
rare name that has to stay, put `// lint:ignore acronym-naming: reason` on its line or the one above.

## The clock and random rules, in detail

Both look inside the body of one kind of function: the rule for the clock inside a function annotated `@Composable`, the
rule for randomness inside one annotated `@Preview...`. Code that is not in such a function is not looked at, so a ViewModel, a
repository and a `MockData` object may read the clock and be random; this is where the date is meant to be read. A
`@Composable` in the *type* of a parameter (`content: @Composable () -> Unit`) does not make anything a composable body, and a
mention in a comment or a string is not a use. Tests are not checked.

A clock that the UI needs (a ticking relative time) or randomness that a preview needs unseeded takes
`// lint:ignore clock-in-composable: reason` or `// lint:ignore unseeded-random-in-preview: reason` on its line, the one above it, or above the function (then it covers every use in it).

## The structure rules

The rules about how pages, ViewModels, UiStates, bottom sheets, previews and top-level functions are laid out. They read the whole app, as they pair files
(an `XPage` with its `XPageContent`), so they are in their own package, [`checks/structure/`](../checks/structure/), which `checks/conventions.py` calls: the CI job
and the hook run them together with the rules above, and the hook shows only the violations of the file just edited. Each has an id (`PAGE-1`, `VM-2`, ...) that the error
shows, and each can be silenced where it really is the exception, with a reason (below, the same way as every other rule). The name, `private` and `AppTheme` of a preview are the rules `preview-naming` and
`preview-app-theme` above, and `AndroidViewModel` is `no-android-view-model`.

### Errors and warnings

**A structure rule is a warning until it is promoted to an error.** A warning is shown on the PR as an annotation (and to Claude, after an edit, by the hook)
but does not fail the `conventions` job or block the edit. An error fails the job. The rules of the sections above are always errors; the structure rules are
warnings except those in `ERRORS` in [`checks/structure/severity.py`](../checks/structure/severity.py). The job runs at `@main` in every app, so a rule is
added to `ERRORS` only once every app that follows the standard has no violation of it: a one-line change, after the apps are fixed. Today none is promoted:
the defect-catching rules (`VM-*`, `UI-*`, `SHEET-*`, `SHOT-*`) are next, once the few violations in the apps are fixed, and the convention rules
(`PAGE-*`, `PRV-*`, `CMP-1`, `TOP-1`) follow as the apps are migrated.

### Top-level functions

| Id | Rule |
|---|---|
| `TOP-1` | The only functions at the top level of a file are extension functions (`fun String?.orDash()`, a function-type receiver too) and `@Composable` functions, previews included, and the ones the platform needs there: `expect` / `actual` / `external` functions and `main`; any other, `private` ones too, is a member of a class or an `object` ([app-conventions.md](app-conventions.md#no-top-level-functions)). The tests are not checked. Properties and constants are not covered. That an extension is generic (a standard or library type, usable in any app) is not checked: it is for the review |

### Pages and files

| Id | Rule |
|---|---|
| `PAGE-1` | `XPage`, `XPageContent`, `XViewModel` and `XUiState` are each in their own file, named after them (`HomePage.kt`, …). A file named after one of them declares it, and no other non-`private` top-level declaration: nested types and `private` helpers are fine, a sibling `HomeEvent` is not |
| `PAGE-2` | Every `XPage` has an `XPageContent` in the same package, and every `XPageContent` has an `XPage` |
| `PAGE-3` | `XPage` is public. `XPageContent` is `internal` (not public, not `private`) |
| `PAGE-4` | A page composable is never `XScreen` or `XScreenContent`, and `XView` or `XContent` of a page `X` is `XPageContent`. A ViewModel is never `XPageViewModel` or `XScreenViewModel` |
| `PAGE-5` | `XPage` calls `XPageContent` exactly once, has no `@Preview` in its file, and draws no UI of its own: its file imports nothing from `androidx.compose.foundation` or `androidx.compose.material*`. (That last part is a heuristic for "draws nothing" and the one most likely to need a `lint:ignore`) |
| `PAGE-6` | `XPageContent` is stateless: it mentions no ViewModel, Koin, `Flow` (or `collectAs…`), repository or navigator (`NavController`, `NavBackStack`, `backStack`), and when the page has an `XUiState` it takes one as a parameter |

### ViewModels: one per page, never shared

| Id | Rule |
|---|---|
| `VM-1` | A ViewModel is requested (`koinViewModel`, `viewModel`, `getViewModel`, `hiltViewModel`, `viewModels`, …) only inside an `XPage`, and only as `XViewModel`, with the type written out: `koinViewModel<HomeViewModel>()` or `val vm: HomeViewModel = koinViewModel()`. A Koin definition (`viewModel { … }`) is not a request |
| `VM-2` | A ViewModel class is requested by one page only. Two pages that ask for the same one are both reported |
| `VM-3` | No ViewModel is scoped to something several pages share: no `activityViewModel`, `sharedViewModel`, `viewModelStoreOwner =`, `LocalViewModelStoreOwner`, `ownerProducer`, and no owner, back stack entry, activity or navigation graph in the arguments of a request |
| `VM-4` | A ViewModel is never a Koin `single`, `factory` or `scoped` definition (`single { HomeViewModel(get()) }`, `singleOf(::HomeViewModel)`): a `single` is one instance for everyone. Use `viewModelOf` or `viewModel { }` |
| `VM-5` | A ViewModel holds no other ViewModel: none in its constructor, properties or body (`get<OtherViewModel>()`). A base class in its supertypes is not holding |
| `VM-6` | A concrete ViewModel (a class with a ViewModel supertype that is not `abstract` or `sealed`) is named `XViewModel` and has an `XPage` in its package |
| `VM-7` | A ViewModel declares no `SharedFlow` or `MutableSharedFlow`: a one-off event goes through a `Channel` exposed with `receiveAsFlow()` ([app-conventions.md](app-conventions.md#one-off-events)) |
| `VM-8` | A `Channel` in a ViewModel is buffered (`Channel(Channel.BUFFERED)`, not `Channel()`) and `private`: the UI gets only `receiveAsFlow()` ([app-conventions.md](app-conventions.md#one-off-events)) |

**Only an `XPage` requests a ViewModel**, so `Root` (the root composable, which is not a page) does not. A state-driven `Root`
holds a `RootCoordinator` instead: a plain class, registered with `single { }` and obtained with `koinInject()`
([app-shell.md](app-shell.md#a-state-driven-root)). The checks do not look at it: it is not a ViewModel.

State that pages share lives below the ViewModels, in a repository (a Koin `single`) that each page's own ViewModel uses
([pages.md](pages.md#names-and-files)).

### UiState

| Id | Rule |
|---|---|
| `UI-1` | An `XUiState` has an `XPage` in its package |
| `UI-2` | An `XUiState` is immutable: no `var`, no `MutableList`, `ArrayList`, `mutableStateOf` or other mutable type. Change it with `copy` |
| `UI-3` | An `XUiState` is plain data: it holds no `Flow`, `StateFlow`, `SharedFlow` or `Channel` |

### Bottom sheets

A bottom sheet is `XSheet` (the container: the sheet itself, its scrim, state, animation) that puts `XSheetContent` (what it shows,
in its own file with its own preview) in it ([pages.md](pages.md)). A composable is an `XSheet` when its name ends in `Sheet` and an
`XSheetContent` when it ends in `SheetContent`; they are matched by `X` **and package**, like the files of a page.

| Id | Rule |
|---|---|
| `SHEET-1` | Every `XSheet` has an `XSheetContent` in its package and calls it: the sheet delegates its content |
| `SHEET-2` | Every `XSheetContent` has an `XSheet` in its package |
| `SHEET-3` | A bottom sheet (`ModalBottomSheet`, `ModalBottomSheetLayout`, `BottomSheetScaffold`, `BottomSheetDialog`, …) is only used inside an `XSheet` composable (or a `private` helper in its file); a page, a card or a preview that wants a sheet calls `XSheet` |
| `SHEET-4` | `XSheetContent` knows nothing of the sheet around it: it uses no sheet, no sheet state (`SheetState`, `rememberModalBottomSheetState`) and no shared sheet layout (`SheetLayout`, `SheetDefaults`) |
| `SHEET-5` | `XSheetContent` is stateless: it mentions no ViewModel, Koin, `Flow` (or `collectAs…`), repository or navigator, like `XPageContent` (`PAGE-6`) |

Its preview is `PRV-1`, its file name and the one public composable per file `CMP-1`. The `screenshot` package is not checked for these.

### Previews and composables

| Id | Rule |
|---|---|
| `PRV-1` | Every `XPageContent` and every `XSheetContent` has a `private` `@Preview` function named exactly `Preview` in its file |
| `PRV-3` | A preview is in the file of the composable it previews: its body shows a composable declared in that file |
| `PRV-5` | A preview needs no ViewModel, Koin or Flow collection, and a URL in it comes with Coil's `LocalAsyncImagePreviewHandler`, so it never depends on the network |
| `PRV-7` | Every public or `internal` composable has a `@Preview` in its file, however short; a `private` helper does not. Exempt: a composable that returns a value (`remember…`: there is nothing to show), `Root`, `AppNavigation`, `Router` and `AppTheme` of the [app shell](app-shell.md). One that needs the camera, a video or Koin has a preview too, with those mocked; one that draws nothing (an effect) takes a `lint:ignore PRV-7` with its reason |
| `CMP-1` | A file has one public or `internal` composable, and the file is named after it. `private` helpers and previews are free |

### Screenshots

[`checks/structure/screenshots.py`](../checks/structure/screenshots.py) holds the rules of the `screenshot` package, and the
helpers that the render and README scripts read the package with (through `scripts/screenshots/check_screenshot_package.py`). The failure is on the first push and not at render time:

| Id | Rule |
|---|---|
| `SHOT-1` | A file of the package holds nothing at the top level but private `@Preview` composables without parameters, each with its own data inside ([screenshots.md](screenshots.md#the-screenshot-package)) |
| `SHOT-2` | The package has an `order.txt` that lists every screenshot once and nothing else. Only for an app that has a `readme.yml`: the apps not migrated yet are not asked for it |

## What is checked, and where

All the Kotlin files of the app, except anything under `build/`. The structure rules read the files under `src/<source set>/` of every
module except the test source sets (a name that ends in `test`). The `screenshot` package is exempt from the page rules (`PAGE-*`,
`CMP-1`), since its files carry the names of the pages they show.

A page is found by its name: a `@Composable` function that ends in `Page` is an `XPage`, one that ends in `PageContent`
is an `XPageContent`, a class that ends in `ViewModel` is a ViewModel, and a type that ends in `UiState` is a state. Pages
are matched by `X` **and package**, so `XPage`, `XPageContent`, `XViewModel` and `XUiState` of a page are in one package.

It is a text scan, not a compiler. It does not know types, only names and the text of a declaration, which is enough for
these rules and cheap to run, and it means a few rules are heuristics (`PAGE-5`'s imports, the name patterns). It does not judge what only a person can: whether a preview really shows the composable, or whether some state
belongs in a repository.

**Not checked yet:** the route of a page (`Route.X` in the one `sealed interface Route`, and the `entry<Route.X>` that
calls `XPage`), the touch targets, the strings in `strings.xml`, and the screenshot package's mock data
beyond what `SHOT-1` reads.

## When it is the exception: `lint:ignore`

There is one way to silence a violation, for every rule on this page: a comment `// lint:ignore RULE: reason`, with `RULE` the id of a structure rule
(`PRV-7`) or the name of any other rule (`acronym-naming`). If a rule does not fit one declaration, say why on the line or the line above it:

```kotlin
// lint:ignore PRV-7: an effect, it draws nothing
@Composable
internal fun CameraSurface(…) { … }
```

The reason is required: a `lint:ignore` with none, or for a rule that is not on this page, is itself an error
(`IGNORE-1`) and silences nothing. The comment silences that one rule for the violation it sits above or beside: from the line above
the declaration (or its first annotation) down to the line the violation is reported on. It never silences a file. Use it for a real exception, not for a violation you have not got round to.

## Where the structure rules are, and how to change one

[`checks/structure/`](../checks/structure/), one module for each group of ids on a shared base (`scan.py`, the Kotlin scanner, and `model.py`, the files of the app and `Violation`), each with a `RULES` dict (id and one line) and a `check(ctx)`: `toplevel.py`, `pages.py`, `viewmodels.py`, `sheets.py`, `previews.py`,
`screenshots.py` (which also has the helpers that the scripts of CI read the screenshot package with), and `severity.py` (which rules are errors). A new group is a new module, added to `checks()` in `model.py`.
Tests: [`tests/test_structure.py`](../tests/test_structure.py). A test fails if the ids here and in the `RULES` differ.

## Changing a rule

The rule goes in the docs it comes from first, then in the script, with a test in
[`tests/test_check_conventions.py`](../tests/test_check_conventions.py) for what it finds and for what it must leave alone. Run the script on the
apps before it is merged: the job runs at `@main` in every app, so a rule that the apps break fails all their PRs at once.

## The same rules, as a hook

The checker also runs in Claude Code, as a `PostToolUse` hook of every `kmp` app (`.claude/hooks/check_conventions.py`, wired up by
the sync, [sync.md](sync.md)). After an edit of a `.kt` file it checks that one file, with the rules that need nothing else of the app (not
`koin-required`), and exits 2 with the errors, which Claude Code shows to Claude at once; a warning is passed to Claude as context and does not block. The hook is a few lines ([hooks-and-checks.md](hooks-and-checks.md)) that call `checks/conventions.py`, the code the job runs, so the two cannot disagree.

## UI test rules

The `UIT-1`..`UIT-24` rules ([`checks/structure/uitests/`](../checks/structure/uitests/)) check the UI tests, the tags objects and the `demos` of `pr.json` ([ui-tests.md](ui-tests.md#the-rules-uit-), which lists each). They read the instrumented source set (`src/androidInstrumentedTest`, `src/androidTest`), which no other rule reads, and are **inert for an app that has no UI tests**. Warnings: `UIT-4b`, `8`, `11`, `14`, `21`, `24`; the rest fail the PR. `// lint:ignore UIT-n: reason` exempts one.
