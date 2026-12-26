package com.lukeneedham.common.uitest

import android.view.View
import android.view.ViewGroup
import android.view.ViewTreeObserver
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.rules.RuleChain
import org.junit.rules.TestRule
import org.junit.runner.Description
import org.junit.runners.model.Statement
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.reflect.KClass

/**
 * The one rule of a flow test (docs/ui-tests.md): `@get:Rule val ui = UiTestRule(MainActivity::class)`. It starts the activity, puts the emulator in the
 * baseline before the test and back after it (also when it fails), writes the log of the test for the demo video, and takes a screenshot when
 * the test fails. The test is `fun addFlagToFavourites() = ui.scenario { ... }` and imports nothing from the Compose test library.
 */
public class UiTestRule(activity: KClass<out ComponentActivity>) : TestRule {
    private val compose = createAndroidComposeRule(activity.java)
    private var driver: UiDriver? = null

    override fun apply(base: Statement, description: Description): Statement {
        val files = UiTestFiles(description)
        val log = UiLog(files.log)
        val shell = EmulatorShell()
        driver = UiDriver(compose, log, shell, back = ::pressBack, flash = ::showFlash, windowOrigin = ::windowOnScreen)
        return RuleChain.outerRule(UiTestSession(log, files, shell))
            .around(EmulatorBaseline(shell))
            .around(compose)
            .around(FailureReport(files, log, shell))
            .apply(base, description)
    }

    // Handed to the activity's own dispatcher, on its thread: a key event needs a window with the input focus, which a CI emulator does not always give
    private fun pressBack() {
        compose.activityRule.scenario.onActivity { it.onBackPressedDispatcher.onBackPressed() }
    }

    /** Where the window of the activity is on the display: what `boundsInWindow` of a node needs to become display coordinates. */
    private fun windowOnScreen(): Pair<Int, Int> {
        var origin = 0 to 0
        compose.activityRule.scenario.onActivity { activity ->
            val location = IntArray(2)
            activity.window.decorView.getLocationOnScreen(location)
            origin = location[0] to location[1]
        }
        return origin
    }

    /**
     * The flash of the clapperboard: a magenta view over the whole window of the activity for [UiTestDefaults.flashDuration]. Returns the device clock when
     * the view was first drawn (a frame or two before it is on the display, which the stitcher allows for), or null when it could not be drawn: then the
     * demo has no flash and the stitcher falls back to an estimate.
     */
    private fun showFlash(): Long? {
        var drawnAt: Long? = null
        var view: View? = null
        val drawn = CountDownLatch(1)
        compose.activityRule.scenario.onActivity { activity ->
            val overlay = View(activity).apply { setBackgroundColor(UiTestDefaults.flashColor) }
            (activity.window.decorView as ViewGroup).addView(overlay, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
            overlay.viewTreeObserver.addOnDrawListener(object : ViewTreeObserver.OnDrawListener {
                override fun onDraw() {
                    if (drawnAt == null) {
                        drawnAt = System.currentTimeMillis()
                        drawn.countDown()
                    }
                }
            })
            view = overlay
        }
        val seen = drawn.await(2, TimeUnit.SECONDS)
        Thread.sleep(UiTestDefaults.flashDuration.inWholeMilliseconds)
        compose.activityRule.scenario.onActivity { view?.let { v -> (v.parent as? ViewGroup)?.removeView(v) } }
        return if (seen) drawnAt else null
    }

    /** The test: the actions, in order, run on the screen. */
    public fun scenario(block: ScenarioScope.() -> Unit) {
        ScenarioScope(checkNotNull(driver) { "UiTestRule must be a @get:Rule of the test class" }).block()
    }
}
