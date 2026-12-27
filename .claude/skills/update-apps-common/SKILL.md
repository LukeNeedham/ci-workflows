---
name: update-apps-common
description: Releases the shared `common` library and/or updates every consuming app to the latest release - checks the auto-merge bump PRs, and for any app that did not update (a major release, a failed build, a conflict) makes the update by hand, fixes breaking API changes and resolves conflicts. Use whenever the user asks to "update all apps with the common library", to release common, or right after a change under common/ is merged.
---

# Releasing `common` and updating the apps

Work from `LukeNeedham/ci-workflows`. Read `docs/bump-common.md` and `docs/library.md#releasing` if anything below is unclear;
this skill is the runbook, with the steps that work and the dead ends already ruled out. Do the steps in order and **do not
skip the verification in step 5**: "the workflow succeeded" is not "every app is updated".

## 0. Know what you are doing

- **The apps that use `common`** are the entries of `apps.json` with stack `kmp` (always) and `webview` (they have the dependency too). `next-js` and `web-toy` have none.
  Read the list from `apps.json` on `origin/main` (`git fetch origin main && git show origin/main:apps.json`): the local copy may be old.
- **A merge to `main` that changes `common/` is released by CI by itself** (`library_auto_release.yml`, `docs/library-auto-release.md`). It dumps the public API of the last release and of the merge,
  `scripts/api_diff.py` compares them, and the kind is: API removed/changed (or an abstract member added to an interface) = `major`, API only added = `minor`, API identical but library code changed = `patch`,
  only tests or notes changed = no release. **You do not choose the kind and do not start the release**; you check it happened (step 2). It cannot see a change of behaviour with the same signature: when the change is one
  that apps must adapt to, put the line `Library-Release: major` (or `minor`) at the end of a commit message of the change **before it is merged**; it raises the kind and never lowers it. Before `1.0.0` nothing is auto-bumped; we are past it.
- **`patch` and `minor`: the apps update themselves.** The release starts `bump_common.yml`, which opens one auto-merge PR `Bump common`
  (branch `bump/common`) per app. Your job is to *verify* and fix only the ones that did not merge. **`major`: nothing is bumped**; you update every app (step 6).

## 1. Check the library change is merged and green

1. The change to `common/` must be **merged to `main`** (a release is cut from `main`). If it is on a PR, check CI first:
   `gh api repos/LukeNeedham/ci-workflows/commits/<sha>/check-runs` and `.../actions/runs?head_sha=<sha>`. **Library CI** (the workflow named `Library CI`, job `build`) is the one
   that compiles and tests `common`; it only runs when `common/**` changes. Merge only when the user has asked you to, and only when it is green.
2. **Do not try to build the library locally** (`./gradlew`) in a cloud session: Maven Central answers 429 and the build fails on dependency resolution, and the Android/iOS targets need more than the sandbox has.
   CI is the compile check. Python tests (`python3 -m pytest tests -q`) do run locally and take seconds.
3. Never `git pull --rebase` a branch whose PR was squash-merged: it conflicts on its own commits. Start a new branch from `origin/main` instead.

## 2. The release happens on the merge: find it and wait for it

After the merge of a change under `common/` (or `gradle/libs.versions.toml`, the root Gradle files), do **not** dispatch a release. Find the run of **Library auto release** for the merge commit:
`gh api "repos/LukeNeedham/ci-workflows/actions/workflows/library_auto_release.yml/runs?head_sha=<merge sha>" --jq '.workflow_runs[] | "\(.id) \(.status) \(.conclusion) \(.html_url)"'`
(no run: the paths did not match, so nothing in the library changed; a change only in `docs/`, `scripts/` or `.github/` is not a library change). Its job summary says what it compared and the kind it chose (`classify` job); the PR showed the same earlier in the **Library API** check.
Tell the user, in one paragraph of its own at the end: the kind and version being released and why (from the summary), and that the apps update themselves. If the kind is wrong for the change, say so: a version is never overwritten, so the fix is a later release.

## 3. Wait for the release (and release by hand only when CI did not)

1. Latest release now: `gh api "repos/LukeNeedham/ci-workflows/releases?per_page=1" --jq '.[0].tag_name'` (the "before").
2. **Wait for the auto run with one bounded foreground loop** (a command may run at most 10 minutes: `timeout: 590000`, a loop of `sleep 10` that stops at `completed`, run it again if still going). `classify` takes about 10 minutes (two Gradle dumps), then the
   `release` job about 10 more once it has a runner, then `bump_apps / bump`. This is a wait for one run, not a recurring check-in: never schedule a repeating check on GitHub.
