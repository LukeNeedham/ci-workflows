package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import org.jetbrains.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.notes.NoteBounds
import com.lukeneedham.common.notes.NoteComponent
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_close
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.painterResource

/** What a chip says about [component]: the last name of its path (`Button 'Save'`), else its role. */
internal fun componentLabel(component: NoteComponent): String =
    component.path.lastOrNull() ?: component.role ?: "Component"

/** A component of the note that is being written, with a button that removes it. */
@Composable
internal fun ComponentChip(component: NoteComponent, onRemove: () -> Unit, modifier: Modifier = Modifier) {
    val theme = LocalDebugTheme.current
    val label = componentLabel(component)
    Row(
        modifier = modifier.clip(RoundedCornerShape(16.dp)).background(theme.surface).padding(start = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        DebugText(label, color = theme.onSurface, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.widthIn(max = 160.dp))
        Box(
            modifier = Modifier.size(36.dp).clickable(role = Role.Button, onClick = onRemove),
            contentAlignment = Alignment.Center,
        ) {
            Image(
                painter = painterResource(Res.drawable.ic_close),
                contentDescription = "Remove $label",
                modifier = Modifier.size(16.dp),
                colorFilter = ColorFilter.tint(theme.onSurface),
            )
        }
    }
}

internal fun sampleComponent(index: Int = 1, name: String = "Button 'Save'") = NoteComponent(
    index = index,
    path = listOf("HomePage", "Column", name),
    role = "Button",
    text = "Save",
    contentDescription = null,
    siblingIndex = 2,
    bounds = NoteBounds(40, 600, 400, 700),
    componentImage = null,
    screenImage = null,
)

@Preview
@Composable
private fun Preview() {
    ComponentChip(sampleComponent(), onRemove = {})
}
