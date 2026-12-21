---
name: web-toy-conventions
description: Luke Needham's conventions for web toys (stack web-toy) - cheap, disposable web apps with no architecture to follow and almost no CI, only a Vercel preview of every pull request. Use when creating or changing a web toy repo, or finishing a pull request.
---

# Luke's web toy conventions

This folder is copied from `LukeNeedham/ci-workflows` (`skills/web-toy-conventions`) by CI, which opens a
"Sync from ci-workflows" PR when it differs, and that PR merges itself once its checks pass. Never edit it here; change it
there. The same goes for the caller in `.github/workflows/`.

The long guide is `docs/web-toy-app.md` in that repo.

## A toy is not a product
- **No architecture, no rules about structure.** Any layout, any libraries, any language the project builds with, whatever is quickest.
  The `XPage`/`XPageContent` split, the layers, Chakra, the lint, the tests and the `@/` imports of the Next.js websites **do not apply**.
  Do not add them, and do not add tests, a linter or a README generator unasked.
- It is deployed on **Vercel** from its repo: every PR gets a preview, `main` is production. It is a Next.js project by default
  (`templates/web-toy/`: one page), and it must build there with `yarn build` (the lockfile `yarn.lock` is committed, `engines.node` is set).
- The only checks are the Vercel build (a toy that does not build fails its PR) and that the PR description is generated.
  **Claude cannot deploy**: push, and read the PR's checks.

## Every PR
- Open a PR to `main`. CI waits for the Vercel preview, checks that it opens without a login, and puts the URL in the PR description.
  **Paste that preview URL into the chat** once the description has it, on a line of its own, as well as the AppHub link from `CLAUDE.md`.
- `PRs/<branch>/pr.json` with `type` `llm`, `session`, `description` and `testing` (what to try in the preview). Never edit the PR
  description by hand.
- A wishlist item (`wishlist/*.md`) is deleted in the PR that does it. Keep the toy small: if it grows into something real, it moves to
  the `next-js` stack (`docs/next-js-app.md`) rather than growing rules here.
