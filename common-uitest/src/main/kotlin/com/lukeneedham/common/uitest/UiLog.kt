package com.lukeneedham.common.uitest

import org.json.JSONObject
import java.io.File

/**
 * The log of one test: one JSON line per entry, written and closed at once so that a crash loses nothing, with the device clock in `epochMs`
 * (the stitcher cuts the screen recording with it, scripts/stitch_demo.py). Kinds: begin, action, system, note, flash, demoStart, demoStop, failure, end.
 * `flash` is the clapperboard of the recording: the whole screen shows a magenta flash for `durationMs`, and `epochMs` is the moment it was drawn, so that the
 * stitcher finds the flash in the video and knows the device clock of every frame (scripts/demo_sync.py).
 */
internal class UiLog(val file: File, private val clock: () -> Long = System::currentTimeMillis) {
    init {
        file.parentFile?.mkdirs()
        file.delete()
    }

    fun write(kind: String, field: String? = null, value: String? = null, epochMs: Long = clock()) {
        val entry = JSONObject().put("kind", kind).put("epochMs", epochMs)
        if (field != null) entry.put(field, value)
        file.appendText(entry.toString() + "\n")
    }

    fun begin(test: String) = write("begin", "test", test)

    fun action(caption: String) = write("action", "caption", caption)

    fun system(caption: String) = write("system", "caption", caption)

    fun note(caption: String) = write("note", "caption", caption)

    fun flash(drawnAtMs: Long, durationMs: Long) = write("flash", "durationMs", durationMs.toString(), drawnAtMs)

    fun demoStart(title: String) = write("demoStart", "title", title)

    fun demoStop(title: String) = write("demoStop", "title", title)

    fun failure(message: String) = write("failure", "message", message)

    fun end() = write("end")
}
