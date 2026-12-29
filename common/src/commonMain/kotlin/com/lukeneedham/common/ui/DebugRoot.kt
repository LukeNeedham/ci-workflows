package com.lukeneedham.common.ui

import androidx.compose.runtime.Composable

/**
 * The root of every app: wrap the app's whole UI in this once, inside the app's theme, and nothing else is needed.
 *
 * It does everything the library has to do at the root:
 *  - provides the debug settings and the [theme] of the library's pages, as [ProvideDebugSettings] does (which is
 *    why an app calls this and not that);
 *  - in a debug build ([com.lukeneedham.common.DebugKitConfig.enabled]) that was installed by AppHub, shows what the build is for: the pull request
 *    that it was made from, so it is clear on every page what is being tested, with a way to open it in AppHub (the app's own page where the build is
 *    not of a pull request).
 *
 * A release build, or a debug build that AppHub did not install (run from the IDE, say), shows only [content], with nothing around it.
 *
 * How the debug information is shown is not part of the API and may change. [content] gets the space that is left, so
 * do not assume that it is the whole screen, or that anything is above or over it. Apply the system bars and the
 * keyboard as always (`Scaffold`, `safeDrawingPadding`): the insets that the library takes up are consumed before
 * [content] sees them.
 */
@Composable
public fun DebugRoot(theme: DebugTheme = DebugTheme(), content: @Composable () -> Unit) {
    ProvideDebugSettings(theme = theme) {
        DebugChrome(content)
    }
}
