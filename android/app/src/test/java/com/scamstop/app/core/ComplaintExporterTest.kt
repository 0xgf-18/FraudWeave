package com.scamstop.app.core

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ComplaintExporterTest {
    private fun sample(band: String = "HIGH", reasons: List<String> = listOf("otp_requested")) =
        ComplaintInput(
            id = "case-123",
            kind = "SCREENSHOT",
            riskBand = band,
            score = 65,
            reasons = reasons,
            inputPreview = "Share your OTP code urgently",
            nextStepKey = "do_not_share_codes_or_money",
            createdAtMs = 0L,
            syncStatus = "LOCAL",
            evidenceStatus = "VERIFIED",
        )

    @Test
    fun rendersCaseEvidenceAndReasons() {
        val text = ComplaintExporter.render(sample(), generatedAtMs = 0L, appVersion = "0.2.0")
        assertTrue(text.startsWith("FraudWeave complaint summary"))
        assertTrue(text.contains("Case ID: case-123"))
        assertTrue(text.contains("Check type: screenshot"))
        assertTrue(text.contains("Risk band: high"))
        assertTrue(text.contains("Status: PROVISIONAL"))
        assertTrue(text.contains("Score: 65 / 100"))
        assertTrue(text.contains("Asked for a one-time code (OTP)"))
        assertTrue(text.contains("Share your OTP code urgently"))
        assertTrue(text.contains("Screenshot evidence status: verified"))
        assertTrue(text.contains("1970-01-01T00:00:00Z"))
        assertTrue(text.contains("App version: 0.2.0"))
    }

    @Test
    fun unknownBandRendersInconclusiveStatusAndNoReasonsLine() {
        val text = ComplaintExporter.render(
            sample(band = "UNKNOWN", reasons = listOf("insufficient_evidence")),
            generatedAtMs = 0L,
            appVersion = "0.2.0",
        )
        assertTrue(text.contains("Status: INCONCLUSIVE"))
        assertTrue(text.contains("Not enough evidence for a rule verdict"))
        assertFalse(text.contains("PROVISIONAL"))
    }

    @Test
    fun emptyReasonsPrintsNoneMatched() {
        val text = ComplaintExporter.render(
            sample(band = "LOW", reasons = emptyList()),
            generatedAtMs = 0L,
            appVersion = "0.2.0",
        )
        assertTrue(text.contains("Warning signs found:\n- None matched"))
        assertTrue(text.contains("cannot prove fraud"))
        assertTrue(text.contains("Limits: FraudWeave is a rule-based helper"))
    }
}
