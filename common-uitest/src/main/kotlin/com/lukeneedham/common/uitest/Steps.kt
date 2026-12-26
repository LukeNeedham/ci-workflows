package com.lukeneedham.common.uitest

/**
 * Reusable setup, written once in an `XFlowSteps` object and used with `steps(...)` in a scenario or a demo:
 *
 *     object FavouritesFlowSteps {
 *         val flagList = Steps { tap(HomePageTags.flagsTab); see(FlagListPageTags.list) }
 *     }
 *
 * A `Steps` block has no `demo` and no `system`: it is part of whatever calls it.
 */
public class Steps(internal val block: ActionScope.() -> Unit)
