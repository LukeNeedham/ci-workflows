package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.semantics.SemanticsNode

// What select mode needs from the platform. Only Android implements it: on the other targets select mode says it is not available.

/**
 * Reads the root of the UNMERGED semantics tree of the composition this is called in, fresh on every call. Null when the
 * platform cannot give it.
 */
@Composable
internal expect fun rememberUnmergedSemanticsRoot(): (() -> SemanticsNode?)?

/** A copy that can be drawn into a canvas and read: on Android 9+ a graphics layer is captured as a hardware bitmap, which cannot be. */
internal expect fun ImageBitmap.toSoftwareBitmap(): ImageBitmap

/** The PNG file of the image, or null when it cannot be encoded. */
internal expect fun ImageBitmap.toPngBytes(): ByteArray?
