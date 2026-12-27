# Pre-releases of the library

A change to `common/` can only be tried in an app once it is released, and a release is made when it is merged. A **pre-release** makes
the APK of a library PR available before that, automatically, without anybody asking: every PR that changes the library publishes a
pre-release of it, a **draft PR in one app, the guinea pig**, is moved to that version, and the app's own CI builds the APK (AppHub download,
previews, unit tests, demos).

## The guinea pig

The app of [`apps.json`](../apps.json) with `"libraryPreview": true`: **Bar** (`LukeNeedham/Bar`, id `bar`). There is exactly one, and `sync_apps.load_apps` refuses a file with none or two.
It is the app that uses the broadest part of the library at run time (the network log, `DebugButton`, navigation transitions, `DebugRoot`, 185 previews). This
is the one setting in `apps.json` besides `productionUrl` ([consuming-apps.md](consuming-apps.md)); no app can set it for itself.

**What it does not exercise**, so that a green build is not trusted too far (the sticky comment says it too): the feedback notes and `ReportCurrentRoute`;
`common-uitest` (Bar has no UI tests yet: this changes when UI tests are added to the apps); the WebView parts of the library.

## What happens on a library PR

[`library_prerelease.yml`](../.github/workflows/library_prerelease.yml) runs on every push of a PR **of this repo** (never a fork) that changes `common/**` or `common-uitest/**` (not their Markdown), and on its
closing. A change to docs only does not start it. On each push:

1. **Test**: `:common:testDebugUnitTest :common-uitest:compileDebugAndroidTestKotlin`, as the release does.
2. **Publish** `common` and `common-uitest` as `<next minor>-pr<N>.<build>` in the same `maven/` folder of `gh-pages` as the releases (no app needs another repository
   entry). The next minor is the one after the latest `common-X.Y.Z` tag, as that is what the PR becomes when merged (`4.1.4` → `4.2.0-pr42.3`); the build is the run number, as a published version never
   changes. **No tag, no GitHub release, no bump of the apps.** The push is in the group `library-release` of [`library_release.yml`](../.github/workflows/library_release.yml), so that the two never push to `gh-pages` together.
3. **Wait** until GitHub Pages serves both artifacts (`library_release.py wait-served`), so that the app does not build before it can resolve them.
4. **The draft PR** (`scripts/library_preview.py`, with `SYNC_TOKEN`, which already writes to the apps and is not widened). The first time, the branch `common-preview/pr-<N>` is made from the app's default branch with the new
   `common =` line of `gradle/libs.versions.toml` and `PRs/common-preview/pr-<N>/pr.json` (type `ci`, an experiment that is never merged, `"automerge": false` and **`"libraryPreview": true`**, the field that marks it for the checks and for AppHub, [below](#it-can-never-reach-main)), and a **draft** PR is opened, titled after the library PR. Its description is generated from that file like any other (never written by hand,
   [pr-description.md](pr-description.md)). After that a push only **adds a commit that changes the `common =` line**, so the fix commits that a Claude session made on the branch survive; nothing is force-pushed.
5. **One sticky comment** on the library PR: the version, the link to the draft PR and to its AppHub page (`https://www.lukeneedham.com/applink/apphub/pr/bar/<number>`), and what the guinea pig does not exercise.

A newer push of the same PR cancels the run that is still going (one run per library PR).

## The session that works on the library PR follows the draft by itself

A Claude session that changes `common/` or `common-uitest/` does not worry that it cannot build an app: `CLAUDE.md` of this repo tells it that the draft PR is its test, and to follow it **without being asked**
([`library-preview-fix`](../.claude/skills/library-preview-fix/SKILL.md)). After it opens the library PR it waits for the sticky comment, pastes the AppHub link, attaches the app (the user approves `add_repo` with push access),
subscribes to the draft, and when the app's CI has finished it checks **the build, the unit tests, the previews and the demos** (the description of the draft PR holds the preview comparison and the demo links, [previews.md](previews.md)). It reports the outcome in its closing message: green with what it looked at,
or red with the fix it pushed. A session with no way to attach the app (the user refused, or the draft is not there) says so instead of calling the change tested.

## When the build of the draft PR is red

The app has to adapt to the change: the library PR is a breaking change for it, or the preview found a bug. If a Claude session is working on the library PR, it follows
[`.claude/skills/library-preview-fix`](../.claude/skills/library-preview-fix/SKILL.md): it attaches the app, watches the draft PR and fixes the app on `common-preview/pr-<N>` until the APK builds. **That diff is the migration
template** for the apps once the PR is released ([`update-apps-common`](../.claude/skills/update-apps-common/SKILL.md) uses it). If no session is running, the draft just stays red.

`android / common-version` is **red on the draft PR by design** (below): a red build does not mean that job.

## It can never reach `main`

- **`"libraryPreview": true` in `PRs/<branch>/pr.json`** marks the draft PR. It is the one switch for everything that must treat it differently: the `common-version` job fails it, `automerge.py` never merges it, a file that also says `automerge` is refused, and AppHub reads it from the `pr.json` of the branch (as it does `automerge`) to show the PR with a flask icon. The description only has a banner for people (block `library-preview`). An existing draft branch gets the field on the next push of the library PR.
- The job `common-version` of `android_pr.yml` fails a PR **to the default branch** that has that field, or whose catalog has a pre-release as `common` (`scripts/common_version.py`). It is a [required check](required-checks.md) (`android / common-version`) and is **not** in the `needs` of
  `automerge`, so the draft PR has nothing to wait for and a person cannot merge it either. `android_main_build.yml` (the build of the default branch) and `android_release.yml` refuse a pre-release too.
- [`bump_common.py`](bump-common.md) reads a pre-release version (it does not report the app as needing a person) and **moves an app that is on one to the newest release**, in its usual PR. It and `sync_apps.py` work on their fixed branches (`bump/common`, `sync/ci-workflows`) of the default branch, never on `common-preview/*`.
- `library_auto_release.py`, `library_api.py` and `api_diff.py` read only the release tags (`common-X.Y.Z`), and a pre-release has none: they are not affected.

## Cleaning up

When the library PR is **closed** (merged or not), the same workflow closes the draft PR, deletes its branch, deletes the `-pr<N>.*` folders of both artifacts from `gh-pages` and rewrites their `maven-metadata.xml` (`library_release.py cleanup --pr N`).
[`library_prerelease_sweep.yml`](../.github/workflows/library_prerelease_sweep.yml) does it every night for any PR that is no longer open (a close that was missed: a PR that stopped touching `common/` has no closing run), for the branches and the versions alike.
Releases are never deleted.

## A known limit

The `library-release` group lets one run and one wait. A pre-release that arrives while a release is running, and a second run behind it, replace each other when they wait; a release that waits can be replaced by a newer run of the group too.
Releases are rare and the next merge makes it again (the kind is worked out from the last release's API), but when a release did not appear after a merge, look at the runs of *Library Auto release*.
