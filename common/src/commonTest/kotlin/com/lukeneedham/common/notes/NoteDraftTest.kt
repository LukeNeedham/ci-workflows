package com.lukeneedham.common.notes

import com.lukeneedham.common.notes.ui.NoteDraft
import com.lukeneedham.common.notes.ui.UNKNOWN_ROUTE
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class NoteDraftTest {
    private val component = SelectedComponent(testNote().components.single(), null, null)

    @Test
    fun theRouteIsTheOneWhereTheNoteWasStarted() {
        val started = NoteDraft().withText("a", "Home")
        assertEquals("Home", started.route)
        assertEquals("Home", started.withText("ab", "Settings").route)
    }

    @Test
    fun withoutAKnownRouteItIsUnknown() {
        assertEquals(UNKNOWN_ROUTE, NoteDraft().withText("a", null).route)
    }

    @Test
    fun aComponentAloneStartsTheNoteButIsNotEnoughToSave() {
        val draft = NoteDraft().withComponent(component, "Home")
        assertEquals("Home", draft.route)
        assertFalse(draft.canSave)
        assertTrue(draft.withText("why", "Home").canSave)
    }

    @Test
    fun emptyingTheDraftForgetsTheRoute() {
        val draft = NoteDraft().withText("a", "Home").withText("", "Settings")
        assertNull(draft.route)
        assertNull(NoteDraft().withComponent(component, "Home").withoutComponent(0).route)
    }

    @Test
    fun removesTheComponentAtThePosition() {
        val other = SelectedComponent(testNote().components.single().copy(text = "other"), null, null)
        val draft = NoteDraft().withComponent(component, "Home").withComponent(other, "Home").withoutComponent(0)
        assertEquals(listOf(other), draft.components)
    }

    @Test
    fun blankTextCannotBeSaved() {
        assertFalse(NoteDraft().withText("  \n", "Home").canSave)
    }
}
