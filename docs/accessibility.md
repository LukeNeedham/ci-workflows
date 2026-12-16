# Apps with an accessibility service

Android switches off an app's accessibility services every time the app is installed over itself, so an app that
needs one (the bar of Bar, the dock of Android-Dock) has to be switched back on by hand after every update. **Every app that has an
accessibility service must have the re-enable receiver below**, so that it can switch them back on by itself.

Which apps these are: those with a class extending `AccessibilityService` (a `<service>` with
`android.permission.BIND_ACCESSIBILITY_SERVICE` in the manifest). At the time of writing, Bar and Android-Dock. When an app gets its
first accessibility service, add the receiver in the same change.

## What the library gives

In `com.lukeneedham.common.accessibility` (Android only):

| | |
|---|---|
| `AccessibilityRestorer` | `restore(context, services)` adds the services to the enabled ones, leaving other apps' as they are. Does nothing without the permission |
| `RestoreAccessibilityReceiver` | An abstract broadcast receiver for `MY_PACKAGE_REPLACED`: it calls the restorer straight away and again 3 and 8 seconds later, because the system can still be switching the services off while it runs |

**The library does not switch any of this on by itself.** It declares no receiver and no permission in its manifest, so an app that
does not use accessibility services gets nothing from it, not even a manifest entry (and R8 drops the unused classes). Only the app
that opts in below has the behaviour.

## In an app with an accessibility service

1. In the app's own manifest, the permission and a receiver:

   ```xml
   <uses-permission android:name="android.permission.WRITE_SECURE_SETTINGS" tools:ignore="ProtectedPermissions" />

   <receiver android:name=".RestoreReceiver" android:exported="false">
       <intent-filter>
           <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
       </intent-filter>
   </receiver>
   ```

2. The receiver, listing every accessibility service of the app:

   ```kotlin
   class RestoreReceiver : RestoreAccessibilityReceiver() {
       override val services = listOf(MyAccessibilityService::class.java)
   }
   ```

3. In `Application.onCreate`, after `DebugKit.init`: `AccessibilityRestorer.restore(this, listOf(MyAccessibilityService::class.java))`.
4. On the app's settings page, a warning while `AccessibilityRestorer.canRestore(context)` is false, telling the user to grant the permission
   with the adb command above (Bar's settings page has one). **Only apps with an accessibility service show it**: it lives in the app's own UI,
   and the library has no warning, so an app without accessibility services never shows it or asks for the permission.
5. In the app's `readme.yml`, a step telling the user to grant the permission once.

## What the user does, once

The permission can only be given over adb (it is lost if the app is uninstalled, kept across updates):

```
adb shell pm grant <application id> android.permission.WRITE_SECURE_SETTINGS
```

No computer is needed: on Android 11 and newer, turn on Wireless debugging in the developer options, pair with an on-device adb client
(LADB, or Termux with `pkg install android-tools`) and run the command there.

Without the permission the app behaves as before (the user switches the service on after each update). Once it is granted, the
services come back on after every update, including one the user had switched off on purpose.

## Installing without the restricted-settings detour

Separate from the above: Android 13+ blocks the accessibility switch ("restricted settings") of an app installed by an
`ACTION_VIEW` intent, until the user allows it in the app info. An installer that uses the `PackageInstaller` session API does not trigger it.
