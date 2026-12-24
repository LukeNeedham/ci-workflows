package com.lukeneedham.common.notes

import kotlinx.coroutines.withContext
import kotlin.coroutines.CoroutineContext

/**
 * A [NotesStore] that writes every note to the local [queue] first and then hands the queue to [sink], so a note that
 * [sink] refuses (AppHub missing, the app not installed by it) stays and goes out on the next try. [io] is where the disk is touched.
 */
internal class QueuedNotesStore(
    private val queue: NoteQueue,
    private val sink: NoteSink,
    private val io: CoroutineContext,
) : NotesStore {
    override val available: Boolean = true

    override suspend fun save(note: Note, images: Map<String, ByteArray>): Boolean {
        withContext(io) { queue.enqueue(note, images) }
        retryQueued()
        // Still in the queue: AppHub did not take it (yet)
        return withContext(io) { queue.pending() }.none { it.id == note.id }
    }

    override suspend fun retryQueued() {
        try {
            withContext(io) { queue.flush(sink) }
        } catch (e: kotlin.coroutines.cancellation.CancellationException) {
            throw e
        } catch (_: Throwable) {
            // The notes are still on disk: this is only the hand-over that failed.
        }
    }
}
