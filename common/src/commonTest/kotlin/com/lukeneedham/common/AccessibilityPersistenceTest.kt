package com.lukeneedham.common

import com.lukeneedham.common.accessibility.persistsAcrossUpdates
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class AccessibilityPersistenceTest {

    @Test fun anAppInstalledByAppHubOrAStorePersists() {
        assertTrue(persistsAcrossUpdates("com.lukeneedham.apphub"))
        assertTrue(persistsAcrossUpdates("com.android.vending"))
        assertTrue(persistsAcrossUpdates("org.fdroid.fdroid"))
    }

    @Test fun anAppInstalledFromAFileDoesNot() {
        assertFalse(persistsAcrossUpdates("com.google.android.packageinstaller"))
        assertFalse(persistsAcrossUpdates("com.android.packageinstaller"))
    }

    @Test fun anUnknownInstallerDoesNot() {
        assertFalse(persistsAcrossUpdates(null))
        assertFalse(persistsAcrossUpdates("com.example.unknown"))
    }
}
