package com.lukeneedham.common.uitest

import android.graphics.Rect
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
        driver.componentAction(Captions.of("Tap", tag), "tap", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
            driver.rule.onNodeWithTag(tag.value).performClick()
        }
    }

    public fun longPress(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("Long press", tag), "longPress", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
            driver.rule.onNodeWithTag(tag.value).performTouchInput { longClick() }
        }
    }

    public fun typeText(tag: StaticTag, text: String, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("Type in", tag), "type", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
            driver.rule.onNodeWithTag(tag.value).performTextInput(text)
        }
    }

    public fun clearText(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("Clear", tag), "clear", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
            driver.rule.onNodeWithTag(tag.value).performTextClearance()
        }
    }

    /** Scrolls the list [inside] until [item] is composed (`performScrollToNode`), which works for a lazy list too. */
    public fun scrollTo(item: StaticTag, inside: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("Scroll to", item), "scroll", inside.value) { ready ->
            awaitShown(inside, timeout)
            // The step is about the list that is scrolled: the item is not composed yet
            ready { driver.locate(inside) }
            driver.rule.onNodeWithTag(inside.value).performScrollToNode(hasTestTag(item.value))
        }
    }

    public fun swipe(tag: StaticTag, direction: SwipeDirection, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of(direction.caption, tag), "swipe", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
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

    /** Back, given to the activity's own back dispatcher: a key event needs a window that has the input focus, which a CI emulator did not give. */
    public fun goBack() {
        driver.action("Go back", "back") { driver.goBack() }
    }

    /** Waits until the node is on screen. */
    public fun see(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("See", tag), "assert", tag.value) { ready ->
            awaitShown(tag, timeout)
            ready { driver.locate(tag) }
        }
    }

    /** Waits until the node is on screen and its text is exactly [text]. The caption does not say the text. */
    public fun see(tag: StaticTag, text: String, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction(Captions.of("See", tag), "assert", tag.value) { ready ->
            driver.waitFor(timeout, "${tag.value} to show '$text'") {
                driver.exists(hasTestTag(tag.value) and hasText(text))
            }
            ready { driver.locate(tag) }
        }
    }

    /** Waits until there is no such node. */
    public fun seeNot(tag: StaticTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.action(Captions.of("See no", tag), "assert", tag.value) {
            driver.waitFor(timeout, "${tag.value} to be gone") { !driver.exists(hasTestTag(tag.value)) }
        }
    }

    /** A caption of its own in the video, for what no action says. Nothing is done. */
    public fun note(text: String) {
        driver.note(text)
    }

    /** Runs the reusable [routine] here, as if they were written in place. */
    public fun perform(routine: Routine) {
        routine.block(this)
    }

    /** For system or third-party screens with no tag; [ExternalTags] says how to find them and needs a `// lint:ignore UIT-15: reason`. */
    public fun tap(external: ExternalTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction("Tap: ${external.description}", "tap", tag = null) { ready ->
            ExternalTagActions(driver.shell.device).tap(external, timeout) { rect -> ready { boundsOf(rect()) } }
        }
    }

    public fun see(external: ExternalTag, timeout: Duration = UiTestDefaults.timeout) {
        driver.componentAction("See: ${external.description}", "assert", tag = null) { ready ->
            ExternalTagActions(driver.shell.device).see(external, timeout) { rect -> ready { boundsOf(rect()) } }
        }
    }

    /** A node can exist before any of it is on screen: an action waits until it can be seen, as [see] does. */
    private fun awaitShown(tag: StaticTag, timeout: Duration) {
        driver.waitFor(timeout, "${tag.value} to be shown") { isDisplayed(tag) }
    }

    private fun boundsOf(rect: Rect): ScreenBounds? = driver.screenBounds(rect.left, rect.top, rect.right, rect.bottom)

    private fun isDisplayed(tag: StaticTag): Boolean =
        driver.exists(hasTestTag(tag.value)) && runCatching { driver.rule.onNodeWithTag(tag.value).assertIsDisplayed() }.isSuccess
}
