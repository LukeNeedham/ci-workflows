# The wishlist

Every app in [`apps.json`](../apps.json) has a `wishlist/` directory at its repo root. **Each Markdown file in it
describes one feature or change that is wanted** in the app or its code base: the file name is the item's name
(`dark-mode.md`), the content says what is wanted and why.

- **Created by CI.** [`sync_apps.py`](../scripts/sync_apps.py) adds `wishlist/.gitkeep` to an app that has no
  wishlist (Git cannot hold an empty directory), in the same "Sync from ci-workflows" PR as the rest ([sync.md](sync.md)).
  An app whose wishlist has files is left alone.
- **Linked from the README.** The generated README has a `## Wishlist` section linking to the directory
  ([readme.md](readme.md)).
- **Picked up in AppHub.** An app's page in AppHub has a *Wishlist* button, which lists the items. Next to each is a
  button that starts a Claude session on it, with the prompt below.
- **Added from an app.** An app (or AppHub itself) can add an item to any app's wishlist by voice or in its own UI, through AppHub: [Adding an item from an app](#adding-an-item-from-an-app).
- **Done means deleted.** The PR that implements an item deletes its file. Claude does not add items unasked; an item the user asked for, in any of the ways above, is not unasked.

## The prompt

AppHub starts the session with this prompt (`<repo>` is `owner/name`, `<file>` the file name):

```
Pick up the wishlist item "<file>" in the repo <repo>: read wishlist/<file>, then implement it.
When the work is done, remove wishlist/<file> from the repo in the same pull request, so the PR that implements the item also removes it from the wishlist.
```

## Adding an item from an app

An app that is installed by AppHub adds an item with `AppHubWishlist.client.submit(repo, title, text)` of the `common` library (`com.lukeneedham.common.wishlist`). **No app needs a GitHub token**: it
hands a *request* to AppHub, which holds the token and makes the commit. This is the second route of the provider of the feedback notes ([feedback-notes.md](feedback-notes.md#the-provider-apphub)), with the same
authority and `<queries>` entry and the same gate (there is no permission: every app has a keystore of its own, so the installer check is the only gate, [feedback-notes.md](feedback-notes.md#the-provider-apphub)) (only apps that AppHub installed; everything else gets a `SecurityException`, which the outbox treats as "not yet").

| Part | Repo | What it does |
|---|---|---|
| Client, text helpers | `common/` (this repo) | `WishlistClient` (`submit`, `status`), `WishlistText` (file name, file text, the prompt, the Claude link) |
| Provider route and the commit | AppHub | `content://com.lukeneedham.apphub.notes/wishlist`, a table of requests, a processor that commits each one to the app's `wishlist/` |

**The request** (the columns are the field names; the app makes the `id`, a random lowercase UUID, so a retry of the same request is the same row):

| Field | Meaning |
|---|---|
| `id` | UUID of the request |
| `repo` | `owner/name` of the app whose wishlist gets the item; must be an app of [`apps.json`](../apps.json), or the request fails |
| `title` | The heading of the item and, through `WishlistText.fileName`, the name of its file |
| `text` | What is wanted and why |
| `createdAt` | Epoch milliseconds |
| `status` | Set by AppHub: `pending` (waiting: no signal, no token, not got to yet; it keeps trying), `added` or `failed` |
| `fileName` | Set by AppHub when `added`: the file in `wishlist/` |
| `error` | Set by AppHub: why it is not added yet, or at all |

- **Who may ask, and for whom.** Like the notes ([feedback-notes.md](feedback-notes.md#the-provider-apphub)), only an app that AppHub installed **and recorded** may use the route (AppHub tells apps it
  does not know to install them again from AppHub). Unlike the notes it is **not narrowed to the caller's own repo**: an app may ask for an item in the wishlist of any app of `apps.json` (Bar, by voice, for LyricTutor), and
  that is the point of it. The cost: a wishlist item is later read by Claude as an instruction ("pick up this item"), so **an app that is compromised could plant a task in another app's wishlist**. The wishlist is in Git and is read before it is
  picked up, which is the check; a request should only ever carry what the user typed or said.
- **The app keeps the request until AppHub has it.** `submit` writes the request to the app's own **outbox** (`filesDir/common/wishlist-queue`, the same mechanism as the feedback notes' queue, `common/outbox`) and then tries to
  `insert` it, so a request made with no AppHub, no signal or an app AppHub did not install is **not lost and not an error**: it waits and goes out on the next `retryQueued()` (call it when the app starts), `status` or `submit`.
  `status(id)` is `pending` while the request is in the outbox, with the reason AppHub did not take it as its `error` (like the notes' "Saved on this phone: AppHub has not taken it yet"), then what AppHub says.
- `insert` stores the request as `pending` and AppHub starts on it at once; AppHub tries the pending ones again on every start. `query` with `id = ?` reads the outcome.
- AppHub writes `wishlist/<file>` with `WishlistText.fileText`. If the file already exists **with that very text** (a retry whose answer was lost) the request is `added`; if it exists with another text it is `failed`.
- A missing or invalid token and a lost connection leave the request `pending`; a repo that is not an app, a title with no letters or digits, and a file that exists with another text are `failed`.
- After `added`, the app can start work on it with `WishlistText.claudeUrl(repo, WishlistText.prompt(repo, fileName))`, the same prompt as above.

## Feedback items

A tester's notes from a debug build ([feedback-notes.md](feedback-notes.md)) reach Claude the same way, with a prompt that knows nothing of the content but the paths, but they are
committed to the PR's branch, not the app's `wishlist/`: one directory per note, `PRs/<branch>/feedback/<noteId>/`, with `note.md` and its images. And the same rule holds:
**done means deleted**, the PR that fixes an item deletes its directory. And **only the prompt starts work on an item**: another session that sees the new directories on its branch leaves them alone ([feedback-notes.md](feedback-notes.md#only-a-prompt-starts-work-on-an-item)).
