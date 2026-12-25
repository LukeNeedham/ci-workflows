package com.lukeneedham.common.notes

import com.lukeneedham.common.outbox.OutboxCodec

/** A note in the [com.lukeneedham.common.outbox.Outbox]: `note.json` in a folder of its id, next to its PNGs. The names are those of the first queue, so notes already waiting are still found. */
internal object NoteCodec : OutboxCodec<Note> {
    override val entryFile: String = "note.json"
    override fun idOf(item: Note): String = item.id
    override fun createdAtOf(item: Note): Long = item.createdAt
    override fun encode(item: Note): String = noteToJson(item)
    override fun decode(text: String): Note? = noteFromJson(text)
}
