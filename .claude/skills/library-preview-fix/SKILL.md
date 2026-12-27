---
name: library-preview-fix
description: Tests a library change in the guinea-pig app (Bar): follows the draft PR that CI opens for every PR that changes common/ or common-uitest/, checks that its CI is green and its previews and demos are right, and fixes the app so that it builds. Use, without being asked, in every Claude session that changes common/ or common-uitest/ in ci-workflows, as soon as its PR is open; also when the sticky "Pre-release" comment of a PR links a draft PR in the app.
---

# Making the guinea-pig app build with a library PR

Every library PR gets a pre-release and a **draft PR in the guinea-pig app** (`docs/library-prereleases.md`). The app's CI builds the APK. This skill is for the Claude session that works on the library PR: if that draft is red, the
app has to adapt to the change, and **the fix is the migration template** for every app (`update-apps-common`, step 6). If no session is running the draft just stays red; that is allowed.

**You cannot build an app here, and you do not need to: the draft PR is your test.** Do not tell the user that the change is untested because the library PR shows no app change. Do this on your own once the library PR is open, and finish it before you say you are done (the draft's CI takes a while: wait for its events, never poll).

## 1. Read the sticky comment

On the library PR (`gh api repos/LukeNeedham/ci-workflows/issues/<N>/comments`) find the comment that starts with `<!-- library-preview -->`. It names the **pre-release version**, the **draft PR** in the app (`<owner>/<repo>#<number>`, branch `common-preview/pr-<N>`)
and its AppHub link. There is none until the first run of *Library Pre-release* has finished (it tests, publishes, waits for Pages, then makes the draft): do not poll for it; end the turn, and continue when it exists.
Paste the **AppHub link** of the draft into the chat as `📦 [Open in AppHub](<link>)` on a line of its own.

## 2. Attach the app and watch the draft

1. `mcp__claude-code-remote__add_repo` with `access: "push"` (owner and repo from the comment). **The user must approve it.** If it is refused, stop and tell the user exactly what the tool said; do not look for another way to push.
2. Clone where the tool says (run `find . -maxdepth 1 -name '*:*'` first, as it instructs), then `git fetch origin common-preview/pr-<N> && git checkout common-preview/pr-<N>`.
3. `mcp__claude-code-remote__subscribe_pr_activity` on the **draft PR**. CI events wake you: never poll, never sleep for a build.

## 3. If the build fails, fix the app

1. Read the failing job's log (`gh api repos/<owner>/<repo>/actions/jobs/<id>/logs`). `android / common-version` is **red by design** on this PR: ignore it. A red `test` or `build` is yours.
2. Find what the library change broke (`git diff origin/main...HEAD -- common/ common-uitest/` in ci-workflows) and every use of it in the app's source, tests and `src/debug` previews. Follow the app's own `CLAUDE.md` and conventions skill.
3. **Do not build locally** (Gradle cannot resolve the dependencies in the sandbox). Push and read the CI.
4. Commit on `common-preview/pr-<N>` with a normal `git push` (never force: CI only adds commits that change the `common =` line, and yours must survive; if the push is rejected, `git pull --rebase` and push again).
   **Never change the `common` version yourself**: CI does it on every push of the library PR, so a newer pre-release will arrive under your fix.
5. If the library PR changes again, a new pre-release arrives as a new commit on the branch: pull it, and see whether your fix still holds.
6. Fix the cause, never skip, disable or quarantine a test. If the right fix is in the library (the change should not break the app at all), change the library PR instead, and say so.

Keep the draft PR's `PRs/common-preview/pr-<N>/pr.json` as it is (type `ci`, `"automerge": false`, `"libraryPreview": true`): it is an experiment that is never merged, and its description is generated. **Never touch `PRs/<branch>/feedback/`** unless AppHub's prompt asked for it.

## 4. When the build is green, look at what it made

A green build is not the end. In the description of the draft PR (the app's AppHub page, the link of the sticky comment) check:
- **the unit tests** (`android / test`) passed, and the APK built;
- **the previews**: the comparison with `main` lists the changed previews. Every change must be one the library change was meant to make, and a change you did not expect is a regression: open the before and after images;
- **the demos**: the clips of the UI tests, if the app has any (Bar has none yet, so there may be none).
Say in your report what you looked at and what you could not (the sticky comment lists what the guinea pig does not exercise).

## 5. Report

Tell the user, in the library PR's conversation: the version tried, whether the APK built, and **what the fix was** (the files changed on the draft branch: the migration template). Say what the guinea pig does not cover (the sticky comment lists it), so that a green build is not over-trusted.
When the library PR is merged and it is a `major` release, give the diff of the draft branch to `update-apps-common` as the template for each app. The draft PR is closed and its branch deleted by CI when the library PR closes: copy what you need before.
