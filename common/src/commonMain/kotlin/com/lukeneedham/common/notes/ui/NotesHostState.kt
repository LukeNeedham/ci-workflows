package com.lukeneedham.common.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset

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
