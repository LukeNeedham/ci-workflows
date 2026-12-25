package com.lukeneedham.common.wishlist

/** Where a [WishlistRequest] is: AppHub commits the item when it can, so a request waits for it. */
public enum class WishlistRequestStatus {
    /** AppHub has the request and has not committed it yet (no signal, no token, or it has not got to it). It keeps trying. */
    Pending,

    /** The item is in the wishlist of the repo: [WishlistRequest.fileName] is its file. */
    Added,

    /** AppHub will not try again: [WishlistRequest.error] says why (not an app of ci-workflows, a different item of that name already exists). */
    Failed,
}
