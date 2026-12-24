package com.lukeneedham.common.notes.select

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.PointerEvent
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.SuspendingPointerInputModifierNode
import androidx.compose.ui.node.DelegatingNode
import androidx.compose.ui.node.ModifierNodeElement
import androidx.compose.ui.node.PointerInputModifierNode
import androidx.compose.ui.platform.InspectorInfo
import androidx.compose.ui.unit.IntSize

/**
 * Takes the taps over what is below it and leaves everything else to it: a **tap** is [onTap] and never reaches the app (nothing is clicked), but a
 * **drag** (or any touch with more fingers) goes on to the app as if this was not here, so the app scrolls as normal. [onDrag] is called when a touch
 * turns out to be a drag: the screen is about to move, so what was picked on it is out of date.
 *
 * How: the touches are shared with the layout's siblings (the app), so both get them. The down is consumed here before the app looks at it; a click, a
 * long press and a press all start from an unconsumed down, so none of them starts, while dragging and scrolling do not need it unconsumed.
 *
 * It must be on a layout that is a sibling of the app (Compose asks only the modifiers of that layout, not those of its children), and that has no
 * buttons on it: a button of this layout would be shared with the app too. Put them in a sibling above it.
 */
internal fun Modifier.tapOnlyOverSiblings(onTap: (Offset) -> Unit, onDrag: () -> Unit): Modifier =
    this then TapOnlyElement(onTap, onDrag)

private data class TapOnlyElement(val onTap: (Offset) -> Unit, val onDrag: () -> Unit) : ModifierNodeElement<TapOnlyNode>() {
    override fun create() = TapOnlyNode(onTap, onDrag)

    override fun update(node: TapOnlyNode) {
        node.onTap = onTap
        node.onDrag = onDrag
    }

    override fun InspectorInfo.inspectableProperties() {
        name = "tapOnlyOverSiblings"
    }
}

private class TapOnlyNode(var onTap: (Offset) -> Unit, var onDrag: () -> Unit) : DelegatingNode(), PointerInputModifierNode {
    private val input = delegate(
        SuspendingPointerInputModifierNode {
            awaitEachGesture {
                // Before the app, and even where another finger already is: the down is ours
                val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                down.consume()
                var isTap = true
                var tracked: PointerInputChange = down
                while (true) {
                    val event = awaitPointerEvent(PointerEventPass.Main)
                    if (event.changes.size > 1) isTap = false
                    val change = event.changes.firstOrNull { it.id == down.id } ?: break
                    tracked = change
                    if (isTap && (change.position - down.position).getDistance() > viewConfiguration.touchSlop) {
                        isTap = false
                        onDrag()
                    }
                    if (!change.pressed) break
                }
                if (isTap && !tracked.pressed) onTap(tracked.position)
            }
        },
    )

    override fun onPointerEvent(pointerEvent: PointerEvent, pass: PointerEventPass, bounds: IntSize) =
        input.onPointerEvent(pointerEvent, pass, bounds)

    override fun onCancelPointerInput() = input.onCancelPointerInput()

    /** Always: the app gets every touch too, and is kept from clicking by the consumed down. */
    override fun sharePointerInputWithSiblings() = true
}
