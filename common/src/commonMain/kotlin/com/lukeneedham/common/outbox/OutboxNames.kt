package com.lukeneedham.common.outbox

internal object OutboxNames {
    /** [name] with everything but letters, digits, `.`, `_` and `-` replaced by `_`, so it is safe as part of a file name. */
    fun sanitize(name: String): String = name.map { if (it.isLetterOrDigit() && it.code < 128 || it in "._-") it else '_' }.joinToString("")
}
