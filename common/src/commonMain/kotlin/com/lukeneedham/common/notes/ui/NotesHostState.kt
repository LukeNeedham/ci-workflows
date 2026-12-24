package com.lukeneedham.common.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset
import com.lukeneedham.common.notes.SelectedComponent

/** Everything the notes bubble remembers, above the app's screens, so it survives navigation and being hidden. */
@Stable
internal class NotesHostState {
    /** Whether the bubble is shown at all: the Notes button of the debug bar toggles it. */
    var visible by mutableStateOf(false)

    /** The bubble is a small chip. */
    var collapsed by mutableStateOf(false)

    /** Select mode is on, so the app is shown to pick a component from. */
    var selecting by mutableStateOf(false)

    var draft by mutableStateOf(NoteDraft())

    /** The result of the last save, shown under the buttons. */
    var status by mutableStateOf<String?>(null)

    var saving by mutableStateOf(false)

    /** The top left of the bubble in pixels of the overlay, or unspecified until the tester moves it. */
    var offset by mutableStateOf(Offset.Unspecified)

    /** The note's text field has the focus, so the keyboard is up (see [consumesKeyboard]). */
    var textFocused by mutableStateOf(false)

    /**
     * The keyboard must not move the app's layout while the tester types a note: the debug chrome takes the keyboard's insets
     * from the app then, and the bubble moves above the keyboard itself.
     */
    val consumesKeyboard: Boolean get() = visible && !collapsed && !selecting && textFocused

    /** Select mode starts: the note's text field is gone, so nothing can be typed, and the keyboard is closed (see [NotesOverlay]). */
    fun startSelecting() {
        selecting = true
        textFocused = false
    }

    /** A component was picked: it joins the draft and select mode ends, back to the note. */
    fun addSelected(component: SelectedComponent, route: String?) {
        draft = draft.withComponent(component, route)
        selecting = false
    }

    /** Back has something to close: select mode, or else the bubble while it is open to write in (a collapsed chip is left alone, Back is the app's then). */
    val handlesBack: Boolean get() = visible && (selecting || !collapsed)

    /** Back: leaves select mode, back to the note; or else hides the bubble (the draft is kept). */
    fun back() {
        if (selecting) selecting = false else visible = false
    }

    /** The Notes button: opens the bubble, or hides it (the draft is kept). */
    fun toggle() {
        if (visible) {
            visible = false
        } else {
            visible = true
            collapsed = false
        }
    }
}

@Composable
internal fun rememberNotesHostState(): NotesHostState = remember { NotesHostState() }
