package com.lukeneedham.common.notes

/** One piece of feedback a tester wrote in a debug build. The fields are the contract of `docs/feedback-notes.md`. */
data class Note(
    /** A random lowercase UUID made when the note is created. Sort by [createdAt], never by id. */
    val id: String,
    val appId: String,
    /** Not sent any more: AppHub knows the repo of a note from the app that sent it. Kept, empty, so that the public API does not change. */
    val repo: String = "",
    val prNumber: Int?,
    val branch: String?,
    val build: String,
    val route: String,
    val text: String,
    val components: List<NoteComponent>,
    val createdAt: Long,
    val status: NoteStatus = NoteStatus.Open,
)

enum class NoteStatus { Open, Sent, Done }

/** A component of the app a note is about, read from the unmerged semantics tree. */
data class NoteComponent(
    val index: Int,
    val path: List<String>,
    val role: String?,
    val text: String?,
    val contentDescription: String?,
    val siblingIndex: Int,
    val bounds: NoteBounds,
    /** `c<index>.png`, or null when it could not be captured. */
    val componentImage: String?,
    /** `c<index>-screen.png`, or null. */
    val screenImage: String?,
)

data class NoteBounds(val left: Int, val top: Int, val right: Int, val bottom: Int)

/** What select mode hands over when the tester confirms a component: the component and the PNG bytes of its two screenshots (file names are set when the note is saved). */
class SelectedComponent(
    val component: NoteComponent,
    val componentPng: ByteArray?,
    val screenPng: ByteArray?,
)
