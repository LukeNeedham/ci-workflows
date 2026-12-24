# Web toys (stack `web-toy`)

A project in [`apps.json`](../apps.json) with `"stack": "web-toy"` is a **toy**: a cheap, disposable web app that is not a real
product, such as `mum-oslo` (a picture book of Norwegian phrases for a family trip). It is built so that it costs almost nothing to
make and to throw away, so it has **no architecture to follow and almost no CI**. The things a [Next.js website](next-js-app.md)
(`"stack": "next-js"`) does to be a maintained product (the layers, the `XPage` / `XPageContent` split, Chakra, lint, tests, a
generated README) are exactly what a toy leaves out.

If a toy turns out to matter, it becomes a `next-js` project: change its `stack` in [`apps.json`](../apps.json) and bring its code
to that standard. Do not grow rules here.

## What a toy has to be

| | |
|---|---|
| Structure | **Anything.** Any folders, any libraries, any styling. Nothing checks it |
| Framework | Next.js and TypeScript by default (the scaffold), because that is what the Vercel setup and the preview expect. It must **build on Vercel** |
| Lockfile | `yarn.lock` committed (the scaffold has it), and `engines.node` in `package.json` |
| Branch | PRs go to `main` |
| Hosting | The repo is connected to a project on [Vercel](https://vercel.com), which deploys every PR as a preview and `main` as production |

Not required, and not to be added unasked: `lint`, `typecheck` and `test` scripts, Prettier, a theme, tests, a `readme.yml`. **But a toy that has tests runs them in CI** (below).

**The README is the toy's own**, written by hand if at all (GitHub's stub is fine). Nothing generates it, so the Claude hook that blocks
edits of `README.md` in the other stacks is turned off here.

## The PR flow

[`web_toy_pr.yml`](../.github/workflows/web_toy_pr.yml) runs on every PR into `main`, and is the preview of
[`web_pr.yml`](../.github/workflows/web_pr.yml) without the rest:

1. **`test`**: when the toy has a `test` script, installs from the lockfile and runs it, and fails the PR when a test fails. It also fails when
   the toy has test files but no `test` script, or one that runs nothing. A toy without tests passes at once. The check `web / test` is a required
   check, set by [required-checks.md](required-checks.md), so a failing test blocks the merge.
2. **`preview`**: waits for the preview that Vercel deploys for the commit, checks that it **opens without a login**, and puts the preview
   in the generated description of the PR ([pr-description.md](pr-description.md)), with the URL, as for every website. A toy that
   Vercel cannot build has a failed deployment, which fails this job: that is the whole check.
3. **`description`**: fails, with the reason, when `PRs/<branch>/pr.json` is missing or wrong.
4. **`automerge`**: merges the sync PR once they have passed ([sync.md](sync.md#merging-the-prs)).

There is no `check` job (no lint, typecheck or build in CI; the tests are the `test` job above) and no `readme` job. The preview mechanics, the first PR
of a new project, why Vercel's own preview and why previews must be public are in [next-js-app.md](next-js-app.md#the-pr-flow).

## What the sync gives it

| What | Where in the project |
|---|---|
| The skill [`web-toy-conventions`](../skills/web-toy-conventions/SKILL.md), a short one that says there is nothing to follow. **No hook makes Claude read it** | `.claude/skills/web-toy-conventions/` |
| The caller [`callers/web-toy/web_pr.yml`](../callers/web-toy/web_pr.yml) | `.github/workflows/web_pr.yml` |
| The hooks that keep the PR description generated and `PRs/<branch>/pr.json` valid | As [sync.md](sync.md#what-is-synced) |
| A block in `CLAUDE.md` | Says it is a toy, and to give the user the preview URL and the AppHub link |

## Vercel

Exactly as for a `next-js` website ([next-js-app.md](next-js-app.md#vercel-setup)): *New App* sets the project up when `VERCEL_TOKEN` is
a secret of this repo, and *Vercel Setup* does it for one that exists. It needs the same two things: the Vercel GitHub app with access to
all repositories, and Deployment Protection off for previews.

## A new project

From *Actions → New App → Run workflow* with `stack` set to `web-toy`
(or AppHub's New project, once it offers the stack; [create-app.md](create-app.md)): it makes the repo, pushes the first commit (the sync of this stack and the bare page of
[`templates/web-toy/`](../templates/web-toy), with a `yarn.lock`), sets the site up on Vercel and adds the entry to `apps.json`. Then
start a session on the repo and write the toy.

To bring an **existing** toy (`mum-oslo`): change its `stack` in [`apps.json`](../apps.json) to `web-toy` and run *Sync Apps*. Its sync
PR swaps the skill and the caller and drops the lint, test and README jobs; the code stays the project's own, and a lint, test or
`readme.yml` it already has just stops being checked.

## Changing the standard

Change the workflow, the caller, the template or the skill here and merge: the sync opens the PRs. When a convention changes, update
this page and [`skills/web-toy-conventions/SKILL.md`](../skills/web-toy-conventions/SKILL.md) together.
