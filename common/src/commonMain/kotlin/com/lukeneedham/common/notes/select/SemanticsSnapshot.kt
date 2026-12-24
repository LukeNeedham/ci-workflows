package com.lukeneedham.common.notes.select

import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.SemanticsPropertyKey
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.semantics.semantics
import com.lukeneedham.common.notes.NoteBounds
import kotlin.math.roundToInt

/** Marks the debug UI of the notes (select mode, the bubble): such a node and what is below it can never be selected. Not a test tag: nothing looks it up by name. */
private val HiddenFromSelection = SemanticsPropertyKey<Unit>("HiddenFromNoteSelection")

/** Keeps this UI, and its children, out of what the tester can select. */
internal fun Modifier.hideFromSelection(): Modifier = semantics { this[HiddenFromSelection] = Unit }

/** Copies the unmerged tree below this node, without the parts that are [hideFromSelection]. */
internal fun SemanticsNode.toSelectionTree(): SelectionTree? = toSelectionNode()?.let(::SelectionTree)

private fun SemanticsNode.toSelectionNode(): SelectionNode? {
    val config = config
    if (HiddenFromSelection in config) return null
    val isPassword = SemanticsProperties.Password in config
    val text = if (isPassword) null else {
        (config.getOrNull(SemanticsProperties.Text)?.joinToString(" ") { it.text }
            ?: config.getOrNull(SemanticsProperties.EditableText)?.text)
            ?.takeIf { it.isNotBlank() }
    }
    val bounds = boundsInRoot
    return SelectionNode(
        id = id,
        role = config.getOrNull(SemanticsProperties.Role)?.toString(),
        text = text,
        contentDescription = config.getOrNull(SemanticsProperties.ContentDescription)
            ?.joinToString(" ")?.takeIf { it.isNotBlank() },
        bounds = NoteBounds(bounds.left.roundToInt(), bounds.top.roundToInt(), bounds.right.roundToInt(), bounds.bottom.roundToInt()),
        children = children.mapNotNull { it.toSelectionNode() },
    )
}
