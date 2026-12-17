package com.lukeneedham.common.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.logger.LogEntry
import com.lukeneedham.common.logger.LogLevel
import com.lukeneedham.common.logger.Logger

/**
 * The logs saved to disk, newest first. Tap a line, then another, to select the lines between; "Copy" copies the selected
 * lines, or every line shown (after the level filter) when none is selected.
 */
@Composable
fun LogsPage(onBack: () -> Unit, modifier: Modifier = Modifier) {
    var entries by remember { mutableStateOf(Logger.entries().asReversed()) }
    var minLevel by remember { mutableStateOf(LogLevel.Debug) }
    val shown = entries.filter { it.level >= minLevel }
    val clipboard = LocalClipboardManager.current
    // Tapped line indexes into [shown]. [selectionEnd] stays null until the second tap.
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
            if (selected != null) DebugTextButton(text = "Deselect", onClick = ::clearSelection)
            DebugTextButton(
                text = if (selected != null) "Copy ${selected.count()}" else "Copy",
                onClick = {
                    val lines = if (selected != null) shown.slice(selected) else shown
                    clipboard.setText(AnnotatedString(lines.joinToString("\n") { it.format() }))
                },
            )
            DebugTextButton(
                text = "Refresh",
                onClick = {
                    entries = Logger.entries().asReversed()
                    clearSelection()
                },
            )
            DebugTextButton(
                text = "Clear",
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
                // once the selected items are recycled. Lines are selected by tapping instead.
                val theme = LocalDebugTheme.current
                LazyColumn(
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    itemsIndexed(shown) { index, entry ->
                        val highlight = if (selected != null && index in selected) theme.primary.copy(alpha = 0.2f) else Color.Transparent
                        Box(
                            Modifier
                                .fillMaxWidth()
                                .background(highlight)
                                .clickable {
                                    if (selectionStart == null || selectionEnd != null) {
                                        selectionStart = index
                                        selectionEnd = null
                                    } else {
                                        selectionEnd = index
                                    }
                                },
                        ) { LogLine(entry) }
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
