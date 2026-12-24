package com.lukeneedham.common.notes.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardCapitalization
import org.jetbrains.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.notes.SelectedComponent
import com.lukeneedham.common.resources.Res
import com.lukeneedham.common.resources.ic_add_component
import com.lukeneedham.common.resources.ic_close
import com.lukeneedham.common.resources.ic_minimize
import com.lukeneedham.common.ui.DebugText
import com.lukeneedham.common.ui.LocalDebugTheme
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.painterResource

/**
 * The inside of the notes bubble: stateless. [headerModifier] goes on the title row, which is where the bubble is dragged by
 * (the text field is not, so it can be used). [requestFocus] puts the cursor in the text field when this is shown, which opens the keyboard.
 */
@Composable
internal fun NotesBubbleContent(
    draft: NoteDraft,
    status: String?,
    saving: Boolean,
    onTextChange: (String) -> Unit,
    onSave: () -> Unit,
    onAddComponent: () -> Unit,
    onRemoveComponent: (Int) -> Unit,
    onCollapse: () -> Unit,
    onClose: () -> Unit,
    onTextFocusChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    headerModifier: Modifier = Modifier,
    requestFocus: Boolean = false,
) {
    val theme = LocalDebugTheme.current
    val focusRequester = remember { FocusRequester() }
    if (requestFocus) {
        LaunchedEffect(Unit) {
            try {
                focusRequester.requestFocus()
            } catch (_: Exception) {
                // The field is not laid out yet; the tester taps it.
            }
        }
    }
    Column(modifier = modifier.padding(bottom = 12.dp)) {
        Row(
            modifier = headerModifier.fillMaxWidth().padding(start = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            DebugText("Note", color = theme.onBackground, fontWeight = FontWeight.Medium, modifier = Modifier.weight(1f))
            HeaderIcon(Res.drawable.ic_minimize, "Collapse the note", onCollapse)
            HeaderIcon(Res.drawable.ic_close, "Hide the note", onClose)
        }
        Column(Modifier.padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            BasicTextField(
                value = draft.text,
                onValueChange = onTextChange,
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(12.dp))
                    .border(BorderStroke(1.dp, theme.outline), RoundedCornerShape(12.dp))
                    .focusRequester(focusRequester)
                    .onFocusChanged { onTextFocusChange(it.isFocused) },
                textStyle = TextStyle(color = theme.onBackground, fontSize = 15.sp, fontFamily = theme.fontFamily),
                cursorBrush = SolidColor(theme.primary),
                minLines = 3,
                maxLines = 6,
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                decorationBox = { field ->
                    Box(Modifier.padding(12.dp)) {
                        if (draft.text.isEmpty()) {
                            DebugText("What did you see?", color = theme.outline, fontSize = 15.sp)
                        }
                        field()
                    }
                },
            )
            if (draft.components.isNotEmpty()) {
                Row(
                    modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    draft.components.forEachIndexed { position, selected ->
                        ComponentChip(selected.component, onRemove = { onRemoveComponent(position) })
                    }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                BubbleButton(
                    label = "Add component",
                    icon = Res.drawable.ic_add_component,
                    onClick = onAddComponent,
                    filled = false,
                    modifier = Modifier.weight(1f),
                )
                BubbleButton(
                    label = if (saving) "Saving" else "Save",
                    icon = null,
                    onClick = onSave,
                    filled = true,
                    enabled = draft.canSave && !saving,
                    modifier = Modifier.weight(1f),
                )
            }
            if (status != null) {
                DebugText(status, color = theme.onBackground, fontSize = 13.sp)
            }
        }
    }
}

@Composable
private fun HeaderIcon(icon: DrawableResource, description: String, onClick: () -> Unit) {
    Box(
        modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp).clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Image(
            painter = painterResource(icon),
            contentDescription = description,
            modifier = Modifier.size(20.dp),
            colorFilter = ColorFilter.tint(LocalDebugTheme.current.onBackground),
        )
    }
}

@Composable
private fun BubbleButton(
    label: String,
    icon: DrawableResource?,
    onClick: () -> Unit,
    filled: Boolean,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val theme = LocalDebugTheme.current
    val content = if (filled) theme.onPrimary else theme.primary
    val shape = RoundedCornerShape(24.dp)
    Row(
        modifier = modifier
            .heightIn(min = 48.dp)
            .alpha(if (enabled) 1f else 0.4f)
            .clip(shape)
            .then(if (filled) Modifier.background(theme.primary) else Modifier.border(BorderStroke(1.dp, theme.primary), shape))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.Center,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) {
            Image(painterResource(icon), contentDescription = null, modifier = Modifier.size(18.dp), colorFilter = ColorFilter.tint(content))
            Box(Modifier.size(4.dp))
        }
        DebugText(label, color = content, fontWeight = FontWeight.Medium, maxLines = 1)
    }
}

private fun previewSelected(index: Int, name: String) = SelectedComponent(sampleComponent(index, name), componentPng = null, screenPng = null)

@Preview
@Composable
private fun Preview() {
    Box(Modifier.background(LocalDebugTheme.current.background)) {
        NotesBubbleContent(
            draft = NoteDraft(
                text = "The Save button does nothing the first time",
                components = listOf(previewSelected(1, "Button 'Save'"), previewSelected(2, "Text 'Title'")),
            ),
            status = "Saved n3",
            saving = false,
            onTextChange = {},
            onSave = {},
            onAddComponent = {},
            onRemoveComponent = {},
            onCollapse = {},
            onClose = {},
            onTextFocusChange = {},
        )
    }
}

@Preview
@Composable
private fun PreviewEmpty() {
    Box(Modifier.background(LocalDebugTheme.current.background)) {
        NotesBubbleContent(
            draft = NoteDraft(),
            status = null,
            saving = false,
            onTextChange = {},
            onSave = {},
            onAddComponent = {},
            onRemoveComponent = {},
            onCollapse = {},
            onClose = {},
            onTextFocusChange = {},
        )
    }
}
