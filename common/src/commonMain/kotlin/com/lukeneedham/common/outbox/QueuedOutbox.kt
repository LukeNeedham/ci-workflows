package com.lukeneedham.common.outbox

import kotlinx.coroutines.withContext
import kotlin.coroutines.CoroutineContext

/**
 * Writes every item to the local [outbox] first and then hands the outbox to [sink], so an item that [sink] refuses (AppHub missing, the app not
 * installed by it, no signal) stays and goes out on the next try. [io] is where the disk is touched.
 */
internal class QueuedOutbox<T : Any>(
    private val outbox: Outbox<T>,
    private val sink: OutboxSink<T>,
    private val io: CoroutineContext,
) {
    /** Keeps [item] and tries to hand it over. Throws only when it could not even be kept on the device; a sink that refuses is no failure. */
    suspend fun submit(item: T, files: Map<String, ByteArray> = emptyMap()) {
        withContext(io) { outbox.enqueue(item, files) }
        retry()
    }

    /** Tries again to hand over the items that still wait. Never throws, but for cancellation. */
    suspend fun retry() {
        try {
            withContext(io) { outbox.flush(sink) }
        } catch (e: kotlin.coroutines.cancellation.CancellationException) {
            throw e
        } catch (_: Throwable) {
            // The items are still on disk: this is only the hand-over that failed.
        }
    }

    /** The items that still wait, oldest first. */
    suspend fun pending(): List<T> = withContext(io) { outbox.pending() }
}
