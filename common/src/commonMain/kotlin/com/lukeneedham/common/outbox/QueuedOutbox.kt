package com.lukeneedham.common.outbox

import kotlinx.coroutines.withContext
import kotlin.coroutines.CoroutineContext

/**
 * Writes every item to the local [outbox] first and then hands the outbox to [sink], so an item that [sink] refuses (AppHub missing, the app not
 * installed by it, no signal) stays and goes out on the next try. [io] is where the disk is touched; [describeProblem] words a refusal for [lastProblem].
 */
internal class QueuedOutbox<T : Any>(
    private val outbox: Outbox<T>,
    private val sink: OutboxSink<T>,
    private val io: CoroutineContext,
    private val describeProblem: (Throwable) -> String = { "${it::class.simpleName}: ${it.message}" },
) {
    /** Why the sink refused the last item it was offered; null when it took it or nothing was offered. */
    var lastProblem: String? = null
        private set

    /** The sink, noting why it refused an item so that the app can say. */
    private val recordingSink = OutboxSink<T> { item, files ->
        try {
            sink.deliver(item, files)
            lastProblem = null
        } catch (e: kotlin.coroutines.cancellation.CancellationException) {
            throw e
        } catch (e: Throwable) {
            lastProblem = describeProblem(e)
            throw e
        }
    }

    /**
     * Keeps [item] and tries to hand it over. Returns true when the sink took it, false when it is only kept on the device and waits for the next [retry].
     * Throws only when it could not even be kept on the device; a sink that refuses is no failure.
     */
    suspend fun submit(item: T, files: Map<String, ByteArray> = emptyMap()): Boolean {
        withContext(io) { outbox.enqueue(item, files) }
        retry()
        // Still in the outbox: the sink did not take it (yet)
        return withContext(io) { !outbox.isPending(item) }
    }

    /** Tries again to hand over the items that still wait. Never throws, but for cancellation. */
    suspend fun retry() {
        try {
            withContext(io) { outbox.flush(recordingSink) }
        } catch (e: kotlin.coroutines.cancellation.CancellationException) {
            throw e
        } catch (_: Throwable) {
            // The items are still on disk: this is only the hand-over that failed.
        }
    }

    /** The items that still wait, oldest first. */
    suspend fun pending(): List<T> = withContext(io) { outbox.pending() }
}
