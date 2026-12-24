package com.lukeneedham.common.notes

import com.lukeneedham.common.readAppHubId
import com.lukeneedham.common.readAppInfo
import com.lukeneedham.common.readPrInfo

/**
 * What every note of this build has in common. The app's AppHub id is `apphub-id.txt`; where there is none (a local build before the first sync)
 * the package is used, so notes still work. Null when nothing identifies the app.
 */
internal fun readNoteContext(): NoteContext? {
    val prInfo = readPrInfo()
    val appInfo = readAppInfo()
    val appId = readAppHubId() ?: appInfo?.id ?: return null
    return NoteContext(
        appId = appId,
        repo = prInfo?.repo.orEmpty(),
        prNumber = prInfo?.number,
        branch = prInfo?.branch,
        build = appInfo?.version ?: "unknown",
    )
}
