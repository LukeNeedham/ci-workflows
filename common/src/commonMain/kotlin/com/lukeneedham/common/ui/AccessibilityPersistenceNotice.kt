package com.lukeneedham.common.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.lukeneedham.common.readAppInfo
import com.lukeneedham.common.accessibility.persistsAcrossUpdates
import com.lukeneedham.common.accessibility.readInstallSource

/**
 * For an app **with an accessibility service**, on its settings page: tells whether the service will stay on across updates, which depends
 * on how the app was installed (`docs/accessibility.md`).
 *
 * - Installed by AppHub or a store (installs through install sessions): a tick, "Accessibility will persist across updates".
 * - Installed any other way (from a file): a warning, "Accessibility will switch off on every update", with the installer, the fix
 *   (update through AppHub) and the exact adb command, with this app's package name written in, that shows who installed it.
 *
 * It does the check itself and shows nothing off Android, so no state is passed in. An app without accessibility services never
 * places it, and the library declares nothing for it. Drawn with the [DebugTheme] of [ProvideDebugSettings].
 */
@Composable
fun AccessibilityPersistenceNotice(modifier: Modifier = Modifier) {
    val source = remember { readInstallSource() } ?: return
    val packageName = remember { readAppInfo()?.id ?: "<package name>" }
    val theme = LocalDebugTheme.current
    val persists = persistsAcrossUpdates(source.installer)
    val accent = if (persists) theme.primary else theme.warning
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(theme.surface)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            DebugText(if (persists) "✓" else "⚠", color = accent, fontSize = 20.sp, fontWeight = FontWeight.Bold)
            DebugText(
                if (persists) "Accessibility will persist across updates" else "Accessibility will switch off on every update",
                color = if (persists) theme.onSurface else accent,
                fontSize = 16.sp,
                fontWeight = FontWeight.Medium,
            )
        }
        val installedBy = source.installer ?: "an unknown installer"
        if (persists) {
            DebugText("Installed by $installedBy, which installs the way an app store does.", color = theme.onSurface)
        } else {
            DebugText(
                "Installed by $installedBy. An app installed from a file is treated as restricted, and Android switches its accessibility " +
                    "service off at every update. Update it through AppHub, which installs the way an app store does, and it stays on.",
                color = theme.onSurface,
            )
            DebugText("To see who installed it, run this on a computer:", color = theme.onSurface)
            DebugText(
                "adb shell pm list packages -i $packageName",
                color = theme.onSurface,
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.Medium,
            )
        }
    }
}
