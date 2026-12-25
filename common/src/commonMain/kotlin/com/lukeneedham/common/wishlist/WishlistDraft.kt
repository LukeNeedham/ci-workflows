package com.lukeneedham.common.wishlist

/** A request that waits in the app's outbox until AppHub has taken it: what [WishlistRequest] says, before AppHub has answered. */
internal data class WishlistDraft(
    val id: String,
    val repo: String,
    val title: String,
    val text: String,
    val createdAt: Long,
) {
    fun toRequest(error: String? = null): WishlistRequest =
        WishlistRequest(id = id, repo = repo, title = title, text = text, status = WishlistRequestStatus.Pending, error = error)
}
