package com.lukeneedham.common

private const val PACKAGE_PREFIX = "com.lukeneedham."

/**
 * The AppHub page of the app with this package id (`com.lukeneedham.<app>`; the repo is named after the app),
 * or null when the id is not one of those, such as the host name of a web build.
 */
internal fun appHubUrl(appId: String): String? {
    if (!appId.startsWith(PACKAGE_PREFIX)) return null
    val app = appId.removePrefix(PACKAGE_PREFIX).substringBefore('.')
    return if (app.isEmpty()) null else "https://www.lukeneedham.com/apphub/$app"
}
