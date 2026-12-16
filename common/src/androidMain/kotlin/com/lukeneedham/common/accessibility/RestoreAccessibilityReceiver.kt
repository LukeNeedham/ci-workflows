package com.lukeneedham.common.accessibility

import android.accessibilityservice.AccessibilityService
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper

/**
 * Switches the app's accessibility services back on after the app is updated. An app with accessibility services
 * subclasses it and lists them:
 *
 * ```
 * class RestoreReceiver : RestoreAccessibilityReceiver() {
 *     override val services = listOf(MyAccessibilityService::class.java)
 * }
 * ```
 *
 * and declares the subclass in its own manifest for `android.intent.action.MY_PACKAGE_REPLACED`, along with the
 * `WRITE_SECURE_SETTINGS` permission. The library declares neither, so apps without accessibility services are not affected.
 * Also call [AccessibilityRestorer.restore] at app start, in case the system was still switching the services off when this ran.
 */
abstract class RestoreAccessibilityReceiver : BroadcastReceiver() {

    /** The accessibility services of the app. */
    abstract val services: List<Class<out AccessibilityService>>

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
        if (!AccessibilityRestorer.canRestore(context)) return
        AccessibilityRestorer.restore(context, services)
        // The system can still be switching the services off while this runs, so try again a few seconds later.
        val pending = goAsync()
        val handler = Handler(Looper.getMainLooper())
        retryDelaysMs.forEachIndexed { index, delay ->
            handler.postDelayed({
                AccessibilityRestorer.restore(context, services)
                if (index == retryDelaysMs.lastIndex) pending.finish()
            }, delay)
        }
    }

    private companion object {
        val retryDelaysMs = listOf(3_000L, 8_000L)
    }
}
