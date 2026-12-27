package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_notes
import com.lukeneedham.common.ui.DebugBarIconButton
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.painterResource

/** The Notes button of the debug bar: the same round button as the AppHub one next to it. */
@Composable
internal fun NotesIconButton(onClick: () -> Unit, modifier: Modifier = Modifier) {
    DebugBarIconButton(
        glyph = painterResource(Res.drawable.ic_notes),
        contentDescription = "Take a note about this build",
        onClick = onClick,
        modifier = modifier,
    )
}

@Preview
@Composable
private fun Preview() {
    Box(Modifier.background(LocalDebugTheme.current.primary).padding(6.dp)) {
        NotesIconButton(onClick = {})
    }
}
