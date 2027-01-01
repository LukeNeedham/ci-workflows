package com.lukeneedham.common.uitest

import android.graphics.Rect
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import kotlin.time.Duration

/** Tapping and waiting for an [ExternalTag] with UiAutomator. */
internal class ExternalTagActions(private val device: UiDevice) {
    /** [onFound] runs once the object is there and before it is tapped, with how to read its bounds on the display. */
    fun tap(external: ExternalTag, timeout: Duration, onFound: (bounds: () -> Rect) -> Unit = {}) {
        val found = find(external, timeout)
        onFound { found.visibleBounds }
        found.click()
    }

    fun see(external: ExternalTag, timeout: Duration, onFound: (bounds: () -> Rect) -> Unit = {}) {
        val found = find(external, timeout)
        onFound { found.visibleBounds }
    }

    private fun find(external: ExternalTag, timeout: Duration) =
        device.wait(Until.findObject(external.selector), timeout.inWholeMilliseconds)
            ?: throw AssertionError("Gave up after $timeout waiting for '${external.description}'")
}
