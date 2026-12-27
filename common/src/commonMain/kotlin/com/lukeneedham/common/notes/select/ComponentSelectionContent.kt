package com.lukeneedham.common.notes.select

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.notes.NoteBounds

/** The colour of the border of the selected component, on screen and in the screenshot. */
internal val SelectionColor = Color(0xFFE91E63)

/**
 * What select mode draws over the app, with no state of its own: the scrim and the border of the selected component. [border] is its bounds in pixels
 * of the scrim, null while nothing is selected. [barBottom] is the room that the debug bar takes at the top: the scrim starts below it, so the bar's buttons are
 * not under it. The buttons themselves are in the bar (see `NotesBar`).
 */
@Composable
internal fun ComponentSelectionContent(
    border: NoteBounds?,
    barBottom: Dp,
    onTap: (Offset) -> Unit,
    onDrag: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val latestOnTap by rememberUpdatedState(onTap)
    val latestOnDrag by rememberUpdatedState(onDrag)
    // The scrim must be a sibling of the app itself (see tapOnlyOverSiblings), so it is not inside a layout of its own. The padding is first, so [modifier] sees
    // the scrim's own place.
    // A tap on the scrim picks a component and clicks nothing in the app; a drag goes on to the app, which scrolls as normal
    Box(
        Modifier.padding(top = barBottom).then(modifier).fillMaxSize().hideFromSelection()
            .background(Color.Black.copy(alpha = 0.08f))
            .tapOnlyOverSiblings(onTap = { latestOnTap(it) }, onDrag = { latestOnDrag() }),
    )
    if (border != null) {
        Canvas(Modifier.padding(top = barBottom).fillMaxSize().hideFromSelection()) {
            val stroke = 3.dp.toPx()
            val topLeft = Offset(border.left.toFloat(), border.top.toFloat())
            val size = Size(border.width.toFloat(), border.height.toFloat())
            drawRect(Color.White, topLeft, size, style = Stroke(stroke + 2.dp.toPx()))
            drawRect(SelectionColor, topLeft, size, style = Stroke(stroke))
        }
    }
}

@Preview
@Composable
private fun ComponentSelectionContentPreview() {
    ComponentSelectionContent(border = NoteBounds(120, 300, 600, 420), barBottom = 50.dp, onTap = {}, onDrag = {})
}
