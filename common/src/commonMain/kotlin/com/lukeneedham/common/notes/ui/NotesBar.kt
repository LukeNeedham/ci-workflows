package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.notes.CurrentRoute
import com.lukeneedham.common.notes.select.SelectionInfo
import com.lukeneedham.common.notes.select.rememberUnmergedSemanticsRoot
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_check
import com.lukeneedham.common.resources.ic_chevron_left
import com.lukeneedham.common.resources.ic_chevron_right
import com.lukeneedham.common.resources.ic_close
import com.lukeneedham.common.resources.ic_components
import com.lukeneedham.common.resources.ic_expand_less
import com.lukeneedham.common.resources.ic_expand_more
import com.lukeneedham.common.resources.ic_save
import com.lukeneedham.common.ui.DebugBarIconButton
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.painterResource

/**
 * What the debug bar shows while the tester writes a note or picks a component. Both go inside the bar's row, which keeps the bar's height:
 * nothing here may be taller than it.
 */
@Composable
internal fun RowScope.NotesBarContent(state: NotesHostState, actions: NotesActions) {
    when (state.mode) {
        NotesMode.Normal -> Unit
        NotesMode.Writing -> {
            val focusRequester = remember { FocusRequester() }
            // Only when writing has just started: coming back from select mode does not open the keyboard
            LaunchedEffect(Unit) {
                if (state.focusWanted) {
                    state.focusWanted = false
                    try {
                        focusRequester.requestFocus()
                    } catch (_: Exception) {
                        // The field is not laid out yet; the tester taps it.
                    }
                }
            }
            WritingBar(
                text = state.draft.text,
                canSave = state.draft.canSave && !state.saving,
                onTextChange = {
                    state.status = null
                    state.draft = state.draft.withText(it, CurrentRoute.name)
                },
                onTextFocusChange = { state.textFocused = it },
                onComponents = { if (state.sheetOpen) state.closeSheet() else state.openSheet() },
                onComponentsLongClick = state::startSelecting,
                onSave = actions.save,
                onCancel = state::stopWriting,
                focusRequester = focusRequester,
            )
        }
        NotesMode.Selecting -> {
            val available = rememberUnmergedSemanticsRoot() != null
            SelectingBar(
                available = available,
                info = state.selection.info,
                adding = state.selection.adding,
                onCrumb = state.selection::selectAncestor,
                onParent = state.selection::parent,
                onChild = state.selection::child,
                onPrevious = state.selection::previous,
                onNext = state.selection::next,
                onAdd = actions.addSelection,
                onExit = state::stopSelecting,
            )
        }
    }
}

/** The bar while writing: the text field takes what the buttons leave, and the buttons are only icons. */
@Composable
internal fun RowScope.WritingBar(
    text: String,
    canSave: Boolean,
    onTextChange: (String) -> Unit,
    onTextFocusChange: (Boolean) -> Unit,
    onComponents: () -> Unit,
    onComponentsLongClick: () -> Unit,
    onSave: () -> Unit,
    onCancel: () -> Unit,
    focusRequester: FocusRequester = remember { FocusRequester() },
) {
    val theme = LocalDebugTheme.current
    val shape = RoundedCornerShape(10.dp)
    // Two lines of 13 sp fit in the bar with the field's padding: the text field never makes the bar taller, it scrolls instead
    val textStyle = TextStyle(color = theme.primary, fontSize = 13.sp, lineHeight = 16.sp, fontFamily = theme.fontFamily)
    BasicTextField(
        value = text,
        onValueChange = onTextChange,
        modifier = Modifier
            .weight(1f)
            .fillMaxHeight()
            .padding(start = 8.dp, top = 6.dp, bottom = 6.dp)
            .clip(shape)
            .background(theme.onPrimary)
            .focusRequester(focusRequester)
            .onFocusChanged { onTextFocusChange(it.isFocused) },
        textStyle = textStyle,
        cursorBrush = SolidColor(theme.primary),
        maxLines = 2,
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        decorationBox = { field ->
            Box(Modifier.fillMaxHeight().padding(horizontal = 10.dp), contentAlignment = Alignment.CenterStart) {
                if (text.isEmpty()) {
                    DebugText("What did you see?", color = theme.primary.copy(alpha = 0.6f), fontSize = 13.sp, maxLines = 1)
                }
                field()
            }
        },
    )
    BarButton(Res.drawable.ic_components, "Components of the note. Long press to select a component", onComponents, onLongClick = onComponentsLongClick)
    BarButton(Res.drawable.ic_save, "Save the note", onSave, enabled = canSave)
    BarButton(Res.drawable.ic_close, "Close the note, the draft is kept", onCancel)
}

