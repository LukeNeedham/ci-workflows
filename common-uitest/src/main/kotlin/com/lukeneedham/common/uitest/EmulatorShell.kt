package com.lukeneedham.common.uitest

import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.UiDevice

/** The shell commands that change the emulator's settings, run as the shell user through UiAutomator. Only [EmulatorBaseline] and [SystemScope] use it. */
internal class EmulatorShell {
    val device: UiDevice = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())

    fun run(command: String) {
        device.executeShellCommand(command)
    }

    fun network(network: Network) {
        val state = if (network == Network.Online) "enable" else "disable"
        // Airplane mode is what the system itself does to take every network away, so it is ON when offline (and wifi on with it shows the system
        // notification "Wi-Fi on in airplane mode", over the top of the app in a video); wifi and data are switched too for an image where it does not
        run("cmd connectivity airplane-mode ${if (network == Network.Online) "disable" else "enable"}")
        run("svc wifi $state")
        run("svc data $state")
    }

    /** No notification may cover the app in a test or a video: the shade is closed and the system shows no heads-up notification. */
    fun quietNotifications() {
        run("settings put global heads_up_notifications_enabled 0")
        run("cmd statusbar collapse")
    }

    fun fontSize(size: FontSize) = run("settings put system font_scale ${size.scale}")

    fun theme(theme: Theme) = run("cmd uimode night ${theme.nightMode}")

    fun orientation(orientation: Orientation) {
        run("settings put system accelerometer_rotation 0")
        run("settings put system user_rotation ${orientation.rotation}")
    }
}
