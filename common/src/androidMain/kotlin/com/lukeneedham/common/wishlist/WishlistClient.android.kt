package com.lukeneedham.common.wishlist

import com.lukeneedham.common.AppContext
import com.lukeneedham.common.outbox.Outbox
import com.lukeneedham.common.outbox.QueuedOutbox
import kotlinx.coroutines.Dispatchers
import okio.FileSystem
import okio.Path.Companion.toPath

/**
 * Requests wait in `filesDir/common/wishlist-queue` until AppHub's provider takes them ([AppHubWishlistSink]). Without the application
 * context (plain JVM unit tests) there is no client.
 */
internal actual fun createWishlistClient(): WishlistClient {
    if (!AppContext.isInitialized) return UnavailableWishlistClient
    val provider = AppHubWishlistProvider(AppContext.app)
    val queueDir = (AppContext.app.filesDir.absolutePath + "/common/wishlist-queue").toPath()
    return QueuedWishlistClient(
        outbox = QueuedOutbox(Outbox(FileSystem.SYSTEM, queueDir, WishlistDraftCodec), AppHubWishlistSink(provider), Dispatchers.IO),
        remote = provider,
        clock = { System.currentTimeMillis() },
    )
}
