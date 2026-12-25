package com.lukeneedham.common.notes

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import com.lukeneedham.common.outbox.OutboxSink
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.FileNotFoundException

/** The provider of AppHub that takes the notes (`docs/feedback-notes.md`). */
internal const val NOTES_AUTHORITY = "com.lukeneedham.apphub.notes"

internal val NotesUri: Uri = Uri.parse("content://$NOTES_AUTHORITY/notes")

/** `content://<authority>/files/<noteId>/<fileName>`: the note id is a UUID, so nothing else is needed. */
internal fun notesFileUri(note: Note, fileName: String): Uri =
    Uri.Builder()
        .scheme("content")
        .authority(NOTES_AUTHORITY)
        .appendPath("files")
        .appendPath(note.id)
        .appendPath(fileName)
        .build()

/** The columns of a note, named as the fields of the contract; `components` and `device` are JSON strings. */
internal fun noteValues(note: Note): ContentValues = ContentValues().apply {
    put("id", note.id)
    put("appId", note.appId)
    if (note.prNumber != null) put("prNumber", note.prNumber) else putNull("prNumber")
    put("branch", note.branch)
    put("build", note.build)
    put("route", note.route)
    put("text", note.text)
    put("components", componentsToJson(note.components))
    put("createdAt", note.createdAt)
    put("status", note.status.column())
    // Older AppHub builds know no such column and leave it out
    put("device", deviceToJsonOrNull(note.device))
}

/**
 * Hands a note to AppHub: the PNGs are written through `openFile` first, then the row is inserted, so a note never points at a file that
 * is not there. Throws when AppHub is not installed, did not install this app (it answers with a `SecurityException`) or refuses
 * for any other reason: the queue keeps the note and tries again.
 */
internal class AppHubNotesSink(private val context: Context) : OutboxSink<Note> {
    override suspend fun deliver(item: Note, files: Map<String, ByteArray>) = withContext(Dispatchers.IO) {
        val resolver = context.contentResolver
        for ((name, bytes) in files) {
            val stream = resolver.openOutputStream(notesFileUri(item, name), "w")
                ?: throw FileNotFoundException("The notes provider did not open $name")
            stream.use { it.write(bytes) }
        }
        resolver.insert(NotesUri, noteValues(item)) ?: throw FileNotFoundException("The notes provider did not take the note ${item.id}")
        Unit
    }
}
