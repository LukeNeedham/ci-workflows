package com.lukeneedham.common.uitest

import org.junit.rules.TestRule
import org.junit.runner.Description
import org.junit.runners.model.Statement

/**
 * Puts the emulator in the same state before every test (online, default font size, light theme, portrait, no notification over the app) and again after it, also when the
 * test failed, so one test cannot leave something behind for the next.
 */
internal class EmulatorBaseline(private val shell: EmulatorShell) : TestRule {
    override fun apply(base: Statement, description: Description): Statement = object : Statement() {
        override fun evaluate() {
            reset()
            try {
                base.evaluate()
            } finally {
                reset()
            }
        }
    }

    private fun reset() {
        shell.quietNotifications()
        shell.network(Network.Online)
        shell.fontSize(FontSize.Default)
        shell.theme(Theme.Light)
        shell.orientation(Orientation.Portrait)
        shell.device.waitForIdle()
    }
}
