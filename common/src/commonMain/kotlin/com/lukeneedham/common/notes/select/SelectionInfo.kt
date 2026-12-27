package com.lukeneedham.common.notes.select

/** What the select bar shows about the selected node, and which moves are possible from it. */
internal class SelectionInfo(
    /** The names from the root to the selected node, outermost first: the last is the selected node. */
    val crumbs: List<String>,
    /** The place of the node among its siblings, counted from 1. */
    val siblingPosition: Int,
    val siblingCount: Int,
    val canParent: Boolean,
    val canChild: Boolean,
    val canPrevious: Boolean,
    val canNext: Boolean,
)

internal fun SelectionTree.infoFor(node: SelectionNode) = SelectionInfo(
    crumbs = path(node),
    siblingPosition = siblingIndex(node) + 1,
    siblingCount = siblingCount(node),
    canParent = parent(node) != null,
    canChild = firstChild(node) != null,
    canPrevious = previousSibling(node) != null,
    canNext = nextSibling(node) != null,
)
