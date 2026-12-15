package com.lukeneedham.common

internal actual fun readAppHubId(): String? {
    if (!AppContext.isInitialized) return null
    return try {
        AppContext.app.assets.open(APP_ID_ASSET).bufferedReader().use { it.readText() }.trim().ifEmpty { null }
    } catch (_: Exception) {
        null
    }
}
