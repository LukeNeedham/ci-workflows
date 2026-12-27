package com.lukeneedham.common.uitest

/**
 * Where a component is, as fractions (0..1) of the display, in screen coordinates (the recording is the whole display, so they map straight onto the picture).
 * Written to the log with every action about a component (docs/ui-tests.md, "The timeline of a clip").
 */
internal data class ScreenBounds(val left: Double, val top: Double, val right: Double, val bottom: Double) {
    companion object {
        /** The pixels of a component on a display of [width] x [height] pixels, or null when the display has no size. */
        fun of(left: Int, top: Int, right: Int, bottom: Int, width: Int, height: Int): ScreenBounds? {
            if (width <= 0 || height <= 0) return null
            fun fraction(value: Int, of: Int) = (Math.round(value.toDouble() / of * 10_000) / 10_000.0).coerceIn(0.0, 1.0)
            return ScreenBounds(fraction(left, width), fraction(top, height), fraction(right, width), fraction(bottom, height))
        }
    }
}
