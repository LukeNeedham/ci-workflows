package com.lukeneedham.common.webview

import android.app.Application
import android.content.Context
import android.content.MutableContextWrapper
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.WebView
import android.widget.FrameLayout
import com.lukeneedham.common.logger.Logger

/** What a [WebViewHost] reports. */
public data class WebViewHostState(
    /** The page failed to load: the retry screen is shown. */
    val errorShown: Boolean = false,
    /** Back can go back in the page's history. */
    val canGoBack: Boolean = false,
    /** The debug inspector is open over the page. */
    val inspectorOpen: Boolean = false,
)

/**
 * The WebView of a wrapper app, with everything every wrapper needs (docs/webview-app.md in ci-workflows): the standard settings
 * ([applyAppSettings]), the [AdBlockingWebViewClient], a retry screen when the page does not load, Back through the page's history,
 * cookies kept, and (in debug builds) the inspector. [view] is what the app draws; the app owns what is around it.
 *
 * The WebView is made with a [MutableContextWrapper] whose base is the application, so it never keeps an activity alive: [attach] puts the
 * activity there while the view is drawn (dialogs the page opens belong to it), [detach] takes it out again. A host may outlive its
 * activity (in a view model) so that the page keeps running; call [destroy] when it is finished with.
 *
 * ```
 * val host = WebViewHost(application, "https://example.com/", siteCss, backgroundColor, "Could not load the page", "Retry")
 * host.attach(activity); setContentView(host.view); host.start()
 * ```
 *
 * @param siteUrl the page the app wraps, see [AdBlockingWebViewClient].
 * @param debug a debug build: the page can be inspected ([toggleInspector], and Chrome's remote debugging). Never for a release build.
 * @param onStateChanged [state] changed. Called on the main thread.
 */
public class WebViewHost(
    private val application: Application,
    private val siteUrl: String,
    siteCss: String,
    public val backgroundColor: Int,
    errorTitle: String,
    retryLabel: String,
    textColor: Int = Color.BLACK,
    buttonColor: Int = Color.BLACK,
    buttonTextColor: Int = Color.WHITE,
    public val debug: Boolean = false,
    onStateChanged: (WebViewHostState) -> Unit = {},
) {
    /** Called, on the main thread, when [state] changed. [WebViewScreen] sets it. */
    public var onStateChanged: (WebViewHostState) -> Unit = onStateChanged

    public var state: WebViewHostState = WebViewHostState()
        private set

    private val webViewContext = MutableContextWrapper(application)

    /** Set when the main page fails to load, so the error screen is not hidden by a later partial load. */
    private var mainFrameFailed = false

    public val webView: WebView = WebView(webViewContext)

    private val errorView = WebViewErrorView(
        context = webViewContext,
        title = errorTitle,
        retryLabel = retryLabel,
        onRetry = ::retry,
        background = backgroundColor,
        textColor = textColor,
        buttonColor = buttonColor,
        buttonTextColor = buttonTextColor,
    ).apply { visibility = View.GONE }

    private val inspector: PageInspector? = if (debug) PageInspector(webView) { open -> update { copy(inspectorOpen = open) } } else null

    /** The WebView with the retry screen over it. Give it the room the app wants it to have: it fills it. */
    public val view: ViewGroup = FrameLayout(webViewContext).apply {
        setBackgroundColor(backgroundColor)
        addView(webView, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        addView(errorView)
    }

    init {
        webView.setBackgroundColor(backgroundColor)
        webView.applyAppSettings()
        webView.webViewClient = AdBlockingWebViewClient(
            context = application,
            siteUrl = siteUrl,
            siteCss = siteCss,
            onPageStarted = { mainFrameFailed = false },
            onPageFinished = { if (!mainFrameFailed) update { copy(errorShown = false) } },
            onMainFrameFailed = {
                mainFrameFailed = true
                update { copy(errorShown = true) }
            },
            onHistoryChanged = { canGoBack -> update { copy(canGoBack = canGoBack) } },
        )
        if (debug) {
            WebView.setWebContentsDebuggingEnabled(true)
            inspector?.install()
        }
        CookieManager.getInstance().setAcceptCookie(true)
    }

    /** Loads the page, or puts it back as it was in [savedState] (from [saveState]). */
    public fun start(savedState: Bundle? = null) {
        if (savedState != null && webView.restoreState(savedState) != null) return
        Logger.i("Loading $siteUrl")
        webView.loadUrl(siteUrl)
    }

    public fun saveState(outState: Bundle) {
        webView.saveState(outState)
    }

    /** The view is drawn in [context]: dialogs and the like the page opens belong to it. */
    public fun attach(context: Context) {
        webViewContext.baseContext = context
    }

    /** The view is no longer drawn. */
    public fun detach() {
        webViewContext.baseContext = application
    }

    /** The screen is visible again. */
    public fun onResume() {
        webView.onResume()
    }

    /** The screen is not visible: the page pauses and its cookies are saved, in case the process is killed. */
    public fun onPause() {
        webView.onPause()
        CookieManager.getInstance().flush()
    }

    /** Back in the page's history. Whether it did: false when the page is at its first screen, so that Back can leave the app. */
    public fun goBack(): Boolean {
        if (!webView.canGoBack()) return false
        webView.goBack()
        return true
    }

    /** What Back does: closes the inspector, then goes back in the page. Whether it did anything. */
    public fun handleBack(): Boolean {
        if (state.inspectorOpen) {
            closeInspector()
            return true
        }
        return goBack()
    }

    public fun retry() {
        mainFrameFailed = false
        update { copy(errorShown = false) }
        if (webView.url == null) webView.loadUrl(siteUrl) else webView.reload()
    }

    /** Opens or closes the inspector. Does nothing in a release build. */
    public fun toggleInspector() {
        inspector?.setOpen(!state.inspectorOpen)
    }

    public fun closeInspector() {
        inspector?.setOpen(false)
    }

    /** Describes the bottom of the page in a dialog ([LayoutReport]). Debug builds only. */
    public fun showLayoutReport(context: Context, selectors: List<String> = emptyList(), extraScript: String = "[]") {
        LayoutReport.show(context, webView, selectors, extraScript)
    }

    /** Takes the view out of its parent and destroys the WebView. */
    public fun destroy() {
        (view.parent as? ViewGroup)?.removeView(view)
        webView.destroy()
    }

    private fun update(change: WebViewHostState.() -> WebViewHostState) {
        val next = state.change()
        if (next == state) return
        state = next
        errorView.visibility = if (next.errorShown) View.VISIBLE else View.GONE
        onStateChanged(next)
    }
}
