package com.lukeneedham.common.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * A button of the debug bar: a round `onPrimary` disc with the glyph in `primary`, so every button of the bar has the bar's colours.
 * [glyph] is a single-colour vector, which is tinted; [glyphSize] is the size of the vector's whole canvas (a vector with room
 * around its shape, such as AppHub's launcher foreground, is given a larger canvas that the disc clips).
 * [size] is the touch target (the disc is 12 dp smaller); [onLongClick] is optional; a disabled button is dimmed and does nothing.
 */
@Composable
internal fun DebugBarIconButton(
    glyph: Painter,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    glyphSize: Dp = 20.dp,
    size: Dp = 48.dp,
    enabled: Boolean = true,
    onLongClick: (() -> Unit)? = null,
) {
    val theme = LocalDebugTheme.current
    Box(
        modifier = modifier
            .size(size)
            .alpha(if (enabled) 1f else 0.4f)
            .clip(CircleShape)
            .combinedClickable(enabled = enabled, role = Role.Button, onLongClick = onLongClick, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Box(Modifier.size(size - 12.dp).clip(CircleShape).background(theme.onPrimary), contentAlignment = Alignment.Center) {
            Image(
                painter = glyph,
                contentDescription = contentDescription,
                modifier = Modifier.requiredSize(glyphSize),
                colorFilter = ColorFilter.tint(theme.primary),
            )
        }
    }
}
