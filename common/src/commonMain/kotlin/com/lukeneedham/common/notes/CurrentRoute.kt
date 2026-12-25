package com.lukeneedham.common.notes

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect

/** The name of the screen that is showing, as the screens reported it with [ReportCurrentRoute]. Read when a note is started. */
internal object CurrentRoute {
    var name: String? = null
        private set

    internal fun enter(route: String) {
        name = route
    }

    internal fun leave(route: String) {
        if (name == route) name = null
    }
}

/**
 * Tells the feedback notes which screen this is, so a note says where the tester was (its `route`). Call it once per screen, in the
 * app's `Router`, with the route's name (`ReportCurrentRoute(route::class.simpleName.orEmpty())`). Without it the notes say `unknown`.
 * It draws nothing and does nothing in a release build.
 */
@Composable
public fun ReportCurrentRoute(name: String) {
    DisposableEffect(name) {
        CurrentRoute.enter(name)
        onDispose { CurrentRoute.leave(name) }
    }
}
