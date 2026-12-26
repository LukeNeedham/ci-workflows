package com.lukeneedham.common.uitest

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.longClick
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeDown
import androidx.compose.ui.test.swipeLeft
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.test.swipeUp
import com.lukeneedham.common.uitag.StaticTag
import kotlin.time.Duration

/**
 * What a test does on the screen. Each action writes its caption to the log, then does it, waiting up to `timeout` for the node to be there,
 * so a test has no sleeps. The caption is made only from the kind of action and the description of the tag ("Tap: Favourite button").
 */
@UiTestDsl
public open class ActionScope internal constructor(internal val driver: UiDriver) {
    public fun tap(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("Tap", tag)) {
            awaitNode(tag, timeout)
            driver.rule.onNodeWithTag(tag.value).performClick()
        }
    }

    public fun longPress(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("Long press", tag)) {
            awaitNode(tag, timeout)
            driver.rule.onNodeWithTag(tag.value).performTouchInput { longClick() }
        }
    }

    public fun typeText(tag: StaticTag, text: String, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("Type in", tag)) {
            awaitNode(tag, timeout)
            driver.rule.onNodeWithTag(tag.value).performTextInput(text)
        }
    }

    public fun clearText(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("Clear", tag)) {
            awaitNode(tag, timeout)
            driver.rule.onNodeWithTag(tag.value).performTextClearance()
        }
    }

    /** Scrolls the list [inside] until [item] is composed (`performScrollToNode`), which works for a lazy list too. */
    public fun scrollTo(item: StaticTag, inside: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("Scroll to", item)) {
            awaitNode(inside, timeout)
            driver.rule.onNodeWithTag(inside.value).performScrollToNode(hasTestTag(item.value))
        }
    }

    public fun swipe(tag: StaticTag, direction: SwipeDirection, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of(direction.caption, tag)) {
            awaitNode(tag, timeout)
            driver.rule.onNodeWithTag(tag.value).performTouchInput {
                when (direction) {
                    SwipeDirection.Left -> swipeLeft()
                    SwipeDirection.Right -> swipeRight()
                    SwipeDirection.Up -> swipeUp()
                    SwipeDirection.Down -> swipeDown()
                }
            }
        }
    }

    /** The system Back, sent as a key event through UiAutomator: Espresso's `pressBack` waits for a window that has focus, which a CI emulator does not always give. */
    public fun goBack() {
        driver.action("Go back") { driver.shell.device.pressBack() }
    }

    /** Waits until the node is on screen. */
    public fun see(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("See", tag)) {
            driver.waitFor(timeout, "${tag.value} to be shown") { isDisplayed(tag) }
        }
    }

    /** Waits until the node is on screen and its text is exactly [text]. The caption does not say the text. */
    public fun see(tag: StaticTag, text: String, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("See", tag)) {
            driver.waitFor(timeout, "${tag.value} to show '$text'") {
                driver.exists(hasTestTag(tag.value) and hasText(text))
            }
        }
    }

    /** Waits until there is no such node. */
    public fun seeNot(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("See no", tag)) {
            driver.waitFor(timeout, "${tag.value} to be gone") { !driver.exists(hasTestTag(tag.value)) }
        }
    }

    /** A caption of its own in the video, for what no action says. Nothing is done. */
    public fun note(text: String) {
        driver.note(text)
    }

    /** Runs the reusable [steps] here, as if they were written in place. */
    public fun steps(steps: Steps) {
        steps.block(this)
    }

    /** For system or third-party screens with no tag; [ExternalTags] says how to find them and needs a `// lint:ignore UIT-15: reason`. */
    public fun tap(external: ExternalTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action("Tap: ${external.description}") { ExternalTagActions(driver.shell.device).tap(external, timeout) }
    }

    public fun see(external: ExternalTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action("See: ${external.description}") { ExternalTagActions(driver.shell.device).see(external, timeout) }
    }

    private fun awaitNode(tag: StaticTag, timeout: Duration) {
        driver.waitFor(timeout, "${tag.value} to exist") { driver.exists(hasTestTag(tag.value)) }
    }

    private fun isDisplayed(tag: StaticTag): Boolean =
        driver.exists(hasTestTag(tag.value)) && runCatching { driver.rule.onNodeWithTag(tag.value).assertIsDisplayed() }.isSuccess
}
