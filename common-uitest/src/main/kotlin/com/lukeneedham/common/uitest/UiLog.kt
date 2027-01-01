package com.lukeneedham.common.uitest

import org.json.JSONObject
import java.io.File

/**
 * The log of one test: one JSON line per entry, written and closed at once so that a crash loses nothing, with the device clock in `epochMs`
 * (the stitcher cuts the screen recording with it, scripts/stitch_demo.py). Kinds: begin, action, system, note, flash, demoStart, demoStop, failure, end.
 * `begin` also has `screen` (the display in pixels); an `action` has `action` (its kind: tap, longPress, type, clear, scroll, swipe, back, assert) and, when it is about a
 * component, `tag` and `bounds` (fractions of the display) and, in a demo, `highlightEndEpochMs` (the highlight runs from `epochMs` to it), from which the stitcher writes the timeline AppHub draws
 * (docs/ui-tests.md, "The timeline of a clip").
 * `flash` is the clapperboard of the recording: the whole screen shows a magenta flash for `durationMs`, and `epochMs` is the moment it was drawn, so that the
 * stitcher finds the flash in the video and knows the device clock of every frame (scripts/demo_sync.py).
 */
internal class UiLog(val file: File, private val clock: () -> Long = System::currentTimeMillis) {
    init {
        file.parentFile?.mkdirs()
        file.delete()
    }

    fun now(): Long = clock()

    fun write(kind: String, field: String? = null, value: String? = null, epochMs: Long = clock()) {
        val entry = JSONObject().put("kind", kind).put("epochMs", epochMs)
        if (field != null) entry.put(field, value)
        append(entry)
    }

    fun begin(test: String, screenWidth: Int? = null, screenHeight: Int? = null) {
        val entry = JSONObject().put("kind", "begin").put("epochMs", clock()).put("test", test)
        if (screenWidth != null && screenHeight != null) {
            entry.put("screen", JSONObject().put("width", screenWidth).put("height", screenHeight))
        }
        append(entry)
    }

    /** [epochMs] is when the step starts, which can be before the entry is written; [highlightEndMs] is when its highlight ends, just before the action. */
    fun action(caption: String, kind: String, tag: String? = null, bounds: ScreenBounds? = null, epochMs: Long = clock(), highlightEndMs: Long? = null) {
        val entry = JSONObject().put("kind", "action").put("epochMs", epochMs).put("caption", caption).put("action", kind)
        if (tag != null) entry.put("tag", tag)
        if (highlightEndMs != null) entry.put("highlightEndEpochMs", highlightEndMs)
        if (bounds != null) {
            entry.put("bounds", JSONObject().put("left", bounds.left).put("top", bounds.top).put("right", bounds.right).put("bottom", bounds.bottom))
        }
        append(entry)
    }

    fun system(caption: String) = write("system", "caption", caption)

    fun note(caption: String) = write("note", "caption", caption)

    fun flash(drawnAtMs: Long, durationMs: Long) = write("flash", "durationMs", durationMs.toString(), drawnAtMs)

    fun demoStart(title: String) = write("demoStart", "title", title)

    fun demoStop(title: String) = write("demoStop", "title", title)

    fun failure(message: String) = write("failure", "message", message)

    fun end() = write("end")

    private fun append(entry: JSONObject) {
        file.appendText(entry.toString() + "\n")
    }
}
