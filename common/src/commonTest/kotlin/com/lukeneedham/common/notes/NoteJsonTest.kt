package com.lukeneedham.common.notes

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class NoteJsonTest {
    @Test
    fun aNoteSurvivesItsJson() {
        val note = testNote().copy(status = NoteStatus.Sent)
        assertEquals(note, noteFromJson(noteToJson(note)))
    }

    @Test
    fun theMainBuildHasNoPrOrBranch() {
        val note = testNote(pr = null).copy(branch = null)
        assertEquals(note, noteFromJson(noteToJson(note)))
    }

    @Test
    fun componentsSurviveTheirJson() {
        val components = testNote().components
        assertEquals(components, componentsFromJson(componentsToJson(components)))
        assertEquals("[]", componentsToJson(emptyList()))
    }

    @Test
    fun theColumnsAreNamedAsTheContract() {
        val json = componentsToJson(testNote().components)
        for (field in listOf("index", "path", "role", "text", "contentDescription", "siblingIndex", "bounds", "componentImage", "screenImage")) {
            assertEquals(true, "\"$field\"" in json, field)
        }
    }

    @Test
    fun garbageIsNotANote() {
        assertNull(noteFromJson(""))
        assertNull(noteFromJson("{}"))
        assertNull(noteFromJson("[1]"))
    }
}
