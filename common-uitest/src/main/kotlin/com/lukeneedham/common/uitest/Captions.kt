package com.lukeneedham.common.uitest

import com.lukeneedham.common.uitag.StaticTag

/** The caption of an action: its kind and the description of the tag, nothing else (so a caption never shows what was typed). */
internal object Captions {
    fun of(action: String, tag: StaticTag): String = "$action: ${tag.description}"
}
