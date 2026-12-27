package com.lukeneedham.common.notes

import com.lukeneedham.common.notes.ui.NoteDraft
import com.lukeneedham.common.notes.ui.NotesHostState
import com.lukeneedham.common.notes.ui.NotesMode
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class NotesHostStateTest {
    private fun picked() = SelectedComponent(NoteComponent(1, listOf("Home", "Button"), "Button", "Save", null, 0, NoteBounds(0, 0, 10, 10), null, null), null, null)

    @Test
    fun theBarIsTheNormalOneUntilTheTesterStartsWriting() {
        val state = NotesHostState()
        assertEquals(NotesMode.Normal, state.mode)
        assertFalse(state.handlesBack)

        state.startWriting()
        assertEquals(NotesMode.Writing, state.mode)
        assertTrue(state.focusWanted)
        assertTrue(state.handlesBack)
    }

    @Test
    fun startingSelectModeForgetsTheTextFocusSoTheKeyboardIsNotKept() {
        val state = NotesHostState()
        state.startWriting()
        state.textFocused = true
        assertTrue(state.consumesKeyboard)

        state.startSelecting()
        assertEquals(NotesMode.Selecting, state.mode)
        assertFalse(state.textFocused)
        assertFalse(state.consumesKeyboard)
    }

    @Test
    fun addingAComponentEndsSelectModeAndOpensTheSheetThatShowsIt() {
        val state = NotesHostState()
        state.startWriting()
        state.startSelecting()

        state.addSelected(picked(), "Home")
        assertEquals(NotesMode.Writing, state.mode)
        assertTrue(state.sheetOpen)
        assertEquals(1, state.draft.components.size)
    }

    @Test
    fun backUnwindsOneStepAtATimeAndKeepsTheDraft() {
        val state = NotesHostState()
        state.startWriting()
        state.draft = state.draft.withText("Looks off", "Home")
        state.openSheet()
        state.startSelecting()

        state.back()
        assertEquals(NotesMode.Writing, state.mode)
        assertFalse(state.sheetOpen)

        state.openSheet()
        state.back()
        assertEquals(NotesMode.Writing, state.mode)
        assertFalse(state.sheetOpen)

        state.back()
        assertEquals(NotesMode.Normal, state.mode)
        assertFalse(state.handlesBack)
        assertEquals("Looks off", state.draft.text)
    }

    @Test
    fun theDraftIsRestoredWhenTheTesterStartsWritingAgain() {
        val state = NotesHostState()
        state.startWriting()
        state.draft = state.draft.withText("Looks off", "Home").withComponent(picked(), "Home")
        state.stopWriting()

        state.startWriting()
        assertEquals("Looks off", state.draft.text)
        assertEquals(1, state.draft.components.size)
    }

    @Test
    fun discardingTheDraftEmptiesItAndClosesTheSheet() {
        val state = NotesHostState()
        state.startWriting()
        state.draft = state.draft.withText("Looks off", "Home")
        state.openSheet()

        state.discardDraft()
        assertEquals(NoteDraft(), state.draft)
        assertFalse(state.sheetOpen)
    }

    @Test
    fun theKeyboardIsOnlyTheAppsToTakeWhileTheTextFieldIsShownAndFocused() {
        val state = NotesHostState()
        state.textFocused = true
        assertFalse(state.consumesKeyboard)

        state.startWriting()
        assertTrue(state.consumesKeyboard)

        state.stopWriting()
        assertFalse(state.consumesKeyboard)
    }
}
