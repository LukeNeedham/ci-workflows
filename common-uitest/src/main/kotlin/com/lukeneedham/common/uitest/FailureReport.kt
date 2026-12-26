package com.lukeneedham.common.uitest

import org.junit.rules.TestRule
import org.junit.runner.Description
import org.junit.runners.model.Statement

/** The innermost rule: when the test fails it writes the failure into the log and takes a screenshot while the activity is still on screen. */
internal class FailureReport(
    private val files: UiTestFiles,
    private val log: UiLog,
    private val shell: EmulatorShell,
) : TestRule {
    override fun apply(base: Statement, description: Description): Statement = object : Statement() {
        override fun evaluate() {
            try {
                base.evaluate()
            } catch (failure: Throwable) {
                log.failure(failure.message ?: failure.toString())
                runCatching { shell.device.takeScreenshot(files.screenshot) }
                throw AssertionError("${failure.message}\n--- Device ---\n${DeviceState(shell).describe()}", failure)
            }
        }
    }
}
