package com.lukeneedham.common.notes.select

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.notes.NoteBounds
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.ui.tooling.preview.Preview

/** The colour of the border of the selected component, on screen and in the screenshot. */
internal val SelectionColor = Color(0xFFE91E63)

/**
 * What select mode draws, with no state of its own. [border] is the selected component's bounds in pixels of this overlay,
 * [info] is null while nothing is selected. [available] is false when the platform cannot read the semantics tree.
 */
@Composable
internal fun ComponentSelectionContent(
    available: Boolean,
    border: NoteBounds?,
    info: SelectionInfo?,
    cardAtTop: Boolean,
    onTap: (Offset) -> Unit,
    onDrag: () -> Unit,
    onParent: () -> Unit,
    onChild: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onAdd: () -> Unit,
    onExit: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val theme = LocalDebugTheme.current
    val latestOnTap by rememberUpdatedState(onTap)
    val latestOnDrag by rememberUpdatedState(onDrag)
    // Three layers, side by side and not inside one layout: the scrim must be a sibling of the app itself (see tapOnlyOverSiblings), and the buttons above it
    // must not be part of it. The first of them is the one [modifier] is for.
    // A tap on the scrim picks a component and clicks nothing in the app; a drag goes on to the app, which scrolls as normal
    Box(
        modifier.fillMaxSize().hideFromSelection()
            .background(Color.Black.copy(alpha = 0.08f))
            .tapOnlyOverSiblings(onTap = { latestOnTap(it) }, onDrag = { latestOnDrag() }),
    )
    if (border != null) {
        Canvas(Modifier.fillMaxSize().hideFromSelection()) {
            val stroke = 3.dp.toPx()
            val topLeft = Offset(border.left.toFloat(), border.top.toFloat())
            val size = Size(border.width.toFloat(), border.height.toFloat())
            drawRect(Color.White, topLeft, size, style = Stroke(stroke + 2.dp.toPx()))
            drawRect(SelectionColor, topLeft, size, style = Stroke(stroke))
        }
    }
    Box(Modifier.fillMaxSize().hideFromSelection().safeDrawingPadding().padding(8.dp)) {
        // Always on screen and always obvious: it is the way out
        Box(
            modifier = Modifier
                .align(if (cardAtTop) Alignment.BottomEnd else Alignment.TopEnd)
                .sizeIn(minHeight = 48.dp)
                .clip(RoundedCornerShape(24.dp))
                .background(theme.error)
                .clickable(role = Role.Button, onClick = onExit)
                .padding(horizontal = 20.dp),
            contentAlignment = Alignment.Center,
        ) {
            DebugText("Exit select mode", color = Color.White, fontWeight = FontWeight.Bold)
        }
        val cardModifier = Modifier.align(if (cardAtTop) Alignment.TopCenter else Alignment.BottomCenter)
        when {
            !available -> Box(cardModifier.clip(RoundedCornerShape(16.dp)).background(theme.background).padding(16.dp)) {
                DebugText("Selecting components is not available on this platform.")
            }
            info == null -> Box(cardModifier.clip(RoundedCornerShape(16.dp)).background(theme.background).padding(16.dp)) {
                DebugText("Tap a component to select it.")
            }
            else -> SelectionInfoCard(info, onParent, onChild, onPrevious, onNext, onAdd, cardModifier)
        }
    }
}

@Preview
@Composable
private fun ComponentSelectionContentSelectedPreview() {
    ComponentSelectionContent(
        available = true,
        border = NoteBounds(120, 300, 600, 420),
        info = SelectionInfo(
            path = "Root > Column > Button 'Save'",
            role = "Button",
            text = "Save",
            contentDescription = null,
            widthPx = 480,
            heightPx = 120,
            canParent = true,
            canChild = true,
            canPrevious = true,
            canNext = false,
        ),
        cardAtTop = false,
        onTap = {},
        onDrag = {},
        onParent = {},
        onChild = {},
        onPrevious = {},
        onNext = {},
        onAdd = {},
        onExit = {},
    )
}

@Preview
@Composable
private fun ComponentSelectionContentNothingSelectedPreview() {
    ComponentSelectionContent(
        available = true,
        border = null,
        info = null,
        cardAtTop = false,
        onTap = {},
        onDrag = {},
        onParent = {},
        onChild = {},
        onPrevious = {},
        onNext = {},
        onAdd = {},
        onExit = {},
    )
}

@Preview
@Composable
private fun ComponentSelectionContentUnavailablePreview() {
    ComponentSelectionContent(
        available = false,
        border = null,
        info = null,
        cardAtTop = true,
        onTap = {},
        onDrag = {},
        onParent = {},
        onChild = {},
        onPrevious = {},
        onNext = {},
        onAdd = {},
        onExit = {},
    )
}
