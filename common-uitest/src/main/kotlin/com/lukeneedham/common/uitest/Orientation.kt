package com.lukeneedham.common.uitest

/** The orientation of the screen, for `system.orientation(...)`. */
public enum class Orientation(internal val rotation: Int, internal val caption: String) {
    Portrait(0, "Orientation portrait"),
    Landscape(1, "Orientation landscape"),
}
