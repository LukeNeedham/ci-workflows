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
- **Done means deleted.** The PR that implements an item deletes its file. Claude does not add items unasked.

## The prompt

AppHub starts the session with this prompt (`<repo>` is `owner/name`, `<file>` the file name):

```
Pick up the wishlist item "<file>" in the repo <repo>: read wishlist/<file>, then implement it.
When the work is done, remove wishlist/<file> from the repo in the same pull request, so the PR that implements the item also removes it from the wishlist.
```

## Feedback items

A tester's notes from a debug build ([feedback-notes.md](feedback-notes.md)) reach Claude the same way, with a prompt that knows nothing of the content but the paths, but they are
committed to the PR's branch, not the app's `wishlist/`: one directory per note, `PRs/<branch>/feedback/<noteId>/`, with `note.md` and its images. And the same rule holds:
**done means deleted**, the PR that fixes an item deletes its directory. And **only the prompt starts work on an item**: another session that sees the new directories on its branch leaves them alone ([feedback-notes.md](feedback-notes.md#only-a-prompt-starts-work-on-an-item)).
