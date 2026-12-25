package com.lukeneedham.common.wishlist

/**
 * A request to AppHub to add one item to the wishlist of [repo] (`owner/name`): [title] is the heading and the name of its file,
 * [text] what is wanted. [id] is a random lowercase UUID made by the app that asks.
 */
public data class WishlistRequest(
    val id: String,
    val repo: String,
    val title: String,
    val text: String,
    val status: WishlistRequestStatus,
    /** The file name of the item in `wishlist/`, such as `pink-back-button.md`, once [status] is [WishlistRequestStatus.Added]. */
    val fileName: String? = null,
    /** Why AppHub could not add it yet (while [WishlistRequestStatus.Pending]) or at all ([WishlistRequestStatus.Failed]). */
    val error: String? = null,
)
