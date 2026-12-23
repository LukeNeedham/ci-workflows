package com.lukeneedham.common.webview

import android.content.Context
import android.content.ContextWrapper
import android.view.ViewGroup
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.lukeneedham.common.ui.CrashesPage
import com.lukeneedham.common.ui.DebugButton
import com.lukeneedham.common.ui.DebugPage
import com.lukeneedham.common.ui.DebugTheme
import com.lukeneedham.common.ui.LogsPage
import com.lukeneedham.common.ui.NetworkPage
import com.lukeneedham.common.ui.ProvideDebugSettings

private enum class DebugRoute { Debug, Logs, Crashes, Network }

/**
 * The whole screen of a WebView wrapper app that is drawn with Compose (docs/webview-app.md in ci-workflows): the [host]'s page filling
 * the screen clear of the system bars and the keyboard, and, **in debug builds only** (`WebViewHost(debug = true)`), a button over the
 * page. The button opens a sheet with the library's debug pages (the logs, the crashes and the network calls, through [DebugPage]), the
 * page inspector and the layout report. Release builds draw the page and nothing else.
 *
 * **The button is the app's**: its look, size, icon and position are whatever [debugButton] draws. The library only decides what a click
 * does, and passes it as `onClick`. Without a [debugButton] the library draws [DebugGear] in the top left corner.
 *
 * The page keeps running under the debug pages: they are drawn over it, not instead of it. Back closes what is on top first (the sheet,
 * the debug pages, the inspector), then goes back in the page's history, then leaves the app. The activity must be a `ComponentActivity`.
 *
 * ```
 * setContent { WebViewScreen(host) }
 *
 * // A button of the app's own, in the page's header
 * setContent {
 *     WebViewScreen(host, debugButton = { onClick ->
 *         MyDebugButton(onClick, Modifier.align(Alignment.TopEnd).padding(end = 100.dp, top = 8.dp))
 *     })
 * }
 * ```
 *
 * @param theme what the debug pages and the sheet look like ([ProvideDebugSettings]).
 * @param layoutSelectors, layoutScript what the layout report adds for this site, see [LayoutReport].
 * @param debugButton draws the debug button, in debug builds only. It runs in the [BoxScope] over the page (clear of the system bars), so
 * `Modifier.align(...)` and padding place it; `onClick` opens the debug sheet and is all the library decides. Make the button
 * [clickable] with `onClick`, and give it the [Role.Button].
 */
@Composable
fun WebViewScreen(
    host: WebViewHost,
    modifier: Modifier = Modifier,
    theme: DebugTheme = DebugTheme(),
    layoutSelectors: List<String> = emptyList(),
    layoutScript: String = "[]",
    debugButton: @Composable BoxScope.(onClick: () -> Unit) -> Unit = { onClick ->
        DebugGear(onClick, Modifier.align(Alignment.TopStart).padding(start = 16.dp, top = 16.dp))
    },
) {
    val context = LocalContext.current
    var state by remember(host) { mutableStateOf(host.state) }
    var sheetOpen by remember { mutableStateOf(false) }
    var routes by remember { mutableStateOf(emptyList<DebugRoute>()) }

    DisposableEffect(host) {
        val previous = host.onStateChanged
        host.onStateChanged = { new ->
            state = new
            previous(new)
        }
        state = host.state
        onDispose { host.onStateChanged = previous }
    }
    // The view is in this activity while the screen is drawn, and the page follows the activity's lifecycle
    DisposableEffect(host, context) {
        host.attach(context)
        val lifecycle = context.findComponentActivity()?.lifecycle
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> host.onResume()
                Lifecycle.Event.ON_PAUSE -> host.onPause()
                else -> Unit
            }
        }
        lifecycle?.addObserver(observer)
        onDispose {
            lifecycle?.removeObserver(observer)
            host.detach()
        }
    }
    BackHandler(enabled = sheetOpen || routes.isNotEmpty() || state.inspectorOpen || state.canGoBack) {
        when {
            sheetOpen -> sheetOpen = false
            routes.isNotEmpty() -> routes = routes.dropLast(1)
            else -> host.handleBack()
        }
    }

    ProvideDebugSettings(theme = theme) {
        Box(
            modifier = modifier
                .fillMaxSize()
                .background(Color(host.backgroundColor))
                // Keep the page clear of the (visible) system bars and the keyboard
                .safeDrawingPadding(),
        ) {
            AndroidView(
                // The view outlives this composition, so it may still belong to the previous AndroidView
                factory = {
                    (host.view.parent as? ViewGroup)?.removeView(host.view)
                    host.view
                },
                modifier = Modifier.fillMaxSize(),
                onRelease = { (it.parent as? ViewGroup)?.removeView(it) },
            )
            if (host.debug) {
                debugButton { sheetOpen = true }
                if (sheetOpen) {
                    DebugSheet(
                        inspectorOpen = state.inspectorOpen,
                        onDismiss = { sheetOpen = false },
                        onOpenDebug = {
                            sheetOpen = false
                            routes = listOf(DebugRoute.Debug)
                        },
                        onToggleInspector = {
                            sheetOpen = false
                            host.toggleInspector()
                        },
                        onShowLayoutReport = {
                            sheetOpen = false
                            host.showLayoutReport(context, layoutSelectors, layoutScript)
                        },
                    )
                }
            }
        }
        // Over the page and its padding: the debug pages draw their own background and handle the insets themselves
        val route = routes.lastOrNull()
        if (route != null) {
            val onBack = { routes = routes.dropLast(1) }
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    // Swallow touches meant for the page underneath
                    .clickable(interactionSource = null, indication = null) {},
            ) {
                when (route) {
                    DebugRoute.Debug -> DebugPage(
                        onBack = onBack,
                        onOpenLogs = { routes = routes + DebugRoute.Logs },
                        onOpenCrashes = { routes = routes + DebugRoute.Crashes },
                        onOpenNetwork = { routes = routes + DebugRoute.Network },
                    )
                    DebugRoute.Logs -> LogsPage(onBack = onBack)
                    DebugRoute.Crashes -> CrashesPage(onBack = onBack)
                    DebugRoute.Network -> NetworkPage(onBack = onBack)
                }
            }
        }
    }
}

