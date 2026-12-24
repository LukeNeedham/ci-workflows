package com.lukeneedham.common

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalUriHandler

@Composable
internal actual fun rememberAppHubOpener(): (url: String) -> Unit {
    val uriHandler = LocalUriHandler.current
    return remember(uriHandler) { { url: String -> uriHandler.openUri(url) } }
}
