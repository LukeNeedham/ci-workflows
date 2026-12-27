package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.notes.SelectedComponent
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_add_component
import com.lukeneedham.common.resources.ic_delete
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.painterResource

/**
 * The sheet that opens from the top, under the bar, while the tester writes: the components of the note, each with a delete icon, a way to add
 * another, and a way to throw the draft away. Stateless.
 */
@Composable
internal fun ComponentsSheet(
    components: List<SelectedComponent>,
    canDiscard: Boolean,
    onRemove: (Int) -> Unit,
    onAdd: () -> Unit,
    onDiscardDraft: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val theme = LocalDebugTheme.current
    Column(
        modifier = modifier
            .fillMaxWidth()
            .background(theme.background)
            .border(1.dp, theme.outline)
            // The sheet swallows taps, so the scrim around it does not close it
            .pointerInput(Unit) { detectTapGestures { } },
    ) {
        Column(Modifier.fillMaxWidth().heightIn(max = 280.dp).verticalScroll(rememberScrollState())) {
            if (components.isEmpty()) {
                DebugText("No components yet", color = theme.outline, modifier = Modifier.padding(16.dp))
            }
            components.forEachIndexed { position, selected ->
                val label = componentLabel(selected.component)
                Row(Modifier.fillMaxWidth().padding(start = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                    DebugText(label, modifier = Modifier.weight(1f), color = theme.onBackground, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    SheetIcon(Res.drawable.ic_delete, "Remove $label from the note") { onRemove(position) }
                }
            }
        }
        Row(Modifier.fillMaxWidth().padding(end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(
                modifier = Modifier
                    .weight(1f)
                    .sizeIn(minHeight = 48.dp)
                    .clickable(role = Role.Button, onClick = onAdd)
                    .padding(horizontal = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Image(painterResource(Res.drawable.ic_add_component), null, Modifier.size(20.dp), colorFilter = ColorFilter.tint(theme.primary))
                Box(Modifier.size(8.dp))
                DebugText("Add component", color = theme.primary, fontWeight = FontWeight.Medium)
            }
            if (canDiscard) {
                Box(
                    modifier = Modifier
                        .sizeIn(minHeight = 48.dp)
                        .clickable(role = Role.Button, onClick = onDiscardDraft)
                        .padding(horizontal = 12.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    DebugText("Discard draft", color = theme.error, fontWeight = FontWeight.Medium)
                }
            }
        }
    }
}

@Composable
private fun SheetIcon(icon: DrawableResource, description: String, onClick: () -> Unit) {
    Box(
        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp).clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Image(
            painter = painterResource(icon),
            contentDescription = description,
            modifier = Modifier.size(20.dp),
            colorFilter = ColorFilter.tint(LocalDebugTheme.current.onBackground),
        )
    }
}

private fun previewSelected(index: Int, name: String) = SelectedComponent(sampleComponent(index, name), componentPng = null, screenPng = null)

@Preview
@Composable
private fun Preview() {
    ComponentsSheet(
        components = listOf(previewSelected(1, "Button 'Save'"), previewSelected(2, "Text 'Title'")),
        canDiscard = true,
        onRemove = {},
        onAdd = {},
        onDiscardDraft = {},
    )
}

@Preview
@Composable
private fun PreviewEmpty() {
    ComponentsSheet(components = emptyList(), canDiscard = false, onRemove = {}, onAdd = {}, onDiscardDraft = {})
}
