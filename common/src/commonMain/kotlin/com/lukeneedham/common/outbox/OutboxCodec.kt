package com.lukeneedham.common.outbox

/** How an [Outbox] keeps one kind of item (a note, a wishlist request) on disk. */
internal interface OutboxCodec<T : Any> {
    /** The name of the file of an entry that holds the item, such as `note.json`. An entry that has it is complete. */
    val entryFile: String

    /** A unique id, safe as part of a file name once sanitized: it names the entry's folder, so the same item is the same entry. */
    fun idOf(item: T): String

    /** Items go out oldest first. */
    fun createdAtOf(item: T): Long

    fun encode(item: T): String

    /** The item of [text], or null when it cannot be read (the entry is then ignored, never a crash). */
    fun decode(text: String): T?
}
