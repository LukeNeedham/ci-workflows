# The conventions check

Every pull request of an app runs the **`conventions`** job of [`android_pr.yml`](../.github/workflows/android_pr.yml). It reads the Kotlin
code with [`scripts/check_conventions.py`](../scripts/check_conventions.py), which only runs the rules of [`checks/conventions.py`](../checks/conventions.py) and fails the PR with an annotation (file and line) on every line
that breaks one of the rules below. It builds nothing, so it needs no settings and no setup in the app, and it runs alongside the build.
To run it on your machine: `python3 scripts/check_conventions.py path/to/app`.

It checks the **code** with the rules below, and the **Gradle files and the version catalog** with the five `catalog-*`, `no-inline-*` and `no-version-constant` rules ([checks/catalog.py](../checks/catalog.py), [below](#the-version-catalog-rules)). It skips `build/`, `.gradle/` and the like. The tests (`test/`, `androidTest/`,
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
| `preview-naming` | A `@Preview` that is not `private fun Preview()` (`PreviewEmpty`, `PreviewLoading` for more in a file); in the `screenshot` package, not `private fun XScreenshot()`. `@Suppress("PreviewNaming")` exempts one | the skill, Previews |
| `preview-app-theme` | A `@Preview` whose body does not use `AppTheme`, and does not call a `private` composable of the same file that does (one level: a `PreviewContent` helper that wraps its content in `AppTheme`, so that each preview need not; not in the `screenshot` package, where a helper fails the `screenshots` job). `@Suppress("PreviewAppTheme")` exempts one | the skill, Pages and screenshots |
| `no-material-theme` | `MaterialTheme` in code: colours and typefaces come from `AppTheme.current`. `@Suppress("NoMaterialTheme")` exempts one line | the skill, Own `AppTheme` |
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
| `no-inline-dependency` | A `"group:artifact[:version]"` string in `implementation`, `api`, `ksp`, `testImplementation`, `classpath` and the like of a build file: it is `implementation(libs.x)`, or `platform(libs.x)` for a BOM |
| `no-inline-plugin` | A plugin of a build file's `plugins {}` block that is not `alias(libs.plugins.x)`: `id("...")` or `kotlin("...")`. Backticked built-ins such as `` `maven-publish` `` pass |
| `no-version-constant` | A `val xVersion = "1.2.3"` at the top of a build file, or a version or coordinate in `buildSrc` |

The `conventions` job runs them with the Kotlin rules. The Claude Code hook ([below](#the-same-rules-as-a-hook)) checks one `.kt` file after an edit and does not run them.

## The acronym rule, in detail

A run of capitals that ends a name, or comes before a digit, is an acronym (`userID`, `newPP`, `UTF8Decoder`). A run of three or more before
a lower case letter is an acronym followed by a word (`HTTPClient`: `HTTP` and `Client`). A run of **two** before a lower case letter is a
one-letter word and a word (`parsesAUri`, `selectedXOffset`), and passes. All-caps constants pass this rule (we do not write them, see [app-conventions.md](app-conventions.md#naming), but CI does not check that). The names the code only uses
(`JSONArray`, `IOException`, `Dispatchers.IO`) are not looked at, and neither is an `override`, whose name the supertype fixed. For the
rare name that has to stay, put `@Suppress("AcronymNaming")` on its line or the one above.

## The clock and random rules, in detail

Both look inside the body of one kind of function: the rule for the clock inside a function annotated `@Composable`, the
rule for randomness inside one annotated `@Preview...`. Code that is not in such a function is not looked at, so a ViewModel, a
repository and a `MockData` object may read the clock and be random; this is where the date is meant to be read. A
`@Composable` in the *type* of a parameter (`content: @Composable () -> Unit`) does not make anything a composable body, and a
mention in a comment or a string is not a use. Tests are not checked.

A clock that the UI needs (a ticking relative time) or randomness that a preview needs unseeded takes
`@Suppress("ClockInComposable")` or `@Suppress("UnseededRandomInPreview")` on its line, the one above it, or the function (then it covers every use in it); give the reason in a comment.

## Changing a rule

The rule goes in the docs it comes from first, then in the script, with a test in
[`tests/test_check_conventions.py`](../tests/test_check_conventions.py) for what it finds and for what it must leave alone. Run the script on the
apps before it is merged: the job runs at `@main` in every app, so a rule that the apps break fails all their PRs at once.

## The same rules, as a hook

The checker also runs in Claude Code, as a `PostToolUse` hook of every `kmp` app (`.claude/hooks/check_conventions.py`, wired up by
the sync, [sync.md](sync.md)). After an edit of a `.kt` file it checks that one file, with the rules that need nothing else of the app (not
`koin-required`), and exits 2 with the violations, which Claude Code shows to Claude at once. The hook is a few lines ([hooks-and-checks.md](hooks-and-checks.md)) that call `checks/conventions.py`, the code the job runs, so the two cannot disagree.
