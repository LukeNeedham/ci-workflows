package com.lukeneedham.common.notes

/** One piece of feedback a tester wrote in a debug build. The fields are the contract of `docs/feedback-notes.md`. */
internal data class Note(
    /** A random lowercase UUID made when the note is created. Sort by [createdAt], never by id. */
    val id: String,
    val appId: String,
    val prNumber: Int?,
    val branch: String?,
    val build: String,
    val route: String,
    val text: String,
    val components: List<NoteComponent>,
    val createdAt: Long,
    val status: NoteStatus = NoteStatus.Open,
    /** The device and screen the note was written on, null for a note made before it was recorded. */
    val device: NoteDevice? = null,
)

internal enum class NoteStatus { Open, Sent, Done }

/**
 * What the tester's device looked like, so that a visual report can be reproduced: the density and sizes to turn pixels into dp, the font scale,
 * theme, language and direction that change a layout, and the device and Android version. Nothing in it identifies the person or the device itself.
 */
internal data class NoteDevice(
    /** Dots per inch of the screen (`densityScale * 160`), for example 420. */
    val densityDpi: Int,
    /** Pixels per dp, for example 2.625. */
    val densityScale: Float,
    /** The user's font size setting, 1.0 by default. */
    val fontScale: Float,
    /** The size of the root the bounds are in, in pixels. */
    val screenWidthPx: Int,
    val screenHeightPx: Int,
    val screenWidthDp: Int,
    val screenHeightDp: Int,
    /** `portrait` or `landscape`. */
    val orientation: String,
    /** The system theme: `light`, `dark`, or null when the platform cannot tell. The app may choose its own. */
    val theme: String?,
    /** A BCP 47 tag such as `en-GB`, or null. */
    val locale: String?,
    /** `ltr` or `rtl`. */
    val layoutDirection: String,
    val manufacturer: String?,
    val model: String?,
    /** The Android API level, or null on other platforms. */
    val apiLevel: Int?,
)

/** A component of the app a note is about, read from the unmerged semantics tree. */
internal data class NoteComponent(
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
    /** The pixels of [screenImage] over the pixels of the root [bounds] are in: 1 when it was not scaled down. */
    val screenImageScale: Float = 1f,
    /** The same for [componentImage]. */
    val componentImageScale: Float = 1f,
    /** What [componentImage] shows, in words a person reads: the component's name as the note refers to it, for example `Button 'Save'`. Null when there is no image. */
    val componentImageTitle: String? = null,
    /** What [screenImage] shows, for example `Full screen with Button 'Save' highlighted`. Null when there is no image. */
    val screenImageTitle: String? = null,
)

internal data class NoteBounds(val left: Int, val top: Int, val right: Int, val bottom: Int)

/** What select mode hands over when the tester confirms a component: the component and the PNG bytes of its two screenshots (file names are set when the note is saved). */
internal class SelectedComponent(
    val component: NoteComponent,
    val componentPng: ByteArray?,
    val screenPng: ByteArray?,
    val screenScale: Float = 1f,
    val componentScale: Float = 1f,
)
