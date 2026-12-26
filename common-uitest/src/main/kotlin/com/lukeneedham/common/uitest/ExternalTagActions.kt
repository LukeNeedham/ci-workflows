package com.lukeneedham.common.uitest

import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import kotlin.time.Duration

/** Tapping and waiting for an [ExternalTag] with UiAutomator. */
internal class ExternalTagActions(private val device: UiDevice) {
    fun tap(external: ExternalTag, timeout: Duration) {
        find(external, timeout).click()
    }

    fun see(external: ExternalTag, timeout: Duration) {
        find(external, timeout)
    }

    private fun find(external: ExternalTag, timeout: Duration) =
        device.wait(Until.findObject(external.selector), timeout.inWholeMilliseconds)
            ?: throw AssertionError("Gave up after $timeout waiting for '${external.description}'")
}
