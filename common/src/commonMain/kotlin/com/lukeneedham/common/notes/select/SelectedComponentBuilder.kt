package com.lukeneedham.common.notes.select

import com.lukeneedham.common.notes.NoteComponent

/**
 * The component of a note for [node]. `index` is 0 and the image file names are null: the note's store sets them when the note is saved.
 */
internal fun SelectionTree.toNoteComponent(node: SelectionNode): NoteComponent = NoteComponent(
    index = 0,
    path = path(node),
    role = node.role,
    text = node.text,
    contentDescription = node.contentDescription,
    siblingIndex = siblingIndex(node),
    bounds = node.bounds,
    componentImage = null,
    screenImage = null,
)
