# Preview changes on a PR

**When a PR changes how a `@Preview` looks, the PR shows the before and after.** Every composable has a preview
([app-conventions.md](app-conventions.md)), so the previews are the app's UI catalogue; the description of the PR lists the ones that
changed, with the image from `main` next to the image from the PR.

## How it works

- `scripts/screenshots/test/AllPreviewsTest.kt` renders **every** `@Preview` of the app's package (private ones too), with
  Roborazzi and Robolectric like the README screenshots, to `app/build/previews/<class>.<function>.png`.
  [`scripts/previews.py`](../scripts/previews.py) runs it and hashes the images into a manifest. A preview that cannot be
  rendered is an error that **fails the PR** (below): a preview that does not render does not work in Android Studio either.
- **Drawables.** The same test renders the drawables of the app too: every `src/*/res/drawable*/*.xml` whose root is `vector`, `shape`,
  `layer-list` or `inset`, once per file name. Each is drawn 96dp wide on a mid grey (so white and black icons both show; a vector is drawn at that
  size, so it is sharp, not an enlarged small image) to `res.drawable.<name>.png`, and compared with `main` like a preview: the description lists it as
  `drawable · <name>` (new, modified, removed). It is found by its file, never by a naming guess. A drawable that cannot be rendered (it needs a theme
  attribute, say) is listed in `skipped.txt` and a notice, and is not an error. Selectors, animations and the drawables of library modules are not rendered.
