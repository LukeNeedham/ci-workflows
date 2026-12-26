package com.lukeneedham.common.uitest

/**
 * Reusable setup, written once in an `XFlowRoutines` object and used with `perform(...)` in a scenario or a demo:
 *
 *     object FavouritesFlowRoutines {
 *         val openFlagList = Routine { tap(HomePageTags.flagsTab); see(FlagListPageTags.list) }
 *     }
 *
 * A `Routine` block has no `demo` and no `system`: it is part of whatever calls it.
 */
public class Routine(internal val block: ActionScope.() -> Unit)
