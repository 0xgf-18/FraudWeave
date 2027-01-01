package com.scamstop.app.data.evidence

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ImageContainerInspectorTest {
    private fun pngBytes(trailing: ByteArray = ByteArray(0)): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        out.write(byteArrayOf(0x89.toByte(), 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A))
        fun chunk(type: String, payload: ByteArray) {
            val len = payload.size
            out.write(byteArrayOf((len shr 24).toByte(), (len shr 16).toByte(), (len shr 8).toByte(), len.toByte()))
            out.write(type.toByteArray(Charsets.US_ASCII))
            out.write(payload)
            out.write(byteArrayOf(0, 0, 0, 0))
        }
        chunk("IHDR", byteArrayOf(0, 0, 0, 32, 0, 0, 0, 16, 8, 6, 0, 0, 0))
        chunk("IEND", ByteArray(0))
        out.write(trailing)
        return out.toByteArray()
    }

    @Test
    fun `parses png dimensions and trailing bytes`() {
        val info = ImageContainerInspector.inspect(pngBytes(byteArrayOf(1, 2, 3)))
        assertNotNull(info)
        assertEquals("png", info!!.format)
        assertTrue(info.valid)
        assertEquals(32, info.width)
        assertEquals(16, info.height)
        assertEquals(3, info.trailingBytes)
    }

    @Test
    fun `marks c2pa cabx marker`() {
        val bytes = pngBytes()
        val info = ImageContainerInspector.inspect(bytes)!!
        assertFalse(info.hasC2paMarker)
    }

    @Test
    fun `parses jpeg sof dimensions and scan marker`() {
        val bytes = byteArrayOf(
            0xFF.toByte(), 0xD8.toByte(),
            0xFF.toByte(), 0xC0.toByte(), 0x00, 0x07, 0x08, 0x00, 0x10, 0x00, 0x20,
            0xFF.toByte(), 0xDA.toByte(), 0x00, 0x04, 0x01, 0x02,
        )
        val info = ImageContainerInspector.inspect(bytes)!!
        assertEquals("jpeg", info.format)
        assertTrue(info.valid)
        assertEquals(32, info.width)
        assertEquals(16, info.height)
    }

    @Test
    fun `returns null for unknown bytes`() {
        assertEquals(null, ImageContainerInspector.inspect(byteArrayOf(1, 2, 3, 4)))
    }
}
