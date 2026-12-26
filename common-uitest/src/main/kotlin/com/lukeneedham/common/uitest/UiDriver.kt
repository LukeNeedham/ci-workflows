package com.lukeneedham.common.uitest

import androidx.compose.ui.test.ComposeTimeoutException
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.junit4.ComposeTestRule
import androidx.compose.ui.test.onNodeWithTag
import com.lukeneedham.common.uitag.StaticTag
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
    private val windowOrigin: () -> Pair<Int, Int> = { 0 to 0 },
) {
    private val demoTitles = mutableSetOf<String>()
    private var inDemo = false

    /** An action about no component of the app (back), or about a tag that is not looked up (it is gone): logged before it is done. */
    fun action(caption: String, kind: String, tag: String? = null, block: () -> Unit) {
        log.action(caption, kind, tag)
        attempt(caption, block)
        settle()
    }

    /**
     * An action about a component: the time of its log entry is when it was taken, but the entry is written once its node is there, because that is when its
     * bounds are known (the block calls `found` with them, after waiting for the node); when the node never comes, it is written without them.
     */
    fun componentAction(caption: String, kind: String, tag: String?, block: (found: (ScreenBounds?) -> Unit) -> Unit) {
        val takenAt = log.now()
        var written = false
        val write: (ScreenBounds?) -> Unit = { bounds ->
            if (!written) {
                written = true
                log.action(caption, kind, tag, bounds, takenAt)
            }
        }
        try {
            attempt(caption) { block(write) }
        } finally {
            write(null)
        }
        settle()
    }

    /** The bounds of the node with [tag] on the display, or null when it cannot be read. */
    fun locate(tag: StaticTag): ScreenBounds? = runCatching {
        val window = rule.onNodeWithTag(tag.value).fetchSemanticsNode().boundsInWindow
        val (originX, originY) = windowOrigin()
        screenBounds(
            Math.round(window.left) + originX,
            Math.round(window.top) + originY,
            Math.round(window.right) + originX,
            Math.round(window.bottom) + originY,
        )
    }.getOrNull()

    /** Pixels of the display to fractions of it. */
    fun screenBounds(left: Int, top: Int, right: Int, bottom: Int): ScreenBounds? =
        ScreenBounds.of(left, top, right, bottom, shell.device.displayWidth, shell.device.displayHeight)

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
