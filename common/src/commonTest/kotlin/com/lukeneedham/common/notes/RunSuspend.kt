package com.lukeneedham.common.notes

import kotlin.coroutines.Continuation
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.coroutines.startCoroutine

/** Runs a suspend block that never really suspends (everything here is in memory) and returns its result, so the tests need no coroutine test library. */
internal fun <T> runSuspend(block: suspend () -> T): T {
    var result: Result<T>? = null
    block.startCoroutine(Continuation(EmptyCoroutineContext) { result = it })
    return checkNotNull(result) { "The block suspended" }.getOrThrow()
}

internal fun testNote(id: String = "n1", appId: String = "app", pr: Int? = 7, createdAt: Long = 1L) = Note(
    id = id,
    appId = appId,
    prNumber = pr,
    branch = "claude/x",
    build = "1.0 (3)",
    route = "Home",
    text = "It \"jumps\"\nsecond line",
    components = listOf(
        NoteComponent(
            index = 1,
            path = listOf("HomePage", "Button 'Save'"),
            role = "Button",
            text = "Save",
            contentDescription = null,
            siblingIndex = 2,
            bounds = NoteBounds(1, 2, 3, 4),
            componentImage = "c1.png",
            screenImage = "c1-screen.png",
        ),
    ),
    createdAt = createdAt,
)

internal fun testDevice() = NoteDevice(
    densityDpi = 420,
    densityScale = 2.625f,
    fontScale = 1.3f,
    screenWidthPx = 1080,
    screenHeightPx = 2400,
    screenWidthDp = 411,
    screenHeightDp = 914,
    orientation = "portrait",
    theme = "dark",
    locale = "en-GB",
    layoutDirection = "ltr",
    manufacturer = "Google",
    model = "Pixel 7",
    apiLevel = 34,
)
