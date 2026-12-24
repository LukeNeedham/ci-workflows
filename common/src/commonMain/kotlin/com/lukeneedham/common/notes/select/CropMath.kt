package com.lukeneedham.common.notes.select

import com.lukeneedham.common.notes.NoteBounds

/**
 * Where [bounds] (pixels of the root) lie in a captured image whose top left corner is at ([originX], [originY]) of the root and
 * which is [imageWidth] x [imageHeight] pixels: translated, then clamped to the image. Null when nothing of it is in the image.
 */
internal fun cropRect(bounds: NoteBounds, originX: Int, originY: Int, imageWidth: Int, imageHeight: Int): NoteBounds? {
    val rect = NoteBounds(
        left = (bounds.left - originX).coerceIn(0, imageWidth),
        top = (bounds.top - originY).coerceIn(0, imageHeight),
        right = (bounds.right - originX).coerceIn(0, imageWidth),
        bottom = (bounds.bottom - originY).coerceIn(0, imageHeight),
    )
    return rect.takeIf { !it.isEmpty }
}

/** The width of the outline of the selected component in the full screenshot: about 0.5% of the longer side, at least 3 pixels. */
internal fun outlineStroke(imageWidth: Int, imageHeight: Int): Int = maxOf(3, maxOf(imageWidth, imageHeight) / 200)
