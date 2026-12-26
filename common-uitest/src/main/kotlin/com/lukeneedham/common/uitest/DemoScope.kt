package com.lukeneedham.common.uitest

/** What is inside a `demo("Title") { }`: the actions of a scenario and nothing else, so no `demo` in a demo and no `system`. */
@UiTestDsl
public class DemoScope internal constructor(driver: UiDriver) : ActionScope(driver)