/**
 * The library's default debug button: a small translucent gear, so it hides little of the page. An app that wants another look uses
 * this as a starting point, or draws its own in `WebViewScreen(debugButton = ...)`; only the `onClick` is the library's.
 */
@Composable
fun DebugGear(onClick: () -> Unit, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .size(width = 40.dp, height = 32.dp)
            .clip(RoundedCornerShape(6.dp))
            .background(Color.Black.copy(alpha = 0.45f))
            .clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        BasicText("⚙", style = TextStyle(color = Color.White.copy(alpha = 0.9f), fontSize = 18.sp))
    }
}

/** The sheet over the page, from the bottom, with the debug entries. Tapping outside it closes it. */
@Composable
private fun DebugSheet(
    inspectorOpen: Boolean,
    onDismiss: () -> Unit,
    onOpenDebug: () -> Unit,
    onToggleInspector: () -> Unit,
    onShowLayoutReport: () -> Unit,
) {
    val theme = com.lukeneedham.common.ui.LocalDebugTheme.current
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.5f))
            .clickable(interactionSource = null, indication = null, onClick = onDismiss),
        contentAlignment = Alignment.BottomCenter,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp))
                .background(theme.background)
                // Taps on the sheet itself must not dismiss it
                .clickable(interactionSource = null, indication = null) {}
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            SheetText("Debug", theme.onBackground, fontSize = 20, bold = true)
            DebugButton(onClick = onOpenDebug, modifier = Modifier.fillMaxWidth())
            SheetRow(
                title = if (inspectorOpen) "Hide the inspector" else "Show the inspector",
                detail = "The page's DOM, console and network (Eruda). Needs a connection the first time.",
                onClick = onToggleInspector,
            )
            SheetRow(
                title = "Layout report",
                detail = "What sits at the bottom of the page and every fixed element, to copy.",
                onClick = onShowLayoutReport,
            )
        }
    }
}

@Composable
private fun SheetRow(title: String, detail: String, onClick: () -> Unit) {
    val theme = com.lukeneedham.common.ui.LocalDebugTheme.current
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(theme.surface)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 20.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        SheetText(title, theme.onSurface, fontSize = 16, bold = true)
        SheetText(detail, theme.onSurface.copy(alpha = 0.7f), fontSize = 13, bold = false)
    }
}

@Composable
private fun SheetText(text: String, color: Color, fontSize: Int, bold: Boolean) {
    val theme = com.lukeneedham.common.ui.LocalDebugTheme.current
    BasicText(
        text = text,
        style = TextStyle(
            color = color,
            fontFamily = theme.fontFamily,
            fontSize = fontSize.sp,
            fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
        ),
    )
}

private fun Context.findComponentActivity(): ComponentActivity? {
    var current: Context? = this
    while (current is ContextWrapper) {
        if (current is ComponentActivity) return current
        current = current.baseContext
    }
    return null
}
