package com.lukeneedham.common

/** The text of the app's asset [name], trimmed; null when there is none or it is empty. */
internal fun readAppAsset(name: String): String? {
    if (!AppContext.isInitialized) return null
    return try {
        AppContext.app.assets.open(name).bufferedReader().use { it.readText() }.trim().ifEmpty { null }
    } catch (_: Exception) {
        null
    }
}
