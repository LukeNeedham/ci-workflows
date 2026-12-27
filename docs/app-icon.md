# The app icon

Every app exposes its icon at a fixed path, so tooling such as the app hub can show it without
building or unpacking the app.

## The rule

- The file is **`app-icon.png`, at the repo root**, and **CI generates it**: you never draw or edit it.
- It is a **512x512 PNG drawn as a circle on a transparent background**: the circle is filled with the
  adaptive launcher icon's **background**, and the **foreground** sits centred on it at the same size and
  position as in the adaptive icon. In other words it looks exactly like the launcher icon under a circular
  launcher mask, which shows the centre 72dp of the 108dp adaptive canvas.
- It lives on `main`, so the icon of any app is at
  `https://raw.githubusercontent.com/LukeNeedham/<repo>/main/app-icon.png`. The repos are public, so no
  auth is needed. The repo names are in [consuming-apps.md](consuming-apps.md).
- The only requirement on the app: it has an **adaptive launcher icon** (`android:icon` in the manifest
  points to a `mipmap-anydpi*` adaptive icon), whose layers are colours, vector drawables or images.

## A new app's icon

A new app starts with the template's placeholder: a white diamond (`M54,30L78,54L54,78L30,54Z`) in `ic_launcher_foreground.xml`.
The managed `CLAUDE.md` block ([sync.md](sync.md)) of a `kmp` or `webview` app tells Claude to check this **at the start of every
session**: if the foreground is still the diamond, Claude designs the real icon from what the app is about (replacing the
foreground vector and the `ic_launcher_background` colour) in that session's PR, or offers to and asks what it should show when
that is not clear yet. It says nothing once the icon is the app's own. It never touches `app-icon.png`: CI renders that.

The instruction is advice, so it is also enforced: the `check_app_icon.py` hook ([hooks-and-checks.md](hooks-and-checks.md)) of a `kmp` or `webview` app blocks a
`git push` while the app's launcher icon is still the template's. What the template's icon is is **written nowhere in the check**: the sync copies the template's own
files (`ic_launcher_foreground.xml.tmpl` and `values/colors.xml.tmpl` under `templates/`, for the app's stack) into `.claude/icon-template/` of the app, and the hook compares
the app's `ic_launcher_foreground.xml` (ignoring comments and whitespace) and its `ic_launcher_background` colour with those copies. The foreground and the background are
compared separately, so an app that replaced only one of them is still told which one is left, **and only that one**: the message names the part that fails and asks for the minimal fix. Changing the template changes the check at the next sync. With no copies
(an app that was not synced yet) or no launcher icon files, nothing is blocked. It is a hook only, with no CI job: a PR that does not come from a Claude Code session is not stopped.

### When the check fails: make the minimal fix

The two parts are checked separately, so fix **only the part that fails**. If the background colour is still the template's but the foreground passes, change only the
`ic_launcher_background` colour and leave the foreground as it is; if the foreground is still the diamond but the background passes, replace only the foreground vector.
Redesigning a part that already passes is outside the task, and it changes the app's icon for no reason. Both are replaced only when both fail (a new app). When the
owner names the colour or the design to use, use exactly that, and do not work around the hook.

## The AppHub icon in the library

The debug bar of `DebugRoot` shows AppHub's icon as a **vector**, `ic_apphub.xml` next to the PNG: a copy, unchanged, of `app/src/main/res/drawable/ic_launcher_foreground.xml` of
`LukeNeedham/AppHub` (the cube, in white). The bar tints it with the bar's colours, like its Notes button (`DebugBarIconButton`). Replace this copy too when AppHub's icon changes.


The debug page's "Open in AppHub" button shows AppHub's icon, which is a **copy** of `app-icon.png` from the root of `LukeNeedham/AppHub`,
at `common/src/commonMain/composeResources/drawable/apphub_icon.png`. **Whenever AppHub's icon changes, replace this copy with the new
file, unchanged** (it is 512x512 like every `app-icon.png`), and release a new `common` version ([library.md](library.md#releasing)) so the apps
get it. Nothing checks that the two are the same, so this is a manual step: do it in the PR that changes AppHub's icon, or when you see
that they differ.

## This repo's own icon

This repo is not an Android app, so there is no adaptive icon to render from and no `app-icon` job. Its
`app-icon.png` is rendered by hand from [`app-icon.svg`](../app-icon.svg) (both at the repo root), to the same
spec (512x512 circle, transparent background). After editing the SVG, re-render it:

```
pip install cairosvg
python3 -c "import cairosvg; cairosvg.svg2png(url='app-icon.svg', write_to='app-icon.png', output_width=512, output_height=512)"
```

## A website

A website has no adaptive icon, so CI generates nothing: its **`app-icon.png`** is drawn by hand and committed, at the repo root
and under this exact name, like the apps. It follows the same spec (512x512 circle on a transparent background), and the
generated README shows it above the name exactly as it does for the apps ([readme.md](readme.md)).

## How it stays in step

The `app-icon` job of [`android_pr.yml`](../.github/workflows/android_pr.yml) runs on every PR, alongside
the build. Its steps are the composite action [`.github/actions/app-icon`](../.github/actions/app-icon/action.yml),
which runs the scripts of [`scripts/`](../scripts) from its own checkout:

1. [`render_app_icon.py`](../scripts/render_app_icon.py) renders the icon from the app's adaptive icon.
2. If the result differs visibly from the committed `app-icon.png` (or there is none),
   [`commit_generated.py`](../scripts/commit_generated.py) **commits the new file to the PR's branch** as
   `github-actions[bot]`. If it is the same it does nothing. Tiny differences
   (the renderer's edge anti-aliasing, a colour shift of 1 or 2 in one channel) are ignored so the file
   does not churn.
3. If the app has no adaptive icon the job fails and says so.

So changing the launcher icon needs no extra step: the PR gets a regenerated `app-icon.png` commit on its
own, and a PR that does not touch the icon gets nothing. This is why every app caller must grant
`contents: write` (the example callers already do).

Things to know:

- **Pull the bot's commit** before pushing again (`git pull --rebase`), as with any commit on your
  branch. A push that races with the bot's is handled by the job (it rebases and retries).
- **The PR description shows the change**: when `app-icon.png` differs from the one on `main`, it is a change of the `previews-diff` block named "App icon"
  (before and after, in the text and in `previews-data`), so AppHub shows it in the same component as a changed preview ([pr-description.md](pr-description.md)). It appears once CI has committed the new icon (that commit rewrites the description).
- **The bot's commit is not built again**: the run it starts is skipped, as it changes only generated files
  ([app-config.md](app-config.md)). The APK does not contain `app-icon.png`, so the build is still valid.
- **PRs from forks** cannot be committed to. There the job fails with instructions to run the script
  yourself.
- **A manual run** (`workflow_dispatch`) cannot commit: it fails if `app-icon.png` is out of date.
- **Script changes** apply to every app at once, because the apps call the action at `@main`. To try one first,
  point a test PR's `uses: …/app-icon@main` in `android_pr.yml` at the branch.

## Previewing it locally

Not needed, but to look at the result before pushing, from the app's repo root:

```
pip install cairosvg pillow
git clone --depth 1 https://github.com/LukeNeedham/ci-workflows /tmp/ci-workflows
python3 /tmp/ci-workflows/scripts/render_app_icon.py
```

(Do not commit the output by hand; CI will do it, and overwrite anything that differs.)

The path is hard-coded in the workflow and cannot be overridden, because it must be the same in every
app.
