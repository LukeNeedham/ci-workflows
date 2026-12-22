# App conventions

The libraries and code patterns every app uses, beyond the architecture basics in
[new-app.md](new-app.md#5-app-architecture). Defaults for a normal app: if the user asks for something
else, do that instead. Check the current stable version of every library before adding it.

The architecture and naming rules here and in [new-app.md](new-app.md) are checked by CI on every PR: see [conventions-check.md](conventions-check.md).

- [Naming](#naming)
- [Libraries](#libraries)
- [Strings](#strings)
- [Theme](#theme)
- [Composables and previews](#composables-and-previews)
- [One-off events](#one-off-events)
- [Touch targets](#touch-targets)
- [Toolbar actions are icon buttons](#toolbar-actions-are-icon-buttons)
- [Release builds](#release-builds)

## Naming

**An acronym or initialism is an ordinary word in a camel case or Pascal case name: only its first letter is a capital.**
`IosSdkManager`, not `iOSSDKManager`. This holds for every class, interface, object, function, property, parameter, file and
enum entry we write, whatever the acronym and however short:

| Not | But |
|---|---|
| `iOSSDKManager` | `IosSdkManager` |
| `HTTPClient`, `parseJSON` | `HttpClient`, `parseJson` |
| `UserDTO` | `UserDto` ([networking.md](networking.md#dtos-xdto)) |
| `UIState`, `userID` | `UiState`, `userId` |
| `URLBuilder`, `apiURL` | `UrlBuilder`, `apiUrl` |
| `HTMLParser`, `XMLNode` | `HtmlParser`, `XmlNode` |

**No all-caps names, for anything.** Kotlin and Android code does not use `SCREAMING_SNAKE_CASE` any more, and neither do we, in
game and other "pattern-heavy" code too:

- **Enum entries are upper camel case** (`GamePhase.GameOver`, `ToadKind.Purple`), like the entries of any sealed type.
- **Constants are camel case**, named like any other property: a `const val`, or a `val` of an object or of the top level that holds a
  fixed value (`const val maxRetries = 3`, `SnakeTuning.speed`, a private `val gold = Color(...)`). Group tuning numbers in small
  objects named after what they tune, not in one object of everything.

| Not | But |
|---|---|
| `GAME_OVER` (enum entry) | `GameOver` |
| `API_URL`, `MAX_RETRIES` | `apiUrl`, `maxRetries` |
| `val GOLD = Color(...)` | `val gold = Color(...)` |

Packages stay all lower case (`com.example.app.sdk`). The one exception is a name we do not choose: an override or a call of a library or
platform API keeps the name it has (`getURL()`, `Dispatchers.IO`, `Float.MAX_VALUE`), and a name a serialization format fixes is kept
in `@SerialName`, not in our own property name.

**Small classes with one job.** A game, an engine or a "manager" is no reason for a God class. Give each job its own class with a
tight responsibility, and let a thin class step them in order: a world that only steps an effect tracker, a spawner, a feeding
rule and a particle system, not one that does all of it; a snake split into head, body and wall bounce; a renderer file that draws
one thing. A class that needs "and" to describe it is two classes.

## Libraries

| Need | Use |
|---|---|
| Dependency injection | Koin ([new-app.md](new-app.md#5-app-architecture)) |
| Images | Coil 3 (`io.coil-kt.coil3`), `AsyncImage` |
| Serialization | `kotlinx.serialization` (also what Navigation 3 keys use) |
| Structured data | Room |
| Settings and small key-value data | DataStore (not `SharedPreferences`) |
| Networking | Ktor client with the OkHttp engine (`ktor-client-okhttp`), only for apps that make network calls, added by the optional skill `networking-setup` (a new app has none of it, nor the `INTERNET` permission). Models, mapping and the debug kit network log are in **[networking.md](networking.md)** |
| Date and time | `kotlinx-datetime` |
| Audio and video | Media3 (ExoPlayer) |

Do not add a second library for a job in this table. Anything else not listed is the app's own choice.

### Every dependency is in the version catalog

All dependencies and plugins are declared in `gradle/libs.versions.toml` and used through the generated `libs`
accessors, in the app module and the root build file alike:

- **Versions** are entries under `[versions]`, libraries under `[libraries]` with `version.ref` (a BOM is used as
  `implementation(platform(libs.x))`), plugins under `[plugins]` (used as `alias(libs.plugins.x)`).
- **Never** an inline version string (`implementation("io.insert-koin:koin-android:4.0.0")`), a version constant in
  `buildSrc` (a `deps` object), or a `val` at the top of a build file. An app has no `buildSrc` for versions.
- One place to look, one place to bump, and scripts (the `common` bump, a dependency update) only have to read one
  file.

The layout is in the template catalog,
[`templates/new-app/gradle/libs.versions.toml.tmpl`](../templates/new-app/gradle/libs.versions.toml.tmpl). Moving an
app that still has versions elsewhere is a move, not an upgrade: keep the versions, the dependency tree must not change.

### The version of `common`

The version of the shared library lives in **one place in every app**: the `common` entry under `[versions]` of
`gradle/libs.versions.toml`, used through the library entry `common = { module = "com.lukeneedham:common", version.ref = "common" }`
as `implementation(libs.common)`. Never a string in a build file (`"com.lukeneedham:common:1.0.0"`), never a constant in
`buildSrc`. CI bumps a non-breaking release of `common` in every app by an auto-merge PR
([bump-common.md](bump-common.md)), and it finds the version only there: an app that keeps it elsewhere is
reported as needing a person. An app with no version catalog yet gets one with just these two entries.

## Strings

**All user-visible text lives in `strings.xml`.** No hard-coded text in composables, ViewModels or
anywhere else: use `stringResource(R.string.…)` in composables, and pass a string resource id (or a
small sealed type) up from ViewModels rather than a finished `String`. This includes content
descriptions.

## Theme

Every app has its own `AppTheme`, set up by hand with a composition local. **The app never uses
`MaterialTheme`**: nothing in the app reads `MaterialTheme.colorScheme`, `.typography` or `.shapes`.
Everything reads `AppTheme.current` (or whatever the app names its local): a colour is `AppTheme.current.colors.background`, a typeface `AppTheme.current.typefaces.body`.

```kotlin
val LocalAppTheme = staticCompositionLocalOf<AppThemeValues> { error("No AppTheme provided") }

@Composable
fun AppTheme(content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalAppTheme provides AppThemeValues(/* … */), content = content)
}

object AppTheme {
    val current: AppThemeValues @Composable get() = LocalAppTheme.current
}
```

- The theme holds **colours** and **typefaces** (font families), in **one** class (`AppThemeValues`) behind **one** composition
  local. Light and dark are decided here. **Things are grouped**: every colour sits in `AppThemeValues.colors` (a nested data class,
  `AppThemeValues.Colors`), never directly in `AppThemeValues`, which holds the groups (`colors`, `typefaces`) so that a new kind of
  value gets its own place. A colour is read `AppTheme.current.colors.border`.
- **Typefaces are grouped the same way**: every font family is a field of the nested `AppThemeValues.Typefaces`, read
  `AppTheme.current.typefaces.title`, **named for its use** (`body`, `title`, `poem`), without `font` or `family` in the name. An app with one typeface
  has `Typefaces` with one field, `body`; add a field when a text gets its own typeface. 
- **Group colours that belong together, to any depth.** A group is a nested class of `Colors` (or of another group), and grouping is
  encouraged: as soon as **two** colours share a name prefix or are used for the same component, they go in a group named for it, and a
  colour that stands alone stays where it is. So `sliderThumb` and `sliderActiveTrack` are `colors.slider.thumb` and `colors.slider.activeTrack`,
  and a card's fill and its text are `colors.card.background` and `colors.card.text`. There is **no limit to the depth**, and a group sits
  next to plain colours: nest as deep as makes the read clearer (`colors.app.destination.slider.thumb`), no deeper.
  - **Name a colour for what it draws**: `background`, `border`, `text`, `icon`; `content` only when one colour draws both. Text with no component
    around it is the general `text` group, `colors.text.primary` and `colors.text.secondary`. The text of a component is in its group,
    `colors.card.text`, and `colors.card.text.primary` and `.secondary` when it has two.
  - **The naming rule above applies in every group**: named for the use, never for a Material slot, and the same name may exist in two groups with
    its own value in each.
  - **A surface that must not affect another is a group too.** An app with a second surface that has to stay independent of the first (a keyboard
    drawn inside other apps, a widget, a screen on another form factor) gives it a group of its own, named for the surface:
    `AppThemeValues.Colors.App` and `AppThemeValues.Colors.Keyboard`, read `colors.app.border` and `colors.keyboard.accent`. Restyling one then cannot
    change the other. `toDebugTheme()` maps the group of the app's own UI (`colors.app.X`).
  - **Light and dark still are one instance of `AppThemeValues.Colors` each**, in `LightColors.kt` and `DarkColors.kt`, with an instance of each group
    inside it (`AppThemeValues.Colors(app = AppThemeValues.Colors.App(...), keyboard = AppThemeValues.Colors.Keyboard(...))`). `Typefaces` can be
    grouped the same way.
- **`AppThemeValues.kt` only defines, and `Colors` holds only colour values.** The file holds the data classes of the theme
  (`AppThemeValues`, `Colors` and its groups, `Typefaces`) and nothing else: no function, no companion object, no computed
  property. **It uses nothing from the rest of the app**: no import that is not a Compose type (`Color`, `FontFamily`,
  `Immutable`), and no reference to another type of its package either (a button style, a page, a view model), which
  compiles without an import. Every field of `Colors` is a `Color` or a group of colours (a nested data class, with the
  same rule), so the class is data and can only be read. Whatever picks or computes a colour is in the code that uses it:
  the composable that maps its own style to the colours of a group, and the colours files that write out every value, a
  derived one included (`disabledContent = ink.copy(alpha = 0.38f)`). The theme then knows nothing of the app, and the
  app can change without it.
- **Light and dark: only the colours differ.** `AppThemeValues.kt` holds the class with both nested classes. The colours of each look are an
  instance of `AppThemeValues.Colors` in a file of its own: `LightColors.kt` (`internal val LightColors = AppThemeValues.Colors(...)`) and
  `DarkColors.kt`. The typefaces are the same in both, so they are built **once**, in `AppTheme`, never repeated per look:

  ```kotlin
  val values = AppThemeValues(
      colors = if (darkTheme) DarkColors else LightColors,
      typefaces = AppThemeValues.Typefaces(body = FontFamily.Default),
  )
  ```

  An app with one look has one colours file (`LightColors.kt` or `DarkColors.kt`) and no `if`. Never a `LightAppThemeValues` and a
  `DarkAppThemeValues`: they would repeat the typefaces. If an app computes its colours at runtime (a system dynamic scheme, say), `AppTheme` builds
  the `Colors` itself and there are no colours files.
- **A colour is named for what it is used for, never for a Material slot.** There is no fixed list of names: each app has the colours it
  needs, named for where they go, and they vary from app to app. For example `background` (behind every page), `border`,
  `text.primary`, `card.background`, `accent.text` (text on the accent), `status.failed`, `status.installed`
  (a colour with no partner stays flat, `text` when it is the only text colour, until a second one makes it a group): the name says
  where the colour goes, so reading `AppTheme.current.colors.border` says what is drawn. Never `primary`, `onPrimary`, `secondary`, `surface`,
  `surfaceVariant`, `onSurface`, `outline`, `error`, `tertiaryContainer` and the like: those say nothing about the use, and tie
  the app to a design system it does not use. Add a name when a colour has a **new meaning**, and give a new meaning its own
  name even when its value is the same as another's today (light and dark can then differ later). The library's `DebugTheme` does use slot names (it is a
  library with no theme of the app's): the app translates its own names to them in `toDebugTheme()`, in one place.
- **No fixed text styles.** Do not define a `titleLarge`-style scale. Each composable sets its own font
  size and line height inline, and takes only the typeface from the theme. Shared styles hide how
  big text really is where you read the code.
- If a Material 3 component is used, give it its colours explicitly from the app theme. The component
  must not fall back to `MaterialTheme` defaults.
- **The shared library's pages** use no Material either: the app maps its theme to a `DebugTheme` and
  passes it to `ProvideDebugSettings` ([using-the-library.md](using-the-library.md#the-theme-of-the-pages)).
  `ProvideDebugSettings` therefore goes *inside* `AppTheme`.

## Composables and previews

<a id="previews"></a>

- **One composable per file**, named after it, with its `@Preview` in the same file. Skip this for
  trivial composables (a few lines, used by one parent only): keep those next to their parent.
- **A preview is a `private` function in the file of its composable, named `Preview`.** A file with several previews
  (other data: empty, loading, error) keeps `Preview` for the main one and adds a differentiator to the others:
  `PreviewEmpty`, `PreviewLoading`. It is `private` so that the same name in every file never clashes, and the name says
  nothing about the composable because the file does. The previews of the `screenshot` package are the exception: they
  are named `XScreenshot`, since their names are unique across the package and become the images and the lines of
  `order.txt` ([screenshots.md](screenshots.md)).
- **The content of a bottom sheet is its own composable, in its own file, with its own preview**: `XSheetContent` in
  `XSheetContent.kt`, stateless and independent of the sheet (`XSheet`, which only draws the sheet around it), see [pages.md](pages.md).
- **Every composable has a preview, except trivial ones.** Previews wrap the content in `AppTheme` and
  use fake `UiState` / sample data, so they need no ViewModel, Koin or network.
  When a file has several previews, one `private` helper of the file may wrap the content in `AppTheme` and each preview call it, instead of
  repeating the wrapper (the `preview-app-theme` check accepts that: one level, in the same file, `private`). Not in the `screenshot` package: each screenshot stands alone, so each wraps `AppTheme` itself ([screenshots.md](screenshots.md)).
- **Every page is an `XPage` and an `XPageContent`**, defined in [pages.md](pages.md): `XPage` holds its own `XViewModel` (one per page, **never shared between pages**) and
  delegates all UI to the stateless, `internal` `XPageContent` (state down, events up), which always has at least one `private` general preview in its file
  (`private fun Preview()`), in the file `XPageContent.kt`; `XPage`, `XViewModel` and `XUiState` each have their own file too. Any README screenshots are separate (a page can have several, or none): a file per page that has some in the
  app's `screenshot` package, with its own mock data ([screenshots.md](screenshots.md)).

## Clocks and randomness in composables

A preview, and so the previews comparison of a PR, must show the same image every time it is rendered. Two things break that.

- **No composable reads the clock.** Not `LocalDate.now()`, `Clock.System.now()`, `System.currentTimeMillis()` or anything
  like them, in the composable or in a lambda of it (`LaunchedEffect`, `onClick`). The date or time comes from the
  ViewModel (which takes it from a repository that reads the clock and, when the app shows a date, changes it at
  midnight), and goes down as a parameter (`today: LocalDate`) like any other state. The previews and the screenshots then pass a
  fixed date, and the composable behaves the same in the preview, in a test and on a phone. `Day.isToday` that reads the clock in
  its constructor is the example of what not to do: `isToday` is `day.date == today`, with `today` a parameter.
- **A preview uses no unseeded randomness.** `Random.nextInt()`, `Random.Default`, `list.shuffled()`, `list.random()`,
  `UUID.randomUUID()` and `Math.random()` give another image on every render. `Random(3)` (a seeded `Random`) is fine, and so is
  `list.shuffled(Random(3))`.

A clock that the UI needs by its nature, such as a relative time ("5 s ago") that keeps counting, may stay in a composable:
put `@Suppress("ClockInComposable")` on its line, the one above, or on the function, with a comment saying why. The same goes for
`@Suppress("UnseededRandomInPreview")`. CI checks both rules ([conventions-check.md](conventions-check.md)).

## One-off events

State goes in the `UiState` `StateFlow`. **One-off events** (navigate, show a snackbar, share) go
through a `Channel` the ViewModel exposes as a `Flow` (`Channel<Event>(Channel.BUFFERED)` with
`receiveAsFlow()`), collected once in the composable. Never put an event in `UiState`, and never use a
`SharedFlow` for it: an event with no collector, or two collectors, is lost or doubled.

## Touch targets

Everything clickable is **at least 48dp high and 48dp wide**, whatever it looks like. Use
`Modifier.minimumInteractiveComponentSize()` on the clickable element to guarantee it, rather than
sizing the visuals up.

## Toolbar actions are icon buttons

**In a top app bar (the toolbar), an action is an icon button, never a text button.** `Previous`, `Settings` or `Save` in words in the
toolbar is how an iOS bar looks, and we follow Material: the way back is an arrow icon, the other actions are icons (history, settings, a
check), each in a 48dp by 48dp touch target ([Touch targets](#touch-targets)) with a `contentDescription` from `strings.xml`, so that the
words are still there for TalkBack. The main action of a page that adds something is a floating action button, and the one that
finishes a form (Save) is a filled button below the form, not a word in the bar.

Text buttons are fine elsewhere (a dialog, a sheet, a form, a card), and **by default we prefer icon buttons** wherever an icon says
it clearly. This is a default: **an app can overrule it in its own `CLAUDE.md`** (outside the managed block), and the app's own
preference then wins, as with every default on this page.

## Release builds

Release builds enable minification: `isMinifyEnabled = true` (and `isShrinkResources = true`) in the
`release` build type, with `proguard-android-optimize.txt` and the app's `proguard-rules.pro`. Add
keep rules for what needs them (serialization, Room, reflection) and check a release build still
starts, because debug builds on CI do not exercise R8.
