package com.lukeneedham.common

import kotlin.test.Test
import kotlin.test.assertEquals

class AppHubLinkTest {
    @Test
    fun linksToTheAppPageByRepoName() {
        assertEquals("https://www.lukeneedham.com/apphub/Android-Dock", appHubUrl("Android-Dock"))
    }
}
