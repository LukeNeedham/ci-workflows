package com.lukeneedham.common

import android.os.Build
import com.lukeneedham.common.notes.NOTES_AUTHORITY

/**
 * The installer of this app is the package that owns AppHub's provider ([NOTES_AUTHORITY], visible through this library's
 * `<queries>` entry), the same check the provider makes of its callers (`docs/feedback-notes.md`). That keeps AppHub's package
 * name out of the library.
 */
internal actual fun isInstalledByAppHub(): Boolean {
    if (!AppContext.isInitialized) return false
    val context = AppContext.app
    return try {
        val pm = context.packageManager
        val appHub = pm.resolveContentProvider(NOTES_AUTHORITY, 0)?.packageName ?: return false
        val installer = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            pm.getInstallSourceInfo(context.packageName).installingPackageName
        } else {
            @Suppress("DEPRECATION")
            pm.getInstallerPackageName(context.packageName)
        }
        installer == appHub
    } catch (_: Exception) {
        false
    }
}
