package com.lukeneedham.common.notes.select

import com.lukeneedham.common.notes.NoteBounds
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SelectionTreeTest {
    private fun node(id: Int, l: Int, t: Int, r: Int, b: Int, role: String? = null, text: String? = null, desc: String? = null, vararg children: SelectionNode) =
        SelectionNode(id, role, text, desc, NoteBounds(l, t, r, b), children.toList())

    // root (0..100) > column (0..100) > [title (0..100 x 0..20), save (10..60 x 30..50), cancel (40..90 x 40..60, painted over save), icon (80..100 x 0..10)]
    private val title = node(3, 0, 0, 100, 20, text = "Title")
    private val save = node(4, 10, 30, 60, 50, role = "Button", text = "Save")
    private val cancel = node(5, 40, 40, 90, 60, role = "Button", text = "Cancel")
    private val icon = node(6, 80, 0, 100, 10, role = "Image", desc = "Logo")
    private val column = node(2, 0, 0, 100, 100, null, null, null, title, save, cancel, icon)
    private val root = node(1, 0, 0, 100, 100, null, null, null, column)
    private val tree = SelectionTree(root)

    @Test
    fun hitTestPicksTheTopmostNode() {
        assertEquals(save, tree.hitTest(20, 35))
        assertEquals(cancel, tree.hitTest(45, 45)) // save and cancel overlap: cancel is painted last
        assertEquals(cancel, tree.hitTest(85, 55))
        assertEquals(column, tree.hitTest(70, 80)) // no child there
    }

    @Test
    fun hitTestPrefersAChildToItsParentAndIgnoresPointsOutside() {
        assertEquals(icon, tree.hitTest(90, 5)) // the title is under the icon in paint order
        assertNull(tree.hitTest(150, 5))
    }

    @Test
    fun emptyNodesAreNotHit() {
        val empty = node(9, 10, 10, 10, 50)
        val t = SelectionTree(node(8, 0, 0, 100, 100, null, null, null, empty))
        assertEquals(8, t.hitTest(10, 20)?.id)
    }

    @Test
    fun navigation() {
        assertEquals(column, tree.parent(save))
        assertNull(tree.parent(root))
        assertEquals(title, tree.firstChild(column))
        assertNull(tree.firstChild(save))
        assertEquals(title, tree.previousSibling(save))
        assertEquals(cancel, tree.nextSibling(save))
        assertNull(tree.previousSibling(title))
        assertNull(tree.nextSibling(icon))
        assertNull(tree.previousSibling(root))
        assertEquals(2, tree.siblingIndex(cancel))
        assertEquals(0, tree.siblingIndex(root))
    }

    @Test
    fun pathIsNamedByRoleAndLabel() {
        assertEquals(listOf("Root", "Node", "Button 'Save'"), tree.path(save))
        assertEquals(listOf("Root", "Node", "Image 'Logo'"), tree.path(icon))
        assertEquals(listOf("Root", "Node", "Text 'Title'"), tree.path(title))
        assertEquals(listOf("Root"), tree.path(root))
    }

    @Test
    fun theInfoSaysWhichSiblingItIsAndWhereItCanGo() {
        val info = tree.infoFor(cancel)
        assertEquals(listOf("Root", "Node", "Button 'Cancel'"), info.crumbs)
        assertEquals(3, info.siblingPosition)
        assertEquals(4, info.siblingCount)
        assertTrue(info.canParent)
        assertFalse(info.canChild)
        assertTrue(info.canPrevious)
        assertTrue(info.canNext)

        val top = tree.infoFor(root)
        assertEquals(1, top.siblingPosition)
        assertEquals(1, top.siblingCount)
        assertFalse(top.canParent)
        assertTrue(top.canChild)
    }

    @Test
    fun theAncestorsAreTheNodesOfThePathAndTheBarCanSelectOneOfThem() {
        assertEquals(listOf(root, column, save), tree.ancestorsAndSelf(save))

        val state = SelectionState()
        state.select(tree, save)
        state.selectAncestor(1)
        assertEquals(column, state.selected)
        state.child()
        assertEquals(title, state.selected)
        state.next()
        assertEquals(save, state.selected)
        state.parent()
        state.parent()
        assertEquals(root, state.selected)
        state.parent() // nothing above the root: it stays
        assertEquals(root, state.selected)
    }

    @Test
    fun longMultilineTextIsShortenedToOneLine() {
        val name = node(1, 0, 0, 1, 1, role = "Button", text = "a\nb ".repeat(30)).displayName()
        assertNotNull(Regex("^Button '[^\n]{1,40}'$").matchEntire(name), name)
    }

    @Test
    fun aRoleWithoutLabelIsNamedByTheRoleAlone() {
        assertEquals("Switch", node(1, 0, 0, 1, 1, role = "Switch").displayName())
        assertEquals("Node", node(1, 0, 0, 1, 1).displayName())
        assertEquals("Switch", node(1, 0, 0, 1, 1, role = "Switch", text = "  ").displayName())
    }

    @Test
    fun theComponentOfANote() {
        val c = tree.toNoteComponent(cancel)
        assertEquals(0, c.index)
        assertEquals(2, c.siblingIndex)
        assertEquals("Button", c.role)
        assertEquals("Cancel", c.text)
        assertEquals(NoteBounds(40, 40, 90, 60), c.bounds)
        assertNull(c.componentImage)
        assertNull(c.screenImage)
        assertEquals(listOf("Root", "Node", "Button 'Cancel'"), c.path)
    }
}
