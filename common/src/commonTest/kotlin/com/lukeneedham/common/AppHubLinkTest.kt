package com.lukeneedham.common

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class AppHubLinkTest {
    @Test
    fun linksToTheAppPage() {
        assertEquals("https://www.lukeneedham.com/apphub/krillion", appHubUrl("com.lukeneedham.krillion"))
    }

    @Test
    fun ignoresDebugSuffix() {
        assertEquals("https://www.lukeneedham.com/apphub/krillion", appHubUrl("com.lukeneedham.krillion.debug"))
    }

    @Test
    fun noLinkForOtherIds() {
        assertNull(appHubUrl("localhost:8080"))
        assertNull(appHubUrl("com.lukeneedham."))
    }
}
