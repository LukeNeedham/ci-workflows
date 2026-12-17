package com.lukeneedham.common.accessibility

/**
 * Who installed the running app. [installer] is the package name of the installer, or null when none is recorded.
 */
internal class InstallSource(val installer: String?)

/** Null where it does not apply or cannot be read: any platform but Android, and plain JVM unit tests. */
internal expect fun readInstallSource(): InstallSource?

/**
 * Whether the app's accessibility service stays on across updates. On Android 13+ an app installed from a file is "restricted" and its
 * accessibility service is switched off by every install; an app installed through a `PackageInstaller` session is not. See `docs/accessibility.md`.
 */
internal fun persistsAcrossUpdates(installer: String?): Boolean = installer in SessionInstallers

/** Installers known to install through install sessions (or, for adb, to be exempt), so that accessibility stays on after an update. */
private val SessionInstallers = setOf(
    "com.lukeneedham.apphub", // AppHub
    "com.android.vending", // Google Play
    "org.fdroid.fdroid", // F-Droid
    "org.fdroid.basic", // F-Droid Basic
    "com.looker.droidify", // Droid-ify
    "dev.imranr.obtainium", // Obtainium
    "com.android.shell", // adb install
)
