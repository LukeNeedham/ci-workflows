package com.lukeneedham.common.wishlist

/**
 * Adds items to the wishlist of any app's repo **through AppHub**, which holds the GitHub token and makes the commit, so no app needs a token
 * (`docs/wishlist.md`). The app must have been installed by AppHub, like the feedback notes' ([com.lukeneedham.common.notes]). A request is kept on the device
 * until AppHub has taken it (the same outbox as the notes), so one made with no AppHub or no signal is not lost.
 */
public interface WishlistClient {
    /** False where requests cannot be made (everything but Android). */
    public val available: Boolean

    /**
     * Keeps a request for an item of [repo] on the device, tries to hand it to AppHub and returns it as [WishlistRequestStatus.Pending]: AppHub commits it in the
     * background (read [status] for the outcome). A request AppHub cannot take now (not installed, no signal, it did not install this app) is no failure: it waits
     * and goes out on the next [retryQueued], [status] or [submit]. Throws an `okio.IOException` only where requests cannot be made, or when it could not even be kept.
     */
    public suspend fun submit(repo: String, title: String, text: String): WishlistRequest

    /**
     * The request with [id]: [WishlistRequestStatus.Pending] with an error while it still waits on the device, then as AppHub has it. Null when nobody knows it.
     * Throws an `okio.IOException` when AppHub cannot be asked.
     */
    public suspend fun status(id: String): WishlistRequest?

    /** Tries again to hand over the requests that still wait. Call it when the app starts. Never throws. */
    public suspend fun retryQueued()
}

/** The [WishlistClient] of this platform. */
public object AppHubWishlist {
    public val client: WishlistClient by lazy { createWishlistClient() }
}

/** A client for a platform that cannot ask AppHub. */
internal object UnavailableWishlistClient : WishlistClient {
    override val available: Boolean = false
    override suspend fun submit(repo: String, title: String, text: String): WishlistRequest =
        throw okio.IOException("Wishlist requests need AppHub, on Android")
    override suspend fun status(id: String): WishlistRequest? = null
    override suspend fun retryQueued() = Unit
}

internal expect fun createWishlistClient(): WishlistClient
