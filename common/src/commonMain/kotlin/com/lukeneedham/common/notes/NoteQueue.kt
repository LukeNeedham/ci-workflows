package com.lukeneedham.common.notes

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okio.FileSystem
import okio.Path

/** Where a note goes when it leaves the app (on Android: the AppHub provider). [deliver] throws when it could not, and then writes nothing the next call cannot repeat. */
internal fun interface NoteSink {
    suspend fun deliver(note: Note, images: Map<String, ByteArray>)
}

/**
 * The notes that the provider has not accepted yet, on disk under [dir]: one folder per note with `note.json` and its PNGs.
 * A note is removed only once the sink has accepted it, so it is never lost; one that is written half (no `note.json`) is
 * ignored. Notes go out oldest first.
 */
internal class NoteQueue(private val fileSystem: FileSystem, private val dir: Path) {
    private val mutex = Mutex()

    /** Writes the images and then the note, so an entry that has a `note.json` is complete. */
    suspend fun enqueue(note: Note, images: Map<String, ByteArray>) = mutex.withLock {
        val folder = dir / entryName(note)
        fileSystem.createDirectories(folder)
        for ((name, bytes) in images) fileSystem.write(folder / name) { write(bytes) }
        val temp = folder / "note.json.tmp"
        fileSystem.write(temp) { writeUtf8(noteToJson(note)) }
        fileSystem.atomicMove(temp, folder / NOTE_FILE)
    }

    /** The notes that wait, oldest first. */
    suspend fun pending(): List<Note> = mutex.withLock { entries().map { it.second } }

    /**
     * Gives every waiting note to [sink], oldest first, and removes the ones it accepts. One that fails stays (and the next
     * ones are still tried: a note must not be stuck behind another). Returns how many were accepted. Never throws for a sink's failure.
     */
    suspend fun flush(sink: NoteSink): Int = mutex.withLock {
        var accepted = 0
        for ((folder, note) in entries()) {
            val images = try {
                fileSystem.list(folder)
                    .filter { it.name != NOTE_FILE && !it.name.endsWith(".tmp") }
                    .associate { it.name to fileSystem.read(it) { readByteArray() } }
            } catch (_: Exception) {
                continue
            }
            try {
                sink.deliver(note, images)
            } catch (e: kotlin.coroutines.cancellation.CancellationException) {
                throw e
            } catch (_: Throwable) {
                continue
            }
            try {
                fileSystem.deleteRecursively(folder)
            } catch (_: Exception) {
                // Delivered but not removed: it is sent again next time, and the provider takes the repeat as the same note.
            }
            accepted++
        }
        accepted
    }

    private fun entries(): List<Pair<Path, Note>> {
        if (!fileSystem.exists(dir)) return emptyList()
        return fileSystem.list(dir).mapNotNull { folder ->
            val file = folder / NOTE_FILE
            val note = try {
                if (fileSystem.exists(file)) noteFromJson(fileSystem.read(file) { readUtf8() }) else null
            } catch (_: Exception) {
                null
            }
            note?.let { folder to it }
        }.sortedWith(compareBy({ it.second.createdAt }, { it.first.name }))
    }

    internal companion object {
        const val NOTE_FILE = "note.json"

        /** The folder of a note: its id, a UUID, so unique. */
        fun entryName(note: Note): String = sanitizeFileName(note.id)
    }
}
