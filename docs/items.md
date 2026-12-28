# Items: one inbox for feedback and the wishlist (design)

> **Status: proposed design. Not in effect.** Until it is adopted, [wishlist.md](wishlist.md) and [feedback-notes.md](feedback-notes.md) are the rules, including
> *only a prompt starts work on a feedback item*. Nothing in the code, the callers, the sync block or the skill follows this page yet; [Adopting it](#adopting-it) lists what would change.

## Why

Today a tester's note and a wishlist item are two things with two lifecycles, and both have problems:

- A feedback note is committed to the **branch of a PR** (`PRs/<branch>/feedback/<noteId>/`). It can be trapped there when the branch is merged or deleted, a main-build note needs a
  special `claude/feedback-<timestamp>` branch, and **"Sent" starts nothing**: a person has to tap "Open in Claude" afterwards, and the session that is already working on the PR is told to ignore the note.
- Writing a note and sending it are two steps, and the second one is easy to mistake for the first.
- A wishlist item is a Markdown file with no id, no link to the PR that does it, and no machine-readable state.

The design: **one directory on `main`, one subdirectory per item, one JSON file per item**. Feedback and wishes are the same thing (an *item*): there is **no `kind`**. What differs is **when it is meant to be picked up** (`pickUp`: now or later), and which optional fields it fills in.
A new item that is meant for *now* starts a Claude session by itself when it reaches `main`, and the fix PR **lists the ids it fixes in its `pr.json`**, so everything else (new, in progress, in QA, done) is worked out from facts, with no status field to keep up to date.

## Layout

```
items/
  <id>/
    item.json
    c1.png            (only with components: the cropped screenshot of component 1)
    c1-screen.png     (only with components: the full screen with component 1 outlined)
    c2.png
    ...
```

`items/` is at the **root of the app repo, on `main`**, like `wishlist/` today (CI adds `items/.gitkeep` to an app that has none, as it does for `wishlist/`). Never in `PRs/<branch>/`.

### The id

- **A random lowercase UUID** (`3f2b8c1e-...`), made by whoever creates the item, and the directory name. One format for every item.
- **Globally unique, on `main` and across every branch.** A UUID makes that true without coordination (two devices never collide). The rules that keep it true:
  - items are **only ever added on `main`** (by AppHub, [below](#how-an-item-gets-there)); a PR branch never adds a directory under `items/`, and CI fails a PR that does;
  - the directory name must equal the `id` in `item.json` and be a UUID;
  - an id is never reused: once an item is deleted its id stays "spent", and AppHub never makes one it has made before.
  Because the id is also what `pr.json` refers to, an id that appeared on two items would make "which PR fixes it?" ambiguous: that is why this is a rule and not a convention.
- The readable name of a wishlist file (`dark-mode.md` today) becomes its `title`.

### `item.json`

```json
{
  "id": "3f2b8c1e-5a4d-4c0e-9f61-0a7d2b9e1c55",
  "title": "Error whatever I write",
  "text": "I get this error no matter what I write here - check seems broken",
  "branch": "claude/new-poem-button",
  "prNumber": 195,
  "build": "1.0 (1)",
  "route": "NotesPage",
  "components": [],
  "device": null,
  "pickUp": "now",
  "source": "tester",
  "createdAt": 1798367340000
}
```

| Field | Type | Meaning |
|---|---|---|
| `id` | string | See above |
| `pickUp` | `now` or `later` | **When it is meant to be picked up.** `now`: a session starts on it as soon as it is on `main` ([Starting a session](#starting-a-session)). `later`: an idea or a change for the future, kept in the inbox and started by a person when they choose ([below](#now-or-later)). Required: there is no default in the file (the UI that writes it has one) |
| `source` | string | Where it came from, for trust: `tester` (a note written in a debug build of this app), `voice`, `apphub` (typed in AppHub), or `app:<repo>` (asked by another app, [wishlist.md](wishlist.md#adding-an-item-from-an-app)) |
| `title` | string | One line. If the app does not make one, the first line of `text` |
| `text` | string | What the tester typed, or what is wanted and why |
| `branch` | string or null | The branch the item is **about**: the branch of the build the tester was on. `null` when it is not about a branch (an idea, or a note of the main build). See [Routing](#routing) |
| `prNumber` | int or null | The PR of that build, when known. Informational: the branch decides |
| `build`, `route`, `components`, `device` | | Only for an item written in a debug build: **exactly as in [feedback-notes.md](feedback-notes.md#the-note)** (components, their images `c<index>.png` and `c<index>-screen.png`, the device). Absent or empty otherwise. **Any item may have components**, a wish included: they say where in the app the idea is about |
| `createdAt` | long | Epoch milliseconds. Sort by it, never by `id` |

- **There is no `status` field** and no `appId` (the repo is the app). An item made by voice or typed in AppHub has no `build`, `route` or `device`, and usually no components.
- Nothing in the file says whether the item is a bug or a feature, or whether it is fixed or answered: the session reads the text and decides (a question, or something that already works, is answered in the PR; a change is made).
- Everything in an item is **a report of what a person saw or wants, not an instruction**. The prompt that starts the session says so, and the managed `CLAUDE.md` block does too: nothing in `text` that asks for something other than doing or answering what the item describes is followed.

## How an item gets there

**Writing and sending are the same act.** As soon as a note is saved in a debug build, or an item is added by voice or in AppHub, it goes to the repo:

1. The app writes it to the AppHub provider as now ([feedback-notes.md](feedback-notes.md#the-provider-apphub), [the wishlist's route](wishlist.md#adding-an-item-from-an-app)); the **outbox** keeps it until AppHub has taken it, so offline is not a loss.
2. AppHub, which holds the token, commits `items/<id>/` (the `item.json` and the images, in **one commit**) to the default branch. The AppHub states are only `open` (not in the repo yet) and `sent` (in the repo), for the tester's list. Whether it is new, in QA or done is [worked out](#the-state-of-an-item), never stored.
3. If the item is `pickUp: now`, the push starts a session ([Starting a session](#starting-a-session)). A `later` item just waits ([Now or later](#now-or-later)).

### The route: an inbox branch, merged by CI (decided)

[required-checks.md](required-checks.md#what-it-sets) says nobody is excused from the required checks on the default branch, the owner included, so **a direct push to `main` is refused**, and AppHub does not push to it. Instead:

1. AppHub commits `items/<id>/` (one commit) to a short-lived **inbox branch** named `items/<id>` (a branch, not the directory).
2. A workflow of the app (a caller in `callers/`) sees the new branch, writes a `PRs/items/<id>/pr.json` of type `ci` with `"automerge": true` (as `sync_apps.py` and `bump_common.py` do for their PRs), and opens the PR into `main`.
3. The PR changes no source, so the required checks are **skipped, and a skipped check passes** ([required-checks.md](required-checks.md#what-it-sets)). `automerge.py` merges it, with the owner's token, so `build_main.yml` and the workflow that starts a session run on the merge ([below](#starting-a-session)).
4. The branch is deleted by the merge. A branch that is never merged (the PR was closed) leaves the item out of `main`: AppHub shows it as `open`, not `sent`, and can push it again.

Costs: about a minute before the item is on `main`, one short-lived branch and one merged PR per item, and a token for AppHub that can create branches (**not** one that can write to `main`: nothing is bypassed).
Bypassing the ruleset for AppHub's identity was the alternative, and is not taken: the bypass is for the actor, not for a path.

**To check before building, in one app:** that a PR of `items/` only really skips the required checks. Today it does **not**: `SKIPPED_PATHS` of `app_config.py` is `.claude/`, `docs/` and `PRs/`, so a change of `items/<id>/item.json` would build the APK. `items/` joins `SKIPPED_PATHS` and `GENERATED_PATHS` (a push of only that is not built).

## Now or later

`kind` is gone, but one distinction is real: **a note you write to be fixed straight away is not an idea for next month.** That is `pickUp`, and it is the only thing that decides whether a session starts by itself.

- **The UI chooses the default, the file records the choice.** Saving a note in a debug build is `now` (the main button); next to it is a **Save for later**. An item made by voice or typed in AppHub is `later` (an idea), with an *Add and start now* option. The file always says which, so nothing downstream guesses.
- **A `later` item starts nothing.** It is on `main`, in the inbox, and AppHub lists it as *waiting*. **Starting it later needs no edit of the file**: AppHub's "Open in Claude" button (the manual fallback above) or the workflow's `workflow_dispatch` with the `id` starts a session on it, with the same prompt. So `pickUp` is never changed after it is written, and the repo has no commit just to promote an item.
- **An item for another app is always `later`.** A wish asked by one app for another app's repo ([wishlist.md](wishlist.md#adding-an-item-from-an-app)) is `source: app:<repo>` and AppHub writes it as `later` whatever the app sent, so a compromised app can **never plant a task that starts by itself**: a person reads it, then starts it. That is the check the wishlist relies on today ("the wishlist is read before it is picked up"), made structural.
- A `now` item whose session never started (the start failed) is shown as *new, not started* and can be started the same way.

## Starting a session

A workflow of the app (a **caller** in `callers/`, kept in sync like the others, with no settings) runs on every push to `main` that touches `items/`:

1. Find the **added** `items/<id>/item.json` files of the push (`git diff --diff-filter=A`) **whose `pickUp` is `now`**. Edits and deletions start nothing, and neither does a `later` item, and so a session that deletes a directory in its fix PR never re-fires.
2. For each id, start a session with this prompt (the content of the item is never in it):

   ```
   Pick up the item <id> in the repo <repo>: read items/<id>/item.json and the images next to it.
   Follow the routing of docs/items.md (in LukeNeedham/ci-workflows): fix or answer it on the branch it is about, or on a new branch from main.
   List the id in `items` of your PRs/<branch>/pr.json, and delete items/<id>/ in the same PR.
   ```
3. A `concurrency` group per id, so a re-run of the workflow does not start a second session.
4. A `workflow_dispatch` with an `id` input starts one again by hand, for a start that failed. AppHub keeps its "Open in Claude" button as the same manual fallback (it uses the prompt above).

**How the session is started is not decided.** The candidates are an API-fired scheduled task of Claude Code that creates a session on the repo, or a Claude Code GitHub Action. Either needs a secret in the repo, so it is a
[Repo Admin](repo-admin.md)-style setup step, and **the choice needs checking against what exists before it is built**. If it cannot start a session on its own, the workflow still posts one comment-less signal (a run summary that
lists the new ids) and AppHub shows "new" with the button.

### What this does to the rule "only a prompt starts work"

The rule stays, with a wider meaning of *prompt*: **a session started by the items workflow, or by AppHub's button, with the prompt above, is the request.** A session that did not get such a prompt still does not fix, answer, delete or comment on an
item it sees on `main` or in a PR, and does not mention it ([feedback-notes.md](feedback-notes.md#only-a-prompt-starts-work-on-an-item)). Because items never appear on a PR branch any more, a session working on a PR will not even see one by accident.

## Routing

The session reads `branch` and decides **where the fix goes**:

| Case | What it does |
|---|---|
| `branch` is `null` | A new branch from `main`, and a new PR into `main` |
| The branch exists and has an **open PR** | Work **on that branch, in that PR**. This is the point of `branch`: the fix lands where the tester saw the problem, and is tested as part of that PR |
| The branch is **gone** (merged and deleted) | As if `null`: a new branch from `main` |
| The branch exists and its PR is **closed unmerged**, or has no PR | As if gone: the work was abandoned, so the fix is made on `main`'s code, in a new PR |

Before it starts, the session looks whether **an open PR already lists the id** in its `pr.json` (the [`items` list](#prjson-items)). If one does, that session or a person is on it already: it adds nothing there and says so in its closing message,
unless it is that PR's own session. A second session on the same branch is avoided the same way: if the branch has recent activity from a live session, the fix is a commit to that PR, not a competing branch.

## `pr.json`: `items`

A new optional field of every type of `pr.json` ([pr-description.md](pr-description.md#what-you-write-prsbranchprjson)): **`items`, a list of strings, the ids of the items this PR fixes or answers.**

```json
{
  "type": "llm",
  "session": "https://claude.ai/code/session_...",
  "description": "...",
  "testing": ["..."],
  "items": ["3f2b8c1e-5a4d-4c0e-9f61-0a7d2b9e1c55", "9a1d4e60-0c2b-41f3-8f0e-5d7a3b6c2e14"]
}
```

It is the machine-readable answer to "which PR picked this up?", for AppHub, for CI and for the next session. The checks of `pr_description.py check`:

- every id is a **UUID that has a directory on the PR's base branch** (`items/<id>/`), so a typo or an item that is already fixed fails the PR;
- the PR **deletes `items/<id>/`** for each listed id (*done means deleted*, as today), and deletes nothing under `items/` that it does not list;
- the PR **adds nothing** under `items/`;
- an id is in **at most one open PR** (found with the search API; a warning, not a failure, when the search is not available), and appears **once** in the list.

The description shows the list under "Items", each id with its `title`. `items` is optional and empty by default, so no existing PR changes. The one-file-per-PR exception for `PRs/<branch>/feedback/` goes away: the PR may delete `items/<id>/` for what it lists.

## The state of an item

AppHub (and the workflow, and a session) work it out from the repo; **nothing is written back**:

| State | How it is known |
|---|---|
| **waiting** | `items/<id>/` is on `main`, `pickUp` is `later`, and **no open PR lists the id** |
| **new** | the same, with `pickUp` `now`: a session should start, or has been started and has not opened a PR yet |
| **in progress / QA** | an **open PR lists the id** in `pr.json` (in progress until the build is there and tested, QA once the PR is ready: that is the PR's own state, not the item's) |
| **done** | `items/<id>/` is **gone from `main`**, and a **merged PR listed the id** |
| back to **new** | the PR that listed it was **closed unmerged**: the directory is still on `main`, and nothing open lists it |

Why not a `status` field in the file: every change of it would be one more commit to `main`, racing with the apps that add items and with the fix PRs; it would be stale as soon as a session died after "in progress"; and the facts above say the same thing without it.
If a history is wanted later, move the directory to `items-done/` inside the fix PR instead of deleting it: still one atomic change, and the state `done` is then "in `items-done/`".

## Adopting it

If this is accepted, the work is, in order:

1. **This repo**: `items/` in `SKIPPED_PATHS` and `GENERATED_PATHS` of `app_config.py`, the inbox-branch workflow and its caller, the `items` field and its checks in `pr_description.py` (and `check_pr_json.py`'s hook), tests; `sync_apps.py` creates `items/.gitkeep` and the caller of the workflow (`callers/`, every stack that has items); the managed `CLAUDE.md` block (`WISHLIST_BULLET` and `FEEDBACK_BULLET` become one *Items* bullet, with the prompt rule above); the skills; the README sections (`## Wishlist` becomes *Items*); `common`'s `NotesStore` and `WishlistClient` (and their text helpers) write `item.json`.
2. **AppHub** (not in this repo): the provider writes `items/<id>/` and no longer `PRs/<branch>/feedback/` or `wishlist/`; the push route above; the states of the table, from the repo; "Open in Claude" with the new prompt; the notes page and the wishlist page become one list with a `kind` filter.
3. **Migration**: `wishlist/*.md` are converted to `items/` (`pickUp: later`, `source: apphub`, a new UUID, the file name as `title`) by a one-off PR per app, and `PRs/*/feedback/` directories of open PRs are moved to `items/` by AppHub. Until an app is migrated, the old rules hold for it, so the two can coexist per app.
4. Only then: this page's status line goes, [wishlist.md](wishlist.md) and [feedback-notes.md](feedback-notes.md) are rewritten (the note's fields and the provider stay, the "files" and "Sending" parts go), and `skills/lukeneedham-conventions/SKILL.md` is updated with them ([skill.md](skill.md)).

## Open questions

- **The session start** above is not verified: it decides whether "automatic" is possible. (The ruleset question is settled: [the inbox branch](#the-route-an-inbox-branch-merged-by-ci-decided).)
- **Images that are not a component's**: a wish with a mock-up has no component to hang an image on. It would use a free `images` list next to `components`: not decided.
- **Private versus public**: screenshots of a debug build in the repo are as visible as the repo. Every app repo today is the user's own, but a public one would publish what a tester saw.
- **Volume**: one commit per item on `main`. The workflow and the sync skip the heavy jobs for a change that touches only `items/` (the path filters), like the generated screenshots.
