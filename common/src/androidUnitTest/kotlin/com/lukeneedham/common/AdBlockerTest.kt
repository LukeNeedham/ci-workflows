package com.lukeneedham.common

import com.lukeneedham.common.webview.AdBlocker
import kotlin.test.Test
import kotlin.test.assertContains
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AdBlockerTest {

    @Test fun anAdHostAndItsSubdomainsAreBlocked() {
        assertTrue(AdBlocker.isAdHost("doubleclick.net"))
        assertTrue(AdBlocker.isAdHost("securepubads.g.doubleclick.net"))
        assertTrue(AdBlocker.isAdHost("DoubleClick.NET"))
    }

    @Test fun otherHostsAreNotBlocked() {
        assertFalse(AdBlocker.isAdHost("krillion.io"))
        assertFalse(AdBlocker.isAdHost("example.com"))
        assertFalse(AdBlocker.isAdHost("notdoubleclick.net"), "only the host itself and its subdomains")
    }

    @Test fun theScriptHidesTheUsualContainersAndHasNoSiteRulesByDefault() {
        val script = AdBlocker.hideAdsScript()
        assertContains(script, "adsbygoogle")
        assertContains(script, "hideEmptyBottomBars")
        assertFalse(script.contains("__SITE_CSS__"))
    }

    @Test fun theRulesOfTheSiteAreAddedAsAnEscapedString() {
        val script = AdBlocker.hideAdsScript(".kr-ad{display:none}\n.a[title='x']{top:0}")
        assertContains(script, ".kr-ad{display:none}\\n.a[title=\\'x\\']{top:0}")
    }
}
