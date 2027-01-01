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

    /** Inside a `demo { }`, how long a component that is shown is left before it is highlighted: what brought it there must be over and drawn in the video. */
    internal val demoSettle: Duration = 700.milliseconds

    /** Inside a `demo { }`, how long the screen is held with the component highlighted, before the action is done. */
    internal val demoHighlight: Duration = 1000.milliseconds

    /** How long the screen is still before `demoStart` (a setup action just before it may still be animating): the clip starts 0.5 s before demoStart and must show a still screen. */
    internal val demoLeadIn: Duration = 700.milliseconds

    /** How long the flash before a demo lasts (a clapperboard for the recording, see `UiLog.flash`): long enough to be several frames of the video. */
    internal val flashDuration: Duration = 200.milliseconds

    /** The colour of the flash: pure magenta, which no app screen is, so that a script finds it by its colour and not by a change. */
    internal const val flashColor: Int = 0xFFFF00FF.toInt()

    /** The shortest a demo lasts, from `demoStart` to `demoStop`: the last state stays on screen until then, so a short demo is still readable and ends on the app, not on a closing window. */
    internal val demoMinimum: Duration = 4500.milliseconds
}
