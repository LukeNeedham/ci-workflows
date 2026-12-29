package com.lukeneedham.common

/** The AppHub page of the app with this AppHub id, which is neither its package nor its repo name. */
internal fun appHubUrl(appId: String): String = "https://www.lukeneedham.com/applink/apphub/app/$appId"

/**
 * Where the AppHub button of the debug bar goes: the page of the PR that the build was made for, or the app's own page
 * where the build is not of a PR ([prNumber] is null). Null without an [appId]: there is no page to open.
 */
internal fun debugBarAppHubUrl(appId: String?, prNumber: Int?): String? = when {
    appId == null -> null
    prNumber == null -> appHubUrl(appId)
    else -> appHubPrUrl(appId, prNumber)
}

/**
 * The app's AppHub id: the `id` of its entry in ci-workflows' `apps.json`, which the sync writes into the app as the
 * asset [APP_ID_ASSET]. Null where there is none (a local build before the first sync, iOS and web).
 */
internal expect fun readAppHubId(): String?

internal const val APP_ID_ASSET = "apphub-id.txt"
