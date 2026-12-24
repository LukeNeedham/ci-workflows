package com.lukeneedham.common

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * The pull request a debug build was made for: its number and the name of its branch, and the `owner/name` of its [repo] when the
 * build says it (feedback notes carry it; null while CI does not write it yet).
 */
@Serializable
internal class PrInfo(val number: Int, val branch: String, val repo: String? = null)

private val prInfoJson = Json { ignoreUnknownKeys = true }

/**
 * The PR build of CI writes the asset [PR_INFO_ASSET] before it builds the APK, a JSON object with the PR `number` and its
 * `branch` (more fields may come: unknown ones are ignored). Null for anything else (no PR, or a file that is not in that shape).
 */
internal fun parsePrInfo(text: String): PrInfo? {
    val info = try {
        prInfoJson.decodeFromString(PrInfo.serializer(), text)
    } catch (_: Exception) {
        return null
    }
    val branch = info.branch.trim()
    return if (info.number > 0 && branch.isNotEmpty()) PrInfo(info.number, branch, info.repo?.trim()?.ifEmpty { null }) else null
}

/** The page of a pull request of the app with this AppHub id in the AppHub app. */
internal fun appHubPrUrl(appId: String, prNumber: Int): String =
    "https://www.lukeneedham.com/applink/apphub/pr/$appId/$prNumber"

/** The text of the app's asset [name]. Null where there is none (any build that CI did not make for a PR, iOS and web). */
internal expect fun readPrInfoAsset(name: String): String?

internal fun readPrInfo(): PrInfo? = readPrInfoAsset(PR_INFO_ASSET)?.let(::parsePrInfo)

internal const val PR_INFO_ASSET = "pr-info.json"
