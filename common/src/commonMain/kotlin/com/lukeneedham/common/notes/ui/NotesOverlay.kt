package com.lukeneedham.common.notes.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.notes.select.ComponentSelection
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import kotlinx.coroutines.delay

/** How long the result of a save stays under the bar if it is not tapped away. */
private const val StatusMillis = 8_000L

/**
 * What the notes put over the app, below the debug bar ([barBottom] is where the bar ends): select mode's scrim and border, or the components sheet, and the result of a
 * save. The bar itself is not here (see [NotesBarContent]). It fills the screen as a layout only: **it has no pointer input of its own, so a touch where nothing of it is
 * shown reaches the app underneath**. The keyboard does not resize the app (see [NotesHostState.consumesKeyboard]).
 */
@Composable
internal fun NotesOverlay(state: NotesHostState, barBottom: Dp, modifier: Modifier = Modifier) {
    // Only while it has something to close, so it is the newest Back handler and the app's screens do not get it first
    if (state.handlesBack) NotesBackHandler(onBack = state::back)

    val keyboard = LocalSoftwareKeyboardController.current
    val focusManager = LocalFocusManager.current
    // Select mode shows the app to pick from, and the sheet is read, not typed in: no keyboard for either
    val needsNoKeyboard = state.selecting || state.sheetOpen
    LaunchedEffect(needsNoKeyboard) {
        if (needsNoKeyboard) {
            focusManager.clearFocus(force = true)
            keyboard?.hide()
        }
    }

    if (state.mode == NotesMode.Selecting) {
        // Direct children of the chrome, as siblings of the app (see tapOnlyOverSiblings): no layout of this function's own around them
        ComponentSelection(state.selection, barBottom)
        return
    }

    LaunchedEffect(state.status) {
        if (state.status != null) {
            delay(StatusMillis)
            state.status = null
        }
    }

    val theme = LocalDebugTheme.current
    Box(modifier.fillMaxSize().padding(top = barBottom)) {
        val writing = state.mode == NotesMode.Writing
        AnimatedVisibility(writing && state.sheetOpen, enter = fadeIn(), exit = fadeOut()) {
            // The scrim behind the sheet: a tap on it closes the sheet
            Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.3f)).clickable(interactionSource = null, indication = null, onClick = state::closeSheet))
        }
        AnimatedVisibility(
            visible = writing && state.sheetOpen,
            modifier = Modifier.align(Alignment.TopCenter),
            enter = expandVertically(expandFrom = Alignment.Top) + fadeIn(),
            exit = shrinkVertically(shrinkTowards = Alignment.Top) + fadeOut(),
        ) {
            ComponentsSheet(
                components = state.draft.components,
                canDiscard = state.draft.text.isNotEmpty() || state.draft.components.isNotEmpty(),
                onRemove = { state.draft = state.draft.withoutComponent(it) },
                onAdd = state::startSelecting,
                onDiscardDraft = state::discardDraft,
            )
        }
        val status = state.status
        if (status != null) {
            DebugText(
                text = status,
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .fillMaxWidth()
                    .background(theme.surface)
                    .border(1.dp, theme.outline)
                    .clickable { state.status = null }
                    .padding(horizontal = 16.dp, vertical = 10.dp),
                color = theme.onSurface,
                fontSize = 13.sp,
            )
        }
    }
}
