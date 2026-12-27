package com.lukeneedham.common.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import com.lukeneedham.common.notes.SelectedComponent
import com.lukeneedham.common.notes.select.SelectionState

/** What the debug bar is showing for the notes. */
internal enum class NotesMode {
    /** The bar as it always is, with the Notes button. */
    Normal,

    /** The bar is the note's text field and its buttons (with the components sheet below it when [NotesHostState.sheetOpen]). */
    Writing,

    /** The bar is the select mode bar and the app is shown to pick a component from. */
    Selecting,
}

/**
 * Everything the notes remember, above the app's screens, so it survives navigation and leaving the writing mode. The draft is kept
 * for as long as the app runs: it is only emptied by a save, or by the tester (see [discardDraft]).
 */
@Stable
internal class NotesHostState {
    /** The tester is writing: the bar is the note's bar. */
    var writing by mutableStateOf(false)

    /** The components sheet is open below the bar (only while [writing]). */
    var sheetOpen by mutableStateOf(false)

    /** Select mode is on, so the app is shown to pick a component from. */
    var selecting by mutableStateOf(false)

    var draft by mutableStateOf(NoteDraft())

    /** The result of the last save, shown under the bar until it is dismissed. */
    var status by mutableStateOf<String?>(null)

    var saving by mutableStateOf(false)

    /** The note's text field has the focus, so the keyboard is up (see [consumesKeyboard]). */
    var textFocused by mutableStateOf(false)

    /** The cursor is to be put in the text field the next time it is shown (the keyboard opens): set when writing starts, taken by the field. */
    var focusWanted by mutableStateOf(false)

    /** What select mode has picked. Only read while [selecting]; a new select mode starts from nothing. */
    val selection = SelectionState()

    val mode: NotesMode get() = when {
        !writing -> NotesMode.Normal
        selecting -> NotesMode.Selecting
        else -> NotesMode.Writing
    }

    /**
     * The keyboard must not move the app's layout while the tester types a note: the debug chrome takes the keyboard's insets
     * from the app then.
     */
    val consumesKeyboard: Boolean get() = mode == NotesMode.Writing && textFocused

    /** The Notes button: the bar becomes the note's bar, with the draft that was left (if any). */
    fun startWriting() {
        writing = true
        sheetOpen = false
        selecting = false
        status = null
        focusWanted = true
    }

    /** Cancel: back to the normal bar. The draft is kept for the next time. */
    fun stopWriting() {
        writing = false
        sheetOpen = false
        selecting = false
        textFocused = false
    }

    fun openSheet() {
        sheetOpen = true
    }

    fun closeSheet() {
        sheetOpen = false
    }

    /** Select mode starts from nothing picked: the note's text field is gone, so nothing can be typed, and the keyboard is closed (see [NotesOverlay]). */
    fun startSelecting() {
        selection.clear()
        sheetOpen = false
        selecting = true
        textFocused = false
    }

    /** Leaves select mode without adding: back to the note, with the sheet closed. */
    fun stopSelecting() {
        selecting = false
        selection.clear()
    }

    /** A component was picked: it joins the draft and select mode ends, back to the sheet that shows it. */
    fun addSelected(component: SelectedComponent, route: String?) {
        draft = draft.withComponent(component, route)
        selecting = false
        selection.clear()
        sheetOpen = true
    }

    /** Throws the draft away (the tester asked for it). */
    fun discardDraft() {
        draft = NoteDraft()
        sheetOpen = false
    }

    /** Back has something to close whenever the bar is not the normal one. */
    val handlesBack: Boolean get() = writing

    /** Back: leaves select mode; or else closes the sheet; or else leaves writing (the draft is kept). */
    fun back() {
        when {
            selecting -> stopSelecting()
            sheetOpen -> closeSheet()
            else -> stopWriting()
        }
    }
}

@Composable
internal fun rememberNotesHostState(): NotesHostState = remember { NotesHostState() }
