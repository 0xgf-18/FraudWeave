package com.scamstop.app.data.evidence

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreenshotBytesTest {
    private val pngHeader = byteArrayOf(
        0x89.toByte(), 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x01,
    )
    private val jpegHeader = byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xE0.toByte(), 0x00)

    @Test
    fun sniffRecognizesPngAndJpeg() {
        assertEquals("image/png", ScreenshotBytes.sniffMediaType(pngHeader))
        assertEquals("image/jpeg", ScreenshotBytes.sniffMediaType(jpegHeader))
        assertNull(ScreenshotBytes.sniffMediaType("hello world".toByteArray()))
    }

    @Test
    fun validateAcceptsSupportedImages() {
        assertEquals("image/png", ScreenshotBytes.validate("image/png", pngHeader).getOrThrow())
        assertEquals(
            "image/jpeg",
            ScreenshotBytes.validate("application/octet-stream", jpegHeader).getOrThrow(),
        )
        assertEquals("image/png", ScreenshotBytes.validate(null, pngHeader).getOrThrow())
    }

    @Test
    fun validateRejectsEmptyOversizeAndUnsupported() {
        assertEquals("empty_upload", failure(ScreenshotBytes.validate("image/png", ByteArray(0))))
        val big = ByteArray((ScreenshotBytes.MAX_BYTES + 1).toInt())
        big[0] = 0x89.toByte(); big[1] = 0x50; big[2] = 0x4E; big[3] = 0x47
        assertEquals("payload_too_large", failure(ScreenshotBytes.validate("image/png", big)))
        assertEquals(
            "unsupported_media_type",
            failure(ScreenshotBytes.validate("text/plain", "not an image".toByteArray())),
        )
    }

    @Test
    fun validateRejectsDeclaredTypeMismatchingBytes() {
        assertEquals(
            "media_type_mismatch",
            failure(ScreenshotBytes.validate("image/jpeg", pngHeader)),
        )
    }

    @Test
    fun safeFilenameStripsPathsAndUnsafeChars() {
        assertEquals("shot 1.png", ScreenshotBytes.safeFilename("../../evil/shot 1.png"))
        assertEquals("a_b_.jpg", ScreenshotBytes.safeFilename("a<b>.jpg"))
        assertNull(ScreenshotBytes.safeFilename("   "))
        assertNotNull(ScreenshotBytes.safeFilename("normal-name_01.png"))
    }

    private fun failure(result: Result<String>): String? =
        result.exceptionOrNull()?.message?.also { assertTrue(result.isFailure) }
}
