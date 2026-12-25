package com.lukeneedham.common.notes

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class NoteDeviceTest {
    private val platform = PlatformDevice("Google", "Pixel 7", 34, darkTheme = true, locale = "en-GB")

    @Test
    fun theSizesAreInPixelsAndDp() {
        val device = buildNoteDevice(1080, 2400, 2.625f, 1.3f, rtl = false, platform = platform)!!
        assertEquals(420, device.densityDpi)
        assertEquals(411, device.screenWidthDp)
        assertEquals(914, device.screenHeightDp)
        assertEquals(1.3f, device.fontScale)
        assertEquals("portrait", device.orientation)
        assertEquals("ltr", device.layoutDirection)
        assertEquals("dark", device.theme)
        assertEquals(34, device.apiLevel)
    }

    @Test
    fun aWiderScreenIsLandscapeAndRtlIsKept() {
        val device = buildNoteDevice(2400, 1080, 2.625f, 1f, rtl = true, platform = platform)!!
        assertEquals("landscape", device.orientation)
        assertEquals("rtl", device.layoutDirection)
    }

    @Test
    fun anUnknownThemeIsNull() {
        val device = buildNoteDevice(100, 200, 1f, 1f, rtl = false, platform = PlatformDevice(null, null, null, null, null))!!
        assertNull(device.theme)
        assertNull(device.model)
    }

    @Test
    fun anUnusableScreenGivesNoDevice() {
        assertNull(buildNoteDevice(0, 2400, 2.625f, 1f, rtl = false, platform = platform))
        assertNull(buildNoteDevice(1080, 2400, 0f, 1f, rtl = false, platform = platform))
    }
}
