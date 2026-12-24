package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.semantics.Role
import org.jetbrains.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_notes
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.painterResource

/** The Notes button of the debug bar: round, the size of the AppHub button next to it. */
@Composable
internal fun NotesIconButton(onClick: () -> Unit, modifier: Modifier = Modifier) {
    val theme = LocalDebugTheme.current
    Box(
        modifier = modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Box(Modifier.size(36.dp).clip(CircleShape).background(theme.onPrimary), contentAlignment = Alignment.Center) {
            Image(
                painter = painterResource(Res.drawable.ic_notes),
                contentDescription = "Take a note about this build",
                modifier = Modifier.size(20.dp),
                colorFilter = ColorFilter.tint(theme.primary),
            )
        }
    }
}

@Preview
@Composable
private fun Preview() {
    Box(Modifier.background(LocalDebugTheme.current.primary).padding(6.dp)) {
        NotesIconButton(onClick = {})
    }
}
