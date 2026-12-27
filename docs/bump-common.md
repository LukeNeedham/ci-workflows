# Bumping `common` in the apps

A release of the shared library ([library.md](library.md#releasing)) reaches the apps **by itself** when it is
non-breaking. Nobody opens, checks or merges those PRs.

## Versions

`common` follows [semver](https://semver.org). A merge to `main` that changes the library is released by CI and the kind is **worked out from the public API** ([library-auto-release.md](library-auto-release.md)); by hand, run **Library Release** and choose the kind:

| Kind | Use it for | The apps |
|---|---|---|
| `patch` | A fix that changes no API and no look | Bumped by auto-merge PRs |
| `minor` | Something added; nothing that was there is removed or behaves differently | Bumped by auto-merge PRs |
| `major` | Anything an app has to adapt to: a removed or renamed API, a changed signature, a changed behaviour | Not touched: you or Claude update each app |

The version is the next one after the latest `common-<version>` tag; the *version* input sets it by hand instead
(only for the first `1.0.0`). Before `1.0.0` a minor version may break, so no app is bumped automatically while it
is on `0.x`.

## Pre-releases are not releases

A pre-release (`4.2.0-pr42.3`, [library-prereleases.md](library-prereleases.md)) is never a version to bump to or from the point of view of the release: the newest version is always the highest `common-X.Y.Z` **tag**, and a pre-release has none. The script still reads a pre-release in
an app's catalog (the `common` line may end in `-pr<N>.<build>`): an app that is on one by a mistake is **moved to the newest release**, whatever its major version, and is never reported as needing a person. It never touches the branches `common-preview/*` (the draft PRs of the guinea pig), only `bump/common`.
The job `android / common-version` fails a PR to the default branch that uses one.

## What happens after a release

`library_release.yml` calls [`bump_common.yml`](../.github/workflows/bump_common.yml), which runs
[`scripts/bump_common.py`](../scripts/bump_common.py). The version is **never an input**: it is always the newest
published release of `common` (the highest `common-X.Y.Z` tag), after a release and by hand alike, so a run can never bump
an app to an older version than the one that exists. After a release it first waits (up to 15 minutes) until GitHub Pages serves
the artifacts, so that the PRs are not built before the library can be resolved. For each `kmp` or `webview` app of `apps.json` it:

1. Reads the version of `common` the app uses: the `common` entry under `[versions]` of `gradle/libs.versions.toml`,
   the one place every app keeps it ([app-conventions.md](app-conventions.md#the-version-of-common)). An app that keeps
   it elsewhere is reported as needing a person: move it to the catalog.
2. Decides. It makes the update when the new version is higher, **the app is on 1.0.0 or later and the major version
   is the same**. Skipping several releases is fine: the major is the same, so none of them was breaking.
3. Otherwise it changes nothing and says `NEEDS A PERSON` in the run summary, with the reason.
4. Pushes the branch `bump/common` (force-pushed: it belongs to the bump) and opens a PR titled
   `Bump common` (its `PRs/bump/common/pr.json` is of type `ci` and says `"automerge": true`), or updates the one that is open. Branch and title are fixed, so there is never more than
   one bump PR per app: a newer release replaces the version in the PR that is still open (the version is in the commit and
   the description).

The PR is merged by the `automerge` job of the app's PR workflow, once every job has passed, exactly as the
[sync PRs](sync.md#merging-the-prs) are. A failed build leaves it open, and the PR then needs a person.

**The gate is a green build.** The previews comparison is a block of the generated PR description, not a job, and a preview that shows
today's date changes on its own at midnight, so it is no gate. Previews in an app must not depend on the date,
the time or random data.

## A breaking release

A major release (or any version before `1.0.0`) bumps no app, but the bump still runs and gives **each app that uses `common` and is held back one issue**
in its own repo ([`scripts/common_migration.py`](../scripts/common_migration.py)):

- Titled `[common migration] Update common 1.3.0 → 2.0.0 (breaking)`, labelled **`common-migration`**, and marked in its body, so the bump never touches an issue a person made. The bump finds its issue **by the marker, not by the label** (GitHub drops the labels of a new issue silently when the token may not set them, which once made every release open a new issue). It says what to do and lists the breaking changes of
  the release: they are in the release's notes between `<!-- breaking-changes:begin -->` and `<!-- breaking-changes:end -->`, written by the auto release ([library-auto-release.md](library-auto-release.md)).
- **One issue per app, always.** If another breaking release comes before the app is migrated, the next bump **edits that issue** to aim at the newest version (a new title, and the breaking changes of every release in between), with a comment saying so.
  An issue is edited rather than closed and opened again, so its number, its discussion and a PR that links to it stay.
- It is closed, with a comment, by the first bump that finds the app on the newest major. The migration PR says `Fixes #<issue>` as well, so merging it closes the issue at once.
- If the token has no **Issues** permission on an app's repo, its line in the run summary says `COULD NOT UPDATE ITS MIGRATION ISSUE` and the other apps carry on ([sync.md](sync.md#the-token-one-time-setup)).

To migrate the apps, ask Claude to update all apps with the common library
([Update all consuming apps](consuming-apps.md#update-all-consuming-apps-to-the-latest-library-version)): it takes the issue of each app as its brief.

## By hand

*Actions → Bump common → Run workflow*, optionally for some apps. It bumps to the newest published version, whichever it is. *force* also makes the
updates that are breaking: this is how the apps get the first `1.0.0`, or a new major version once its changes are
done. The script can run locally too (`--dry-run` shows what it would do and pushes nothing). It needs `SYNC_TOKEN`,
the same secret as the [sync](sync.md).

There is no schedule: the bump runs only when a release is published (or by hand). An app that was missed is caught by the
next release, or by running the workflow by hand.
