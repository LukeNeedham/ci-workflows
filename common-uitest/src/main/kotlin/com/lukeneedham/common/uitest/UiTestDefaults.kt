package com.lukeneedham.common.uitest

import kotlin.time.Duration
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.seconds

/** The numbers every test shares. A test sets none of them (UIT-10): it waits by asking for what it expects to see. */
public object UiTestDefaults {
    /** How long an action waits for its node to appear. */
    public val timeout: Duration = 10.seconds

    /** The longest `timeout` a test may ask for (UIT-10). */
    public val maxTimeout: Duration = 30.seconds

    /** What the video of a demo lingers after each action, so the result of a tap can be seen. Only inside a `demo { }`. */
    internal val demoPause: Duration = 600.milliseconds
}
