package com.lukeneedham.common.uitest

/**
 * The state of the emulator, changed from the test with shell commands. Only in a scenario, never in `Routine`. Font size, theme and orientation
 * recreate the activity, so each call waits until the UI is idle again. A test is reset to the baseline before and after (online, default
 * font size, light, portrait), so it never has to undo what it did.
 */
@UiTestDsl
public class SystemScope internal constructor(private val driver: UiDriver) {
    public fun network(network: Network) {
        driver.system("System: ${network.caption}") { driver.shell.network(network) }
    }

    public fun fontSize(size: FontSize) {
        driver.system("System: ${size.caption}") { driver.shell.fontSize(size) }
    }

    public fun theme(theme: Theme) {
        driver.system("System: ${theme.caption}") { driver.shell.theme(theme) }
    }

    public fun orientation(orientation: Orientation) {
        driver.system("System: ${orientation.caption}") { driver.shell.orientation(orientation) }
    }
}
