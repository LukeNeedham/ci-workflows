package com.lukeneedham.common

import android.content.Intent
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import com.lukeneedham.common.logger.Logger

@Composable
internal actual fun rememberAppHubOpener(): (url: String) -> Unit = remember { ::openInAppHubTask }

/**
 * Starts the link with the application context and `FLAG_ACTIVITY_NEW_TASK`, so AppHub opens in its own task instead of on top of
 * the tested app's task. If AppHub already has a task it is brought to the front and navigated to the link.
 */
internal fun openInAppHubTask(url: String) {
    if (!AppContext.isInitialized) return
    val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { AppContext.app.startActivity(intent) }
        .onFailure { Logger.w("Could not open $url in AppHub", it) }
}