/** The bar in select mode: what it says, the moves around the tree, and the way out. */
@Composable
internal fun RowScope.SelectingBar(
    available: Boolean,
    info: SelectionInfo?,
    adding: Boolean,
    onCrumb: (Int) -> Unit,
    onParent: () -> Unit,
    onChild: () -> Unit,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onAdd: () -> Unit,
    onExit: () -> Unit,
) {
    val theme = LocalDebugTheme.current
    if (info == null) {
        DebugText(
            text = if (available) "Select component" else "Selecting components is not available on this platform",
            modifier = Modifier.weight(1f).padding(start = 16.dp),
            color = theme.onPrimary,
            fontSize = 14.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
    } else {
        Breadcrumb(info.crumbs, onCrumb, Modifier.weight(1f).padding(start = 12.dp))
        BarButton(Res.drawable.ic_chevron_left, "Previous sibling", onPrevious, enabled = info.canPrevious, compact = true)
        DebugText(
            text = "${info.siblingPosition}/${info.siblingCount}",
            modifier = Modifier
                .widthIn(min = 28.dp)
                .semantics { contentDescription = "Child ${info.siblingPosition} of ${info.siblingCount} in its parent" },
            color = theme.onPrimary,
            fontSize = 12.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
        )
        BarButton(Res.drawable.ic_chevron_right, "Next sibling", onNext, enabled = info.canNext, compact = true)
        BarButton(Res.drawable.ic_expand_less, "Select the parent", onParent, enabled = info.canParent, compact = true)
        BarButton(Res.drawable.ic_expand_more, "Select the first child", onChild, enabled = info.canChild, compact = true)
        BarButton(Res.drawable.ic_check, "Add the selected component to the note", onAdd, enabled = !adding, compact = true)
    }
    BarButton(Res.drawable.ic_close, "Leave select mode", onExit, compact = info != null)
}

/**
 * The path from the root to the selected node, as one row that scrolls (it starts at the end, where the selected node is). Every node of it can be tapped
 * to select that node instead.
 */
@Composable
private fun Breadcrumb(crumbs: List<String>, onCrumb: (Int) -> Unit, modifier: Modifier = Modifier) {
    val theme = LocalDebugTheme.current
    val scroll = rememberScrollState()
    LaunchedEffect(crumbs) { snapshotFlow { scroll.maxValue }.collect { scroll.scrollTo(it) } }
    Row(modifier.horizontalScroll(scroll), verticalAlignment = Alignment.CenterVertically) {
        crumbs.forEachIndexed { depth, name ->
            val isSelected = depth == crumbs.lastIndex
            if (depth > 0) DebugText("\u203A", color = theme.onPrimary.copy(alpha = 0.7f), fontSize = 14.sp, modifier = Modifier.padding(horizontal = 2.dp))
            DebugText(
                text = name,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .then(if (isSelected) Modifier.background(theme.onPrimary) else Modifier.clickable(role = Role.Button) { onCrumb(depth) })
                    .padding(horizontal = 6.dp, vertical = 4.dp),
                color = if (isSelected) theme.primary else theme.onPrimary,
                fontSize = 12.sp,
                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Normal,
                maxLines = 1,
            )
        }
    }
}

@Composable
private fun BarButton(
    icon: DrawableResource,
    description: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    compact: Boolean = false,
    onLongClick: (() -> Unit)? = null,
) {
    DebugBarIconButton(
        glyph = painterResource(icon),
        contentDescription = description,
        onClick = onClick,
        size = if (compact) 36.dp else 48.dp,
        glyphSize = if (compact) 18.dp else 20.dp,
        enabled = enabled,
        onLongClick = onLongClick,
    )
}

@Preview
@Composable
private fun WritingBarPreview() {
    Box(Modifier.background(LocalDebugTheme.current.primary)) {
        Row(Modifier.padding(end = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            WritingBar("The Save button does nothing the first time", true, {}, {}, {}, {}, {}, {})
        }
    }
}

@Preview
@Composable
private fun SelectingBarPreview() {
    Box(Modifier.background(LocalDebugTheme.current.primary)) {
        Row(Modifier.padding(end = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            SelectingBar(
                available = true,
                info = SelectionInfo(listOf("Root", "Column", "Row", "Button 'Save'"), 3, 7, canParent = true, canChild = false, canPrevious = true, canNext = true),
                adding = false,
                onCrumb = {}, onParent = {}, onChild = {}, onPrevious = {}, onNext = {}, onAdd = {}, onExit = {},
            )
        }
    }
}

@Preview
@Composable
private fun SelectingBarNothingPickedPreview() {
    Box(Modifier.background(LocalDebugTheme.current.primary)) {
        Row(Modifier.padding(end = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            SelectingBar(true, null, false, {}, {}, {}, {}, {}, {}, {})
        }
    }
}
