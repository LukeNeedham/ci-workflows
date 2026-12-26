package com.lukeneedham.common.uitest

/**
 * What the device says about the window that has the focus and the network, added to the message of a failed test, so the log of CI alone tells why (the
 * screenshot is an artifact, which is not always at hand). A shell command has no pipe here, so the lines are picked in Kotlin.
 */
internal class DeviceState(private val shell: EmulatorShell) {
    fun describe(): String = QUERIES.joinToString(" ## ") { query ->
        val lines = runCatching { shell.device.executeShellCommand(query.command).lines() }.getOrElse { listOf("unknown ($it)") }
        "${query.title}: " + lines.map { it.trim() }.filter { query.pattern.containsMatchIn(it) }.take(query.limit).joinToString(" | ")
    }

    private class Query(val title: String, val command: String, val pattern: Regex, val limit: Int)

    private companion object {
        val QUERIES = listOf(
            Query("Focus", "dumpsys window", Regex("mCurrentFocus|mFocusedApp"), 3),
            Query("Resumed", "dumpsys activity activities", Regex("topResumedActivity"), 1),
            Query("Network", "dumpsys connectivity", Regex("Active default network|CONNECTED|state: "), 6),
            Query("Airplane", "settings get global airplane_mode_on", Regex("."), 1),
        )
    }
}
