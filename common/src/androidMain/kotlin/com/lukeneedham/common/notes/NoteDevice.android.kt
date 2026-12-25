package com.lukeneedham.common.notes

import android.content.res.Configuration
import android.content.res.Resources
import android.os.Build
import java.util.Locale

internal actual fun readPlatformDevice(): PlatformDevice {
    val night = Resources.getSystem().configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK
    return PlatformDevice(
        manufacturer = Build.MANUFACTURER?.takeIf { it.isNotBlank() },
        model = Build.MODEL?.takeIf { it.isNotBlank() },
        apiLevel = Build.VERSION.SDK_INT,
        darkTheme = when (night) {
            Configuration.UI_MODE_NIGHT_YES -> true
            Configuration.UI_MODE_NIGHT_NO -> false
            else -> null
        },
        locale = Locale.getDefault().toLanguageTag(),
    )
}
