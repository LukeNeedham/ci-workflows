package com.lukeneedham.common.accessibility

import android.accessibilityservice.AccessibilityService
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings

/**
 * What every app with an accessibility service needs for its setup screen, written once: is the service on, and the two system pages the user
 * goes to to switch it on (Settings > Accessibility, and the app info, where "Allow restricted settings" is for an app installed from a file).
 *
 * It declares nothing in the library's manifest and does nothing by itself, so an app without accessibility services is not affected.
 * It cannot switch the service on (nothing can, `docs/accessibility.md`): the user does that on the system page.
 */
object AccessibilitySetup {

    /** Whether [service] of this app is among the user's enabled accessibility services. */
    fun isEnabled(context: Context, service: Class<out AccessibilityService>): Boolean {
        val enabled = Settings.Secure.getString(context.contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES)
            ?: return false
        val component = ComponentName(context, service)
        return enabled.split(':').any { ComponentName.unflattenFromString(it) == component }
    }

    /** Opens Settings > Accessibility, where the user switches the service on. */
    fun openSettings(context: Context) {
        context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    /** Opens this app's info page, whose ⋮ menu has "Allow restricted settings" (Android 13+, for an app installed from a file). */
    fun openAppInfo(context: Context) {
        val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
        context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}
