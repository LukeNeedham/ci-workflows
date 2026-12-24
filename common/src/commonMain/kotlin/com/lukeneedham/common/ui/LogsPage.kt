package com.lukeneedham.common.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectDragGesturesAfterLongPress
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.logger.LogEntry
import com.lukeneedham.common.logger.LogLevel
import com.lukeneedham.common.logger.Logger
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_close
import com.lukeneedham.common.resources.ic_copy
import com.lukeneedham.common.resources.ic_delete
import com.lukeneedham.common.resources.ic_refresh
import kotlinx.coroutines.launch

/**
 * The logs saved to disk, newest first. Long press a line and drag to select whole lines (a tap then moves the end of the
 * selection); "Copy" copies the selected lines, or every line shown (after the level filter) when none is selected.
 */
@Composable
public fun LogsPage(onBack: () -> Unit, modifier: Modifier = Modifier) {
    var entries by remember { mutableStateOf(Logger.entries().asReversed()) }
    var minLevel by remember { mutableStateOf(LogLevel.Debug) }
    val shown = entries.filter { it.level >= minLevel }
    val clipboard = LocalClipboardManager.current
    // Selected lines, as indexes into [shown]. The end can be above the start.
    var selectionStart by remember { mutableStateOf<Int?>(null) }
    var selectionEnd by remember { mutableStateOf<Int?>(null) }
    val selected = selectionStart?.let { start ->
        val end = selectionEnd ?: start
        minOf(start, end)..maxOf(start, end)
    }?.takeIf { it.last < shown.size }
    fun clearSelection() {
        selectionStart = null
        selectionEnd = null
    }

    DebugScaffold(
        title = "Logs",
        onBack = onBack,
        modifier = modifier,
        actions = {
            if (selected != null) DebugIconButton(Res.drawable.ic_close, "Deselect", onClick = ::clearSelection)
            DebugIconButton(
                icon = Res.drawable.ic_copy,
                description = if (selected != null) "Copy ${selected.count()} selected lines" else "Copy",
                onClick = {
                    val lines = if (selected != null) shown.slice(selected) else shown
                    clipboard.setText(AnnotatedString(lines.joinToString("\n") { it.format() }))
                },
            )
            DebugIconButton(
                icon = Res.drawable.ic_refresh,
                description = "Refresh",
                onClick = {
                    entries = Logger.entries().asReversed()
                    clearSelection()
                },
            )
            DebugIconButton(
                icon = Res.drawable.ic_delete,
                description = "Clear",
                onClick = {
                    Logger.clear()
                    entries = emptyList()
                    clearSelection()
                },
            )
        },
    ) { padding ->
        Column(modifier = Modifier.fillMaxSize().padding(padding)) {
            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                LogLevel.entries.forEach { level ->
                    DebugChip(
                        label = level.name,
                        selected = minLevel == level,
                        onClick = {
                            minLevel = level
                            clearSelection()
                        },
                    )
                }
            }
            if (shown.isEmpty()) {
                DebugText("No logs", modifier = Modifier.padding(16.dp))
            } else {
                // No SelectionContainer around the LazyColumn: selection over it crashes with "Cannot find value for key N"
                // once the selected items are recycled. Whole lines are selected by gesture instead.
                val theme = LocalDebugTheme.current
                val listState = rememberLazyListState()
                val scope = rememberCoroutineScope()
                var dragging by remember { mutableStateOf(false) }
                val spacingPx = with(LocalDensity.current) { 6.dp.toPx() }
                val edgePx = with(LocalDensity.current) { 56.dp.toPx() }

                /** The index of the line at [y] in the list's own coordinates, the nearest one for a gap or outside the list. */
                fun lineAt(y: Float): Int? {
                    val visible = listState.layoutInfo.visibleItemsInfo
                    return visible.firstOrNull { y < it.offset + it.size + spacingPx / 2 }?.index ?: visible.lastOrNull()?.index
                }

                LazyColumn(
                    state = listState,
                    // Scrolling would take the drag over from the selection once the finger moves.
                    userScrollEnabled = !dragging,
                    modifier = Modifier
                        .pointerInput(Unit) {
                            // A tap starts a selection, or moves the end of the one there is.
                            detectTapGestures { offset ->
                                val line = lineAt(offset.y) ?: return@detectTapGestures
                                if (selectionStart == null) selectionStart = line
                                selectionEnd = line
                            }
                        }
                        .pointerInput(Unit) {
                            detectDragGesturesAfterLongPress(
                                onDragStart = { offset ->
                                    val line = lineAt(offset.y)
                                    selectionStart = line
                                    selectionEnd = line
                                    dragging = line != null
                                },
                                onDragEnd = { dragging = false },
                                onDragCancel = { dragging = false },
                                onDrag = { change, _ ->
                                    change.consume()
                                    val y = change.position.y
                                    lineAt(y)?.let { selectionEnd = it }
                                    // Near the top or bottom edge, keep scrolling so the selection can grow past the screen.
                                    when {
                                        y < edgePx -> scope.launch { listState.scrollBy(-24f) }
                                        y > size.height - edgePx -> scope.launch { listState.scrollBy(24f) }
                                    }
                                },
                            )
                        },
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    itemsIndexed(shown) { index, entry ->
                        val highlight = if (selected != null && index in selected) theme.primary.copy(alpha = 0.2f) else Color.Transparent
                        Box(Modifier.fillMaxWidth().background(highlight)) { LogLine(entry) }
                    }
                }
            }
        }
    }
}

@Composable
private fun LogLine(entry: LogEntry) {
    DebugText(
        text = entry.format(),
        color = entry.level.color(),
        fontSize = 12.sp,
        fontFamily = FontFamily.Monospace,
    )
}

@Composable
private fun LogLevel.color(): Color {
    val theme = LocalDebugTheme.current
    return when (this) {
        LogLevel.Error -> theme.error
        LogLevel.Warning -> theme.warning
        else -> theme.onBackground
    }
}
