package com.lukeneedham.common.webview

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import com.lukeneedham.common.logger.Logger

/**
 * The `WebViewClient` of every WebView wrapper app (docs/webview-app.md in ci-workflows): it keeps the pages of the site in the app,
 * opens every other link in the browser, blocks ads ([AdBlocker]) and reports how loading went.
 *
 * `webView.webViewClient = AdBlockingWebViewClient(context, "https://example.com/")`
 *
 * @param siteUrl the page the app wraps. Its host, and its subdomains, over https, stay in the app.
 * @param siteCss CSS rules of this site for [AdBlocker.hideAdsScript]: its own ad slots, or a layout that reserves room for them.
 * @param onPageStarted a page starts loading.
 * @param onPageFinished a page has loaded.
 * @param onMainFrameFailed the page itself (not an image or a tracker on it) failed to load; it is logged too.
 * @param onHistoryChanged the history changed: whether Back can go back in the page.
 */
public open class AdBlockingWebViewClient(
    private val context: Context,
    siteUrl: String,
    private val siteCss: String = "",
    private val onPageStarted: () -> Unit = {},
    private val onPageFinished: () -> Unit = {},
    private val onMainFrameFailed: () -> Unit = {},
    private val onHistoryChanged: (canGoBack: Boolean) -> Unit = {},
) : WebViewClient() {

    private val siteHost = Uri.parse(siteUrl).host.orEmpty()
    private val hideAdsScript = AdBlocker.hideAdsScript(siteCss)

    override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
        val uri = request.url
        if (uri.isSite()) return false // stay in the app
        // Everything else (ads, social links, other sites) opens in the browser
        runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            .onFailure { Logger.w("No app can open $uri", it) }
        return true
    }

    override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
        // Answer ad requests with an empty page, so nothing is downloaded or shown
        val host = request.url.host
        return if (host != null && AdBlocker.isAdHost(host)) AdBlocker.emptyResponse() else null
    }

    override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
        onPageStarted()
        view.evaluateJavascript(hideAdsScript, null)
    }

    override fun onPageFinished(view: WebView, url: String?) {
        view.evaluateJavascript(hideAdsScript, null)
        onPageFinished()
    }

    override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
        onHistoryChanged(view.canGoBack())
    }

    override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
        // A failed sub-resource (an image, a tracker) must not replace the page with an error
        if (request.isForMainFrame) {
            Logger.e("The page failed to load: ${error.description} (code ${error.errorCode})")
            onMainFrameFailed()
        }
    }

    private fun Uri.isSite(): Boolean {
        val host = host ?: return false
        return scheme == "https" && (host == siteHost || host.endsWith(".$siteHost"))
    }
}
