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
public const val NAV_TRANSITION_MS: Int = 300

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
 *     predictivePopTransitionSpec = navPredictiveBackTransition(),
 * )
 * ```
 *
 * The duration follows the animation speed debug setting ([LocalAnimationSpeed]).
 */
@Composable
public fun <S> navForwardTransition(): AnimatedContentTransitionScope<S>.() -> ContentTransform {
    val ms = LocalAnimationSpeed.current.scale(NAV_TRANSITION_MS)
    return {
        slideInHorizontally(tween(ms)) { it } togetherWith slideOutHorizontally(tween(ms)) { -it / 3 }
    }
}

/** The reverse of [navForwardTransition], for `popTransitionSpec` (`predictivePopTransitionSpec` takes [navPredictiveBackTransition]). */
@Composable
public fun <S> navBackTransition(): AnimatedContentTransitionScope<S>.() -> ContentTransform {
    val ms = LocalAnimationSpeed.current.scale(NAV_TRANSITION_MS)
    return {
        // The page being left slides away on top of the one revealed underneath it
        (slideInHorizontally(tween(ms)) { -it / 3 } togetherWith slideOutHorizontally(tween(ms)) { it })
            .apply { targetContentZIndex = -1f }
    }
}

/**
 * [navBackTransition] for `predictivePopTransitionSpec`, whose lambda also takes the edge the system back gesture
 * started from (`BackEvent.EDGE_LEFT` is 0, `EDGE_RIGHT` is 1). From the left edge the page being left slides away to
 * the right, as on a normal back; from the right edge the slide is mirrored, so the page follows the finger.
 *
 * The gesture only reaches the app when the manifest's `<application>` sets
 * `android:enableOnBackInvokedCallback="true"` (the default when targeting SDK 36 or newer).
 */
@Composable
public fun <S> navPredictiveBackTransition(): AnimatedContentTransitionScope<S>.(Int) -> ContentTransform {
    val ms = LocalAnimationSpeed.current.scale(NAV_TRANSITION_MS)
    return { edge ->
        val fromRight = edge == EDGE_RIGHT
        val sign = if (fromRight) -1 else 1
        (slideInHorizontally(tween(ms)) { -sign * it / 3 } togetherWith slideOutHorizontally(tween(ms)) { sign * it })
            .apply { targetContentZIndex = -1f }
    }
}

private const val EDGE_RIGHT = 1
