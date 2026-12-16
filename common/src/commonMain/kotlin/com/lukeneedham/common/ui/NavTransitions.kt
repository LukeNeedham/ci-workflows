package com.lukeneedham.common.ui

import androidx.compose.animation.AnimatedContentTransitionScope
import androidx.compose.animation.ContentTransform
import androidx.compose.animation.core.tween
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.runtime.Composable
import com.lukeneedham.common.debug.scale

/** How long a page transition takes at 1x animation speed. */
const val NAV_TRANSITION_MS = 300

/**
 * The page transition of every app: a new page slides in from the right while the old one moves a third of the
 * width to the left, and back is the reverse. Never a fade.
 *
 * Pass it to the `NavDisplay` of `AppNavigation`; the scope type is inferred, so the library needs no navigation
 * dependency:
 *
 * ```
 * NavDisplay(
 *     ...,
 *     transitionSpec = navForwardTransition(),
 *     popTransitionSpec = navBackTransition(),
 *     predictivePopTransitionSpec = navBackTransition(),
 * )
 * ```
 *
 * The duration follows the animation speed debug setting ([LocalAnimationSpeed]).
 */
@Composable
fun <S> navForwardTransition(): AnimatedContentTransitionScope<S>.() -> ContentTransform {
    val ms = LocalAnimationSpeed.current.scale(NAV_TRANSITION_MS)
    return {
        slideInHorizontally(tween(ms)) { it } togetherWith slideOutHorizontally(tween(ms)) { -it / 3 }
    }
}

/** The reverse of [navForwardTransition], for `popTransitionSpec` and `predictivePopTransitionSpec`. */
@Composable
fun <S> navBackTransition(): AnimatedContentTransitionScope<S>.() -> ContentTransform {
    val ms = LocalAnimationSpeed.current.scale(NAV_TRANSITION_MS)
    return {
        // The page being left slides away on top of the one revealed underneath it
        (slideInHorizontally(tween(ms)) { -it / 3 } togetherWith slideOutHorizontally(tween(ms)) { it })
            .apply { targetContentZIndex = -1f }
    }
}
