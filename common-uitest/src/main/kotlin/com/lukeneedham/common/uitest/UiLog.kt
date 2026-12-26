package com.lukeneedham.common.uitest

import org.json.JSONObject
import java.io.File

/**
 * The log of one test: one JSON line per entry, written and closed at once so that a crash loses nothing, with the device clock in `epochMs`
 * (the stitcher cuts the screen recording with it, scripts/stitch_demo.py). Kinds: begin, action, system, note, demoStart, demoStop, failure, end.
 */
internal class UiLog(val file: File, private val clock: () -> Long = System::currentTimeMillis) {
    init {
        file.parentFile?.mkdirs()
        file.delete()
    }

    fun write(kind: String, field: String? = null, value: String? = null) {
        val entry = JSONObject().put("kind", kind).put("epochMs", clock())
        if (field != null) entry.put(field, value)
        file.appendText(entry.toString() + "\n")
    }

    fun begin(test: String) = write("begin", "test", test)

    fun action(caption: String) = write("action", "caption", caption)

    fun system(caption: String) = write("system", "caption", caption)

    fun note(caption: String) = write("note", "caption", caption)

    fun demoStart(title: String) = write("demoStart", "title", title)

    fun demoStop(title: String) = write("demoStop", "title", title)

    fun failure(message: String) = write("failure", "message", message)

    fun end() = write("end")
}
