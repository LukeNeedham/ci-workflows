package com.lukeneedham.common.notes

import kotlin.math.roundToInt

/** What only the platform knows about the device, each null when it cannot tell. */
internal class PlatformDevice(
    val manufacturer: String?,
    val model: String?,
    val apiLevel: Int?,
    /** True when the system theme is dark. */
    val darkTheme: Boolean?,
    /** A BCP 47 tag. */
    val locale: String?,
)

internal expect fun readPlatformDevice(): PlatformDevice

/**
 * The [NoteDevice] of a screen of [widthPx] x [heightPx] pixels (the root the components' bounds are in) at [densityScale] pixels per dp.
 * Null when the density or the size is not usable, so a note is never held back for it.
 */
internal fun buildNoteDevice(
    widthPx: Int,
    heightPx: Int,
    densityScale: Float,
    fontScale: Float,
    rtl: Boolean,
    platform: PlatformDevice = readPlatformDevice(),
): NoteDevice? {
    if (widthPx <= 0 || heightPx <= 0 || !(densityScale > 0f)) return null
    return NoteDevice(
        densityDpi = (densityScale * 160f).roundToInt(),
        densityScale = densityScale,
        fontScale = fontScale,
        screenWidthPx = widthPx,
        screenHeightPx = heightPx,
        screenWidthDp = (widthPx / densityScale).roundToInt(),
        screenHeightDp = (heightPx / densityScale).roundToInt(),
        orientation = if (widthPx > heightPx) "landscape" else "portrait",
        theme = platform.darkTheme?.let { if (it) "dark" else "light" },
        locale = platform.locale,
        layoutDirection = if (rtl) "rtl" else "ltr",
        manufacturer = platform.manufacturer,
        model = platform.model,
        apiLevel = platform.apiLevel,
    )
}
