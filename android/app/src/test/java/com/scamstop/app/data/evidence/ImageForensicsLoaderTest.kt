package com.scamstop.app.data.evidence

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ImageForensicsLoaderTest {
    private val png = byteArrayOf(0x89.toByte(), 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A)
    private val jpeg = byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xE0.toByte())
    private val webp = "RIFF1234WEBP".toByteArray()

    @Test
    fun `sniffs supported image signatures`() {
        assertEquals("image/png", ImageForensicsBytes.sniffMediaType(png))
        assertEquals("image/jpeg", ImageForensicsBytes.sniffMediaType(jpeg))
        assertEquals("image/webp", ImageForensicsBytes.sniffMediaType(webp))
    }

    @Test
    fun `rejects empty oversized mismatched and unsupported bytes`() {
        assertEquals("empty_file", ImageForensicsBytes.validate("image/png", ByteArray(0)).exceptionOrNull()?.message)
        val big = ByteArray((ImageForensicsBytes.MAX_BYTES + 1).toInt())
        assertEquals("file_too_large", ImageForensicsBytes.validate("image/png", big).exceptionOrNull()?.message)
        assertEquals("declared_media_mismatch", ImageForensicsBytes.validate("image/jpeg", png).exceptionOrNull()?.message)
        assertEquals("unsupported_media_type", ImageForensicsBytes.validate(null, "GIF89a".toByteArray()).exceptionOrNull()?.message)
    }

    @Test
    fun `accepts webp and cleans filenames`() {
        assertTrue(ImageForensicsBytes.validate("image/webp", webp).isSuccess)
        assertEquals("shot.png", ImageForensicsBytes.safeFilename("folder/shot.png"))
        assertEquals("bad_name_.jpg", ImageForensicsBytes.safeFilename("bad:name?.jpg"))
        assertEquals(null, ImageForensicsBytes.safeFilename("   "))
    }
}
