package com.lukeneedham.common.uitest

import org.junit.rules.TestRule
import org.junit.runner.Description
import org.junit.runners.model.Statement

/** The outermost rule: opens the log of the test with `begin` and closes it with `end`, whatever happens in between. */
internal class UiTestSession(private val log: UiLog, private val files: UiTestFiles, private val shell: EmulatorShell) : TestRule {
    override fun apply(base: Statement, description: Description): Statement = object : Statement() {
        override fun evaluate() {
            log.begin(files.testName, shell.device.displayWidth, shell.device.displayHeight)
            try {
                base.evaluate()
            } finally {
                log.end()
                runCatching { files.export(shell) }
            }
        }
    }
}
