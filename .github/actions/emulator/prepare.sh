#!/usr/bin/env bash
# Run on the booted emulator, before the tests (.github/actions/emulator): puts the status bar in demo mode, so that every recording shows
# the same clock, a full battery, a full wifi signal and no notification icon, whatever the time and the runner. Nothing here may fail the run:
# a recording with a different status bar is still a recording.
adb shell settings put global sysui_demo_allowed 1 || true
demo() { adb shell am broadcast -a com.android.systemui.demo -e command "$@" >/dev/null || true; }
demo enter
demo clock -e hhmm 1000
demo battery -e level 100 -e plugged false
demo network -e wifi show -e level 4 -e fully true
demo network -e mobile hide
demo notifications -e visible false
demo status -e volume hide -e bluetooth hide -e location hide -e alarm hide -e sync hide -e tty hide -e eri hide -e mute hide -e speakerphone hide

# The screen stays on and unlocked, and no dialog of the system is in the way: a window that has no focus cannot be sent keys
adb shell svc power stayon true || true
adb shell input keyevent KEYCODE_WAKEUP || true
adb shell wm dismiss-keyguard || true
adb shell input keyevent 82 || true
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null || true
adb shell settings put secure show_ime_with_hard_keyboard 0 || true

# No notification may cover the app in a test or a video (the baseline of common-uitest does the same before each test): no heads-up, the shade closed
adb shell settings put global heads_up_notifications_enabled 0 || true
adb shell cmd statusbar collapse || true
