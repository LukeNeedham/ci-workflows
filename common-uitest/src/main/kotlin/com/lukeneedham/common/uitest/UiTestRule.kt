package com.lukeneedham.common.uitest

import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.rules.RuleChain
import org.junit.rules.TestRule
import org.junit.runner.Description
import org.junit.runners.model.Statement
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
        driver = UiDriver(compose, log, shell, back = ::pressBack)
        return RuleChain.outerRule(UiTestSession(log, files.testName))
            .around(EmulatorBaseline(shell))
            .around(compose)
            .around(FailureReport(files, log, shell))
            .apply(base, description)
    }

    // Handed to the activity's own dispatcher, on its thread: a key event needs a window with the input focus, which a CI emulator does not always give
    private fun pressBack() {
        compose.activityRule.scenario.onActivity { it.onBackPressedDispatcher.onBackPressed() }
    }

    /** The test: the actions, in order, run on the screen. */
    public fun scenario(block: ScenarioScope.() -> Unit) {
        ScenarioScope(checkNotNull(driver) { "UiTestRule must be a @get:Rule of the test class" }).block()
    }
}
