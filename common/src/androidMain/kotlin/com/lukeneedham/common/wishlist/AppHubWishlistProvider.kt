package com.lukeneedham.common.wishlist

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okio.IOException

/**
 * The wishlist route of AppHub's provider, `content://com.lukeneedham.apphub.notes/wishlist` (`docs/wishlist.md`). The
 * `<queries>` entry is the notes' (this library's manifest); there is no permission, and the provider lets in only the apps AppHub installed: an app it did not install gets a
 * `SecurityException`, which is reported as an `IOException` here.
 */
internal class AppHubWishlistProvider(private val context: Context) : WishlistRemote {
    private val uri: Uri = Uri.Builder().scheme("content").authority(WishlistContract.authority).appendPath(WishlistContract.path).build()

    /** Hands the request to AppHub. A request with the id of an earlier one is the same request, so a repeat is harmless. Throws an `IOException` when AppHub does not take it. */
    suspend fun insert(draft: WishlistDraft) = withContext(Dispatchers.IO) {
        val values = ContentValues().apply {
            put(WishlistContract.id, draft.id)
            put(WishlistContract.repo, draft.repo)
            put(WishlistContract.title, draft.title)
            put(WishlistContract.text, draft.text)
            put(WishlistContract.createdAt, draft.createdAt)
        }
        guarded { context.contentResolver.insert(uri, values) } ?: throw IOException("AppHub did not take the request")
        Unit
    }

    override suspend fun query(id: String): WishlistRequest? = withContext(Dispatchers.IO) {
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

    /** A provider that is not there or that refuses this app is an `IOException`, which the outbox waits out. */
    private fun <T> guarded(call: () -> T): T = try {
        call()
    } catch (e: SecurityException) {
        throw IOException("AppHub only takes wishlist requests from the apps it installed", e)
    } catch (e: IllegalArgumentException) {
        throw IOException("AppHub is not installed (or is too old for wishlist requests)", e)
    }
}
