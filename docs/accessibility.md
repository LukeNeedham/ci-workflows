# Apps with an accessibility service

## Android turns the service off after an update **of an app installed from a file**. Install through a `PackageInstaller` session and it stays on.

**Cause (found; confirmed on a Pixel 5, Android 14, with Bar installed and updated through AppHub):** on Android 13 and newer an app installed from a file
(an `ACTION_VIEW` intent, a browser, a file manager) is a "restricted" sideload, and the system keeps its accessibility service off after every
install until the user allows restricted settings in the app info. An app installed through a **`PackageInstaller` session** (an app store, `adb install`, AppHub
since its PR #92) is not restricted, and its accessibility service **stays on across updates**. The fix is how the app is installed, not code in the app.

## ⛔ What does NOT work: switching the service back on from the app. Do not try again.

It was tried, twice, in two apps, and it does not work, **even with the adb permission, even with an update receiver, even with retries**:

1. The permission `WRITE_SECURE_SETTINGS`, granted over adb (`adb shell pm grant <application id> android.permission.WRITE_SECURE_SETTINGS`, confirmed `granted=true`).
2. A `MY_PACKAGE_REPLACED` receiver that added the app's services to the `enabled_accessibility_services` secure setting and set `accessibility_enabled` to 1, immediately and again 3 and 8 seconds later.
3. The same again in `Application.onCreate`, at every app start.

In **Bar** (LukeNeedham/Bar PR #18) and, before that, in **Android-Dock** (its PR #4): every write **succeeded** (no `SecurityException`) and the system **reverted it** each time; the
service never stayed on. The reason is the restricted state above, which the writes do not change.

**No app of this family may add any of the following** (a reviewer, or Claude, who is asked to "automate it" should point here instead):

- the `WRITE_SECURE_SETTINGS` permission, or an adb grant in the setup steps;
- a `MY_PACKAGE_REPLACED` or boot receiver that switches accessibility services on;
- retries, delays or rechecks of the enabled-services setting;
- a warning in the app that this permission is missing;
- a shared helper for any of it in the `common` library (it was written and removed again).

What an app does instead: nothing in the app. It is updated through AppHub (or another installer that uses sessions). If the user says accessibility is off after an
update, the update was installed from a file: install it through AppHub, or allow restricted settings once in the app info.

## What the library gives: `AccessibilitySetup`

In `com.lukeneedham.common.accessibility` (Android only), for the setup screen of an app with an accessibility service:

| | |
|---|---|
| `AccessibilitySetup.isEnabled(context, MyService::class.java)` | Whether the service is on. Replaces the app's own copy of the `enabled_accessibility_services` check |
| `AccessibilitySetup.openSettings(context)` | Opens Settings > Accessibility |
| `AccessibilitySetup.openAppInfo(context)` | Opens the app info, for "Allow restricted settings" |

**Not switched on for every app:** the library declares no service, receiver or permission for it in its manifest, and the object does nothing until an app calls it, so an app
without accessibility services is not affected (R8 drops it). It cannot switch the service on: nothing can, see above.

### The notice: `AccessibilityPersistenceNotice()`

A composable (`com.lukeneedham.common.ui`) for the **settings page of an app with an accessibility service**. It does the check itself (it reads who installed the app, with
`getInstallSourceInfo`) and needs no state passed in. Drawn with the `DebugTheme` of `ProvideDebugSettings`, so wrap the UI in it.

- **Installed by AppHub or a store** (a session installer: AppHub, Play, F-Droid, Droid-ify, Obtainium, adb): a tick and "Accessibility will persist across updates".
- **Installed any other way** (from a file, or an installer not on that list): a warning, "Accessibility will switch off on every update", the installer it found,
  the fix (update through AppHub), and the exact adb command **with the app's own package name written in**, which shows who installed it:
  `adb shell pm list packages -i <package name>`.
- Shows nothing on iOS and the web. It declares nothing in the library's manifest, so an app that never places it, or has no accessibility service, is not affected.
- It is **not** about the adb permission `WRITE_SECURE_SETTINGS`, which does not help (the ⛔ section above): there is no permission to grant and no command that fixes it. The only fix is to install through a session installer.

## Checklist for an app with an accessibility service

1. Use `AccessibilitySetup` for the setup screen, and do not write the check or the intents again in the app. Place `AccessibilityPersistenceNotice()` on the settings page.
2. **Document the install method in the app's `readme.yml` (a step) and in its `docs`:** update the app through AppHub, which installs through `PackageInstaller` sessions, so the accessibility service stays on across updates.
   An update installed from a file switches it off, and the user then switches it on again by hand (and allows restricted settings once).
3. No receiver, no `WRITE_SECURE_SETTINGS`, no retries, no warning about a missing permission (the ⛔ section above).

## Something else: the "restricted settings" detour

The same restricted state, seen on a first install from a file: the accessibility switch is greyed out until "Allow restricted settings" is chosen on the app info page.
Installing through AppHub (session installer) avoids it.
