package com.lukeneedham.common.webview

import android.annotation.SuppressLint
import android.webkit.WebSettings
import android.webkit.WebView

/**
 * The settings every WebView wrapper app uses: the page is the app, so it gets its scripts, its storage (saves, logins) and audio without
 * a tap, and nothing else: no file access, no zoom.
 */
@SuppressLint("SetJavaScriptEnabled")
public fun WebView.applyAppSettings() {
    settings.apply {
        javaScriptEnabled = true
        domStorageEnabled = true // localStorage / sessionStorage
        databaseEnabled = true
        mediaPlaybackRequiresUserGesture = false // let audio start without a tap
        cacheMode = WebSettings.LOAD_DEFAULT
        allowFileAccess = false
        allowContentAccess = false
        setSupportZoom(false)
        builtInZoomControls = false
    }
}
