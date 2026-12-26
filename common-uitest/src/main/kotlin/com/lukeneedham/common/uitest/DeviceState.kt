package com.lukeneedham.common.uitest

/** What the device says about the window that has the focus and the network, added to the message of a failed test, so the log of CI alone tells why (the screenshot is an artifact, which is not always at hand). */
internal class DeviceState(private val shell: EmulatorShell) {
    fun describe(): String = QUERIES.joinToString(" ## ") { (title, command) ->
        "$title: " + runCatching { shell.device.executeShellCommand(command) }.getOrElse { "unknown ($it)" }.lines().joinToString(" ") { it.trim() }
    }

    private companion object {
        val QUERIES = listOf(
            "Focus" to "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'",
            "Resumed" to "dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'",
            "Network" to "dumpsys connectivity | grep -E 'Active default network|mDefaultNetworkRequest' | head -n 3",
        )
    }
}
