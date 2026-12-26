package com.lukeneedham.common.uitest

import androidx.compose.ui.test.ComposeTimeoutException
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.junit4.ComposeTestRule
import kotlin.time.Duration

/**
 * What every action does: log the caption, wait for what it needs, do it, let the screen settle. The one place that touches the Compose test rule.
 * Inside a demo it also lets the result stay on screen for a moment, which is what makes the video readable.
 */
internal class UiDriver(
    val rule: ComposeTestRule,
    val log: UiLog,
    val shell: EmulatorShell,
    private val back: () -> Unit,
    private val flash: () -> Long? = { null },
) {
    private val demoTitles = mutableSetOf<String>()
    private var inDemo = false

    fun action(caption: String, block: () -> Unit) {
        log.action(caption)
        attempt(caption, block)
        settle()
    }

    fun system(caption: String, block: () -> Unit) {
        log.system(caption)
        attempt(caption, block)
        rule.waitForIdle()
        shell.device.waitForIdle()
        settle()
    }

    /** The Back of the system, as the activity gets it. */
    fun goBack() {
        back()
    }

    fun note(caption: String) {
        log.note(caption)
        settle()
    }

    fun demo(title: String, block: () -> Unit) {
        require(demoTitles.add(title)) { "The demo '$title' is used twice in this test: a title is unique in a test" }
        // The clapperboard: a flash of the whole screen, logged with the moment it was drawn, so that the video can be tied to the device clock exactly
        // (scripts/demo_sync.py). Then the screen is still for the lead-in: the clip starts a little before demoStart, after the flash, and shows a still screen.
        rule.waitForIdle()
        flash()?.let { log.flash(it, UiTestDefaults.flashDuration.inWholeMilliseconds) }
        rule.waitForIdle()
        Thread.sleep(UiTestDefaults.demoLeadIn.inWholeMilliseconds)
        log.demoStart(title)
        inDemo = true
        val began = System.nanoTime()
        try {
            block()
        } finally {
            inDemo = false
        }
        // The final state stays on screen until the demo has lasted its minimum: demoStop is the last frame of the clip, and the activity is closed right after it
        val left = UiTestDefaults.demoMinimum.inWholeMilliseconds - (System.nanoTime() - began) / 1_000_000
        if (left > 0) Thread.sleep(left)
        log.demoStop(title)
    }

    /** Waits until [condition] holds, or fails naming what was waited for. */
    fun waitFor(timeout: Duration, what: String, condition: () -> Boolean) {
        try {
            rule.waitUntil(timeout.inWholeMilliseconds, condition)
        } catch (e: ComposeTimeoutException) {
            throw AssertionError("Gave up after $timeout waiting for $what", e)
        }
    }

    fun exists(matcher: SemanticsMatcher): Boolean = rule.onAllNodes(matcher).fetchSemanticsNodes().isNotEmpty()

    private fun attempt(caption: String, block: () -> Unit) {
        try {
            block()
        } catch (e: AssertionError) {
            throw AssertionError("$caption: ${e.message}", e)
        }
    }

    private fun settle() {
        rule.waitForIdle()
        if (inDemo) Thread.sleep(UiTestDefaults.demoPause.inWholeMilliseconds)
    }
}
