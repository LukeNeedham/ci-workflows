package com.lukeneedham.common.notes

import com.lukeneedham.common.notes.ui.NotesHostState
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class NotesHostStateTest {
    private fun picked() = SelectedComponent(NoteComponent(1, listOf("Home", "Button"), "Button", "Save", null, 0, NoteBounds(0, 0, 10, 10), null, null), null, null)

    @Test
    fun startingSelectModeForgetsTheTextFocusSoTheKeyboardIsNotKept() {
        val state = NotesHostState()
        state.visible = true
        state.textFocused = true
        assertTrue(state.consumesKeyboard)

        state.startSelecting()
        assertTrue(state.selecting)
        assertFalse(state.textFocused)
        assertFalse(state.consumesKeyboard)
    }

    @Test
    fun addingAComponentEndsSelectModeAndKeepsTheComponentInTheDraft() {
        val state = NotesHostState()
        state.visible = true
        state.startSelecting()

        state.addSelected(picked(), "Home")
        assertFalse(state.selecting)
        assertEquals(1, state.draft.components.size)
    }
}
