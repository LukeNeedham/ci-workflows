package com.lukeneedham.common.notes.ui

import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable

@Composable
internal actual fun NotesBackHandler(onBack: () -> Unit) = BackHandler(onBack = onBack)
