package com.lukeneedham.common

/** The pull request a debug build was made for: its number and the name of its branch. */
internal class PrInfo(val number: Int, val branch: String)

/**
 * The PR build of CI writes the asset [PR_INFO_ASSET] before it builds the APK: the PR number on the first line and the
 * branch name on the second. Null for anything else (no PR, or a file that is not in that shape).
 */
internal fun parsePrInfo(text: String): PrInfo? {
    val lines = text.lines()
    val number = lines.getOrNull(0)?.trim()?.toIntOrNull()?.takeIf { it > 0 } ?: return null
    val branch = lines.getOrNull(1)?.trim().orEmpty().ifEmpty { return null }
    return PrInfo(number, branch)
}

/** The page of a pull request of the app with this AppHub id in the AppHub app. */
internal fun appHubPrUrl(appId: String, prNumber: Int): String =
    "https://www.lukeneedham.com/applink/apphub/pr/$appId/$prNumber"

/** The text of the asset [PR_INFO_ASSET]. Null where there is none (any build that CI did not make for a PR, iOS and web). */
internal expect fun readPrInfoText(): String?

internal fun readPrInfo(): PrInfo? = readPrInfoText()?.let(::parsePrInfo)

internal const val PR_INFO_ASSET = "pr-info.txt"
