package com.lukeneedham.common.notes.select

import com.lukeneedham.common.notes.NoteBounds

/**
 * One node of the unmerged semantics tree, copied out of Compose so that the navigation and the naming below are plain
 * Kotlin. [id] is the semantics id and is unique in a tree. [children] are in paint order: the last one is on top.
 */
internal class SelectionNode(
    val id: Int,
    val role: String?,
    val text: String?,
    val contentDescription: String?,
    val bounds: NoteBounds,
    val children: List<SelectionNode> = emptyList(),
)

internal val NoteBounds.width: Int get() = right - left
internal val NoteBounds.height: Int get() = bottom - top
internal val NoteBounds.isEmpty: Boolean get() = width <= 0 || height <= 0
internal fun NoteBounds.contains(x: Int, y: Int): Boolean = x >= left && x < right && y >= top && y < bottom

/** The longest text or content description that is put in a name. */
private const val MaxNameText = 40

/**
 * The name of a node in a path: its role and its text or content description (`Button 'Save'`), or the role alone.
 * A node without a role is named by what it shows (`Text 'Hello'`) or `Node`.
 */
internal fun SelectionNode.displayName(isRoot: Boolean = false): String {
    val label = (text ?: contentDescription)?.let(::shortLabel)
    val kind = role ?: when {
        isRoot -> return "Root"
        text != null -> "Text"
        contentDescription != null -> "Image"
        else -> "Node"
    }
    return if (label == null) kind else "$kind '$label'"
}

private fun shortLabel(raw: String): String? {
    val oneLine = raw.replace('\n', ' ').replace('\r', ' ').trim()
    if (oneLine.isEmpty()) return null
    val cut = if (oneLine.length > MaxNameText) oneLine.take(MaxNameText - 1) + "\u2026" else oneLine
    return cut.replace("'", "\u2019")
}

/** A snapshot of the tree with the moves the info bubble offers. A node that is not in the tree has no parent, children or siblings. */
internal class SelectionTree(val root: SelectionNode) {
    private val parents = HashMap<Int, SelectionNode>()

    init {
        fun walk(node: SelectionNode) {
            node.children.forEach {
                parents[it.id] = node
                walk(it)
            }
        }
        walk(root)
    }

    fun parent(node: SelectionNode): SelectionNode? = parents[node.id]

    fun firstChild(node: SelectionNode): SelectionNode? = node.children.firstOrNull()

    /** The position among the children of the parent; 0 for the root. */
    fun siblingIndex(node: SelectionNode): Int =
        parent(node)?.children?.indexOfFirst { it.id == node.id }?.coerceAtLeast(0) ?: 0

    fun previousSibling(node: SelectionNode): SelectionNode? =
        parent(node)?.children?.getOrNull(siblingIndex(node) - 1)

    fun nextSibling(node: SelectionNode): SelectionNode? = parent(node)?.children?.getOrNull(siblingIndex(node) + 1)

    /** The nodes from the root to [node] (included), outermost first. */
    fun ancestorsAndSelf(node: SelectionNode): List<SelectionNode> {
        val chain = ArrayList<SelectionNode>()
        var current: SelectionNode? = node
        while (current != null) {
            chain.add(current)
            current = parent(current)
        }
        chain.reverse()
        return chain
    }

    /** The names from the root to [node], outermost first. */
    fun path(node: SelectionNode): List<String> = ancestorsAndSelf(node).map { it.displayName(isRoot = it.id == root.id) }

    /** How many nodes share the parent of [node], itself included; 1 for the root. */
    fun siblingCount(node: SelectionNode): Int = parent(node)?.children?.size ?: 1

    /** The topmost node that has a size and contains the point (pixels of the root): the last child wins over earlier ones, a child over its parent. */
    fun hitTest(x: Int, y: Int): SelectionNode? = hit(root, x, y)

    private fun hit(node: SelectionNode, x: Int, y: Int): SelectionNode? {
        for (i in node.children.indices.reversed()) {
            hit(node.children[i], x, y)?.let { return it }
        }
        return node.takeIf { !it.bounds.isEmpty && it.bounds.contains(x, y) }
    }
}
