package com.lukeneedham.common

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PrInfoTest {
    @Test
    fun readsTheNumberAndTheBranch() {
        val info = parsePrInfo("42\nclaude/debug-root-x1y2z3\n")!!
        assertEquals(42, info.number)
        assertEquals("claude/debug-root-x1y2z3", info.branch)
    }

    @Test
    fun toleratesWindowsLineEndingsAndSpaces() {
        val info = parsePrInfo(" 7 \r\n feature/a b \r\n")!!
        assertEquals(7, info.number)
        assertEquals("feature/a b", info.branch)
    }

    @Test
    fun rejectsAnythingElse() {
        assertNull(parsePrInfo(""))
        assertNull(parsePrInfo("42"))
        assertNull(parsePrInfo("42\n\n"))
        assertNull(parsePrInfo("main\nfeature"))
        assertNull(parsePrInfo("0\nfeature"))
        assertNull(parsePrInfo("-3\nfeature"))
    }

    @Test
    fun linksToThePrPageById() {
        assertEquals("https://www.lukeneedham.com/applink/apphub/pr/android-dock/12", appHubPrUrl("android-dock", 12))
    }
}
