package com.lukeneedham.common.notes

import com.lukeneedham.common.AppContext
import com.lukeneedham.common.outbox.Outbox
import com.lukeneedham.common.outbox.QueuedOutbox
import kotlinx.coroutines.Dispatchers
import okio.FileSystem
import okio.Path.Companion.toPath

/**
 * Notes are kept in `filesDir/common/notes-queue` until AppHub's provider takes them ([AppHubNotesSink]). Without the application
 * context (plain JVM unit tests) there is no store.
 */
internal actual fun createNotesStore(): NotesStore {
    if (!AppContext.isInitialized) return UnavailableNotesStore
    val queueDir = (AppContext.app.filesDir.absolutePath + "/common/notes-queue").toPath()
    return QueuedNotesStore(
        QueuedOutbox(
            outbox = Outbox(FileSystem.SYSTEM, queueDir, NoteCodec),
            sink = AppHubNotesSink(AppContext.app),
            io = Dispatchers.IO,
            describeProblem = { describeProblem(it) },
        ),
    )
}
