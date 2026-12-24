package com.lukeneedham.common.wishlist

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okio.IOException
import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/**
 * The wishlist route of AppHub's provider, `content://com.lukeneedham.apphub.notes/wishlist` (`docs/wishlist.md`). The permission and the
 * `<queries>` entry are the notes' (this library's manifest), and the provider lets in only the apps AppHub installed: an app it did not install gets a
 * `SecurityException`, which is reported as an `IOException` here.
 */
internal class AppHubWishlistClient(private val context: Context) : WishlistClient {
    private val uri: Uri = Uri.Builder().scheme("content").authority(WishlistContract.authority).appendPath(WishlistContract.path).build()

    override val available: Boolean
        get() = try {
            // ContentProviderClient is only AutoCloseable from API 24, and the library's minSdk is 23
            val client = context.contentResolver.acquireContentProviderClient(uri)
            client?.release()
            client != null
        } catch (e: SecurityException) {
            false
        }

    @OptIn(ExperimentalUuidApi::class)
    override suspend fun submit(repo: String, title: String, text: String): WishlistRequest = withContext(Dispatchers.IO) {
        val id = Uuid.random().toString()
        val values = ContentValues().apply {
            put(WishlistContract.id, id)
            put(WishlistContract.repo, repo)
            put(WishlistContract.title, title)
            put(WishlistContract.text, text)
            put(WishlistContract.createdAt, System.currentTimeMillis())
        }
        guarded { context.contentResolver.insert(uri, values) } ?: throw IOException("AppHub did not take the request")
        WishlistRequest(id = id, repo = repo, title = title, text = text, status = WishlistRequestStatus.Pending)
    }

    override suspend fun status(id: String): WishlistRequest? = withContext(Dispatchers.IO) {
        val cursor = guarded { context.contentResolver.query(uri, null, "${WishlistContract.id} = ?", arrayOf(id), null) } ?: return@withContext null
        cursor.use {
            if (!it.moveToFirst()) return@withContext null
            WishlistRequest(
                id = id,
                repo = it.string(WishlistContract.repo).orEmpty(),
                title = it.string(WishlistContract.title).orEmpty(),
                text = it.string(WishlistContract.text).orEmpty(),
                status = WishlistContract.statusOf(it.string(WishlistContract.status)),
                fileName = it.string(WishlistContract.fileName),
                error = it.string(WishlistContract.error),
            )
        }
    }

    private fun android.database.Cursor.string(column: String): String? {
        val index = getColumnIndex(column)
        return if (index < 0 || isNull(index)) null else getString(index)
    }

    /** A provider that is not there or that refuses this app is an `IOException`, which the caller can wait out or report. */
    private fun <T> guarded(call: () -> T): T = try {
        call()
    } catch (e: SecurityException) {
        throw IOException("AppHub only takes wishlist requests from the apps it installed", e)
    } catch (e: IllegalArgumentException) {
        throw IOException("AppHub is not installed (or is too old for wishlist requests)", e)
    }
}
