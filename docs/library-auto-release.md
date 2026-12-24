# Releasing the library on every merge

A merge to `main` that changes the library releases it, with a version that **CI works out from the public API**. Nobody
chooses `patch`, `minor` or `major`, and nobody has to start **Library Release** (it still can be started by hand, [library.md](library.md#releasing)).

## What runs

1. **Library auto release** ([`library_auto_release.yml`](../.github/workflows/library_auto_release.yml)) runs on a push to `main` that touches `common/**`,
   `gradle/libs.versions.toml` or the root Gradle files. Runs are queued one at a time; a waiting run is replaced by a newer one, which compares with the newest release anyway.
2. Its `classify` job runs [`scripts/library_api.py`](../scripts/library_api.py): it checks out the **last release tag** (`common-X.Y.Z`) next to the merge and, in both, runs
   `./gradlew :common:apiDump`. For that run only, the script adds the [Binary Compatibility Validator](https://github.com/Kotlin/binary-compatibility-validator) (with its klib dump) to the `plugins {}` block of
   `common/build.gradle.kts` and puts the file back afterwards, so both versions are dumped **by the same tool, the committed build files need nothing, nothing is committed and there is no baseline to keep up to date**.
   (It has to be in the build script: a plugin added by a Gradle init script is loaded by another class loader and cannot find the Kotlin plugin's classes.)
3. [`scripts/api_diff.py`](../scripts/api_diff.py) compares the dumps as text, with no network and no Gradle, and decides:

| The public API | Library code changed? | Release |
|---|---|---|
| Something removed or changed (a signature, a class, a supertype, `open` made `final`), or an **abstract member added to an interface or abstract class** (an app that implements it stops compiling) | | `major` |
| Only additions | | `minor` |
| Identical | yes (sources, resources, build, versions of what it uses) | `patch` |
| Identical | no (only tests, notes or the dump folder) | none |

   The Compose compiler's generated classes (`ComposableSingletons`, `lambda-N`) are ignored: they change with any edit of a composable. A first release does not exist yet: with no `common-*` tag nothing is compared and nothing is released.
4. The `release` job calls [`library_release.yml`](../.github/workflows/library_release.yml) with that kind, exactly as a person would; it publishes, tags, and for a `patch` or `minor` opens the auto-merge `Bump common` PRs in every app ([bump-common.md](bump-common.md)).
5. A **`major`** release is made too, with its breaking changes in the release notes. **No app is bumped** (they would not compile), but the bump runs and opens **one `common-migration` issue in each app's own repo**
   that lists them, and keeps it up to date if another breaking release comes first ([bump-common.md](bump-common.md#a-breaking-release)). A summary issue in this repo links to the run. Claude migrates the apps with
   [`.claude/skills/update-apps-common`](../.claude/skills/update-apps-common/SKILL.md).

The same comparison runs on a PR that touches `common/` as the check **Library API** ([`library_api.yml`](../.github/workflows/library_api.yml)): its job summary lists what was removed, changed or added and the release the merge will make. It releases nothing.

## What it cannot see

A change of **behaviour** with the same signature (a different default, a renamed key, a changed layout of a page) is not in the API. If apps must adapt to it, put the line

```
Library-Release: major
```

at the end of a commit message of the change, before it is merged (`minor` and `patch` work too). It can raise the kind and never lower it: nothing can make a removed method a `patch`. A squash merge keeps the messages of the PR's commits in the merge commit, so check the run summary after the merge: it lists the line when it was used.
A wrong version is not undone (a published version cannot be overwritten): the fix is a later release.

## When it fails

- **`classify` fails in `apiDump`**: the Validator could not dump the library, for example after a Kotlin upgrade that the pinned version (`VALIDATOR` in `scripts/library_api.py`) does not support. Raise it there. Release by hand meanwhile.
- **The release job is cancelled for lack of a runner** (it runs on macOS): nothing was published; re-run the failed jobs of the run. The result of `classify` is kept. To get the Android and web artifacts at once, without the iOS ones (a version is immutable, so that version never gets them), dispatch *Library Release* by hand with the runner `ubuntu-latest`.
- **A release the kind of which was wrong**: release again with the right kind by hand.
- **The tag of the last release does not build** with the current Gradle files: the dump of the old tag fails the same way. Release by hand once; the next merge compares with the new tag.
