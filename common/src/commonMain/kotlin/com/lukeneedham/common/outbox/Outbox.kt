package com.lukeneedham.common.outbox

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okio.FileSystem
import okio.Path

/**
 * The items that the receiver has not accepted yet, on disk under [dir]: one folder per item with its file ([OutboxCodec.entryFile]) and
 * its attached files. An item is removed only once the sink has accepted it, so it is never lost; one that is written half (no entry file)
 * is ignored. Items go out oldest first. The notes of a debug build and the wishlist requests of an app both wait here for AppHub.
 */
internal class Outbox<T : Any>(
    private val fileSystem: FileSystem,
    private val dir: Path,
    private val codec: OutboxCodec<T>,
) {
    private val mutex = Mutex()

    /** Writes the [files] and then the item, so an entry that has its entry file is complete. */
    suspend fun enqueue(item: T, files: Map<String, ByteArray>) = mutex.withLock {
        val folder = dir / entryName(item)
        fileSystem.createDirectories(folder)
        for ((name, bytes) in files) fileSystem.write(folder / name) { write(bytes) }
        val temp = folder / "${codec.entryFile}.tmp"
        fileSystem.write(temp) { writeUtf8(codec.encode(item)) }
        fileSystem.atomicMove(temp, folder / codec.entryFile)
    }

    /** The items that wait, oldest first. */
    suspend fun pending(): List<T> = mutex.withLock { entries().map { it.second } }

    /** Whether an item with the id of [item] still waits. */
    suspend fun isPending(item: T): Boolean = mutex.withLock { entries().any { codec.idOf(it.second) == codec.idOf(item) } }

    /**
     * Gives every waiting item to [sink], oldest first, and removes the ones it accepts. One that fails stays (and the next
     * ones are still tried: an item must not be stuck behind another). Returns how many were accepted. Never throws for a sink's failure.
     */
    suspend fun flush(sink: OutboxSink<T>): Int = mutex.withLock {
        var accepted = 0
        for ((folder, item) in entries()) {
            val files = try {
                fileSystem.list(folder)
                    .filter { it.name != codec.entryFile && !it.name.endsWith(".tmp") }
                    .associate { it.name to fileSystem.read(it) { readByteArray() } }
            } catch (_: Exception) {
                continue
            }
            try {
                sink.deliver(item, files)
            } catch (e: kotlin.coroutines.cancellation.CancellationException) {
                throw e
            } catch (_: Throwable) {
                continue
            }
            try {
                fileSystem.deleteRecursively(folder)
            } catch (_: Exception) {
                // Delivered but not removed: it is sent again next time, and the receiver takes the repeat as the same item.
            }
            accepted++
        }
        accepted
    }

    private fun entries(): List<Pair<Path, T>> {
        if (!fileSystem.exists(dir)) return emptyList()
        return fileSystem.list(dir).mapNotNull { folder ->
            val file = folder / codec.entryFile
            val item = try {
                if (fileSystem.exists(file)) codec.decode(fileSystem.read(file) { readUtf8() }) else null
            } catch (_: Exception) {
                null
            }
            item?.let { folder to it }
        }.sortedWith(compareBy({ codec.createdAtOf(it.second) }, { it.first.name }))
    }

    /** The folder of an item: its id, a UUID, so unique. */
    private fun entryName(item: T): String = OutboxNames.sanitize(codec.idOf(item))
}
