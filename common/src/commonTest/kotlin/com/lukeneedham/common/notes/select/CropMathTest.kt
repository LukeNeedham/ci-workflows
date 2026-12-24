package com.lukeneedham.common.notes.select

import com.lukeneedham.common.notes.NoteBounds
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class CropMathTest {
    @Test
    fun translatesByTheOrigin() {
        assertEquals(NoteBounds(10, 20, 60, 70), cropRect(NoteBounds(10, 120, 60, 170), 0, 100, 1080, 1800))
    }

    @Test
    fun clampsToTheImage() {
        assertEquals(NoteBounds(0, 0, 100, 100), cropRect(NoteBounds(-50, 90, 150, 300), 0, 100, 100, 100))
    }

    @Test
    fun nothingInTheImageIsNull() {
        assertNull(cropRect(NoteBounds(0, 0, 500, 50), 0, 100, 1000, 1000)) // above the content (in the debug bar)
        assertNull(cropRect(NoteBounds(10, 10, 10, 50), 0, 0, 100, 100))
    }

    @Test
    fun outlineIsAtLeastThreePixels() {
        assertEquals(3, outlineStroke(100, 100))
        assertEquals(9, outlineStroke(1080, 1800))
    }
}
