package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.unit.Dp
import com.lukeneedham.common.notes.NoteBounds
import kotlin.math.roundToInt

/**
 * Select mode over the app: a scrim that catches the taps, so the app is not clicked (a drag is still the app's, so it scrolls as normal). A tap selects the topmost node of
 * the unmerged semantics tree at that point, into [state]; what the tester does with it (the path, the moves, adding it) is the debug bar's.
 * Meant to fill the root below the debug bar ([barBottom] is where the bar ends), drawn above the app and as a sibling of it.
 */
@Composable
internal fun ComponentSelection(state: SelectionState, barBottom: Dp) {
    val readRoot = rememberUnmergedSemanticsRoot()
    var origin by remember { mutableStateOf(Offset.Zero) }

    val node = state.selected
    val border = node?.bounds?.let {
        NoteBounds(
            it.left - origin.x.roundToInt(), it.top - origin.y.roundToInt(),
            it.right - origin.x.roundToInt(), it.bottom - origin.y.roundToInt(),
        )
    }

    ComponentSelectionContent(
        border = border,
        barBottom = barBottom,
        onTap = { position ->
            // A fresh snapshot per tap: the app may have scrolled or changed since the last one
            val fresh = readRoot?.invoke()?.toSelectionTree() ?: return@ComponentSelectionContent
            val hit = fresh.hitTest((origin.x + position.x).roundToInt(), (origin.y + position.y).roundToInt())
            if (hit != null) state.select(fresh, hit)
        },
        // A drag goes on to the app, which scrolls: the screen then moves, so the selection is no longer where it was
        onDrag = state::clear,
        modifier = Modifier.onGloballyPositioned { origin = it.positionInRoot() },
    )
}
