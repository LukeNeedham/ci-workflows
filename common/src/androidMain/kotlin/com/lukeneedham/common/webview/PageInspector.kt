package com.lukeneedham.common.webview

import android.webkit.JavascriptInterface
import android.webkit.WebView
import com.lukeneedham.common.logger.Logger
import okhttp3.OkHttpClient
import okhttp3.Request
import kotlin.concurrent.thread

/** The name the inspector's bridge has in the page. */
private const val BRIDGE = "AppDevTools"

/** Where the inspector's script comes from, so that no app has to carry its 450 KB. Fetched once, by the app and not by the page. */
private const val ERUDA_URL = "https://cdn.jsdelivr.net/npm/eruda@3.4.1/eruda.js"

/**
 * The Eruda DevTools, for inspecting the DOM of the page on the device. For debug builds only: [WebViewHost] makes one only when it is
 * made with `debug = true`. It adds a bridge to the page, so a release build must never have one.
 *
 * @param onOpenChanged the panel was shown or hidden, including by its own close button.
 */
internal class PageInspector(private val webView: WebView, private val onOpenChanged: (open: Boolean) -> Unit) {

    @Volatile
    private var script: String? = null

    private inner class Bridge {
        @JavascriptInterface
        fun onChanged(open: Boolean) {
            webView.post { onOpenChanged(open) }
        }
    }

    fun install() {
        webView.addJavascriptInterface(Bridge(), BRIDGE)
    }

    /** Opens or closes the inspector over the page, loading it into the page on first use. */
    fun setOpen(open: Boolean) {
        val loaded = script
        when {
            loaded != null -> run(loaded, open)
            !open -> Unit
            else -> thread(name = "page-inspector-download") {
                val source = runCatching {
                    OkHttpClient().newCall(Request.Builder().url(ERUDA_URL).build()).execute().use { response ->
                        check(response.isSuccessful) { "HTTP ${response.code}" }
                        response.body!!.string()
                    }
                }.onFailure { Logger.w("Could not load the page inspector", it) }.getOrNull() ?: return@thread
                script = source
                webView.post { run(source, open = true) }
            }
        }
    }

    private fun run(eruda: String, open: Boolean) {
        val js = "(function () {\n" +
            "if (!window.eruda) {\n$eruda\n}\n" +
            "if (!window.__erudaInit) {\n" +
            "  window.__erudaInit = true;\n" +
            "  eruda.init();\n" +
            // The app controls the inspector, so hide Eruda's own draggable entry button (it lives in a shadow root,
            // which a plain querySelector cannot reach).
            "  eruda.get('entryBtn').hide();\n" +
            "  var host = document.getElementById('eruda');\n" +
            "  if (host && host.shadowRoot) {\n" +
            "    var style = document.createElement('style');\n" +
            "    style.textContent = '.eruda-entry-btn { display: none !important; }';\n" +
            "    host.shadowRoot.appendChild(style);\n" +
            "  }\n" +
            // Tell the app whenever the panel opens or closes, including its own close button.
            "  eruda.get().on('show', function () { window.$BRIDGE.onChanged(true); });\n" +
            "  eruda.get().on('hide', function () { window.$BRIDGE.onChanged(false); });\n" +
            "}\n" +
            "if ($open) eruda.show(); else eruda.hide();\n" +
            "})()"
        webView.evaluateJavascript(js, null)
    }
}
