package com.lukeneedham.common.notes.select

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.layer.GraphicsLayer
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.toSize
import com.lukeneedham.common.notes.NoteBounds
import kotlin.coroutines.cancellation.CancellationException
import kotlin.math.roundToInt

/**
 * Where the pixels of the app come from. `DebugRoot` records the app's content into a graphics layer ([recordForNotes]), which has
 * nothing of the debug bar, the bubble or select mode in it, so a capture never shows them.
 */
internal class NotesCapture {
    internal var layer: GraphicsLayer? = null

    /** Where the recorded content starts, in pixels of the root. */
    internal var originInRoot: Offset = Offset.Zero

    /** The app's content as it is now, or null when nothing is recorded or the platform cannot capture it. */
    suspend fun captureContent(): ImageBitmap? {
        val recorded = layer ?: return null
        return try {
            recorded.toImageBitmap().toSoftwareBitmap()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Throwable) {
            null
        }
    }
}

/**
 * The PNGs of one component, each null when it could not be made, and the scale of each: its pixels over the pixels of the root
 * (1 when it was not scaled down, see [ScreenImageMaxEdge]).
 */
internal class CapturedPngs(
    val componentPng: ByteArray?,
    val screenPng: ByteArray?,
    val screenScale: Float = 1f,
    val componentScale: Float = 1f,
)

internal val LocalNotesCapture = staticCompositionLocalOf<NotesCapture?> { null }

/** Provides a [NotesCapture] to [content]: what `DebugChrome` wraps its whole UI in, so the bubble and select mode can reach it. */
@Composable
internal fun ProvideNotesCapture(content: @Composable () -> Unit) {
    val capture = remember { NotesCapture() }
    CompositionLocalProvider(LocalNotesCapture provides capture, content = content)
}

/** Put this on the box that holds the app's content: it records what that box draws into the [NotesCapture]'s layer and draws it. */
@Composable
internal fun Modifier.recordForNotes(): Modifier {
    val capture = LocalNotesCapture.current ?: return this
    val layer = rememberGraphicsLayer()
    DisposableEffect(capture, layer) {
        capture.layer = layer
        onDispose { if (capture.layer === layer) capture.layer = null }
    }
    return this
        .onGloballyPositioned { capture.originInRoot = it.positionInRoot() }
        .drawWithContent {
            layer.record { this@drawWithContent.drawContent() }
            drawLayer(layer)
        }
}

/**
 * The two PNGs of a component: [bounds] (pixels of the root) cropped out of the app's content, and the whole content with
 * [bounds] outlined in [outline]. Both are scaled down to fit [ScreenImageMaxEdge] and [ComponentImageMaxEdge], the outline is drawn after
 * scaling, and the scales are returned. Never throws: a PNG that cannot be made is null.
 */
internal suspend fun NotesCapture.captureComponent(bounds: NoteBounds, outline: Color, background: Color): CapturedPngs {
    val screen = captureContent() ?: return CapturedPngs(null, null)
    val crop = cropRect(bounds, originInRoot.x.toInt(), originInRoot.y.toInt(), screen.width, screen.height)
    return try {
        // The crop is taken from the full-size capture, so it is as sharp as it can be, and then scaled by itself
        val componentScale = crop?.let { scaleToFit(it.width, it.height, ComponentImageMaxEdge) } ?: 1f
        val screenScale = scaleToFit(screen.width, screen.height, ScreenImageMaxEdge)
        val scaledScreen = screen.scaledBy(screenScale)
        CapturedPngs(
            componentPng = crop?.let { screen.cropped(it).scaledBy(componentScale).toPngBytes() },
            screenPng = scaledScreen.outlined(crop?.scaled(screenScale), outline, background).toPngBytes(),
            screenScale = screenScale,
            componentScale = componentScale,
        )
    } catch (e: CancellationException) {
        throw e
    } catch (e: Throwable) {
        CapturedPngs(null, null)
    }
}

private val CaptureDensity = Density(1f)

private fun ImageBitmap.cropped(rect: NoteBounds): ImageBitmap {
    val out = ImageBitmap(rect.width, rect.height)
    CanvasDrawScope().draw(CaptureDensity, LayoutDirection.Ltr, Canvas(out), IntSize(rect.width, rect.height).toSize()) {
        drawImage(
            image = this@cropped,
            srcOffset = IntOffset(rect.left, rect.top),
            srcSize = IntSize(rect.width, rect.height),
            dstOffset = IntOffset.Zero,
            dstSize = IntSize(rect.width, rect.height),
        )
    }
    return out
}

/** This image at [scale] (at most 1) of its size: itself when it is 1. */
private fun ImageBitmap.scaledBy(scale: Float): ImageBitmap {
    if (scale >= 1f) return this
    val w = maxOf(1, (width * scale).roundToInt())
    val h = maxOf(1, (height * scale).roundToInt())
    val out = ImageBitmap(w, h)
    CanvasDrawScope().draw(CaptureDensity, LayoutDirection.Ltr, Canvas(out), Size(w.toFloat(), h.toFloat())) {
        drawImage(
            image = this@scaledBy,
            srcSize = IntSize(this@scaledBy.width, this@scaledBy.height),
            dstSize = IntSize(w, h),
            filterQuality = FilterQuality.High,
        )
    }
    return out
}

private fun ImageBitmap.outlined(rect: NoteBounds?, outline: Color, background: Color): ImageBitmap {
    val out = ImageBitmap(width, height)
    CanvasDrawScope().draw(CaptureDensity, LayoutDirection.Ltr, Canvas(out), Size(width.toFloat(), height.toFloat())) {
        drawRect(background)
        drawImage(this@outlined)
        if (rect != null) {
            val stroke = outlineStroke(width, height).toFloat()
            // Drawn on the outside edge so that the component itself stays visible
            drawRect(
                color = outline,
                topLeft = Offset(rect.left - stroke / 2, rect.top - stroke / 2),
                size = Size(rect.width + stroke, rect.height + stroke),
                style = Stroke(width = stroke),
            )
        }
    }
    return out
}
