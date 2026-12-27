package com.lukeneedham.common.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.unit.LayoutDirection
import com.lukeneedham.common.nowMillis
import com.lukeneedham.common.notes.CurrentRoute
import com.lukeneedham.common.notes.NoteContext
import com.lukeneedham.common.notes.NoteDevice
import com.lukeneedham.common.notes.NotesStore
import com.lukeneedham.common.notes.SelectedComponent
import com.lukeneedham.common.notes.assembleNote
import com.lukeneedham.common.notes.buildNoteDevice
import com.lukeneedham.common.notes.newNoteId
import com.lukeneedham.common.notes.readNoteContext
import com.lukeneedham.common.notes.select.CapturedPngs
import com.lukeneedham.common.notes.select.LocalNotesCapture
import com.lukeneedham.common.notes.select.SelectionColor
import com.lukeneedham.common.notes.select.captureComponent
import com.lukeneedham.common.notes.select.toNoteComponent
import com.lukeneedham.common.ui.LocalDebugTheme
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** The two things the notes bar does that take time: saving the note, and adding the selected component (its screenshots are taken first). */
internal class NotesActions(val save: () -> Unit, val addSelection: () -> Unit)

@Composable
internal fun rememberNotesActions(state: NotesHostState, store: NotesStore): NotesActions {
    val scope = rememberCoroutineScope()
    val context = remember { readNoteContext() }
    val capture = LocalNotesCapture.current
    val theme = LocalDebugTheme.current
    // What the screen looks like, read here and used when the note is saved
    val density = LocalDensity.current
    val windowSize = LocalWindowInfo.current.containerSize
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl

    // The notes that could not be handed over on an earlier run go out when the app starts.
    LaunchedEffect(store) { if (store.available) store.retryQueued() }

    fun save() {
        val draft = state.draft
        if (!draft.canSave || state.saving) return
        if (context == null) {
            state.status = "Could not save: the app is not known"
            return
        }
        state.saving = true
        val device = buildNoteDevice(windowSize.width, windowSize.height, density.density, density.fontScale, rtl)
        scope.launch {
            val result = withContext(NonCancellable) { trySave(store, context, draft, device) }
            state.saving = false
            when (result) {
                null -> state.status = "Could not save the note"
                SaveResult.Delivered -> {
                    state.draft = NoteDraft()
                    state.status = "Note saved in AppHub"
                    state.stopWriting()
                }
                is SaveResult.Waiting -> {
                    state.draft = NoteDraft()
                    state.status = "Note saved on this phone: AppHub has not taken it yet. " + (result.problem ?: "No reason was given.")
                    state.stopWriting()
                }
            }
        }
    }

    fun addSelection() {
        val selection = state.selection
        val tree = selection.tree ?: return
        val node = selection.selected ?: return
        if (selection.adding) return
        selection.adding = true
        // The screenshots are taken from the graphics layer around the app, which select mode is not part of, and before anything here changes
        scope.launch {
            val pngs = capture?.captureComponent(node.bounds, SelectionColor, theme.background) ?: CapturedPngs(null, null)
            // Select mode was left while the screenshots were taken: nothing is added
            if (!state.selecting) return@launch
            state.addSelected(
                SelectedComponent(tree.toNoteComponent(node), pngs.componentPng, pngs.screenPng, pngs.screenScale, pngs.componentScale),
                CurrentRoute.name,
            )
        }
    }

    return NotesActions(save = ::save, addSelection = ::addSelection)
}

/** Where a saved note is. */
private sealed interface SaveResult {
    data object Delivered : SaveResult
    data class Waiting(val problem: String?) : SaveResult
}

/** Where the note went, or null when it could not even be kept. Never throws (except cancellation, which cannot happen here). */
private suspend fun trySave(store: NotesStore, context: NoteContext, draft: NoteDraft, device: NoteDevice?): SaveResult? = try {
    val id = newNoteId()
    val assembled = assembleNote(id, context, draft.route ?: CurrentRoute.name ?: UNKNOWN_ROUTE, draft.text, draft.components, nowMillis(), device)
    if (store.save(assembled.note, assembled.images)) SaveResult.Delivered else SaveResult.Waiting(store.lastProblem)
} catch (e: CancellationException) {
    throw e
} catch (_: Throwable) {
    null
}
