package com.lukeneedham.common.uitest

/** The connection of the emulator, for `system.network(...)`. */
public enum class Network(internal val caption: String) {
    Online("Network online"),
    Offline("Network offline"),
}
