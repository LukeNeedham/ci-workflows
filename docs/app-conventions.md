# App conventions

The libraries and code patterns every app uses, beyond the architecture basics in
[new-app.md](new-app.md#5-app-architecture). Defaults for a normal app: if the user asks for something
else, do that instead. Check the current stable version of every library before adding it.

The architecture and naming rules here and in [new-app.md](new-app.md) are checked by CI on every PR: see [conventions-check.md](conventions-check.md).

- [Naming](#naming)
- [No top-level functions](#no-top-level-functions)
- [Libraries](#libraries)
- [Strings](#strings)
- [Theme](#theme)
- [Composables and previews](#composables-and-previews)
- [One-off events](#one-off-events)
- [Touch targets](#touch-targets)
- [Toolbar actions are icon buttons](#toolbar-actions-are-icon-buttons)
- [Destructive actions ask for confirmation](#destructive-actions-ask-for-confirmation)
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

## No top-level functions

**A function is a member of a class or an `object`. The only functions at the top level of a file are extension functions and
composable functions** (previews are composables), **and the ones that the platform or the language needs there: the `expect` and
`actual` functions of a Kotlin Multiplatform app, an `external` function (a bridge to JavaScript or native code), and `main`.** 

**Logic that is not a method of anything**, a helper, a mapper, a parser, **goes where it belongs**: in the class that owns the data
(a repository, a ViewModel, a state holder), or in an `object` named for what it does (`object CalendarDayIndex { fun resolveCurrent(...) }`,
`object RequiredPermissionIcon`) when no class owns it. A `private` helper at the top of a file is a top-level function too: make it a
`private` member of the class or object that uses it, or a `private object` in the file.

**An extension function is for something generic**: it adds to a standard or library type something that any app could use
(`fun Int.toDp()`, `fun String?.orDash()`, `fun <T> List<T>.second()`), and it sits in a file of its own with the others like it. It is
not a way to avoid an `object`: a function about the days of this diary, the permissions of this app or the routes of this
navigation is app logic and is not an extension of `List<Day>`, `RequiredPermission` or `NavBackStack`. The check cannot tell the two
apart, so this part is for the author and the review to hold to.

It is checked by CI (`TOP-1`, [conventions-check.md](conventions-check.md)), in the code of the app and not in its tests. Any other exception takes a `// lint:ignore TOP-1: reason`. Top-level properties and
constants are not covered by this rule.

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

The version is `X.Y.Z`. A pre-release of the library (`X.Y.Z-prN.M`) passes this check too, and the `common-version` job keeps it off
the default branch ([library-prereleases.md](library-prereleases.md)).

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
  passes it to `DebugRoot` ([using-the-library.md](using-the-library.md#the-theme-of-the-pages)).
  `DebugRoot` therefore goes *inside* `AppTheme`.

## The debug bar is on every page

`DebugRoot` draws the debug bar (the PR's title, the AppHub button, the Notes button) in a debug build that was installed by AppHub, and **it must be visible on every page of the app**, full-screen ones included.
Everything the app shows is composed inside the content of `DebugRoot` and **stays within the bounds it is given**: a full-screen viewer (an image viewer, a player, a map) is laid out in the space below the bar,
and nothing may size itself past its parent or draw over the bar. In particular, do not put full-screen content in a separate window (`Dialog`, `Popup`, a second activity) or let an image grow to its own size: the bar
is hidden, and a tester can no longer open the note, the PR or the debug pages from that page. When you add or change a full-screen screen, open it in a debug build and check that the bar is still there.

## Composables and previews

<a id="previews"></a>

**The rules of this section, of [pages.md](pages.md) and of the ViewModels and states are checked by CI** (the `conventions`
job of every PR, [conventions-check.md](conventions-check.md)): a PR that breaks one fails.

- **One composable per file**, named after it, with its `@Preview` in the same file. A helper that only one composable
  uses is `private` and sits next to it.
- **A preview is a `private` function in the file of its composable, named `Preview`.** A file with several previews
  (other data: empty, loading, error) keeps `Preview` for the main one and adds a differentiator to the others:
  `PreviewEmpty`, `PreviewLoading`. It is `private` so that the same name in every file never clashes, and the name says
  nothing about the composable because the file does. The previews of the `screenshot` package are the exception: they
  are named `XScreenshot`, since their names are unique across the package and become the images and the lines of
  `order.txt` ([screenshots.md](screenshots.md)).
- **The content of a bottom sheet is its own composable, in its own file, with its own preview**: `XSheetContent` in
  `XSheetContent.kt`, stateless and independent of the sheet (`XSheet`, which only draws the sheet around it), see [pages.md](pages.md).
- **Split every UI into small stateless composables, each with several previews** (not only the page). Every section of a page that has a look of
  its own (a search box, a filter row, a card, a header, the rows of a list) is its own `internal` composable in its own file: stateless (state down,
  events up; no ViewModel, Koin or `Flow`), with **several** `private` previews of its different setups, each with its own mock data (empty, filled, one item, many,
  long text, picked, loading, error), so every variant can be seen without running the app. State that a section needs, even a query or a picked
  filter that only the page keeps with `remember`, is a parameter of the section: the page keeps the `remember` and only puts the sections together. The page content may take
  the starting state of such a section as parameters with defaults, so that its previews can show the page in each mode (search open, a filter picked). Write new code
  this way by default, and when you change existing code that has a section of its own, extract it.
- **Every public or `internal` composable has a preview, however small**, and **a new composable is written together with
  its preview** (a changed one gets its preview updated). A `private` helper needs none. Previews wrap the content in
  `AppTheme` and use fake `UiState` / sample data, so they need no ViewModel, Koin or network, and what needs the camera,
  a video or the like is **mocked** (a placeholder, as the app's video player already does in inspection mode): a preview that
  cannot render fails in CI's renders as it would in an IDE. Only a composable that returns a value, or that draws nothing
  (an effect), has none, with a `lint:ignore PRV-7` and its reason; `Root`, `AppNavigation`, `Router` and `AppTheme` of the app
  shell are exempt by name.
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
put `// lint:ignore clock-in-composable: why` on its line, the one above, or above the function. The same goes for
`// lint:ignore unseeded-random-in-preview: why`. CI checks both rules ([conventions-check.md](conventions-check.md)).

## One-off events

State goes in the `UiState` `StateFlow`. **One-off events** (navigate, show a snackbar, share) go
through a `Channel` the ViewModel exposes as a `Flow` (`Channel<Event>(Channel.BUFFERED)` with
`receiveAsFlow()`), collected once in the composable. Never put an event in `UiState`, and never use a
`SharedFlow` for it: an event with no collector, or two collectors, is lost or doubled.

The channel is **buffered** because the UI may not be collecting when the event fires (a rotation, the app in the
background): the buffer holds it until the UI collects again, and it is delivered once. An unbuffered `Channel()` makes
`send` wait for a collector. Keep the `Channel` `private` and expose only `receiveAsFlow()`. **Send with `send(...)`
from a coroutine** (`viewModelScope.launch`): it suspends if the buffer is ever full and never drops the event. Use
`trySend(...)` only where you cannot suspend (a plain callback), since it drops the event when the buffer is full.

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

## Destructive actions ask for confirmation

**Every destructive action has a confirmation dialog.** A button (or swipe, menu item or gesture) that deletes, removes, clears, resets or otherwise
throws away something the user made or saved (a contact, a note, a list, a history, an account, a download) never does it on the first tap: it opens
a dialog that names what will be lost, with a cancel button and a confirm button whose text says the action (`Remove`, `Delete`, not `OK`). Only the
confirm button does it; back, a tap outside and cancel leave everything as it was.

- **When you add such an action, add its dialog in the same change**, without being asked: a stateless `internal` composable in its own file, with
  its previews ([Composables and previews](#composables-and-previews)), and the text in `strings.xml`. The page keeps the state of whether the dialog
  is open and only puts it together. A flow test of the feature covers it ([ui-tests.md](ui-tests.md)).
- **A destructive action that already exists without one is not changed on your own.** When the work you are doing touches such an action and you see
  that it has no confirmation, **ask the user** whether to add one to it, and do it only if they say yes. Do not add it unasked, and do not skip it
  silently either: ask once, in the same message as the rest of your report.
- Not destructive, so no dialog: an action that can be undone at once (a snackbar with *Undo* is fine instead), or that only hides something.
- This is a default: an app can overrule it in its own `CLAUDE.md` (outside the managed block).

## UI tests

A new feature gets Compose UI tests that run on an emulator in CI, and the PR lists the tests to record as demo videos in `pr.json`. Tags are `XPageTags` objects with descriptions, tests are `XFlowTest` classes that use only the DSL of `common-uitest`, shared setup is `XFlowRoutines`. The whole
feature, the `UIT-*` rules and the CI behaviour are in [ui-tests.md](ui-tests.md). Existing code is not given tests unless asked.

## Room databases open a newer version too

While testing, the builds of several branches are installed one over the other, and a branch may have raised the database version. The
build installed last then meets a database **newer than its own code**, and Room crashes on launch with
`A migration from 5 to 4 was required but not found`. A build must therefore be able to migrate **down** as well as up: every change of a
schema is written both ways, and no build ever crashes on a database of a newer version.

> **The downgrade is for debug builds only.** It drops data (see below), so it is registered `if (BuildConfig.DEBUG)` and never in a release
> build: a release build that meets a newer database keeps Room's crash, which loses nothing. The forward migrations are in every build.

- **Forward** as always: a `Migration(n - 1, n)` for each new version, and the version number in one `const val` (`TicketDatabase.version`)
  that the `@Database` annotation uses.
- **Backward**: a build cannot know what a later version looks like, so a `Migration(n, n - 1)` written for one step helps only builds that
  contain it, and the crash is in the older build. So every app with Room has a `XDowngrade` object (`TicketDowngrade` in Wallet) that
  registers, **in a debug build only**, with `addMigrations(..., *XDowngrade.migrations())`, a migration from each of the next 20 versions above the app's own *down
  to* its own version. Each one **rebuilds every table as the current entities describe it**: rename the table to `x_old`, `CREATE TABLE` it
  as the entity says, copy the columns that exist in both (read the old ones with `PRAGMA table_info`), drop `x_old`. The columns the build
  does not know are dropped with their data; the rows stay, and the files of the app stay.
- **Whenever an entity changes** (a new version, a new column, a new table), change the `CREATE TABLE` statements of `XDowngrade` in the same
  PR, so that they say exactly what Room expects: Room validates the schema after a migration and a statement that differs crashes again. This
  is the backward half of the migration: **never raise the version without it**.
- **Read what a newer build wrote without dropping the row**: a column the build does not know is ignored, and a stored value it does not
  know (the name of an enum entry another branch added, such as a ticket type) falls back to a default (`Other`, `Unknown`) with a logged
  warning. A row that fails to decode must never disappear from the lists: it looks exactly like lost data.
- Never `fallbackToDestructiveMigration*` as the answer: it deletes the tickets, lists or notes of the user.

**Why this is safe enough, and what it still loses.** A downgrade drops the columns the older build does not know, with their data. The
rows and the files stay, and what a newer build wrote there is not recovered when the newer build is installed again (it only runs its
forward migrations again, which fill the columns with their defaults). So the downgrade is a tool for testing, and has three safeguards:

- **Debug builds only.** `XDowngrade.migrations()` is registered only `if (BuildConfig.DEBUG)`. A release build that meets a newer database
  (a user who rolls back to an older version) keeps Room's crash, which loses nothing, instead of silently dropping data.
- **A copy before anything is dropped.** Before it builds the database, a debug build reads the file's `user_version` and, when it is higher
  than the app's own, copies the database and its `-wal` and `-shm` files aside (`wallet-v7.db.bak`, one per version, a later downgrade from
  the same version replaces it). The copy happens before Room opens the file, in plain files, because a migration runs inside a transaction
  and cannot copy the database it is changing. It never throws: a copy that fails is logged and the app opens as it would.
- **The table cannot drift from the entity.** A unit test compares the column names of `XDowngrade`'s `CREATE TABLE` with the fields of
  the entity, so a column that is added to one and not the other fails the test and not the next downgrade (Room checks the table after a
  migration and crashes on a difference). Room's own check is the net under it: a migration runs in a transaction, so a table that does not
  match rolls back and nothing is left half-migrated.

Known gaps: two branches that raise the version to the same number with different schemas cannot be told apart (Room's schema check still
crashes); a newer build that changes what an existing column means is copied as it is, and the older build may not read those rows (it logs
them and leaves them out of the lists, it never deletes them).

## Deep links

Every link that opens an app is an https link of the form **`https://www.lukeneedham.com/applink/<app>/<whatever the app wants>`**, where `<app>` is the
app's AppHub `id` (the `id` of its entry in `apps.json`, which survives renames of the repo and the package): `/applink/apphub/pr/<id>/<number>`,
`/applink/wallet/ticket/<uuid>`. An https link, not a custom scheme, because calendars and chats only make `http(s)` links tappable, and a
link that is opened without the app installed lands on the site instead of failing.

- **Manifest**: a `VIEW` intent filter with `android:autoVerify="true"`, categories `DEFAULT` and `BROWSABLE`, scheme `https`, host `www.lukeneedham.com`
  and `android:pathPrefix="/applink/<app>/"`. `MainActivity` handles the intent in `onCreate` and `onNewIntent` and hands `Root` the parsed link; the
  parsing is in a plain class with a unit test, and an unknown or malformed link is ignored.
- **Verification**: Android opens the link in the app without asking only when `https://www.lukeneedham.com/.well-known/assetlinks.json` lists the app's
  package and the SHA-256 fingerprint of its signing key. That file is `public/.well-known/assetlinks.json` in the `PersonalWebsite` repo: add the app there
  when it gets its first deep link.
- **Not covered**: a redirect URI that a third party owns (Bar's `bikemode://spotify`, registered with Spotify) keeps its custom scheme.
- **Moving a link**: keep a filter and a parser for the old form for a while, because links that were already pasted into PRs, chats and calendars still point at it.

## Release builds

Release builds enable minification: `isMinifyEnabled = true` (and `isShrinkResources = true`) in the
`release` build type, with `proguard-android-optimize.txt` and the app's `proguard-rules.pro`. Add
keep rules for what needs them (serialization, Room, reflection) and check a release build still
starts, because debug builds on CI do not exercise R8.
