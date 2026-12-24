package com.lukeneedham.common

import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.net.Uri

/** Holds the application context. Content providers are created before `Application.onCreate`. */
internal object AppContext {
    lateinit var app: Context

    /** False until [CommonInitProvider] has run, which it has not in plain JVM unit tests. */
    val isInitialized: Boolean get() = ::app.isInitialized
}

public class CommonInitProvider : ContentProvider() {
    override fun onCreate(): Boolean {
        AppContext.app = requireNotNull(context).applicationContext
        return true
    }

    override fun query(uri: Uri, projection: Array<out String>?, selection: String?, selectionArgs: Array<out String>?, sortOrder: String?): Cursor? = null
    override fun getType(uri: Uri): String? = null
    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int = 0
    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?): Int = 0
}
