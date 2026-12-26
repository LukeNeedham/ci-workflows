package com.lukeneedham.common.uitest

/** The system font size, for `system.fontSize(...)`: the four steps of Android's own setting. */
public enum class FontSize(internal val scale: String, internal val caption: String) {
    Small("0.85", "Font size small"),
    Default("1.0", "Font size default"),
    Large("1.15", "Font size large"),
    Largest("1.3", "Font size largest"),
}
