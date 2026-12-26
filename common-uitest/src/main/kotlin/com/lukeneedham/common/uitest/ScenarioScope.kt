package com.lukeneedham.common.uitest

/**
 * What a test is: actions, `demo("Title") { }` blocks that are cut out as videos (several in a row are allowed, never nested, titles unique in the
 * test) and `system`, for the state of the emulator.
 */
@UiTestDsl
public class ScenarioScope internal constructor(driver: UiDriver) : ActionScope(driver) {
    public val system: SystemScope = SystemScope(driver)

    public fun demo(title: String, block: DemoScope.() -> Unit) {
        driver.demo(title) { DemoScope(driver).block() }
    }
}
