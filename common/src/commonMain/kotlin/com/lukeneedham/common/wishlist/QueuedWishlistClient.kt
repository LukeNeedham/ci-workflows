package com.lukeneedham.common.wishlist

import com.lukeneedham.common.outbox.QueuedOutbox
import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/**
 * A [WishlistClient] that keeps every request in the local outbox until AppHub has taken it, as the notes do, so a request made with no AppHub,
 * no signal or before AppHub has started is never lost. [remote] answers for the requests that AppHub has.
 */
internal class QueuedWishlistClient(
    private val outbox: QueuedOutbox<WishlistDraft>,
    private val remote: WishlistRemote,
    private val clock: () -> Long,
    private val newId: () -> String = { randomId() },
) : WishlistClient {
    override val available: Boolean = true

    override suspend fun submit(repo: String, title: String, text: String): WishlistRequest {
        val draft = WishlistDraft(id = newId(), repo = repo, title = title, text = text, createdAt = clock())
        outbox.submit(draft)
        return draft.toRequest()
    }

    override suspend fun status(id: String): WishlistRequest? {
        outbox.retry()
        outbox.pending().firstOrNull { it.id == id }?.let { return it.toRequest(error = outbox.lastProblem ?: waiting) }
        return remote.query(id)
    }

    override suspend fun retryQueued() = outbox.retry()

    companion object {
        const val waiting = "Waiting to reach AppHub"

        @OptIn(ExperimentalUuidApi::class)
        fun randomId(): String = Uuid.random().toString()
    }
}
