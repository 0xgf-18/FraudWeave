package com.scamstop.app.data.evidence

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.core.RiskBand
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreenshotAnalysisTest {
    @Test
    fun extractsTransactionFieldsFromOcrText() {
        val text = "Payment Successful\nAmount: Rs. 50,000\nSender: ABC Bank\nUPI Ref: 435712345678\n31/12/2026 10:45"
        val fields = ScreenshotFieldsParser.extract(text)
        assertEquals(listOf("50,000"), fields.amounts)
        assertTrue("successful" in fields.statuses)
        assertEquals(listOf("ABC Bank"), fields.banks)
        assertTrue(fields.references.contains("435712345678"))
        assertTrue(fields.dates.contains("31/12/2026"))
    }

    @Test
    fun editorMetadataAndTrailingBytesAreFlagged() {
        val png = buildList<Byte> {
            addAll(listOf(0x89.toByte(), 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A))
            addAll(pngChunk("tEXt", "Software\u0000Adobe Photoshop".toByteArray()).toList())
            addAll(pngChunk("IEND", ByteArray(0)).toList())
            addAll("extra".toByteArray().toList())
        }.toByteArray()
        val scan = ScreenshotForensics.scan(png)
        assertTrue(scan.hasEndMarker)
        assertEquals(5, scan.trailingBytes)
        assertTrue(scan.embeddedKeywords.contains("Software"))
    }

    @Test
    fun scamEngineFlagsOtpTextFromOcr() {
        val text = "URGENT bank account blocked share OTP now"
        val fields = ScreenshotFieldsParser.extract(text)
        val ocr = OcrEngine.report(text, fields)
        assertTrue(ocr.summary.contains("ML Kit OCR read"))
        val scam = ScamIntelEngine.report(text, fields)
        assertEquals(EngineStatus.FINDINGS, scam.status)
        assertTrue(scam.findings.any { it.code == "scam_otp_requested" })
        assertEquals(RiskBand.HIGH, LocalRiskEngine.check(CheckKind.MESSAGE, text).riskBand)
    }

    @Test
    fun blankTextIsUnavailableForScamRules() {
        val report = ScamIntelEngine.report("", ScreenshotFieldsParser.extract(""))
        assertEquals(EngineStatus.NO_FINDINGS, report.status)
        assertFalse(report.summary.contains("high-risk", ignoreCase = true))
    }

    private fun pngChunk(type: String, data: ByteArray): ByteArray {
        val out = mutableListOf<Byte>()
        val len = data.size
        out += ((len ushr 24) and 0xFF).toByte()
        out += ((len ushr 16) and 0xFF).toByte()
        out += ((len ushr 8) and 0xFF).toByte()
        out += (len and 0xFF).toByte()
        out.addAll(type.toByteArray(Charsets.ISO_8859_1).toList())
        out.addAll(data.toList())
        out.addAll(listOf<Byte>(0, 0, 0, 0))
        return out.toByteArray()
    }
}
