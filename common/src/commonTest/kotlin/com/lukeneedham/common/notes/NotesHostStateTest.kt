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

    @Test
    fun backHidesTheBubbleWhileItIsOpenToWriteInAndKeepsTheDraft() {
        val state = NotesHostState()
        state.toggle()
        state.draft = state.draft.withText("Looks off", "Home")
        assertTrue(state.handlesBack)

        state.back()
        assertFalse(state.visible)
        assertFalse(state.handlesBack)
        assertEquals("Looks off", state.draft.text)
    }

    @Test
    fun backLeavesSelectModeFirstAndThenTheBubble() {
        val state = NotesHostState()
        state.toggle()
        state.startSelecting()
        assertTrue(state.handlesBack)

        state.back()
        assertFalse(state.selecting)
        assertTrue(state.visible)

        state.back()
        assertFalse(state.visible)
    }

    @Test
    fun backIsTheAppsWhileTheBubbleIsHiddenOrCollapsed() {
        val state = NotesHostState()
        assertFalse(state.handlesBack)

        state.toggle()
        state.collapsed = true
        assertFalse(state.handlesBack)
    }
}
