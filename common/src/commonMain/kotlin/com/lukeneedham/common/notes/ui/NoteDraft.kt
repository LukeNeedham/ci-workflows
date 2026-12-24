package com.lukeneedham.common.notes.ui

import com.lukeneedham.common.notes.SelectedComponent

/** What a note says when the screen is unknown (the app did not call `ReportCurrentRoute`). */
internal const val UNKNOWN_ROUTE = "unknown"

/**
 * The note the tester is writing. Immutable: every change gives the next draft.
 *
 * [route] is the screen the tester was on when the draft became more than empty (the first letter or the first component),
 * not where they are when they press Save: the bubble stays over the app while it navigates.
 */
internal data class NoteDraft(
    val text: String = "",
    val components: List<SelectedComponent> = emptyList(),
    val route: String? = null,
) {
    /** A note needs words; components alone are not a note. */
    val canSave: Boolean get() = text.isNotBlank()

    private val isEmpty: Boolean get() = text.isEmpty() && components.isEmpty()

    fun withText(text: String, currentRoute: String?): NoteDraft = copy(text = text).started(currentRoute)

    fun withComponent(component: SelectedComponent, currentRoute: String?): NoteDraft =
        copy(components = components + component).started(currentRoute)

    fun withoutComponent(position: Int): NoteDraft =
        copy(components = components.filterIndexed { index, _ -> index != position }).started(null)

    private fun started(currentRoute: String?): NoteDraft = when {
        isEmpty -> copy(route = null)
        route == null -> copy(route = currentRoute ?: UNKNOWN_ROUTE)
        else -> this
    }
}
