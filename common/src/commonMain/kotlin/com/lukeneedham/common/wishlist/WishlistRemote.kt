package com.lukeneedham.common.wishlist

/** AppHub's side of the wishlist requests, as far as the client reads it (on Android: the provider). */
internal interface WishlistRemote {
    /** The request with [id] as AppHub has it; null when it does not know it. Throws an `okio.IOException` when AppHub cannot be asked. */
    suspend fun query(id: String): WishlistRequest?
}
