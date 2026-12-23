package com.lukeneedham.common

import kotlin.test.Test
import kotlin.test.assertEquals

class AppHubLinkTest {
    @Test
    fun linksToTheAppPageById() {
        assertEquals("https://www.lukeneedham.com/applink/apphub/app/android-dock", appHubUrl("android-dock"))
    }
}
