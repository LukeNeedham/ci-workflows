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

    @Test
    fun theDeviceAndTheImageScalesSurviveTheirJson() {
        val base = testNote()
        val note = base.copy(
            device = testDevice(),
            components = base.components.map { it.copy(screenImageScale = 0.53f, componentImageScale = 0.5f) },
        )
        assertEquals(note, noteFromJson(noteToJson(note)))
        assertEquals(testDevice(), deviceToJsonOrNull(testDevice())?.let { noteFromJson(noteToJson(note.copy(device = testDevice())))?.device })
    }

    @Test
    fun aNoteWithoutADeviceHasNoColumnValue() {
        assertNull(deviceToJsonOrNull(null))
        assertNull(noteFromJson(noteToJson(testNote()))?.device)
    }

    @Test
    fun aQueuedNoteOfAnOlderBuildStillReads() {
        val old = noteToJson(testNote()).replace(",\"device\":null", "").replace(",\"screenImageScale\":1.0", "").replace(",\"componentImageScale\":1.0", "")
        val note = noteFromJson(old)
        assertEquals(testNote(), note)
        assertEquals(1f, note?.components?.first()?.screenImageScale)
    }

    @Test
    fun anUnreadableDeviceDropsOnlyTheDevice() {
        val broken = noteToJson(testNote().copy(device = testDevice())).replace("\"densityDpi\":420", "\"densityDpi\":\"x\"")
        val note = noteFromJson(broken)
        assertEquals(testNote().id, note?.id)
        assertNull(note?.device)
    }
}
