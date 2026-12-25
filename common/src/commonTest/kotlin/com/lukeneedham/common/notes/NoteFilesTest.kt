package com.lukeneedham.common.notes

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull

class NoteFilesTest {
    private val context = NoteContext("app", 7, "claude/x", "1.0 (3)")

    private fun selected(name: String, png: ByteArray?, screen: ByteArray?) = SelectedComponent(
        component = NoteComponent(0, listOf("Root", name), "Button", name, null, 0, NoteBounds(0, 0, 1, 1), "wrong.png", "wrong-screen.png"),
        componentPng = png,
        screenPng = screen,
    )

    @Test
    fun namesTheFilesAfterTheNoteAndTheIndex() {
        assertEquals("c2.png", componentImageName(2))
        assertEquals("c2-screen.png", screenImageName(2))
    }

    @Test
    fun assignsIndexesAndFileNames() {
        val a = byteArrayOf(1)
        val b = byteArrayOf(2)
        val c = byteArrayOf(3)
        val result = assembleNote(
            id = "n9",
            context = context,
            route = "Home",
            text = "  hello  ",
            selected = listOf(selected("A", a, b), selected("B", c, null)),
            createdAt = 99L,
        )
        assertEquals(listOf(1, 2), result.note.components.map { it.index })
        assertEquals(listOf("c1.png", "c2.png"), result.note.components.map { it.componentImage })
        assertEquals(listOf("c1-screen.png", null), result.note.components.map { it.screenImage })
        assertEquals(setOf("c1.png", "c1-screen.png", "c2.png"), result.images.keys)
        assertContentEquals(b, result.images.getValue("c1-screen.png"))
        assertContentEquals(c, result.images.getValue("c2.png"))
    }

    @Test
    fun aComponentWithoutPngsHasNoFileNames() {
        val result = assembleNote("n1", context, "Home", "x", listOf(selected("A", null, null)), 1L)
        assertNull(result.note.components.single().componentImage)
        assertNull(result.note.components.single().screenImage)
        assertEquals(emptyMap(), result.images)
    }

    @Test
    fun newIdsAreRandomLowercaseUuids() {
        val a = newNoteId()
        assertEquals(a.lowercase(), a)
        assertEquals(36, a.length)
        assertEquals(false, a == newNoteId())
    }

    @Test
    fun carriesTheContextAndTrimsTheText() {
        val note = assembleNote("n1", context, "Settings", "  hello \n", emptyList(), 5L).note
        assertEquals("hello", note.text)
        assertEquals("Settings", note.route)
        assertEquals("app", note.appId)
        assertEquals(7, note.prNumber)
        assertEquals("claude/x", note.branch)
        assertEquals("1.0 (3)", note.build)
        assertEquals(NoteStatus.Open, note.status)
        assertEquals(5L, note.createdAt)
    }

    @Test
    fun carriesTheDeviceAndTheScaleOfEachImage() {
        val selected = SelectedComponent(testNote().components.single(), byteArrayOf(1), byteArrayOf(2), screenScale = 0.53f, componentScale = 0.5f)
        val note = assembleNote("n1", context, "Home", "x", listOf(selected), 5L, testDevice()).note
        assertEquals(testDevice(), note.device)
        assertEquals(0.53f, note.components.single().screenImageScale)
        assertEquals(0.5f, note.components.single().componentImageScale)
    }

    @Test
    fun eachImageGetsATitleInWordsAPersonReads() {
        val component = testNote().components.single()
        val selected = SelectedComponent(component, byteArrayOf(1), byteArrayOf(2))
        val result = assembleNote("n1", context, "Home", "x", listOf(selected), 5L).note.components.single()
        assertEquals("Button 'Save'", result.componentImageTitle)
        assertEquals("Full screen with Button 'Save' highlighted", result.screenImageTitle)
    }

    @Test
    fun aMissingImageHasNoTitle() {
        val selected = SelectedComponent(testNote().components.single(), null, byteArrayOf(2))
        val result = assembleNote("n1", context, "Home", "x", listOf(selected), 5L).note.components.single()
        assertNull(result.componentImageTitle)
        assertEquals("Full screen with Button 'Save' highlighted", result.screenImageTitle)
    }

    @Test
    fun aComponentWithNoPathIsNamedByItsIndex() {
        val component = testNote().components.single().copy(path = emptyList())
        val result = assembleNote("n1", context, "Home", "x", listOf(SelectedComponent(component, byteArrayOf(1), null)), 5L).note.components.single()
        assertEquals("Component 1", result.componentImageTitle)
    }
}