3. **If `classify` fails** (the dump task, not the comparison): read its log (`gh api repos/LukeNeedham/ci-workflows/actions/jobs/<job id>/logs`) and fix the cause (`with_validator` in `scripts/library_api.py`, `docs/library-auto-release.md#when-it-fails`). Meanwhile release by hand (step 6) if the user wants the change out now.
4. **If the `release` job ends `cancelled` with "The job was not acquired by Runner of type hosted"**, GitHub had no macOS runner and **nothing was published**: confirm the release list is unchanged, then
   `gh api -X POST repos/LukeNeedham/ci-workflows/actions/runs/<run id>/rerun-failed-jobs` (the `classify` result is kept). It waits up to 15 minutes before giving up. Retry once or twice, and if it keeps failing tell the user it is GitHub capacity and offer to try later. Do not change the workflow to dodge it.
5. **If it fails in a step** (tests, publish): read the job log, fix the cause in a PR, and never re-run blindly. A published version cannot be overwritten.
6. **By hand** (the auto run never started, or the user wants a kind the API did not give): `gh api -X POST repos/LukeNeedham/ci-workflows/actions/workflows/library_release.yml/dispatches -f ref=main -f 'inputs[bump]=minor'`
   (`patch` / `minor` / `major`; leave `version` out), then find the run with `.../library_release.yml/runs?per_page=1` and wait as in 2 (it works from a cloud session; use `gh api`, `gh pr` and GraphQL are refused there).
7. Success is: the run `completed success` **and** a new tag at the top of the releases list (`common-<new>`). A `major` also opens an issue titled "common is released as a major version". Tell the user the version and the release URL.

## 4. See what the bump job did

