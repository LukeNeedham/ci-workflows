package com.lukeneedham.common.notes

/**
 * Where the notes of a debug build go. It never loses a note: [save] keeps it until AppHub's provider has accepted it, and
 * a provider that cannot be reached is no failure (the note waits for the next [retryQueued]).
 */
internal interface NotesStore {
    /** False where notes cannot be taken (everything but Android): the Notes button is not shown then. */
    val available: Boolean

    /**
     * Saves [note] with its PNGs, keyed by file name (the names [Note.components] point to; see [assembleNote]).
     * Returns true when AppHub accepted the note, false when it is only kept on the device and waits for the next [retryQueued].
     * Throws only when the note could not even be kept on the device. That the provider is out of reach does not throw.
     */
    suspend fun save(note: Note, images: Map<String, ByteArray>): Boolean

    /** Why AppHub did not take the last note it was offered, in words for the tester; null when it took it or nothing was offered. */
    val lastProblem: String? get() = null

    /** Tries again to hand over the notes that are still waiting. Called on every launch and after each [save]. Never throws. */
    suspend fun retryQueued()
}

/** A store for a platform that cannot take notes. */
internal object UnavailableNotesStore : NotesStore {
    override val available: Boolean = false
    override suspend fun save(note: Note, images: Map<String, ByteArray>): Boolean = false
    override suspend fun retryQueued() = Unit
}

/** The store of this platform, in the app's private storage. */
internal expect fun createNotesStore(): NotesStore

/** The store the debug UI uses. */
internal val DefaultNotesStore: NotesStore by lazy { createNotesStore() }
