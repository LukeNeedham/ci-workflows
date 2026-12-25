package com.lukeneedham.common.notes

import com.lukeneedham.common.outbox.QueuedOutbox

/**
 * A [NotesStore] that writes every note to the local outbox first and then hands it to AppHub's provider, so a note that
 * the provider refuses (AppHub missing, the app not installed by it) stays and goes out on the next try.
 */
internal class QueuedNotesStore(private val outbox: QueuedOutbox<Note>) : NotesStore {
    override val available: Boolean = true

    override val lastProblem: String? get() = outbox.lastProblem

    override suspend fun save(note: Note, images: Map<String, ByteArray>): Boolean = outbox.submit(note, images)

    override suspend fun retryQueued() = outbox.retry()
}
