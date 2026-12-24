package com.lukeneedham.common.notes.select

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.ui.tooling.preview.Preview

/** What the info bubble shows about the selected node, and which moves are possible from it. */
internal class SelectionInfo(
    val path: String,
    val role: String?,
    val text: String?,
    val contentDescription: String?,
    val widthPx: Int,
    val heightPx: Int,
    val canParent: Boolean,
    val canChild: Boolean,
    val canPrevious: Boolean,
    val canNext: Boolean,
)

internal fun SelectionTree.infoFor(node: SelectionNode) = SelectionInfo(
    path = path(node).joinToString(" > "),
    role = node.role,
    text = node.text,
    contentDescription = node.contentDescription,
    widthPx = node.bounds.width,
    heightPx = node.bounds.height,
    canParent = parent(node) != null,
    canChild = firstChild(node) != null,
    canPrevious = previousSibling(node) != null,
    canNext = nextSibling(node) != null,
)

/** The small floating card of select mode: what is selected, the moves around the tree, and Add. Stateless. */
@Composable
internal fun SelectionInfoCard(
    info: SelectionInfo,
    onParent: () -> Unit,
    onChild: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onAdd: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val theme = LocalDebugTheme.current
    val shape = RoundedCornerShape(16.dp)
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(theme.background)
            .border(1.dp, theme.outline, shape)
            // The card swallows taps, so they do not select what is below it
            .pointerInput(Unit) { detectTapGestures { } }
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        DebugText(info.path, color = theme.onBackground, fontWeight = FontWeight.Medium, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
        DebugText("Role: ${info.role ?: "none"}")
        DebugText("Text: ${info.text ?: "none"}", maxLines = 3)
        DebugText("Description: ${info.contentDescription ?: "none"}", maxLines = 3)
        DebugText("Size: ${info.widthPx} x ${info.heightPx} px")
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            CardButton("Parent", info.canParent, onParent)
            CardButton("Child", info.canChild, onChild)
            CardButton("Prev", info.canPrevious, onPrevious)
            CardButton("Next", info.canNext, onNext)
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .sizeIn(minHeight = 48.dp)
                .clip(RoundedCornerShape(24.dp))
                .background(theme.primary)
                .clickable(role = Role.Button, onClick = onAdd),
            contentAlignment = Alignment.Center,
        ) {
            DebugText("Add to note", color = theme.onPrimary, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun CardButton(label: String, enabled: Boolean, onClick: () -> Unit) {
    val theme = LocalDebugTheme.current
    Box(
        modifier = Modifier
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 8.dp),
        contentAlignment = Alignment.Center,
    ) {
        DebugText(label, color = if (enabled) theme.primary else theme.outline, fontWeight = FontWeight.Medium)
    }
}

@Preview
@Composable
private fun SelectionInfoCardPreview() {
    SelectionInfoCard(
        info = SelectionInfo(
            path = "Root > Column > Button 'Save'",
            role = "Button",
            text = "Save",
            contentDescription = null,
            widthPx = 312,
            heightPx = 96,
            canParent = true,
            canChild = true,
            canPrevious = false,
            canNext = true,
        ),
        onParent = {},
        onChild = {},
        onPrevious = {},
        onNext = {},
        onAdd = {},
        modifier = Modifier.padding(8.dp),
    )
}
