package com.lukeneedham.common.uitest

/** The system theme, for `system.theme(...)`. */
public enum class Theme(internal val nightMode: String, internal val caption: String) {
    Light("no", "Theme light"),
    Dark("yes", "Theme dark"),
}
