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
     * An action about a component. [block] waits for the node to be on screen, calls `ready` with how to read its bounds, then acts. Inside a demo `ready`
     * lets the screen settle, then holds it still for the highlight: the log entry says when the highlight starts (`epochMs`, also when the step starts) and
     * ends (`highlightEndEpochMs`, just before the action). So a highlight is never drawn before its component is there, nor once the action changes the
     * screen. When the node never comes, the entry is written without either.
     */
    fun componentAction(caption: String, kind: String, tag: String?, block: (ready: (bounds: () -> ScreenBounds?) -> Unit) -> Unit) {
        val takenAt = log.now()
        var written = false
        val ready: (() -> ScreenBounds?) -> Unit = { locate ->
            rule.waitForIdle()
            pause(UiTestDefaults.demoSettle)
            val bounds = locate()
            val shownAt = log.now()
            pause(UiTestDefaults.demoHighlight)
            written = true
            log.action(caption, kind, tag, bounds, shownAt, highlightEndMs = if (inDemo && bounds != null) log.now() else null)
        }
        try {
            attempt(caption) { block(ready) }
        } finally {
            if (!written) log.action(caption, kind, tag, epochMs = takenAt)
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
        pause(UiTestDefaults.demoPause)
    }

    /** Only a demo is recorded, so only a demo waits for the viewer. */
    private fun pause(duration: Duration) {
        if (inDemo) Thread.sleep(duration.inWholeMilliseconds)
    }
}
