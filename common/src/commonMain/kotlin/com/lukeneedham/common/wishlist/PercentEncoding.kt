package com.lukeneedham.common.wishlist

/** Percent-encoding of a URL query value, in plain Kotlin because `java.net.URLEncoder` does not exist on iOS and the web. */
internal object PercentEncoding {
    private const val hex = "0123456789ABCDEF"

    /** Every byte of the UTF-8 form of [value] that is not unreserved (letters, digits, `-`, `_`, `.`, `~`) as `%XX`; a space is `%20`. */
    fun encode(value: String): String = buildString {
        for (byte in value.encodeToByteArray()) {
            val code = byte.toInt() and 0xFF
            val char = code.toChar()
            if (char in 'a'..'z' || char in 'A'..'Z' || char in '0'..'9' || char == '-' || char == '_' || char == '.' || char == '~') {
                append(char)
            } else {
                append('%').append(hex[code shr 4]).append(hex[code and 0x0F])
            }
        }
    }
}
