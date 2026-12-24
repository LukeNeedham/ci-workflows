package com.lukeneedham.common.notes.select

import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEvent
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.changedToDown
import androidx.compose.ui.node.ModifierNodeElement
import androidx.compose.ui.node.PointerInputModifierNode
import androidx.compose.ui.platform.InspectorInfo
import androidx.compose.ui.unit.IntSize

/**
 * Lets a second finger through to what is under this layout, while the first finger stays with it: select mode keeps a single touch (a tap picks a
 * component, nothing is clicked in the app), and a touch with two fingers is the app's, so a two-finger scroll scrolls it as normal.
 *
 * Compose hit tests every finger on its own when it goes down. While another finger is already down on this layout, the new finger is shared with the
 * siblings of this layout (the app), so the app sees it and its scroll follows it. [onSecondFinger] is called when it goes down: the screen is about to move,
 * so what was selected on it is out of date.
 *
 * It must be on the layout that is a sibling of the app (Compose asks only the modifiers of that layout, not those of its children).
 */
internal fun Modifier.passSecondFingerThrough(onSecondFinger: () -> Unit): Modifier = this then SecondFingerElement(onSecondFinger)

private data class SecondFingerElement(val onSecondFinger: () -> Unit) : ModifierNodeElement<SecondFingerNode>() {
    override fun create() = SecondFingerNode(onSecondFinger)

    override fun update(node: SecondFingerNode) {
        node.onSecondFinger = onSecondFinger
    }

    override fun InspectorInfo.inspectableProperties() {
        name = "passSecondFingerThrough"
    }
}

private class SecondFingerNode(var onSecondFinger: () -> Unit) : Modifier.Node(), PointerInputModifierNode {
    /** The fingers that are down on this layout, as of the last event. */
    private var fingers = 0

    override fun onPointerEvent(pointerEvent: PointerEvent, pass: PointerEventPass, bounds: IntSize) {
        if (pass != PointerEventPass.Main) return
        fingers = pointerEvent.changes.count { it.pressed }
        if (fingers >= 2 && pointerEvent.changes.any { it.changedToDown() }) onSecondFinger()
    }

    override fun onCancelPointerInput() {
        fingers = 0
    }

    /** Asked when a finger goes down: the first one is not shared, any other one is. */
    override fun sharePointerInputWithSiblings() = fingers > 0
}
