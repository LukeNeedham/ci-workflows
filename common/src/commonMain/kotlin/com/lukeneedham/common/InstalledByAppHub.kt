package com.lukeneedham.common

/**
 * Whether this app was installed by AppHub: only then is a build one that is being tested through AppHub, so only then
 * does `DebugRoot` show its debug bar. False on every platform that has no AppHub, and where it cannot be told.
 */
internal expect fun isInstalledByAppHub(): Boolean
