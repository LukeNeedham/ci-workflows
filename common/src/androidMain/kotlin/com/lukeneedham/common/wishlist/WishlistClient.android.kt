package com.lukeneedham.common.wishlist

import com.lukeneedham.common.AppContext

/** Asks AppHub's provider. Without the application context (plain JVM unit tests) there is no client. */
internal actual fun createWishlistClient(): WishlistClient =
    if (AppContext.isInitialized) AppHubWishlistClient(AppContext.app) else UnavailableWishlistClient
