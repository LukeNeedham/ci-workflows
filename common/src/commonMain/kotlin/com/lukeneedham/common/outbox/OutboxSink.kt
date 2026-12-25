package com.lukeneedham.common.outbox

/**
 * Where an item goes when it leaves the app (on Android: the AppHub provider). [deliver] throws when it could not, and then
 * writes nothing the next call cannot repeat: the receiver takes the same item sent twice as one.
 */
internal fun interface OutboxSink<T : Any> {
    suspend fun deliver(item: T, files: Map<String, ByteArray>)
}
