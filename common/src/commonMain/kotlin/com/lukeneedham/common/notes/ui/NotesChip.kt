package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import org.jetbrains.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme

/** The collapsed bubble: a small chip that opens it again when it is tapped. [dragModifier] is how it is moved. */
@Composable
internal fun NotesChip(draftStarted: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier, dragModifier: Modifier = Modifier) {
    val theme = LocalDebugTheme.current
    Box(
        modifier = modifier
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
            .clip(RoundedCornerShape(24.dp))
            .background(theme.primary)
            .then(dragModifier)
            .clickable(role = Role.Button, onClick = onClick)
            .semantics { contentDescription = "Open the note" }
            .padding(horizontal = 16.dp),
        contentAlignment = Alignment.Center,
    ) {
        DebugText(if (draftStarted) "Note •" else "Note", color = theme.onPrimary, fontWeight = FontWeight.Medium, maxLines = 1)
    }
}

@Preview
@Composable
private fun Preview() {
    NotesChip(draftStarted = true, onClick = {})
}
