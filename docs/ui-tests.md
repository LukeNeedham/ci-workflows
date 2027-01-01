# UI tests and demo videos

Every app can run **Compose UI tests on an Android emulator** on the GitHub-hosted runners (the repos are public, so the minutes are free). The emulator records the
screen, and CI cuts the recording into **demo videos** and, from a log the tests write, a **timeline** of each (the captions and the components to highlight), which AppHub draws over the video. The videos are published on the PR, so the reviewer sees what the
feature does without installing anything. Agents that write a feature write the tests for it, and list the tests to record in `PRs/<branch>/pr.json`.

**Nothing here is enforced on an app that has no UI tests.** An app has UI tests when an instrumented source set (`src/androidInstrumentedTest` or `src/androidTest` of a module)
holds a Kotlin file that uses `UiTestRule`. No app has any today: the new CI jobs do nothing for them and the new lint rules find nothing to check. The rule "write UI tests for a new
feature" is for new sessions only ([in the managed `CLAUDE.md` block and the skill](#how-apps-learn-it)); existing apps are not given tests retrofitted.

- [The pieces](#the-pieces)
- [Tags](#tags)
- [A flow test](#a-flow-test)
- [Routines](#routines)
- [Demos and `pr.json`](#demos-and-prjson)
- [System actions](#system-actions)
- [Outside the app: `ExternalTags`](#outside-the-app-externaltags)
- [The log](#the-log)
- [What CI does](#what-ci-does)
- [Real network, and videos are public](#real-network-and-videos-are-public)
- [The `demos` branch and `manifest.json`](#the-demos-branch-and-manifestjson)
- [The rules (`UIT-*`)](#the-rules-uit-)
- [Adopting it in an app](#adopting-it-in-an-app)
- [Decisions](#decisions)
- [What is not verified](#what-is-not-verified)

## The pieces

| Piece | Where | What |
|---|---|---|
| `StaticTag`, `DynamicTag`, `TagGroup`, `Modifier.testTag(StaticTag)` | `common` (main, public) | A test tag that has a value (unique) **and a description** (the caption of the video). The only public additions of `common` for this |
| `common-uitest` | a Gradle module of this repo, released with `common` under the same version | The test API: `UiTestRule`, the scenario DSL, `Routine`, the system actions, `ExternalTags`, and the log. An app has it as `androidTestImplementation(libs.common.uitest)`; the Compose and UiAutomator test libraries come with it and **never reach `common` or the app's main code** |
| `scripts/stitch_demo.py` | this repo | Cuts the recording at the demo ranges and re-encodes it (the plain screen), and writes the timeline of each clip next to it |
| `scripts/ui_demos.py` | this repo | The orchestration, used by the PR job and by the self-test: detect, assemble, run (with or without recording), manifest, check, publish, unpublish |
| `scripts/ui_apks.py`, `scripts/ui_instrument.py` | this repo | `assemble`: the app APK and the test APK, built once by Gradle into one folder. `run`: installs them and runs `am instrument`, with no Gradle, and reads its output for the verdict |
| `UIT-*` rules | `checks/structure/` | The lint of the tests, in the `conventions` job and in the hook |
| `android_pr_ui_tests.yml` | this repo, called by `android_pr.yml` | The emulator job of a PR |
| `library_ui_tests.yml` | this repo | The self-test of the pipeline: the sample tests of `common-uitest` through the same scripts |

## Tags

A tag is made by a `TagGroup`, an `object` next to its page or sheet, named after it with `Tags` added. A **static tag** (`tag("Description")`) has a fixed value (`FlagListPage.favouriteButton`, made from the name of the object and of the
property, so it is **unique in the app as long as the objects' names are**) and the description that the caption says. A **dynamic tag** (`tag { name -> ... }`) needs an id, for repeated items such as the cards of a list: called with an id (and an optional label) it
gives a static tag, `flagCard("fr", label = "France")`, with the value `FlagListPage.flagCard.fr` and the caption "France flag card". The label changes the caption only, never the value, so a test finds the card by its id. The lambda must use its parameter (`UIT-24`).

```kotlin
// FlagListPageTags.kt, in commonMain next to FlagListPage.kt
object FlagListPageTags : TagGroup() {
    val favouriteButton by tag("Favourite button")          // a StaticTag
    val flagList by tag("Flag list")
    val flagCard by tag { name -> "$name flag card" }       // a DynamicTag
}
```

The composable puts the tag on a node with `Modifier.testTag(FlagListPageTags.favouriteButton)` (the overload of `common`; never a string, `UIT-4`), in the `XPageContent` or `XSheetContent` of its page, and for a dynamic tag calls it with the id of the item
(`Modifier.testTag(FlagListPageTags.flagCard(flag.code, flag.name))`). The tag is put on the node that has the click and the text (the tests use the merged semantics tree, so a tag on a child inside a clickable parent is not found).

**A test never calls a dynamic tag.** The specific items it needs are made **once**, in an `XPageItems` (or `XSheetItems`) object of the **instrumented source set** (never in `commonMain`: the app does not use them), one per page or sheet that has dynamic tags, one file each,
and every flow shares them. Tests read fixed tags from `XPageTags` and specific items from `XPageItems` (`UIT-13`, `UIT-23`):

```kotlin
// FlagListPageItems.kt, in androidInstrumentedTest
object FlagListPageItems {
    val franceCard = FlagListPageTags.flagCard("fr", label = "France")   // built once, shared by all flows
}
```

## A flow test

One class per flow, `XFlowTest`, in `<app package>.uitest.flows`, in the instrumented source set, one file per class. The class has **one rule and nothing else**, and every test is a scenario:

```kotlin
class FavouritesFlowTest {
    @get:Rule
    val ui = UiTestRule(MainActivity::class)

    @Test
    fun addFlagToFavourites() = ui.scenario {
        perform(FavouritesFlowRoutines.openFlagList)
        demo("Favourite a flag") {
            scrollTo(FlagListPageItems.franceCard, inside = FlagListPageTags.flagList)
            tap(FlagListPageItems.franceCard)
            see(FlagDetailPageTags.title, text = "France")
            tap(FlagDetailPageTags.favouriteButton)
            see(FlagDetailPageTags.favouriteButton, text = "Remove from favourites")
        }
    }
}
```

A test imports nothing from `androidx.compose.ui.test`, Espresso or UiAutomator (`UiTestRule` creates the Compose rule itself), has no `if`, `for`, `while`, `when`, sleeps or coroutines (`UIT-3`), and uses only
`StaticTag`s. What a scenario can do:

| Action | Caption | Does |
|---|---|---|
| `tap(tag)`, `longPress(tag)` | `Tap: Favourite button`, `Long press: ...` | A click or a long click on the node |
| `typeText(tag, "text")`, `clearText(tag)` | `Type in: Search field`, `Clear: ...` | Types or clears (the caption never says what was typed: it is public) |
| `scrollTo(item, inside = list)` | `Scroll to: France flag card` | `performScrollToNode` on the list, which works for a lazy list |
| `swipe(tag, SwipeDirection.Left)` | `Swipe left: ...` | A swipe on the node |
| `goBack()` | `Go back` | Back, given to the activity's own back dispatcher |
| `see(tag)`, `see(tag, text = "...")`, `seeNot(tag)` | `See: ...`, `See no: ...` | Waits until the node is shown (with exactly this text) or gone |
| `note("Text")` | the text | A caption in the timeline of the video, nothing is done |
| `perform(FavouritesFlowRoutines.openFlagList)` | (its actions) | [Reusable setup](#routines) |

Every action **writes its caption to the log, then performs**, and waits up to `UiTestDefaults.timeout` (10 s, `timeout = 20.seconds` per call, at most 30 s, `UIT-10`) for its node, so a test has no sleeps.
A caption is made only from the kind of action and the **description of the tag**. Every action waits until its component is shown. Inside a `demo { }` the library also lets the screen settle (0.7 s), holds it with the component highlighted (1 s) before the action, and lets the result stay for 1.5 s after it, so the video can be read.

`UiTestRule` also: puts the emulator in a **baseline** before each test (online, default font size, light theme, portrait, **no notification over the app**: heads-up notifications are off and the shade is closed) and again after it, **also when the test fails**; takes a **screenshot when it fails**; writes the
[log](#the-log). Length limits (`UIT-2`): a test method is at most 25 lines and a scenario at most 30 actions. Test methods are named for what they check, never start with `test`, and are unique in the app (`UIT-5`, `UIT-19`).

## Routines

Setup that several tests share is a value in an `XFlowRoutines` object (`<app package>.uitest.routines`), written once:

```kotlin
object FavouritesFlowRoutines {
    val openFlagList = Routine {
        tap(HomePageTags.flagsTab)
        see(FlagListPageTags.list)
    }
}
```

A routine has no `demo` and no `system` (the compiler stops you), at most 8 actions, and may use another `perform(...)` up to two deep (`UIT-16`).

## Demos and `pr.json`

`demo("Title") { ... }` inside a scenario marks what is **recorded as a video**; the setup outside it is cut away. Several sequential demos in one test are allowed (the default is one); they are never nested (the scope
types stop that), titles are unique in a test, at most 60 characters, and a demo has at most 10 actions, **ends with a `see`** and has at least one action that changes something besides it (`UIT-2`, `UIT-5`, `UIT-12`).
A test with no `demo` produces no video. A demo lasts at least 4.5 s (the library holds the final state on screen until it has, `UiTestDefaults.demoMinimum`) and at most 60 s.

The PR says which tests to record, in `PRs/<branch>/pr.json`, as full `package.Class#method` names:

```json
"demos": ["com.lukeneedham.flags.uitest.flows.FavouritesFlowTest#addFlagToFavourites"]
```

At most 5, no duplicates, each a real `@Test` that contains a `demo { }` (`UIT-7`, `UIT-20`). **List the new tests, and also the existing ones whose screens you changed, even when the test code did not change**: the video of an unchanged test
changes when the code under it changes, and a stale video on the PR is worse than none (`UIT-21`, a warning, reminds you).

## System actions

Inside a scenario only (not in a `demo`, not in a routine, `UIT-22`), `system` changes the emulator, as a step before the demo:

```kotlin
system.network(Network.Offline)        // Online | Offline
system.fontSize(FontSize.Largest)      // Small | Default | Large | Largest
system.theme(Theme.Dark)               // Light | Dark
system.orientation(Orientation.Landscape)   // Portrait | Landscape
```

They are shell commands run through UiAutomator (`cmd connectivity airplane-mode`, `svc wifi/data`, `settings put system font_scale`, `cmd uimode night`, `accelerometer_rotation`/`user_rotation`), and each waits until the UI is idle again (font size, theme and orientation
recreate the activity). They are logged as `system` entries with the caption `System: Network offline` and shown as a step like the others. The next test starts from the baseline again, so a test never undoes what it did.

## Outside the app: `ExternalTags`

System and third-party UI that cannot carry a tag (a permission dialog, a share sheet) is found with UiAutomator through `ExternalTags.withText(...)`, `withResourceId(...)`, `withContentDescription(...)`, and used with `tap(tag)` and
`see(tag)`. It needs a reason: `// lint:ignore UIT-15: the system permission dialog has no tag`. Prefer a tag in the app's own UI.

## The log

The rule writes one JSON line per entry, closed at once so that a crash loses nothing, to `/sdcard/Android/media/<app package>/uidemo/<Class>.<method>.jsonl` (the app's media folder) and, when the test ends, a copy to `/data/local/tmp/uidemo/` (Gradle removes the app, and its media folder with it, before anything can be pulled), with the device clock
in `epochMs`; the failure screenshot is next to it as `.png`.

```
{"kind":"begin","epochMs":1760000000000,"test":"FavouritesFlowTest.addFlagToFavourites","screen":{"width":1080,"height":2340}}
{"kind":"action","epochMs":1760000001200,"caption":"Tap: Home flags tab","action":"tap","tag":"HomePage.flagsTab","bounds":{"left":0.0,"top":0.92,"right":0.5,"bottom":1.0}}
{"kind":"flash","epochMs":1760000001300,"durationMs":"200"}
{"kind":"demoStart","epochMs":1760000002000,"title":"Favourite a flag"}
{"kind":"action","epochMs":1760000002100,"caption":"Tap: France flag card","action":"tap","tag":"FlagListPage.flagCard.fr","bounds":{"left":0.05,"top":0.31,"right":0.95,"bottom":0.42}}
{"kind":"system","epochMs":1760000003000,"caption":"System: Network offline"}
{"kind":"note","epochMs":1760000004000,"caption":"Back online later"}
{"kind":"demoStop","epochMs":1760000009000,"title":"Favourite a flag"}
{"kind":"failure","epochMs":1760000010000,"message":"..."}
{"kind":"end","epochMs":1760000010100}
```

`scripts/stitch_demo.py` needs the device clock at the start of the recording. For each demo it cuts `demoStart`..`demoStop` from **0.5 s before `demoStart`** (the screen before the first action) to **0.15 s before `demoStop`** (the first frame after it can already be the closing window: the activity is closed right after the test ends, and anything later is a blank window; the demo holds its last state on screen until `demoStop`), **re-encodes** (frame accurate, constant frame rate, because `screenrecord` records
at a variable one) at 720 px wide, h264, `faststart`. The recording itself is made at 720 px wide and the shape of the screen, which `scripts/demo_record.py` reads from the device (`wm size`): at any other shape `screenrecord` adds black bars to the picture. **Nothing is drawn on the clip**: it is the plain screen (720 px wide, the height of the display's aspect). The entries inside the demo become the steps of its
[timeline](#the-timeline-of-a-clip-the-contract-between-ci-and-apphub), `<slug>.json` next to `<slug>.mp4`, each from its own timestamp until the next entry (the last until the end of the clip).
A clip over 60 s or under 4 s fails and names the demo.

**Where the recording starts: the flash.** A video has no clock, and the clock read before `screenrecord` launches is not the time of its first frame (the encoder starts 0.1-0.9 s later, differently on every run). So, like the clapperboard of a film, the library **flashes the whole screen magenta for 200 ms before every demo** (a view over the activity's window, `UiTestRule.showFlash`) and logs a `flash` entry whose `epochMs` is the moment it was drawn. `scripts/demo_sync.py` finds the flash in the recording **by its colour** (a frame with nearly all pixels magenta; a run of 0.1-0.6 s), which is pure arithmetic on pixels: no judgement, no search, nothing tuned to the app. The first frame of the recording is then at `logged time + 30 ms (the flash reaches the display about two frames after it is drawn) - video time of the flash`. Every flash gives that number, they agree to a frame when it is right, and the median of the group of agreeing ones is used (a flash paired with the wrong one gives a number seconds away and is out-voted; several recording segments each get their own start from their own flashes). The flash comes 0.7 s before `demoStart` and the clip starts 0.5 s before it, so the flash is never in a clip, and the screen is still when the clip starts. **There is no fallback:** a log without a flash (an app on an older library), or a recording where it is not found, fails the job (exit 3, naming the demo and the reason), because a guess would put the steps of the timeline off by a few tenths of a second. The job log prints `Sync:` lines. `scripts/demo_timing.py` then measures the real clips of the self-test (the time the picture changes against the `startMs` of the steps of its timeline) and fails when a step starts more than 0.15 s after its picture changed, or the clip ends on a blank frame or still changes in its last second.

## The timeline of a clip (the contract between CI and AppHub)

CI cuts and re-encodes the **plain screen recording** and writes a JSON **timeline** next to each clip, `<slug>.json` beside `<slug>.mp4`; **AppHub draws the captions and the highlights itself**, live, from the position of the player. Nothing is burned into a video, and there is no
other format: every clip has a timeline (a reader that cannot get it plays the video with no overlay).

```json
{
  "version": 1,
  "test": "FavouritesFlowTest.addFlagToFavourites",
  "demo": "Favourite a flag",
  "video": {"width": 720, "height": 1560, "durationMs": 12400},
  "steps": [
    {"startMs": 700, "endMs": 2300, "kind": "tap", "caption": "Tap: France flag card", "tag": "FlagListPage.flagCard.fr",
     "bounds": {"left": 0.05, "top": 0.31, "right": 0.95, "bottom": 0.42}, "highlight": {"startMs": 700, "endMs": 1700}},
    {"startMs": 2300, "endMs": 4100, "kind": "system", "caption": "System: Network offline"}
  ]
}
```

- **Times are integer milliseconds from the first frame of that clip**, already remapped by the cut (so the reader does no arithmetic), from the same synced device clock as before. `startMs` is the time of the log entry (for a step about a component, the moment it is on screen and settled; otherwise the moment the action is taken), `endMs` is the next step's `startMs`, the last one's is the length of the clip. `0 <= startMs < endMs <= video.durationMs`; steps are in order and do not overlap.
- **`video`** is read from the encoded file (`ffprobe`): `width` is 720, `height` follows the aspect of the display (even number), `durationMs` is the real length. The clip is just the screen: no bar, no padding.
- **`kind`** mirrors the log: for an action `tap`, `longPress`, `type`, `clear`, `scroll`, `swipe`, `back`, `assert` (`see` and `seeNot`), `system`, `note`; a reader treats an unknown kind as a plain step (the list may grow, never shrinks). `caption` is the same text as before (kind and tag description; never typed text or node text: `UIT-18`).
  `tag` is the test tag (`StaticTag.value`) the step is about, absent for a step with no component.
- **`bounds`** are the bounds of the component the step is about, **fractions (0..1) of the display** (`left`, `top`, `right`, `bottom`), taken in **screen** coordinates (`screenrecord` records the whole display, system bars included; the test reads the node's bounds in the window with `boundsInWindow` and adds the position of the window on the screen,
  or asks UiAutomator for an external one) and divided by the display size (`begin` logs it). Because they are fractions they do not depend on the size of the video; the video is the whole display, so they map straight onto the picture. **They are taken at the start of the step**, once the component is on screen and settled; a component that moves is not followed.
- **`highlight`** is when the reader draws the bounds: `startMs` (the step's own) up to `endMs`, **the moment of the action**. The test holds the screen still in between (`demoSettle`, then `demoHighlight`), so a highlight is never drawn before its component is there, nor over what the action changes. A step with no `highlight` (a clip of an older library) is not highlighted. A step with no component
  (`note`, `system`, back) has no `tag` and no `bounds`.
- The reader is lenient: unknown keys are ignored, every field may be missing, a step it cannot use is dropped, a file it cannot use means no overlay. New fields are additive; `version` stays 1 until the reader would misread the file.
- **Where the reader finds it:** each clip of the hidden `<!-- demos-data: ... -->` line of the generated description has `"timeline"`, the URL of the JSON (`https://github.com/<owner>/<repo>/raw/demos/demos/<pr>/<Class>.<method>/<slug>.json`), next to `"url"`; `manifest.json` has `timeline` (relative to its folder) next to `file`.

The log entries it is built from (additive to the log below): `begin` has `screen: {"width": px, "height": px}` (the display); an `action` entry has `action` (the kind above), and, when it is about a component, `tag` and `bounds` as above and, in a demo, `highlightEndEpochMs`.

## What CI does

The job `ui-tests` of `android_pr.yml` calls `android_pr_ui_tests.yml`, in parallel with the build, and it is **not required** at first ([required-checks.md](required-checks.md#promoting-the-ui-test-job)). Its first job only looks whether the app has UI tests and which
tests `pr.json` lists; **every other job is skipped for an app that has none**.

0. **The APKs, built once.** The job `apks` (it starts with `detect`, alongside the build, and does not wait for it) runs Gradle **once**: `ui_demos.py assemble` builds `:app:assembleDebug` and `:app:assembleDebugAndroidTest` in one run and uploads the two APKs as the artifact `ui-apks`
   (`app.apk`, `test.apk` and `apks.json`, which says the package of each). **The jobs that run the tests have no checkout, no JDK and no Gradle**: they download the artifact, boot the emulator, `adb install` the two APKs and run `am instrument -w -r`
   (`ui_instrument.py`). A build that does not compile (the app, or the tests: a missing dependency shows here, [see below](#adopting-it-in-an-app)) fails this job and so skips the rest.
1. **Pass 1, the whole instrumented suite once, no recording.** This decides pass or fail of the check. The emulator is `reactivecircus/android-emulator-runner` with a pinned API level, x86_64, `google_apis`, a fixed resolution, animations off and the
   SystemUI demo mode; the emulator is booted again **once** if it fails to boot, and a failing test is **never** retried. The untrimmed recording, the log and the screenshot of a failed test are uploaded as artifacts. **The verdict** is read from the raw output of
   `am instrument` (it exits 0 whatever the tests did): the run passes when the runner finished (`INSTRUMENTATION_CODE: -1`), no test failed or was left unfinished (the app crashed), and **at least one test ran**. Each failed test is an annotation with the start of its stack.
   Both packages are uninstalled before and after the run, as Gradle did, so a test never starts from the data of an earlier one.
2. **Pass 2, each test of `demos`, one at a time, with recording.** `ui_demos.py run --record` records, runs the test (`-e class pkg.Class#method`), stitches the clips, from the same APKs. **A demo that fails only in pass 2 is a flake**: it is reported in the job summary and is not a PR failure.
3. **Publish.** The passing clips and `manifest.json` go to the branch `demos` ([below](#the-demos-branch-and-manifestjson)), and the generated description of the PR gets the block `<!-- demos -->` with a link to each clip and the hidden
   line `<!-- demos-data: {...} -->` that AppHub reads ([pr-description.md](pr-description.md#the-demos-block)). A PR from a fork publishes nothing (no write token): the clips are an artifact.
4. **Cleanup.** When the PR closes, the `cleanup` job of `android_pr.yml` removes `demos/<pr>/` from the branch.

The same scripts run in the self-test of this repo (`library_ui_tests.yml`: one job builds the APKs of the sample, the other runs them on the emulator, as in an app), so the part that cannot be tried without an emulator is tried on every change to it.

## Real network, and videos are public

Tests run **against the real network by default**: an end-to-end test is worth more than one against a fake, and the app is what is being shown. So:

- **Test accounts and public data only.** Never the owner's account, never real personal data.
- **Least-privilege tokens**, if the app needs one: read-only, scoped to the test data. A token in a test is in the repo and in the log of the run.
- **The videos on the `demos` branch are public** (the repos are), and so are the timelines. Nothing shown on screen during a demo may be private. Never type a secret in a test (`UIT-18`).
- A flow that **writes data** (a post, a purchase, a deletion) uses a fake of the backend, or an account made for the tests that is reset; do not point a destructive flow at a real service.

## The `demos` branch and `manifest.json`

Clips are published to the branch **`demos`** of the app repo: an orphan branch, separate from the PR branch and never in the history of `main`. One folder per PR, `demos/<pr number>/`, replaced by each run for the PR and removed when it closes:

```
demos/42/manifest.json
demos/42/FavouritesFlowTest.addFlagToFavourites/favourite-a-flag.mp4
demos/42/FavouritesFlowTest.addFlagToFavourites/favourite-a-flag.json
```

The URL of a clip is `https://github.com/<owner>/<repo>/raw/demos/demos/<pr>/<file>`. `manifest.json`, which a later AppHub change reads:

```json
{
  "version": 1,
  "pr": 42,
  "commit": "<sha of the PR head the clips were recorded on>",
  "repo": "owner/name",
  "clips": [
    {"test": "FavouritesFlowTest.addFlagToFavourites", "testId": "com.x.uitest.flows.FavouritesFlowTest#addFlagToFavourites",
     "demo": "Favourite a flag", "file": "FavouritesFlowTest.addFlagToFavourites/favourite-a-flag.mp4", "timeline": "FavouritesFlowTest.addFlagToFavourites/favourite-a-flag.json", "durationSec": 12.4, "steps": 5}
  ]
}
```

`file` and `timeline` are relative to the folder of the manifest (`demos/<pr>/...`; the `.json` of a clip is published with its `.mp4`). MP4 is kept as it is. `commit` lets the reader say that a video is out of date when the PR has moved on.

## The rules (`UIT-*`)

Checked by the `conventions` job and by the hook after an edit, like the page rules ([conventions-check.md](conventions-check.md#ui-test-rules)); `// lint:ignore UIT-n: reason` works for each. They look at the instrumented source set and the tags,
and find nothing in an app without UI tests. The instrumented source set is read for these rules only; the other rules still skip tests. `UIT-21` needs the files of the PR and runs only where they are given (`--changed-files`), so the `conventions` job does not run it yet.

| Id | Severity | Rule |
|---|---|---|
| `UIT-1` | error | Names and files: `XFlowTest` in `<app package>.uitest.flows`, `XFlowRoutines` in `<app package>.uitest.routines`, `XPageTags`/`XSheetTags` next to their page, `XPageItems`/`XSheetItems` in the instrumented source set; one declaration per file, named after it |
| `UIT-2` | error | Length: a test body is at most 25 lines, a scenario 30 actions, a demo 10 actions, and a demo ends with a `see` (or `seeNot`) |
| `UIT-3` | error | A test is only DSL calls: no imports from `androidx.compose.ui.test`, Espresso or UiAutomator; no `Thread.sleep`, `delay`, `runBlocking`, `runTest`; no `for`, `while`, `if`, `when`, `repeat` in a scenario or steps; no `UiDevice`, `Settings`, shell, `InstrumentationRegistry` |
| `UIT-4` | error | A tags object extends `TagGroup`, has an `XPage`/`XSheet` in its package and a unique name; `Modifier.testTag("literal")` fails (once the app has UI tests) |
| `UIT-4b` | warning | `testTag(` outside an `XPageContent`/`XSheetContent` file |
| `UIT-5` | error | Demo titles are non-empty, unique in a test and not nested; a test method name does not start with `test` |
| `UIT-6` | error | Tag descriptions are non-empty, unique per tags object and at most 40 characters |
| `UIT-7` | error | `demos` of `pr.json`: each entry is `package.Class#method` of a real `@Test` whose body contains a `demo { }` |
| `UIT-8` | warning | A flow test class has exactly one `@get:Rule val ui = UiTestRule(...)` and nothing else; its methods are `= ui.scenario { }` |
| `UIT-9` | error | No `@Ignore`, `assume...`, `@Test(expected = ...)`, `@FixMethodOrder`, `@BeforeClass`, `@Before` |
| `UIT-10` | error | No waiting or threading (`Thread`, `launch`, `async`, `waitForIdle`, `waitUntil`, ...); a `timeout` argument is at most 30 s |
| `UIT-11` | warning | No clock or randomness in a test |
| `UIT-12` | error | A demo has a changing action (`tap`, `typeText`, `scrollTo`, `swipe`, `goBack`, `longPress`, `clearText`, `perform`) besides its final `see` |
| `UIT-13` | error | A test uses only `StaticTag`s read from `XPageTags` or `XPageItems`: no string as a tag, no raw matcher (`onNode...`, `hasText`, `hasTestTag`, `By.`) |
| `UIT-14` | warning | Every tag is used in main code, and a page uses only its own tags |
| `UIT-15` | error | `ExternalTags` needs `// lint:ignore UIT-15: reason` |
| `UIT-16` | error | A `Routine { }` only in an `XFlowRoutines` object, at most 8 actions, no `demo`, `perform(...)` nested at most two deep |
| `UIT-17` | error | Descriptions, titles, labels and notes: capital first, no final full stop, at most 40 characters (60 for a title), only letters, digits, spaces and `- , ( ) '`; labels, notes and titles are literals or constants |
| `UIT-18` | error | No secret-looking literal in `typeText` (`ghp_`, `Bearer`, password, long random strings): captions are public |
| `UIT-19` | error | Test method names are unique in the app and at most 60 characters |
| `UIT-20` | error | `demos` has no duplicates and at most 5 entries |
| `UIT-21` | warning | The PR adds a `@Test` that is not in `demos`, or changes a page whose `XPageTags` are used by tests that are not |
| `UIT-22` | error | `system.*` only in a scenario, never in a routine or a `demo` |
| `UIT-23` | error | A dynamic tag is invoked only as the initializer of a `val` inside an `XPageItems`/`XSheetItems` object of the instrumented source set, never in a test, in a routine or as an argument; the same dynamic tag with the same id appears once in the tests; labels follow `UIT-17` |
| `UIT-24` | warning | The lambda of a dynamic tag, `tag { name -> ... }`, uses its parameter |

## Adopting it in an app

1. In `libs.versions.toml`: `common-uitest = { module = "com.lukeneedham:common-uitest", version.ref = "common" }` (the same `common` version, so the bump PRs update both).
2. In `app/build.gradle.kts`: `defaultConfig { testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner" }` and `androidTestImplementation(libs.common.uitest)`; the tests are in `app/src/androidInstrumentedTest/kotlin/<package>/uitest/`.
3. Tags objects next to the pages, tags on the composables, a first `XFlowTest`, and its name in `demos` of `pr.json`. Nothing else: the workflows and the rules start by themselves because `UiTestRule` is in the source set.

**If the build fails at `:app:processDebugAndroidTestManifest`** (the `apks` job, or `./gradlew :app:assembleDebugAndroidTest` on your machine) with `Could not resolve androidx.concurrent:concurrent-futures:{strictly 1.1.0}` (or another androidx library, with its own number): the test classpath
of an app is **pinned to the versions of the app's own debug classpath** (Android Gradle Plugin's "consistent resolution"), and a test library asks for a newer one, so the two disagree. It happens to an app whose own dependencies are older than what its test libraries need. The fix is in the **app**:
add the library, at the version the message says the tests need, to the app's own dependencies, so that the app's classpath moves up and the tests agree with it. In a Kotlin Multiplatform app that is `androidMain` through the version catalog:

```toml
androidx-concurrent-futures = { module = "androidx.concurrent:concurrent-futures", version = "1.2.0" }   # libs.versions.toml
```
```kotlin
androidMain.dependencies { implementation(libs.androidx.concurrent.futures) }   // app/build.gradle.kts
```

(FlagTutor needed exactly this.) Say in the PR why it is there, so nobody removes it. `common-uitest` itself cannot avoid every case: declaring its dependencies as `api` only changes what the app's *compile* classpath sees, not the runtime classpath that the pinning is about,
and a library cannot relax the pinning of the app. It does not ask for more than it uses: from the release after 4.1.0 it no longer brings `androidx.test.ext:junit` (nothing in it used it), which was what pulled `androidx.test:core` 1.7.0 and `concurrent-futures` 1.2.0 into every app, and the apps are left with what Compose's
own test library needs.

## How apps learn it

The managed `CLAUDE.md` block (`scripts/sync_apps.py`) and the skill `lukeneedham-conventions` say: **write UI tests for a new feature** (a flow test, tags with descriptions, routines), and **list the tests to record in `pr.json` `demos`**, re-listing existing tests whose
screens you changed. They reach the apps through the *Sync from ci-workflows* PR; no app's copy is edited by hand.

## Decisions

Taken without the owner, in the order they came up; change any of them here and in the code.

- **`common-uitest` is an Android library, not Kotlin Multiplatform**, with the `org.jetbrains.kotlin.android` plugin: the UI tests run on Android only, and the instrumented source set is the usual `src/androidTest`.
  It applies the Compose plugin too, otherwise Gradle cannot resolve `:common` for it (Skiko version).
- **It is released with `common`, one version, one release**: `library_release.yml` publishes both, `library_api.py` dumps the API of both and an app's `common-uitest` entry shares `version.ref = "common"`.
- **Captions come from the tag description and the kind of action only**, never from the typed text or the node's text (they could be private).
- **The merged semantics tree** is used to find nodes (the default of the Compose test API), so a tag goes on the node that has the click and the text.
- **The baseline is applied before the activity starts and again after the test**, rather than restoring what the emulator had: the emulator of CI is always the same, and "back to the baseline" cannot depend on a test that crashed.
- **Notifications are turned off for the tests and videos** (`heads_up_notifications_enabled 0`, shade collapsed, in the baseline and in the emulator action): a heads-up notification (FlagTutor PR 170 showed "Wi-Fi on in airplane mode") covers the top of the app in a clip. Airplane mode is on when the test is offline and off when online; it was the other way round, which is what caused that notification.
- **System actions are not allowed in a `demo`**: a demo shows the app, and a setup change is cut away; the demo that follows shows its effect.
- **A magenta flash before every demo is the clapperboard of the recording** (the launch clock, the stop clock and the matching of taps to changes of the picture were each tried on the emulator and were off by 0.2-1 s, or flaky): one deterministic rule in a script finds it by colour.
- **1.5 s stay on screen after each action inside a demo** (`UiTestDefaults.demoPause`; 600 ms was a flash that nobody could read), and a demo lasts at least 4.5 s (`demoMinimum`: the last state is held until then), after 0.7 s of a still screen before `demoStart` (`demoLeadIn`: the effect of a setup action, such as the offline banner, must be over before the clip starts); outside a demo the suite runs at full speed.
- **The log is in the app's external media folder**, so that it can be read with `adb pull` without a permission; the file name is the simple class name and the method, so method names are unique in the app (`UIT-19`).
- **Font sizes** are the four steps of Android's setting: 0.85, 1.0, 1.15 and 1.3.
- **The suite (pass 1) decides the check; the recording pass never fails the PR** (a flake of a demo is reported, not a failure).
- **Not required at first**: the job is not in `automerge`'s `needs` and not a required check ([required-checks.md](required-checks.md#promoting-the-ui-test-job)).
- **The captions are no longer burned into the video, in a black bar or anywhere: that decision (an earlier version of this page) is reversed.** CI now records the plain screen and writes a JSON timeline (kind, caption, tag and bounds of every step); AppHub draws the captions and the highlights live. Why: (1) all styling and placement
  (the bar, its font, its size, the numbering, where a caption goes on a landscape or a tablet) belongs in AppHub, where it can change without CI and without re-recording; (2) highlighting the component a step is about (a ring around the tapped card) needs a live overlay, which a burned-in video cannot do after the fact, and bounds
  are only known to the test; (3) one source of truth: the same timeline serves the caption list, the highlight and any later reader, instead of text that exists only as pixels; (4) a change of look never means re-encoding every clip of every PR. The cost: a reader that does not read the timeline shows a plain video with no captions at all; that is accepted (AppHub is the reader).
- **The bounds are taken in screen coordinates at the start of the step, after the node is awaited**, and the log entry keeps the time the action was taken (written once the bounds are known; when the node never comes it is written without them). `scroll` is about the list that is scrolled, not the item (which is not composed yet); an assertion's bounds are those of the node once it is shown.
- **Videos are 720 px wide, re-encoded to H.264 at a constant frame rate, starting 0.5 s before the demo and ending 0.15 s before its end**, one per demo, 4 to 60 s.
- **The recording pass runs only when the suite passed**, and **a demo that fails only there is a flake** (an annotation and a row in the job summary, no clip, the job passes); a clip that cannot be stitched (over 60 s, no log) fails the job, because the PR has to change.
- **Publishing uses the workflow token** (`contents: write` of the caller), not the owner's token: a push to the orphan `demos` branch then starts no workflow, and no secret reaches the publish script. A PR from a fork publishes nothing and keeps the clips as an artifact; a PR that was closed while the job ran is not published.
- **The pass-2 logic is a script** (`scripts/ui_demo_pass.py`), not shell in the YAML, so it is tested.
- **The emulator**: Pixel 6, API 34, x86_64, `google_apis`, SwiftShader, SystemUI demo mode, one configuration shared by the apps and the self-test (`.github/actions/emulator`). The only retry is a second boot when the first warm-up boot fails (on a cache miss of the AVD).
- **`UIT-21` is not run by the `conventions` job yet**: that job has `contents: read` and a shallow checkout, so it has no list of the PR's files; the rule works where `--changed-files` is given.
- **Back goes to the activity's back dispatcher, not to Espresso or a key event**: the self-test on a CI emulator showed Espresso's `pressBack` waiting 10 s for a window with focus, and a key event through UiAutomator not reaching the app's `BackHandler`. The dispatcher is what a key press ends in.
- **A reusable group of actions is a `Routine`, run with `perform(...)`**, defined in an `XFlowRoutines` object (`<app package>.uitest.routines`) and named for what it does (`openFlagList`): "steps" said nothing about what it was.
- **Names** (decided with the owner while the PR was written): `StaticTag` for a tag with a fixed value, `DynamicTag` for one that needs an id, one overloaded delegate `tag("...")` / `tag { name -> ... }`, `XPageItems`/`XSheetItems` objects in the test source set for the specific tags a test uses (`UIT-23`), `ExternalTags` for the UiAutomator escape hatch.
- **The APKs are built once, by a job of their own, and the tests run from them with adb** (`ui_apks.py`, `ui_instrument.py`). Before, `suite` and `demos` each ran `connectedDebugAndroidTest` on their own runner, which compiled the whole app again (a Kotlin Multiplatform app with Compose resources and flag images) next to the
  `build` job, three times for the same code; and the demos pass again for every test it records. Now Gradle runs in one job, `apks`, and the two passes need no JDK, no Gradle and no checkout. Measured on FlagTutor, PR 170, run 51940895760: the build step of `build` took
  2 m 29 s, `connectedDebugAndroidTest` of the suite 3 m 14 s and, in the demos job, the first test 3 m 50 s against **17 s and 18 s** for the next two (the same test, with the build already done). The compile was most of both; the emulator boots in 12 s from the snapshot. The wall-clock of the
  UI tests goes from the slower of two jobs to `apks` plus the emulator, which is still shorter, because the demos no longer compile.
- **`apks` is a job of the UI workflow, not a step of `build`**: a step in `build` would delay the APK and the description of every PR of every app (the test APK is more to compile) and the UI tests would wait for the screenshots, the previews and the release upload after it (`needs` is by job, and `build` is one called workflow);
  an app without UI tests would pay for it too. The price is that the debug APK is compiled in `apks` and in `build`, in parallel, instead of three times one after the other. A failing build of the app also fails `apks`, so the UI tests are skipped; that is accepted.
- **The debug APK is compiled twice, in parallel, on purpose (`build` and `apks`), not once.** The test APK has to be built by a job that the UI tests can wait for, and `build` is not that job: it is one called workflow (`android_pr_build.yml`), `needs` is by job, so what a later job can wait for is the end of the whole of `build`, not of its `Build APK` step.
  In the FlagTutor run measured above the APK was ready at 11:28:52 and `build` ended at 11:29:54, after the release upload, the descriptions, the screenshots and the previews. `build` cannot take the APK from `apks` either: its screenshot and preview steps reuse the classes that the same Gradle run compiled for the APK, so it would compile again, and it
  would wait for the test APK first. **The alternatives, and why they lost:** (1) `apks` waits for `build`: the UI tests start about a minute later (the tail above) and lose the point of a job of their own; (2) the test APK is built inside `build` (`assembleDebugAndroidTest` in its Gradle run, the two APKs uploaded from there, `ui-tests` needs `build`): the app is compiled exactly once, about 2.5 minutes of runner time are
  saved per PR, but the UI tests start about a minute later, `build` (and so the release APK and the description of every PR) is slower for an app with UI tests, and `build` has to know whether the app has UI tests; (3) what is done: two parallel compiles, which costs runner minutes (free on the public repos) and no wall-clock time, and leaves `build` untouched for every app.
  **Change it** (option 2) if runner minutes ever matter more than a minute of wall clock: `android_pr_build.yml` and the `needs` of `ui-tests` in `android_pr.yml`.
- **`am instrument -r` is read by a script, not trusted**: it exits 0 whatever the tests did. A run passes only when the runner finished, no test failed or was left unfinished (a crash), and at least one test ran: a `-e class` that matches nothing is a failure here, where Gradle said nothing.
- **Both packages are uninstalled before and after each run** (Gradle did), so pass 2 never starts from the data that pass 1 left; the log is copied to `/data/local/tmp/uidemo` by the rule for that reason.
- **Detection of an app with UI tests** is a file in `src/androidInstrumentedTest` or `src/androidTest` that mentions `UiTestRule`; nothing else switches the jobs on.

## What is not verified

Nothing here could be run on an emulator before the PR was merged (the sandbox has none). Verified: the Kotlin compiles (`:common-uitest:compileDebugAndroidTestKotlin`), the Python (stitching real ffmpeg video, the orchestration with fakes, publishing to a real local git
repository), the lint rules on fixtures, the workflows with `actionlint`. **Not verified until the self-test (`library_ui_tests.yml`) has run on the PR, and not at all without an adopting app**:

- that the emulator boots with the chosen configuration, and that `screenrecord` produces a usable file there;
- the **system actions** on a real emulator: `svc wifi/data` for the network, `settings put system font_scale`, `cmd uimode night`, and the rotation settings, and that the Compose rule survives the recreation of the activity;
- the **alignment of the timeline with the video** is checked by `demo_timing.py` on the sample clips of the self-test (a step may start 0.15 s after its picture changed at most), not on the clips of an app. It rests on the flash: the 30 ms between drawing it and seeing it on the display is an estimate, not measured on a device (the self-test would show a constant offset); a demo whose flash was not drawn (the view could not be added) fails the job, there is no estimate;
- Back through the activity's dispatcher and the `performScrollToNode` of a real lazy list in an app;
- **the time the single APK build saves**, until a run of the new jobs has been measured on an app (the numbers above are of the old jobs, and the new total is estimated from them);
- the **timeline's `bounds`** on a real device: the Kotlin that reads them (`UiDriver.locate`, `boundsInWindow` plus the position of the window on the display, `UiObject2.visibleBounds` for an external tag, `UiDevice.displayWidth/Height`) was written without a Gradle or an Android SDK to compile it, so the compile and the numbers (that they land on the component in the picture, system bars included) are first shown by the self-test; the Python side is tested with real ffmpeg video and logs written by hand;
- that the generated description's `demos` block and AppHub's reading of it work on a real PR of an app (AppHub needs a follow-up);
- `ExternalTags` against a real permission dialog.
