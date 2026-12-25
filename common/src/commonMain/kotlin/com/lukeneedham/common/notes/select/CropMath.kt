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

/** The longer side of the full screenshot, in pixels. Bigger images are scaled down: the model reads no more of them, and an image costs tokens by its area. */
internal const val ScreenImageMaxEdge = 1280

/** The same for the cropped screenshot of a component. */
internal const val ComponentImageMaxEdge = 768

/** The factor, at most 1, that makes an image of [width] x [height] fit [maxEdge] on its longer side. 1 when it already does. */
internal fun scaleToFit(width: Int, height: Int, maxEdge: Int): Float {
    val longer = maxOf(width, height)
    return if (longer <= maxEdge || longer <= 0) 1f else maxEdge.toFloat() / longer
}

/** [rect] in the pixels of an image scaled by [scale], at least 1 pixel wide and high. */
internal fun NoteBounds.scaled(scale: Float): NoteBounds {
    if (scale == 1f) return this
    val l = (left * scale).toInt()
    val t = (top * scale).toInt()
    return NoteBounds(l, t, maxOf(l + 1, (right * scale).toInt()), maxOf(t + 1, (bottom * scale).toInt()))
}
