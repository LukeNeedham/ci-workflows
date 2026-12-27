package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/**
 * What select mode has picked: the snapshot of the tree it was picked in, and the selected node. Held by the notes state, because the debug bar shows
 * it (the path and the moves) while the app below it shows the border.
 */
@Stable
internal class SelectionState {
    var tree by mutableStateOf<SelectionTree?>(null)
        private set
    var selected by mutableStateOf<SelectionNode?>(null)
        private set

    /** The screenshots of the selected component are being taken. */
    var adding by mutableStateOf(false)

    fun select(tree: SelectionTree, node: SelectionNode) {
        this.tree = tree
        selected = node
    }

    fun clear() {
        tree = null
        selected = null
        adding = false
    }

    /** What the bar shows about the selection, or null while nothing is selected. */
    val info: SelectionInfo?
        get() {
            val t = tree ?: return null
            val n = selected ?: return null
            return t.infoFor(n)
        }

    private fun move(to: (SelectionTree, SelectionNode) -> SelectionNode?) {
        val t = tree ?: return
        val n = selected ?: return
        to(t, n)?.let { selected = it }
    }

    fun parent() = move { t, n -> t.parent(n) }
    fun child() = move { t, n -> t.firstChild(n) }
    fun previous() = move { t, n -> t.previousSibling(n) }
    fun next() = move { t, n -> t.nextSibling(n) }

    /** Selects an ancestor that the bar's path names: [depth] is its position in [SelectionInfo.crumbs] (0 is the root). */
    fun selectAncestor(depth: Int) {
        val t = tree ?: return
        val n = selected ?: return
        t.ancestorsAndSelf(n).getOrNull(depth)?.let { selected = it }
    }
}