- **Main.** On each push to the default branch the main build ([`android_main_build.yml`](../.github/workflows/android_main_build.yml),
  [setup.md](setup.md#4-the-main-build-every-push-to-main)) renders the previews and keeps them as the
  assets of the pre-release `previews-main` (and `previews-manifest.json`). It also builds the APK, which does not stop the previews.
- **A PR.** The build job of [`android_pr_build.yml`](../.github/workflows/android_pr_build.yml) renders them again after the
  APK (nothing is built twice), uploads **all** of them to the PR build's own pre-release, and puts the comparison in the description: the previews
  that are new, modified or removed against `previews-main`, under the headings New, Removed and Changed, a subheading per composable, and its previews side by side at the same size
  (before (main) and after (PR) for the changed ones). More than 20
  previews are listed by name. Unchanged previews are not shown.
- **Main moves while a PR is open.** After publishing, the main workflow redoes the comparison in the description of every open PR against the new
  images of main (from the manifest of the PR's latest build release), so it never compares with an old main. Until
  that has run, it says `main` has moved on.
- Until main has been rendered once there is nothing to compare with, and the description says so.
- **A preview must render the same every time**, or the comment lists changes that are not changes (a preview that showed
  today's date changed at every midnight). The conventions check therefore fails a composable that reads the clock and a
  preview with unseeded randomness ([app-conventions.md](app-conventions.md#clocks-and-randomness-in-composables)).

Neither the images nor the comment need the app to do anything: the previews are the ones the app already has.

## The preview annotation

**`@Preview` is always `androidx.compose.ui.tooling.preview.Preview`**, in `commonMain` and on every target. It comes from the
`org.jetbrains.compose.ui:ui-tooling-preview` dependency (`libs.compose.ui.tooling.preview` in the version catalog), which publishes that
package in its common metadata and for the Android, iOS, web and desktop targets alike. **Never import
`org.jetbrains.compose.ui.tooling.preview.Preview`**: that is the old JetBrains annotation, deprecated (the compiler warns `Use
androidx.compose.ui.tooling.preview.Preview`) and a *different annotation class*, from the artifact `components-ui-tooling-preview`, which
is what the `compose.components.uiToolingPreview` accessor of the Compose plugin resolves to: **do not use that accessor either**, take the
dependency from the catalog. The scanner of `AllPreviewsTest` looks for the androidx annotation only, so a preview with the JetBrains one
is never rendered and never compared with `main`. The `preview-import` rule of the [conventions check](conventions-check.md) fails the PR on
the old import, and [the count of the previews](#the-number-of-previews-must-match-the-source) fails it for any other reason a preview is
not found.

## The number of previews must match the source

A preview that the scanner never finds cannot fail to render, and the `previews` job (below) only reports a render that failed, so
the render also checks the **count**. After it, `previews.py render` lists the `@Preview` functions of the source (the source sets
`commonMain`, `androidMain`, `main`, `debug` and `androidDebug`: what the Android target compiles, tests excluded; any annotation named
`@Preview...`) and the images it made (the drawables aside), and **fails the build when they differ**: a function with no image
(`Preview not rendered`, usually the wrong annotation) or an image that no function explains (`Preview not in the source`). A
function with a parameter provider is one function however many images it makes, and an `internal` function (`name$app_debug`) is
the function it comes from. A `@Preview` in the source set of another target (`iosMain`, `wasmJsMain`) is not counted, as the render
does not compile it. The check reads the source with the same finder as the conventions check (`PREVIEW_FUN` of
`checks/conventions.py`), so they cannot disagree about what a preview is.

## Every preview must render

**The Android jar comes from a mirror and is cached.** Robolectric needs an Android jar (`android-all-instrumented`, 151 MB) and
downloads it from Maven Central the first time it runs, which rate limits the shared runners (`HTTP 429`): with many apps and
many pull requests, runs fail on it. The [`robolectric-cache`](../.github/actions/robolectric-cache/action.yml) action, before
the first render, (1) restores `~/.m2/repository/org/robolectric` from the cache of the repository (a pull request reads what
main saved), and (2) runs [`scripts/robolectric_mirror.py`](../scripts/robolectric_mirror.py), which fetches what is missing from
Google's public mirror of Maven Central (then from Maven Central) and checks it against the SHA-512 pinned in
[`scripts/screenshots/robolectric-jars.txt`](../scripts/screenshots/robolectric-jars.txt). Robolectric skips its own download
for a jar that is already in the folder. The mirror is what all the apps share (GitHub's cache cannot be shared between
repositories); it takes about a second. If no source works it only warns, and the retry of the Gradle render (below) is the
last line of defence. **When the Robolectric version of `scripts/screenshots/screenshots.init.gradle` changes**, update the list: the
version of the jar is in the error of a render that cannot find it (`Failed to fetch maven artifact
org.robolectric:android-all-instrumented:<version>`), and its SHA-512 is in the `.jar.sha512` next to the jar on Maven Central.

**A download that fails is retried.** Both renders run Robolectric, which downloads an Android jar from Maven Central the
first time it runs, and the shared runners are sometimes rate limited there (`HTTP 429`). `scripts/gradle_retry.py` runs
Gradle again after 30, 60 and 120 seconds (plus a random few) when the output shows a failed download, up to four runs in
all. Any other failure is returned at once, so a real failure is never hidden or slowed down.

If any preview cannot be rendered, `previews.py render` fails and lists them as error annotations. In a PR the build job
still publishes the APK, then the `previews` job of [`android_pr.yml`](../.github/workflows/android_pr.yml) fails (no preview
comment is posted), so the PR cannot be merged once that check is required. On main the main build still publishes the APK, fails the run, and keeps
the last good previews. Fix the preview, or mock what it needs (camera, video).

**To block merging**, make the check `android / previews` required in the repo's branch protection.

## Things to know

- An app with no `@Preview` at all (a WebView wrapper, with no composables) has nothing to render: the render step succeeds,
  the comment says the app has no previews, and nothing fails.
- `previews-main` is a pre-release that is not a build: the "delete pre-releases" sweep skips it, and PR cleanup never
  matches it (a build tag is `<branch>-<run>-<attempt>`).
- A comparison is by the hash of the PNG, so a preview that draws something different on each render (time, animation, a
  random value) shows as modified every time. Give it fixed data.
- The images are served from the repo's public releases, so this needs the repo to be public.
