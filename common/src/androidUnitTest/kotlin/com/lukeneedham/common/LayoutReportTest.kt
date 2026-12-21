package com.lukeneedham.common

import com.lukeneedham.common.webview.LayoutReport
import kotlin.test.Test
import kotlin.test.assertContains
import kotlin.test.assertFalse

class LayoutReportTest {

    @Test fun theSelectorsAndTheExtraLinesAreInTheScript() {
        val script = LayoutReport.script(listOf(".a", "#b"), "['extra']")
        assertContains(script, "['.a','#b'].forEach")
        assertContains(script, ".concat(['extra'])")
    }

    @Test fun aQuoteInASelectorCannotEndItsString() {
        val script = LayoutReport.script(listOf("a[href='x']"), "[]")
        assertContains(script, "'a[href=\\'x\\']'")
        assertFalse(script.contains("'a[href='x']'"))
    }
}
