package com.lukeneedham.common.accessibility

import android.Manifest
import android.accessibilityservice.AccessibilityService
import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import android.provider.Settings
import com.lukeneedham.common.logger.Logger

/**
 * Switches an app's accessibility services back on, which Android turns off on every install of the app.
 *
 * It needs the permission to write secure settings, which only the user can give, over adb:
 * `adb shell pm grant <application id> android.permission.WRITE_SECURE_SETTINGS`. Without it, every call does nothing.
 *
 * The library does **not** switch this on by itself: it declares nothing in its manifest, so an app that does not use
 * accessibility services is untouched. An app that does opts in ([RestoreAccessibilityReceiver], `docs/accessibility.md`).
 */
object AccessibilityRestorer {

    /** The tag of the log lines. */
    private const val TAG = "Accessibility"

    fun canRestore(context: Context): Boolean =
        context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) == PackageManager.PERMISSION_GRANTED

    /**
     * Adds [services] to the enabled accessibility services, leaving those of other apps as they are, and turns accessibility
     * on. Returns whether it changed anything.
     */
    fun restore(context: Context, services: List<Class<out AccessibilityService>>): Boolean {
        if (!canRestore(context)) return false
        val resolver = context.contentResolver
        val ours = services.map { ComponentName(context, it) }
        val current = Settings.Secure.getString(resolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES)
            ?.split(':')?.filter { it.isNotBlank() }.orEmpty()
        val enabled = current.mapNotNull { ComponentName.unflattenFromString(it) }
        val missing = ours.filter { it !in enabled }
        if (missing.isEmpty()) return false
        return try {
            Settings.Secure.putString(
                resolver,
                Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
                (current + missing.map { it.flattenToString() }).joinToString(":"),
            )
            Settings.Secure.putInt(resolver, Settings.Secure.ACCESSIBILITY_ENABLED, 1)
            Logger.i("accessibility services switched back on: ${missing.map { it.flattenToString() }}", tag = TAG)
            true
        } catch (e: SecurityException) {
            Logger.w("cannot switch accessibility services on", e, tag = TAG)
            false
        }
    }
}
