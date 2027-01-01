package com.scamstop.app.data.evidence

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ImageSignalMathTest {
    @Test
    fun `block means averages each 16x16 cell`() {
        val values = FloatArray(32 * 16) { 2f }
        val (cells, cols) = ImageSignalMath.blockMeans(values, 32, 16)
        assertEquals(2, cols)
        assertEquals(2, cells.size)
        assertEquals(2f, cells[0], 0.001f)
    }

    @Test
    fun `flat image has neutral blockiness`() {
        val gray = IntArray(32 * 32) { 120 }
        assertEquals(1.0, ImageSignalMath.blockiness(gray, 32, 32), 0.0001)
    }

    @Test
    fun `summarize flags outlier cells above robust threshold`() {
        val cells = FloatArray(64) { 1f }
        cells[0] = 50f
        val result = ImageSignalMath.summarize(cells, madK = 4.0, minAbs = 1.2, maxFraction = 0.15)
        assertTrue(result.outlierCells >= 1)
    }
}
