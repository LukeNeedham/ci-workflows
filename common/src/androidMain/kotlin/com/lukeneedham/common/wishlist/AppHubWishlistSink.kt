package com.lukeneedham.common.wishlist

import com.lukeneedham.common.outbox.OutboxSink

/** Hands a waiting request to AppHub's provider; throws when it does not take it, and the outbox keeps the request. */
internal class AppHubWishlistSink(private val provider: AppHubWishlistProvider) : OutboxSink<WishlistDraft> {
    override suspend fun deliver(item: WishlistDraft, files: Map<String, ByteArray>) = provider.insert(item)
}
