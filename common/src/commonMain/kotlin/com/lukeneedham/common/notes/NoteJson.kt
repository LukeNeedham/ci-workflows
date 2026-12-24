package com.lukeneedham.common.notes

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put

// The JSON of a note, with the field names of docs/feedback-notes.md. The `components` column of the provider is
// `componentsToJson(note.components)`; the local queue keeps whole notes as `noteToJson`.

private val json = Json { ignoreUnknownKeys = true }

private fun String?.orNull() = this?.let(::JsonPrimitive) ?: JsonNull

internal fun componentToJson(component: NoteComponent): JsonObject = buildJsonObject {
    put("index", component.index)
    put("path", JsonArray(component.path.map(::JsonPrimitive)))
    put("role", component.role.orNull())
    put("text", component.text.orNull())
    put("contentDescription", component.contentDescription.orNull())
    put("siblingIndex", component.siblingIndex)
    put(
        "bounds",
        buildJsonObject {
            put("left", component.bounds.left)
            put("top", component.bounds.top)
            put("right", component.bounds.right)
            put("bottom", component.bounds.bottom)
        },
    )
    put("componentImage", component.componentImage.orNull())
    put("screenImage", component.screenImage.orNull())
}

/** The value of the provider's `components` column. */
internal fun componentsToJson(components: List<NoteComponent>): String =
    JsonArray(components.map(::componentToJson)).toString()

private fun JsonObject.string(key: String): String? = (this[key] as? JsonPrimitive)?.contentOrNull

private fun componentFromJson(obj: JsonObject): NoteComponent {
    val bounds = obj.getValue("bounds").jsonObject
    return NoteComponent(
        index = obj.getValue("index").jsonPrimitive.int,
        path = obj.getValue("path").jsonArray.map { it.jsonPrimitive.content },
        role = obj.string("role"),
        text = obj.string("text"),
        contentDescription = obj.string("contentDescription"),
        siblingIndex = obj.getValue("siblingIndex").jsonPrimitive.int,
        bounds = NoteBounds(
            bounds.getValue("left").jsonPrimitive.int,
            bounds.getValue("top").jsonPrimitive.int,
            bounds.getValue("right").jsonPrimitive.int,
            bounds.getValue("bottom").jsonPrimitive.int,
        ),
        componentImage = obj.string("componentImage"),
        screenImage = obj.string("screenImage"),
    )
}

internal fun componentsFromJson(text: String): List<NoteComponent> =
    json.parseToJsonElement(text).jsonArray.map { componentFromJson(it.jsonObject) }

internal fun noteToJson(note: Note): String = buildJsonObject {
    put("id", note.id)
    put("appId", note.appId)
    put("repo", note.repo)
    put("prNumber", note.prNumber?.let(::JsonPrimitive) ?: JsonNull)
    put("branch", note.branch.orNull())
    put("build", note.build)
    put("route", note.route)
    put("text", note.text)
    put("components", JsonArray(note.components.map(::componentToJson)))
    put("createdAt", note.createdAt)
    put("status", note.status.column())
}.toString()

/** Null when [text] is not a note in that shape (a half-written or foreign file). */
internal fun noteFromJson(text: String): Note? = try {
    val obj = json.parseToJsonElement(text).jsonObject
    Note(
        id = obj.getValue("id").jsonPrimitive.content,
        appId = obj.getValue("appId").jsonPrimitive.content,
        repo = obj.getValue("repo").jsonPrimitive.content,
        prNumber = (obj["prNumber"] as? JsonPrimitive)?.intOrNull,
        branch = obj.string("branch"),
        build = obj.getValue("build").jsonPrimitive.content,
        route = obj.getValue("route").jsonPrimitive.content,
        text = obj.getValue("text").jsonPrimitive.content,
        components = obj.getValue("components").jsonArray.map { componentFromJson(it.jsonObject) },
        createdAt = obj.getValue("createdAt").jsonPrimitive.long,
        status = NoteStatus.entries.firstOrNull { it.column() == obj.string("status") } ?: NoteStatus.Open,
    )
} catch (_: Exception) {
    null
}

/** The value of the provider's `status` column: `open`, `sent` or `done`. */
internal fun NoteStatus.column(): String = name.lowercase()
