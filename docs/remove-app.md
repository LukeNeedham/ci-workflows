# Removing a project

When a project's repo is deleted, its entry has to leave [`apps.json`](../apps.json), or the [sync](sync.md) fails on it every run
(a 404 on the repo). This is done by CI, so nobody edits the file by hand.

**The repo is deleted by a person, on GitHub. No token of this repo can delete repos**, the same rule as for
[creating them](create-app.md). Two steps:

1. **Delete the repo** in its settings on GitHub (*Settings → Danger Zone → Delete this repository*). The app hub's page for the
   project has a *Delete repo* button that opens that page, `https://github.com/<owner>/<repo>/settings#danger-zone`.
2. **Run [`remove_app.yml`](../.github/workflows/remove_app.yml)** (*Actions → Remove App → Run workflow*, with the project's name),
   which the app hub does with its button *Repo is deleted, clean up*. It runs [`scripts/remove_app.py`](../scripts/remove_app.py)
   with the sync's `SYNC_TOKEN`, and commits the removal of the entry to `main`.

The run **refuses**, and changes nothing, unless:

- the repo is really gone (GitHub answers `404`; anything else, a `403` included, is not a yes),
- the project is listed in `apps.json` (otherwise it says there is nothing to remove),
- it is not this repo, which is never removed.

So a stray or repeated run can never take a live app out of the list. The removal is a commit to `main` that touches `apps.json`, which
starts a sync as every change to it does; the sync has nothing to do for the removed app. Anything the project had elsewhere
(a Vercel project of a website, the apps' own secrets) is not touched.
