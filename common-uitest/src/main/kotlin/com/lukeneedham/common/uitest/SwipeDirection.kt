package com.lukeneedham.common.uitest

/** The way a finger moves for `swipe(tag, direction)`. */
public enum class SwipeDirection(internal val caption: String) {
    Left("Swipe left"),
    Right("Swipe right"),
    Up("Swipe up"),
    Down("Swipe down"),
}