`bump_apps / bump`'s log lists one line per app: `LukeNeedham/<repo>: opened <PR url>`, or `NEEDS A PERSON` with the reason (an app on another major, an app that keeps `common` outside the catalog).
```
jid=$(gh api repos/LukeNeedham/ci-workflows/actions/runs/<run id>/jobs --jq '.jobs[] | select(.name|test("bump")) | .id')
gh api repos/LukeNeedham/ci-workflows/actions/jobs/$jid/logs | sed 's/^[0-9TZ:.-]* //' | grep -E "opened|NEEDS|skip|error"
```
Keep the list of PR URLs: they go to the user at the end. For a **major** release, an app held back shows `NEEDS A PERSON, ... new major version` followed by `opened/updated the migration issue <url>`: that issue (label `common-migration`, in the app's repo)
is the app's brief, with the breaking changes of every release since the app's version. `COULD NOT UPDATE ITS MIGRATION ISSUE` means the token lacks the Issues permission on that repo: tell the user.

## 5. Verify every app is on the new version (do not skip)

**This session cannot call the GitHub API of the app repos** (`gh api repos/LukeNeedham/<app>/...` answers "not enabled for this session"), **but they are public, so read them over HTTPS**:
```
curl -s -m 20 https://raw.githubusercontent.com/LukeNeedham/<repo>/main/gradle/libs.versions.toml | grep -E '^common ='
```
for each app (`<repo>` is the part after `LukeNeedham/` in `apps.json`). `common = "<new>"` means it merged. Auto-merge takes as long as the app's CI (often 10-30 minutes): if some are still on the old version, say which, and **wait for the PR events rather than polling**
(subscribing needs the repo attached, see step 6.2; otherwise ask the user to tell you when to look again). Never schedule a recurring check.

All on the new version: report "all N apps are on common <new>" with the list and stop. For the ones that are not, go to step 6.

## 6. Update an app by hand (a major release, a conflict, a red build)

Do this **per app**, one at a time, in this order. Skip nothing, and skip nothing that fails in a known way:

1. **Why it did not merge.** Look at the app's bump PR (URL from step 4). Public pages and `raw.githubusercontent.com` work without access; to read PR checks, files or logs, or to push, you need the repo attached (step 2).
   Typical causes: the build failed on a **breaking API change** (the usual one), the PR has a **merge conflict** with `main`, or a flaky check (re-run failed jobs once, not more).
2. **Attach the repo with push access**: `mcp__claude-code-remote__add_repo` with `access: "push"` (owner `LukeNeedham`, the repo). Read-only access (`access: "read"`) only gives anonymous `git clone`; it cannot push, comment or use the API.
   If push access is refused, **stop for that app and tell the user exactly what the tool said**; do not look for another way to push. Then clone where the tool says and run `find . -maxdepth 1 -name '*:*'` in the folder first, as the tool instructs.
3. **Work on the bump branch** if a PR is open: `git fetch origin bump/common && git checkout bump/common`. Its branch belongs to the bump script and is force-pushed by it, so **merge `origin/main` into it** (`git merge origin/main`) to resolve a conflict; never rebase or force-push it.
   If no PR is open (a major release), branch from `origin/main`: `claude/<topic>-$(date +%s)$RANDOM`.
4. **Set the version**: the `common` entry under `[versions]` in `gradle/libs.versions.toml`, nowhere else (`docs/app-conventions.md#the-version-of-common`). Do not touch other entries.
5. **Find what broke.** **If the library PR had a pre-release, start from its migration template**: the draft PR of the guinea-pig app (`common-preview/pr-<N>` in the app with `"libraryPreview": true` in `apps.json`, `docs/library-prereleases.md`) holds the fix that a session made for the
   library change, while the PR was open; CI deletes it when the PR closes, so the session that has it saved copies the diff. Apply the same change to this app, then look for the uses it does not have. The API change is in the library, so read it, not the app's error alone: the GitHub release notes of the new tag, and `git diff common-<old> common-<new> -- common/src` in a checkout of ci-workflows (`git fetch --tags`). Search the app for every use of what changed
   (`grep -rn "<OldName>" app/src`). Fix **all** the uses, in source and tests and in `src/debug` previews (`@Preview`s in package `screenshot`). Follow the app's own `CLAUDE.md` and its conventions skill (read it before editing Kotlin: a hook blocks source edits until you have).
6. **Do not build locally** (Gradle cannot resolve dependencies in the sandbox; it fails with 429 and wastes minutes). The PR's CI is the build: push, then read the failing job's log
   (`gh api repos/LukeNeedham/<repo>/actions/jobs/<id>/logs`) and fix what it names. Fix the cause, never skip, disable or quarantine a test.
7. **`PRs/<branch>/pr.json`** is required on the branch (type `llm`, `session`, `description`, `testing`; `docs/pr-description.md`). For an existing `bump/common` PR it is the bump's own `ci` file: leave it as is. Never edit a PR description by hand.
8. **Push** (`git push -u origin <branch>`; retry network errors up to 4 times) and open the PR if none exists (`gh api repos/LukeNeedham/<repo>/pulls -X POST -f title="Bump common" -f head=<branch> -f base=main -f body="Bump common to <version>"`; a new one for an app that has none).
   **Auto-merge when the version is all you changed.** If the only change on the branch is the `common` version in `gradle/libs.versions.toml` (plus its `PRs/<branch>/pr.json`: check `git diff --stat origin/main` shows just those two files),
   put `"automerge": true` in the `pr.json` (type `llm`): the `automerge` job of the app's PR workflow then merges it once every job, the build included, has passed, so a red build still leaves it open.
   If you changed anything else (a fix for a breaking API, a new file, a conflict resolution beyond the version), leave `automerge` out: the user merges it. Then `subscribe_pr_activity` and let CI events wake you; do not poll.
9. **Close the migration issue with the PR**: for an app held back by a breaking release, find its issue (`gh api "repos/LukeNeedham/<repo>/issues?labels=common-migration&state=open"`, needs the repo attached) and put `Fixes #<number>` in the commit message and in the `description` of `pr.json`. If a newer breaking release comes while you work, the issue is retargeted: migrate to the newest version it names.
10. Paste the PR's AppHub link into the chat: `📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/<id>/<number>)` (`<id>` is the app's `id` in `apps.json`), on a line of its own. For an auto-merging PR say that it merges itself once CI passes.

Repeat for the next app. Apps are independent: if one is blocked, finish the others and report it.

## 7. Report

One table to the user: app, version it is on now, and for each not updated the PR link and what blocks it. Say plainly what you did **not** verify (an app you could not attach, a build you did not see pass).
Also remind that the "Sync from ci-workflows" PRs (skills, callers, the `CLAUDE.md` block) are separate and merge themselves.
