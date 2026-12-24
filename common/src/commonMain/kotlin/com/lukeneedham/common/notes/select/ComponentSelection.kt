package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.unit.IntSize
import com.lukeneedham.common.notes.NoteBounds
import com.lukeneedham.common.notes.SelectedComponent
import com.lukeneedham.common.ui.LocalDebugTheme
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/**
 * Select mode: a full screen overlay that catches the touches, so the app is not clicked (except a touch with two fingers, which is the app's, so it can be
 * scrolled). A tap selects the topmost node of
 * the unmerged semantics tree at that point; the card moves around the tree and "Add" calls [onAdd] with the component and its two
 * PNGs. [onExit] leaves the mode. Meant to fill the whole root, drawn above the app.
 */
@Composable
internal fun ComponentSelection(onAdd: (SelectedComponent) -> Unit, onExit: () -> Unit) {
    val readRoot = rememberUnmergedSemanticsRoot()
    val capture = LocalNotesCapture.current
    val theme = LocalDebugTheme.current
    val scope = rememberCoroutineScope()

    var tree by remember { mutableStateOf<SelectionTree?>(null) }
    var selected by remember { mutableStateOf<SelectionNode?>(null) }
    var adding by remember { mutableStateOf(false) }
    var origin by remember { mutableStateOf(Offset.Zero) }
    var size by remember { mutableStateOf(IntSize.Zero) }

    val currentTree = tree
    val currentNode = selected
    val info = if (currentTree != null && currentNode != null) currentTree.infoFor(currentNode) else null
    val border = currentNode?.bounds?.let {
        NoteBounds(
            it.left - origin.x.roundToInt(), it.top - origin.y.roundToInt(),
            it.right - origin.x.roundToInt(), it.bottom - origin.y.roundToInt(),
        )
    }
    // The card goes to the half of the screen that the selected component is not in
    val cardAtTop = border != null && (border.top + border.bottom) / 2 > size.height / 2

    fun move(to: (SelectionTree, SelectionNode) -> SelectionNode?) {
        val t = tree ?: return
        val n = selected ?: return
        to(t, n)?.let { selected = it }
    }

    ComponentSelectionContent(
        available = readRoot != null,
        border = border,
        info = info,
        cardAtTop = cardAtTop,
        onTap = { position ->
            // A fresh snapshot per tap: the app may have scrolled or changed since the last one
            val fresh = readRoot?.invoke()?.toSelectionTree() ?: return@ComponentSelectionContent
            val hit = fresh.hitTest((origin.x + position.x).roundToInt(), (origin.y + position.y).roundToInt())
            if (hit != null) {
                tree = fresh
                selected = hit
            }
        },
        onParent = { move { t, n -> t.parent(n) } },
        onChild = { move { t, n -> t.firstChild(n) } },
        onPrevious = { move { t, n -> t.previousSibling(n) } },
        onNext = { move { t, n -> t.nextSibling(n) } },
        onAdd = onAdd@{
            val t = tree ?: return@onAdd
            val n = selected ?: return@onAdd
            if (adding) return@onAdd
            adding = true
            // The screenshots are taken from the graphics layer around the app, which select mode is not part of, and before anything here changes
            scope.launch {
                val pngs = capture?.captureComponent(n.bounds, SelectionColor, theme.background) ?: CapturedPngs(null, null)
                adding = false
                onAdd(SelectedComponent(t.toNoteComponent(n), pngs.componentPng, pngs.screenPng))
            }
        },
        onExit = onExit,
        // A touch with two fingers is the app's (a two-finger scroll), and the screen then moves: the selection is no longer where it was
        modifier = Modifier
            .onGloballyPositioned {
                origin = it.positionInRoot()
                size = it.size
            }
            .passSecondFingerThrough {
                tree = null
                selected = null
            },
    )
}
