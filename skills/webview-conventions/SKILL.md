---
name: webview-conventions
description: Luke Needham's conventions for WebView wrapper apps (stack webview) - an Android app that is one WebView around one web page, such as the Krillion wrapper. Covers what the app is and is not, where the URL and settings live, the debug keystore, the CI that builds it, the manual screenshot, and what to leave out. Use when creating or changing a WebView wrapper repo, its build or CI, or finishing a pull request.
---

# Luke's WebView wrapper conventions

This folder is copied from `LukeNeedham/ci-workflows` (`skills/webview-conventions`) by CI, which opens a
"Sync from ci-workflows" PR when it differs, and that PR merges itself once its checks pass. Never edit it here; change it
there. The same goes for the callers in `.github/workflows/`.

The long guide is `docs/webview-app.md` in that repo. If you can reach GitHub, read it; otherwise the rules below are enough.

## What the app is
- **One web page in a full-screen `WebView`, and nothing else.** The page is the product; the app is its frame. The reference is
  the Krillion wrapper (`LukeNeedham/krillion-wrapper`), and a new wrapper starts from `templates/webview/` of ci-workflows.
- Do not add features, screens or architecture. If the wish is something the web page can do, it belongs **in the web page**, not here.
- **The general conventions of the other apps do not apply**: no `XPage`/`XPageContent`, no Navigation 3, no MVVM, no Koin, no Compose
  theme, no screenshot package, no `Route`/`Root`/`Router` shell, no conventions check. One `MainActivity` makes the `WebViewHost` and calls
  `setContent { WebViewScreen(host) }`; that is the only Compose, and it is the library's (the debug pages). Add Koin, navigation or screens
  only when the wrapper really needs them; then follow `docs/app-conventions.md` for what you add.

## The code
- `WebAppConfig` is the one place for what makes the app *this* page: `URL` (https only; the host is taken from it), the few
  settings (`KEEP_SCREEN_ON`) and `SITE_CSS`. Orientation and the like are manifest attributes.
- **`WebViewHost` from the shared library (`com.lukeneedham.common.webview`) is the `WebView` of every wrapper**: standard settings, retry
  screen, cookies and Back, and **`WebViewScreen`** draws it: in debug builds a debug button with the debug pages (logs, crashes, network), the
  inspector and the layout report. **The button is the app's own, the library has none**: look, size, icon and position are its required `debugButton = { onClick -> ... }` argument
  of `WebViewScreen` (the app's `DebugButton.kt`); only the click is the library's. Never rewrite the rest in the app; an app that draws more than the page keeps the host in a ViewModel.
- **`AdBlockingWebViewClient`, which it uses, (`common`, package `com.lukeneedham.common.webview`) is the `WebViewClient` of every
  wrapper**: it keeps the URL's host (and subdomains), over https, in the app, opens other links in the browser, blocks ad hosts and hides
  ad containers. **Never copy or rewrite an ad blocker in the app**: a new ad host or a rule every site needs goes into the library
  (`common/src/androidMain/.../webview/AdBlocker.kt` in ci-workflows), and the app only has `WebAppConfig.SITE_CSS` for the CSS of its own
  ad slots. `App` calls `DebugKit.init(...)` first; log with `Logger`.
- Back goes back in the page's history, then leaves the app. The state of the page is saved across rotation (`configChanges`).
- Cookies and DOM storage stay between launches, so the page's saves survive. Cleartext traffic is off (`network_security_config.xml`).
- Strings are in `strings.xml`. A launcher icon is an **adaptive icon** (`mipmap-anydpi-v26`): CI renders `app-icon.png` from it
  and commits it; never create or edit that file.

## Project and CI (the same as every Android app)
- Package `com.lukeneedham.<app>`, module `:app`, branch `main`, versions as in ci-workflows (AGP, Kotlin, Gradle in
  `gradle/libs.versions.toml`, every dependency in the catalog). **`app/debug.keystore` is committed** and used by the `debug`
  signing config, so builds install over each other.
- The callers in `.github/workflows/` are synced and hold no settings. A PR builds the debug APK; the AppHub link and the APK link are
  in the PR description. There is no conventions check and no screenshot rendering.
- **Claude cannot build the app** (no Gradle or Android SDK here): write carefully, push, read the PR build, fix what its log says.

## The README
- `readme.yml` is written by hand (from `docs/readme-template.yml`), `README.md` is generated: never edit it. A wrapper has
  **`screenshots: manual`** and at least one screenshot in `docs/screenshots/` (`01-Home.png`, numbered for order), committed by hand.
  Take it of the page at phone size with Playwright (`deviceScaleFactor` 2) and put it there; CI leaves `docs/screenshots/` alone.
- There is a `LICENSE` file. The minimum Android version and the setup are generated.

## Every PR
- `PRs/<branch>/pr.json` with `type` `llm`, `session`, `description` and `testing` (steps for a tester with the updated app installed). Never
  edit the PR description by hand. As soon as the PR is open, paste the AppHub link from `CLAUDE.md` into the chat.
- A wishlist item (`wishlist/*.md`) is deleted in the PR that does it.
