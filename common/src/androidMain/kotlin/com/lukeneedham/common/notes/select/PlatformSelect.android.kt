package com.lukeneedham.common.notes.select

import android.graphics.Bitmap
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.node.RootForTest
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.SemanticsNode
import java.io.ByteArrayOutputStream

/**
 * `LocalView` is the `AndroidComposeView` of the composition, and that class implements the public `RootForTest`, which has the
 * `SemanticsOwner`. Its `unmergedRootSemanticsNode` is the unmerged tree. (A `Dialog` or `Popup` has a view of its own, so the tree
 * of the window the caller is composed in is the one that is read.)
 */
@Composable
internal actual fun rememberUnmergedSemanticsRoot(): (() -> SemanticsNode?)? {
    val view = LocalView.current
    val root = view as? RootForTest ?: return null
    return { root.semanticsOwner.unmergedRootSemanticsNode }
}

internal actual fun ImageBitmap.toSoftwareBitmap(): ImageBitmap {
    val bitmap = asAndroidBitmap()
    if (bitmap.config != Bitmap.Config.HARDWARE) return this
    return bitmap.copy(Bitmap.Config.ARGB_8888, false)?.asImageBitmap() ?: this
}

internal actual fun ImageBitmap.toPngBytes(): ByteArray? {
    val out = ByteArrayOutputStream()
    return if (asAndroidBitmap().compress(Bitmap.CompressFormat.PNG, 100, out)) out.toByteArray() else null
}
