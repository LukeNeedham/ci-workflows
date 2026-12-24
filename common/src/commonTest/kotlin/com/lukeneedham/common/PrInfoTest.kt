package com.lukeneedham.common

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PrInfoTest {
    @Test
    fun readsTheNumberAndTheBranch() {
        val info = parsePrInfo("""{"number": 42, "branch": "claude/debug-root-x1y2z3"}""")!!
        assertEquals(42, info.number)
        assertEquals("claude/debug-root-x1y2z3", info.branch)
    }

    @Test
    fun ignoresFieldsItDoesNotKnow() {
        val info = parsePrInfo("""{"number": 7, "branch": " feature/a b ", "sha": "abc", "title": "x"}""")!!
        assertEquals(7, info.number)
        assertEquals("feature/a b", info.branch)
    }

    @Test
    fun rejectsAnythingElse() {
        assertNull(parsePrInfo(""))
        assertNull(parsePrInfo("42\nfeature\n"))
        assertNull(parsePrInfo("""{"number": 42}"""))
        assertNull(parsePrInfo("""{"branch": "feature"}"""))
        assertNull(parsePrInfo("""{"number": 0, "branch": "feature"}"""))
        assertNull(parsePrInfo("""{"number": -3, "branch": "feature"}"""))
        assertNull(parsePrInfo("""{"number": 5, "branch": "  "}"""))
        assertNull(parsePrInfo("""{"number": "five", "branch": "feature"}"""))
    }

    @Test
    fun readsTheLegacyTwoLineFormat() {
        val info = parseLegacyPrInfo(" 7 \r\n feature/a b \r\n")!!
        assertEquals(7, info.number)
        assertEquals("feature/a b", info.branch)
        assertNull(parseLegacyPrInfo("42"))
        assertNull(parseLegacyPrInfo("main\nfeature"))
        assertNull(parseLegacyPrInfo("0\nfeature"))
    }

    @Test
    fun linksToThePrPageById() {
        assertEquals("https://www.lukeneedham.com/applink/apphub/pr/android-dock/12", appHubPrUrl("android-dock", 12))
    }
}
