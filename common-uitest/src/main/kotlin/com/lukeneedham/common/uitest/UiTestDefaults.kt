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
    internal val demoPause: Duration = 1500.milliseconds

    /** The shortest a demo lasts, from `demoStart` to `demoStop`: the last state stays on screen until then, so a short demo is still readable and ends on the app, not on a closing window. */
    internal val demoMinimum: Duration = 4500.milliseconds
}
