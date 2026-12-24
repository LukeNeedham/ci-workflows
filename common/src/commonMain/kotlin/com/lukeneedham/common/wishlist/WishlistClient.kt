package com.lukeneedham.common.wishlist

/**
 * Adds items to the wishlist of any app's repo **through AppHub**, which holds the GitHub token and makes the commit, so no app needs a token
 * (`docs/wishlist.md`). The app must have been installed by AppHub, like the feedback notes' ([com.lukeneedham.common.notes]).
 */
interface WishlistClient {
    /** False where requests cannot be made (everything but Android), or when AppHub is not installed. */
    val available: Boolean

    /**
     * Hands AppHub a request for an item of [repo] and returns it as [WishlistRequestStatus.Pending]: AppHub commits it in the background
     * (read [status] for the outcome). Throws an `okio.IOException` when AppHub cannot take it: not installed, or it did not install this app.
     */
    suspend fun submit(repo: String, title: String, text: String): WishlistRequest

    /** The request with [id] as AppHub has it now; null when AppHub does not know it. Throws as [submit] does. */
    suspend fun status(id: String): WishlistRequest?
}

/** The [WishlistClient] of this platform. */
object AppHubWishlist {
    val client: WishlistClient by lazy { createWishlistClient() }
}

/** A client for a platform that cannot ask AppHub. */
internal object UnavailableWishlistClient : WishlistClient {
    override val available: Boolean = false
    override suspend fun submit(repo: String, title: String, text: String): WishlistRequest =
        throw okio.IOException("Wishlist requests need AppHub, on Android")
    override suspend fun status(id: String): WishlistRequest? = null
}

internal expect fun createWishlistClient(): WishlistClient
