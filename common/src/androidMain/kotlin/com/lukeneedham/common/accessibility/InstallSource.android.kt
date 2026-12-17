package com.lukeneedham.common.accessibility

import android.os.Build
import com.lukeneedham.common.AppContext

internal actual fun readInstallSource(): InstallSource? {
    if (!AppContext.isInitialized) return null
    val context = AppContext.app
    return try {
        val packages = context.packageManager
        val installer = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            packages.getInstallSourceInfo(context.packageName).installingPackageName
        } else {
            @Suppress("DEPRECATION")
            packages.getInstallerPackageName(context.packageName)
        }
        InstallSource(installer)
    } catch (_: Exception) {
        null
    }
}
