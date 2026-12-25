package com.lukeneedham.common.wishlist

import com.lukeneedham.common.outbox.OutboxCodec
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put

/** A request in the [com.lukeneedham.common.outbox.Outbox]: `request.json` in a folder of its id. */
internal object WishlistDraftCodec : OutboxCodec<WishlistDraft> {
    private val json = Json { ignoreUnknownKeys = true }

    override val entryFile: String = "request.json"
    override fun idOf(item: WishlistDraft): String = item.id
    override fun createdAtOf(item: WishlistDraft): Long = item.createdAt

    override fun encode(item: WishlistDraft): String = buildJsonObject {
        put(WishlistContract.id, item.id)
        put(WishlistContract.repo, item.repo)
        put(WishlistContract.title, item.title)
        put(WishlistContract.text, item.text)
        put(WishlistContract.createdAt, item.createdAt)
    }.toString()

    override fun decode(text: String): WishlistDraft? = try {
        val obj = json.parseToJsonElement(text).jsonObject
        WishlistDraft(
            id = obj.getValue(WishlistContract.id).jsonPrimitive.content,
            repo = obj.getValue(WishlistContract.repo).jsonPrimitive.content,
            title = obj.getValue(WishlistContract.title).jsonPrimitive.content,
            text = obj.getValue(WishlistContract.text).jsonPrimitive.content,
            createdAt = obj.getValue(WishlistContract.createdAt).jsonPrimitive.long,
        )
    } catch (_: Exception) {
        null
    }
}
