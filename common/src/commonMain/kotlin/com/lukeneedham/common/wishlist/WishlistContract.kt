package com.lukeneedham.common.wishlist

/** The wishlist route of AppHub's provider (`docs/wishlist.md`): the provider of the feedback notes, a path of its own. */
internal object WishlistContract {
    const val authority = "com.lukeneedham.apphub.notes"
    const val path = "wishlist"

    const val id = "id"
    const val repo = "repo"
    const val title = "title"
    const val text = "text"
    const val status = "status"
    const val fileName = "fileName"
    const val error = "error"
    const val createdAt = "createdAt"

    const val statusPending = "pending"
    const val statusAdded = "added"
    const val statusFailed = "failed"

    /** The status as stored; an unknown word (a newer AppHub) is still pending, never a crash. */
    fun statusOf(column: String?): WishlistRequestStatus = when (column) {
        statusAdded -> WishlistRequestStatus.Added
        statusFailed -> WishlistRequestStatus.Failed
        else -> WishlistRequestStatus.Pending
    }
}
