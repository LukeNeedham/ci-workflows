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
- **A release is `patch`, `minor` or `major`** ([semver](https://semver.org), `docs/bump-common.md#versions`). Decide it from the change:
  nothing removed/renamed/behaving differently is `minor` (something added) or `patch` (a fix). Anything an app must adapt to is `major`.
  Before `1.0.0` nothing is auto-bumped; we are past it. **If unsure between minor and major, ask the user** in one line.
- **`patch` and `minor`: the apps update themselves.** The release starts `bump_common.yml`, which opens one auto-merge PR `Bump common`
  (branch `bump/common`) per app. Your job is to *verify* and fix only the ones that did not merge. **`major`: nothing is bumped**; you update every app (step 6).

## 1. Check the library change is merged and green

1. The change to `common/` must be **merged to `main`** (a release is cut from `main`). If it is on a PR, check CI first:
   `gh api repos/LukeNeedham/ci-workflows/commits/<sha>/check-runs` and `.../actions/runs?head_sha=<sha>`. **Library CI** (the workflow named `Library CI`, job `build`) is the one
   that compiles and tests `common`; it only runs when `common/**` changes. Merge only when the user has asked you to, and only when it is green.
2. **Do not try to build the library locally** (`./gradlew`) in a cloud session: Maven Central answers 429 and the build fails on dependency resolution, and the Android/iOS targets need more than the sandbox has.
   CI is the compile check. Python tests (`python3 -m pytest tests -q`) do run locally and take seconds.
3. Never `git pull --rebase` a branch whose PR was squash-merged: it conflicts on its own commits. Start a new branch from `origin/main` instead.

## 2. Offer the release (when it was not asked for yet)

Whenever you have changed `common/` for the user, **say so at the end and offer**, in one paragraph of its own: "Want me to release this as `common` <next version> and update all the apps?" (name the kind, `patch`/`minor`/`major`, and why).
Do the release only after a yes, or when the user already asked for it. A change in `docs/`, `scripts/` or `.github/` alone is not a library change.

## 3. Run the release

1. Latest release now: `gh api "repos/LukeNeedham/ci-workflows/releases?per_page=1" --jq '.[0].tag_name'` (write it down: it is the "before").
2. Start it. **This works from a cloud session** (the `gh api` REST dispatch was used and worked; `gh pr` and GraphQL are refused there, so use `gh api`):
   `gh api -X POST repos/LukeNeedham/ci-workflows/actions/workflows/library_release.yml/dispatches -f ref=main -f 'inputs[bump]=minor'`
   (`patch` / `minor` / `major`; leave `version` out.) It answers with no body. Never put a version in `version` except for a first `1.0.0`.
3. Find the run, 15 seconds later: `gh api "repos/LukeNeedham/ci-workflows/actions/workflows/library_release.yml/runs?per_page=1" --jq '.workflow_runs[0] | "\(.id) \(.status) \(.conclusion)"'`.
4. **Wait for it with one bounded foreground loop** (a command may run at most 10 minutes, so use `timeout: 590000`, a loop of `sleep 10` that stops at `completed`, and run it again if still going). The `release` job
   takes about 10 minutes once it has a runner, then `bump_apps / bump`. This is a wait for one run, not a recurring check-in: never schedule a repeating check on GitHub.
5. **If a job ends `cancelled` with "The job was not acquired by Runner of type hosted"**, GitHub had no macOS runner (the release job is `macos-latest`) and **nothing was published**: confirm the release list is unchanged, then
   retry with a **new dispatch** (same command) or `gh api -X POST repos/LukeNeedham/ci-workflows/actions/runs/<id>/rerun-failed-jobs`. It waits up to 15 minutes before giving up. Retry once or twice, and if it keeps failing tell the user it is GitHub capacity and offer to try later. Do not change the workflow to dodge it.
6. **If it fails in a step** (tests, publish): read the job log (`gh api repos/LukeNeedham/ci-workflows/actions/jobs/<job id>/logs`), fix the cause in a PR, and never re-run blindly. A published version cannot be overwritten.
7. Success is: the run `completed success` **and** a new tag at the top of the releases list (`common-<new>`). Tell the user the version and the release URL.

## 4. See what the bump job did

`bump_apps / bump`'s log lists one line per app: `LukeNeedham/<repo>: opened <PR url>`, or `NEEDS A PERSON` with the reason (an app on another major, an app that keeps `common` outside the catalog).
```
jid=$(gh api repos/LukeNeedham/ci-workflows/actions/runs/<run id>/jobs --jq '.jobs[] | select(.name|test("bump")) | .id')
gh api repos/LukeNeedham/ci-workflows/actions/jobs/$jid/logs | sed 's/^[0-9TZ:.-]* //' | grep -E "opened|NEEDS|skip|error"
```
Keep the list of PR URLs: they go to the user at the end.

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
5. **Find what broke.** The API change is in the library, so read it, not the app's error alone: the GitHub release notes of the new tag, and `git diff common-<old> common-<new> -- common/src` in a checkout of ci-workflows (`git fetch --tags`). Search the app for every use of what changed
   (`grep -rn "<OldName>" app/src`). Fix **all** the uses, in source and tests and in `src/debug` previews (`@Preview`s in package `screenshot`). Follow the app's own `CLAUDE.md` and its conventions skill (read it before editing Kotlin: a hook blocks source edits until you have).
6. **Do not build locally** (Gradle cannot resolve dependencies in the sandbox; it fails with 429 and wastes minutes). The PR's CI is the build: push, then read the failing job's log
   (`gh api repos/LukeNeedham/<repo>/actions/jobs/<id>/logs`) and fix what it names. Fix the cause, never skip, disable or quarantine a test.
7. **`PRs/<branch>/pr.json`** is required on the branch (type `llm`, `session`, `description`, `testing`; `docs/pr-description.md`). For an existing `bump/common` PR it is the bump's own `ci` file: leave it as is. Never edit a PR description by hand.
8. **Push** (`git push -u origin <branch>`; retry network errors up to 4 times) and open the PR if none exists (`gh api repos/LukeNeedham/<repo>/pulls -X POST -f title="Bump common" -f head=<branch> -f base=main -f body="Bump common to <version>"`; a new one for an app that has none).
   An `llm` PR is **not** auto-merged unless its `pr.json` says so: the user merges it. Then `subscribe_pr_activity` and let CI events wake you; do not poll.
9. Paste the PR's AppHub link into the chat: `📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/<id>/<number>)` (`<id>` is the app's `id` in `apps.json`), on a line of its own.

Repeat for the next app. Apps are independent: if one is blocked, finish the others and report it.

## 7. Report

One table to the user: app, version it is on now, and for each not updated the PR link and what blocks it. Say plainly what you did **not** verify (an app you could not attach, a build you did not see pass).
Also remind that the "Sync from ci-workflows" PRs (skills, callers, the `CLAUDE.md` block) are separate and merge themselves.
