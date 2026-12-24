package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.isSpecified
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.min
import com.lukeneedham.common.nowMillis
import com.lukeneedham.common.notes.CurrentRoute
import com.lukeneedham.common.notes.NoteContext
import com.lukeneedham.common.notes.NotesStore
import com.lukeneedham.common.notes.NoteDevice
import com.lukeneedham.common.notes.assembleNote
import com.lukeneedham.common.notes.buildNoteDevice
import com.lukeneedham.common.notes.newNoteId
import com.lukeneedham.common.notes.readNoteContext
import com.lukeneedham.common.notes.select.ComponentSelection
import com.lukeneedham.common.ui.LocalDebugTheme
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlin.math.max
import kotlin.math.roundToInt

private val BubbleMaxWidth = 340.dp
private val ScreenMargin = 12.dp

/**
 * The notes over the app: the floating bubble (or its collapsed chip), and select mode when it is on. It fills the screen as a
 * layout only: **it has no pointer input of its own, so a touch outside the bubble's bounds reaches the app underneath**.
 * It takes the keyboard into account itself (the bubble moves above it); the app is not resized, see [NotesHostState.consumesKeyboard].
 */
@Composable
internal fun NotesOverlay(state: NotesHostState, store: NotesStore, modifier: Modifier = Modifier) {
    val scope = rememberCoroutineScope()
    val context = remember { readNoteContext() }
    // What the screen looks like, read here and used when the note is saved
    val density = LocalDensity.current
    val windowSize = LocalWindowInfo.current.containerSize
    val rtl = LocalLayoutDirection.current == LayoutDirection.Rtl

    // The notes that could not be handed over on an earlier run go out when the app starts.
    LaunchedEffect(store) { store.retryQueued() }

    // Only while it has something to close, so it is the newest Back handler and the app's screens do not get it first
    if (state.handlesBack) NotesBackHandler(onBack = state::back)

    if (!state.visible) return

    if (state.selecting) {
        // The app is to be seen and picked from: the keyboard goes, and with the note's field gone nothing can be typed
        val keyboard = LocalSoftwareKeyboardController.current
        val focusManager = LocalFocusManager.current
        LaunchedEffect(Unit) {
            focusManager.clearFocus(force = true)
            keyboard?.hide()
        }
        ComponentSelection(
            onAdd = { state.addSelected(it, CurrentRoute.name) },
            onExit = { state.selecting = false },
        )
        return
    }

    fun save() {
        val draft = state.draft
        if (!draft.canSave || state.saving) return
        if (context == null) {
            state.status = "Could not save: the app is not known"
            return
        }
        state.saving = true
        val device = buildNoteDevice(windowSize.width, windowSize.height, density.density, density.fontScale, rtl)
        scope.launch {
            val result = withContext(NonCancellable) { trySave(store, context, draft, device) }
            state.saving = false
            when (result) {
                null -> state.status = "Could not save the note"
                SaveResult.Delivered -> {
                    state.draft = NoteDraft()
                    state.status = "Saved in AppHub"
                }
                is SaveResult.Waiting -> {
                    state.draft = NoteDraft()
                    state.status = "Saved on this phone: AppHub has not taken it yet. " + (result.problem ?: "No reason was given.")
                }
            }
        }
    }

    BoxWithConstraints(modifier.fillMaxSize()) {
        val density = LocalDensity.current
        val theme = LocalDebugTheme.current
        val containerWidth = constraints.maxWidth
        val containerHeight = constraints.maxHeight
        val keyboard = WindowInsets.ime.getBottom(density)
        val top = WindowInsets.safeDrawing.getTop(density)
        val margin = with(density) { ScreenMargin.roundToPx() }
        var size by remember { mutableStateOf(IntSize.Zero) }

        // Where the tester left it, kept inside the screen and above the keyboard without forgetting the place it was left.
        val wanted = if (state.offset.isSpecified) state.offset else Offset((containerWidth - size.width - margin).toFloat(), (top + margin).toFloat())
        val x = wanted.x.coerceIn(0f, max(0, containerWidth - size.width).toFloat())
        val maxY = max(top, containerHeight - keyboard - size.height).toFloat()
        val y = wanted.y.coerceIn(top.toFloat(), maxY)
        val position = rememberUpdatedState(Offset(x, y))
        val drag = Modifier.pointerInput(Unit) {
            detectDragGestures { change, amount ->
                change.consume()
                state.offset = position.value + amount
            }
        }
        val bubble = Modifier
            .offset { IntOffset(x.roundToInt(), y.roundToInt()) }
            .onSizeChanged { size = it }

        if (state.collapsed) {
            NotesChip(
                draftStarted = state.draft.route != null,
                onClick = { state.collapsed = false },
                modifier = bubble,
                dragModifier = drag,
            )
        } else {
            val shape = RoundedCornerShape(16.dp)
            NotesBubbleContent(
                draft = state.draft,
                status = state.status,
                saving = state.saving,
                onTextChange = {
                    state.status = null
                    state.draft = state.draft.withText(it, CurrentRoute.name)
                },
                onSave = ::save,
                onAddComponent = state::startSelecting,
                onRemoveComponent = { state.draft = state.draft.withoutComponent(it) },
                onCollapse = { state.collapsed = true },
                onClose = { state.visible = false },
                onTextFocusChange = { state.textFocused = it },
                modifier = bubble
                    .width(min(BubbleMaxWidth, maxWidth - ScreenMargin * 2))
                    .shadow(8.dp, shape)
                    .background(theme.background, shape)
                    .border(1.dp, theme.outline, shape),
                headerModifier = drag,
                requestFocus = true,
            )
        }
    }
}

/** Where a saved note is. */
private sealed interface SaveResult {
    data object Delivered : SaveResult
    data class Waiting(val problem: String?) : SaveResult
}

/** Where the note went, or null when it could not even be kept. Never throws (except cancellation, which cannot happen here). */
private suspend fun trySave(store: NotesStore, context: NoteContext, draft: NoteDraft, device: NoteDevice?): SaveResult? = try {
    val id = newNoteId()
    val assembled = assembleNote(id, context, draft.route ?: CurrentRoute.name ?: UNKNOWN_ROUTE, draft.text, draft.components, nowMillis(), device)
    if (store.save(assembled.note, assembled.images)) SaveResult.Delivered else SaveResult.Waiting(store.lastProblem)
} catch (e: CancellationException) {
    throw e
} catch (_: Throwable) {
    null
}
