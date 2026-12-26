package com.lukeneedham.common.uitest

/** Keeps a scenario honest: inside a `demo { }` the scenario's own `demo` and `system` are out of reach, and a `Routine` block has neither. */
@DslMarker
public annotation class UiTestDsl
