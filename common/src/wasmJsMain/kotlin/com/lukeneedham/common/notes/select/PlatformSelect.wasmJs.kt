package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.semantics.SemanticsNode

// Select mode is Android only for now: the semantics tree is not reachable from common code here.

@Composable
internal actual fun rememberUnmergedSemanticsRoot(): (() -> SemanticsNode?)? = null

internal actual fun ImageBitmap.toSoftwareBitmap(): ImageBitmap = this

internal actual fun ImageBitmap.toPngBytes(): ByteArray? = null
