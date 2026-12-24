package com.lukeneedham.common.notes

/** What a failed hand-over to AppHub means for the tester. The exceptions are those of the platform's content resolver, so they are told apart by name and text. */
internal fun describeProblem(e: Throwable): String {
    val name = e::class.simpleName.orEmpty()
    val message = e.message.orEmpty()
    return when {
        name == "SecurityException" ->
            "AppHub refused it: this build was not installed by AppHub, or it lacks the notes permission. Install it again from AppHub ($message)"
        message.contains("provider", ignoreCase = true) && (message.contains("No content", true) || message.contains("Unknown", true) || message.contains("find", true)) ->
            "AppHub's notes provider was not found: install the newest AppHub ($message)"
        else -> "$name: $message"
    }.take(MAX_LENGTH)
}

private const val MAX_LENGTH = 220
