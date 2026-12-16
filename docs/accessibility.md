# Apps with an accessibility service

## ⛔ Android turns the service off on every update, and an app CANNOT switch it back on. Do not try again.

Every time an app with an accessibility service is installed over itself (an update), Android turns the service off. The user has to switch
it back on by hand (Settings > Accessibility > the app). **There is no way to automate this from the app.** It was tried, twice, in two apps, and
it does not work, **even with the adb permission, even with an update receiver, even with retries.** Do not spend time on it again.

### What was tried

In **Bar** (LukeNeedham/Bar PR #18) and, before that, in **Android-Dock** (its PR #4):

1. The permission `WRITE_SECURE_SETTINGS`, granted over adb:
   `adb shell pm grant <application id> android.permission.WRITE_SECURE_SETTINGS` (confirmed `granted=true`).
2. A `MY_PACKAGE_REPLACED` receiver that added the app's services to the `enabled_accessibility_services` secure setting and set
   `accessibility_enabled` to 1, immediately and again 3 and 8 seconds later.
3. The same again in `Application.onCreate`, at every app start.

### What happened

Pixel 5, Android 14, both apps:

- Every write **succeeded**: `Settings.Secure.putString` returned normally, with no `SecurityException`.
- The system **reverted it** each time. Each retry found the services missing again, so did the next app start, and the services never stayed on or bound.
  Toggling them in the Settings app worked every time.
- The cause was never found.

### The rule

**No app of this family may add any of the following** (a reviewer, or Claude, who is asked to "automate it" should point here instead):

- the `WRITE_SECURE_SETTINGS` permission, or an adb grant in the setup steps;
- a `MY_PACKAGE_REPLACED` or boot receiver that switches accessibility services on;
- retries, delays or rechecks of the enabled-services setting;
- a warning in the app that this permission is missing;
- a shared helper for any of it in the `common` library (it was written and removed again).

What an app does instead: its `readme.yml` tells the user to switch accessibility back on after every update, and if the user says it is off after an
update, that is expected.

Only reopen this if the platform changes (a new Android version with a different behaviour), and then test it on a real device first,
with the log lines that show what the system does after the write, before writing any shared code.

## Something else: the "restricted settings" detour

Separate, and real: on Android 13 and newer, an app installed by an `ACTION_VIEW` intent (as AppHub's installer does) is "restricted", and its
accessibility switch is greyed out until "Allow restricted settings" is chosen on its app info page. An installer that uses the `PackageInstaller`
session API should avoid it, but this is not tested. It concerns the first install and has nothing to do with updates.
