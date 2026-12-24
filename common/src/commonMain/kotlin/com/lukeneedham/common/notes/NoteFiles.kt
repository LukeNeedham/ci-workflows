package com.lukeneedham.common.notes

import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/** `c<index>.png`: the cropped screenshot of one component of a note. The name holds no note id: it is only used inside the note's own directory. */
internal fun componentImageName(index: Int): String = "c$index.png"

/** `c<index>-screen.png`: the full-screen screenshot with that component outlined. */
internal fun screenImageName(index: Int): String = "c$index-screen.png"

/** The name of [component] as the note refers to it (the last part of its path, for example `Button 'Save'`), on one line. */
internal fun componentName(component: NoteComponent): String =
    component.path.lastOrNull()?.replace(Regex("\\s+"), " ")?.trim()?.takeIf { it.isNotEmpty() } ?: "Component ${component.index}"

/** The title of the cropped image of [component], in words a person reads. */
internal fun componentImageTitle(component: NoteComponent): String = componentName(component)

/** The title of the full-screen image of [component]. */
internal fun screenImageTitle(component: NoteComponent): String = "Full screen with ${componentName(component)} highlighted"

/** A new note id: a random lowercase UUID, unique everywhere. Sort notes by `createdAt`, never by id. */
@OptIn(ExperimentalUuidApi::class)
internal fun newNoteId(): String = Uuid.random().toString()

/** [name] with everything but letters, digits, `.`, `_` and `-` replaced by `_`, so it is safe as part of a file name. */
internal fun sanitizeFileName(name: String): String = name.map { if (it.isLetterOrDigit() && it.code < 128 || it in "._-") it else '_' }.joinToString("")

/** Where a note is written: the app it is in and the build it is of, which is the same for every note of a session. */
internal class NoteContext(
    val appId: String,
    val prNumber: Int?,
    val branch: String?,
    val build: String,
)

/** A [Note] ready to be saved, with its PNGs keyed by file name (the names the note's components point to). */
internal class AssembledNote(val note: Note, val images: Map<String, ByteArray>)

/**
 * Builds the [Note] and its files from what the tester gave. The indexes of the components are their position in [selected]
 * (from 1), and the file names are set here, never by select mode: a component with no PNG has no file name.
 */
internal fun assembleNote(
    id: String,
    context: NoteContext,
    route: String,
    text: String,
    selected: List<SelectedComponent>,
    createdAt: Long,
    device: NoteDevice? = null,
): AssembledNote {
    val images = linkedMapOf<String, ByteArray>()
    val components = selected.mapIndexed { position, item ->
        val index = position + 1
        val componentFile = item.componentPng?.let { componentImageName(index).also { name -> images[name] = it } }
        val screenFile = item.screenPng?.let { screenImageName(index).also { name -> images[name] = it } }
        item.component.copy(
            index = index,
            componentImage = componentFile,
            screenImage = screenFile,
            componentImageTitle = componentFile?.let { componentImageTitle(item.component) },
            screenImageTitle = screenFile?.let { screenImageTitle(item.component) },
            screenImageScale = item.screenScale,
            componentImageScale = item.componentScale,
        )
    }
    val note = Note(
        id = id,
        appId = context.appId,
        prNumber = context.prNumber,
        branch = context.branch,
        build = context.build,
        route = route,
        text = text.trim(),
        components = components,
        createdAt = createdAt,
        device = device,
    )
    return AssembledNote(note, images)
}
