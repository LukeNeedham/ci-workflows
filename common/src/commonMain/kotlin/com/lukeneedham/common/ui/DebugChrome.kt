package com.lukeneedham.common.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.DebugKit
import com.lukeneedham.common.appHubPrUrl
import com.lukeneedham.common.isInstalledByAppHub
import com.lukeneedham.common.readAppHubId
import com.lukeneedham.common.rememberAppHubOpener
import com.lukeneedham.common.readPrInfo
import com.lukeneedham.common.notes.select.ProvideNotesCapture
import com.lukeneedham.common.notes.select.hideFromSelection
import com.lukeneedham.common.notes.select.recordForNotes
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.notes.DefaultNotesStore
import com.lukeneedham.common.notes.NotesStore
import com.lukeneedham.common.notes.ui.NotesIconButton
import com.lukeneedham.common.notes.ui.NotesOverlay
import com.lukeneedham.common.notes.ui.rememberNotesHostState
import com.lukeneedham.common.resources.apphub_icon
import org.jetbrains.compose.resources.painterResource

/** The height of the debug bar, with the room for the system bar above it left out. */
private val DebugBarHeight = 50.dp

/**
 * What [DebugRoot] puts around the app's content in a debug build. The one place that decides how the debug information
 * is shown: today a thin bar above the content, which could become a floating button over a full screen content
 * without any app changing. Nothing outside this file may depend on that.
 */
@Composable
internal fun DebugChrome(content: @Composable () -> Unit) {
    // The debug bar is for a debug build that AppHub installed; any other build (a release, or a debug build run from the IDE) shows only the content
    val installedByAppHub = remember { isInstalledByAppHub() }
    if (!DebugKit.enabled || !installedByAppHub) {
        content()
        return
    }
    val topInsets = WindowInsets.safeDrawing.only(WindowInsetsSides.Top)
    val notes = rememberNotesHostState()
    val notesStore: NotesStore = DefaultNotesStore
    // The capture holder wraps the whole chrome, so the notes overlay and select mode are inside it (the screenshots read it)
    ProvideNotesCapture {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                DebugBar(topInsets, onNotesClick = if (notesStore.available) notes::toggle else null)
                // The bar took up the top of the screen: the content must not leave room for it a second time
                val contentModifier = Modifier.weight(1f).fillMaxWidth().consumeWindowInsets(topInsets).recordForNotes()
                // While a note is typed the keyboard must not resize the app: the content sees it as already taken up, and the bubble moves above it
                Box(if (notes.consumesKeyboard) contentModifier.consumeWindowInsets(WindowInsets.ime) else contentModifier) {
                    content()
                }
            }
            // After the content, so it is drawn over it; it only takes touches inside the bubble
            if (notesStore.available) NotesOverlay(notes, notesStore)
        }
    }
}

@Composable
private fun DebugBar(topInsets: WindowInsets, onNotesClick: (() -> Unit)?) {
    val theme = LocalDebugTheme.current
    val openAppHub = rememberAppHubOpener()
    val info = remember { readPrInfo() }
    val prUrl = remember(info) {
        val appId = readAppHubId()
        if (info != null && appId != null) appHubPrUrl(appId, info.number) else null
    }
    Box(Modifier.fillMaxWidth().hideFromSelection().background(theme.primary).windowInsetsPadding(topInsets)) {
        Row(
            modifier = Modifier.fillMaxWidth().height(DebugBarHeight).padding(start = 16.dp, end = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            DebugText(
                text = info?.label ?: "main",
                modifier = Modifier.weight(1f),
                color = theme.onPrimary,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
                // Two lines fit in the bar (2 x 12sp x 1.4); the text starts at the left and is centred vertically by the row
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            if (onNotesClick != null) NotesIconButton(onClick = onNotesClick)
            if (prUrl != null) {
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .clip(CircleShape)
                        .clickable(role = Role.Button, onClick = { openAppHub(prUrl) }),
                    contentAlignment = Alignment.Center,
                ) {
                    Image(
                        painter = painterResource(Res.drawable.apphub_icon),
                        contentDescription = "Open this pull request in AppHub",
                        modifier = Modifier.size(36.dp).clip(CircleShape),
                    )
                }
            }
        }
    }
}
