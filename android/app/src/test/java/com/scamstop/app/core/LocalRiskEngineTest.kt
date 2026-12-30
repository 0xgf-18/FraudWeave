package com.scamstop.app.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalRiskEngineTest {
    @Test
    fun otpRequestIsSuspiciousOrHigh() {
        val result = LocalRiskEngine.check(
            CheckKind.MESSAGE,
            "Dear customer, please share your OTP code immediately to avoid account blocked",
        )
        assertTrue(result.riskBand != RiskBand.LOW)
        assertTrue("otp_requested" in result.reasons)
        assertTrue(result.limitKeys.contains("not_a_guarantee"))
    }

    @Test
    fun benignMessageIsLowWithNoWarningReasons() {
        val result = LocalRiskEngine.check(CheckKind.MESSAGE, "Karachi weather is hot today")
        assertEquals(RiskBand.LOW, result.riskBand)
        assertTrue(result.reasons.isEmpty())
        assertEquals("verify_before_paying", result.nextStepKey)
        assertFalse(result.limitKeys.isEmpty())
    }

    @Test
    fun maliciousCombinationLinkIsHigh() {
        val result = LocalRiskEngine.check(
            CheckKind.LINK,
            "http://xn--bank-xyz.com@1.2.3.4/login",
        )
        assertEquals(RiskBand.HIGH, result.riskBand)
        assertTrue(
            result.reasons.containsAll(
                listOf("url_uses_http", "punycode_domain", "ip_literal_url", "url_userinfo"),
            ),
        )
    }

    @Test
    fun shortenerLinkIsSuspicious() {
        val result = LocalRiskEngine.check(CheckKind.LINK, "https://bit.ly/abc123")
        assertEquals(RiskBand.SUSPICIOUS, result.riskBand)
        assertEquals(listOf("shortener_chain"), result.reasons)
    }

    @Test
    fun urduScriptOtpRequestIsFlagged() {
        val result = LocalRiskEngine.check(
            CheckKind.MESSAGE,
            "براہ کرم اپنا او ٹی پی کوڈ فوری شیئر کریں ورنہ اکاؤنٹ بلاک ہو جائے گا",
        )
        assertTrue(result.riskBand != RiskBand.LOW)
        assertTrue("otp_requested" in result.reasons)
        assertTrue("urgency_language" in result.reasons)
    }

    @Test
    fun leetspeakAndZeroWidthAreNormalized() {
        val result = LocalRiskEngine.check(
            CheckKind.MESSAGE,
            "Sh4re y0ur 0TP c\u200Bode with us",
        )
        assertTrue("otp_requested" in result.reasons)
        assertTrue(result.score >= 30)
    }

    @Test
    fun blankInputReturnsLowWithoutReasons() {
        val result = LocalRiskEngine.check(CheckKind.MESSAGE, "   ")
        assertEquals(RiskBand.LOW, result.riskBand)
        assertEquals(0, result.score)
        assertTrue(result.reasons.isEmpty())
    }

    @Test
    fun messageContainingUrlGetsLinkReasons() {
        val result = LocalRiskEngine.check(
            CheckKind.MESSAGE,
            "Check this: http://192.168.1.9/login",
        )
        assertTrue("url_uses_http" in result.reasons)
        assertTrue("ip_literal_url" in result.reasons)
    }

    @Test
    fun screenshotWithoutCaptionIsInconclusiveUnknown() {
        val result = LocalRiskEngine.check(CheckKind.SCREENSHOT, "   ")
        assertEquals(RiskBand.UNKNOWN, result.riskBand)
        assertEquals("inconclusive", result.status)
        assertEquals(listOf("insufficient_evidence"), result.reasons)
        assertEquals("add_screenshot_text_or_verify", result.nextStepKey)
    }

    @Test
    fun screenshotWithOtpCaptionScoresLikeMessage() {
        val result = LocalRiskEngine.check(
            CheckKind.SCREENSHOT,
            "Bank alert: share your OTP code immediately or account blocked",
        )
        assertTrue(result.riskBand != RiskBand.UNKNOWN)
        assertTrue("otp_requested" in result.reasons)
        assertEquals("provisional", result.status)
    }

    @Test
    fun screenshotWithSingleBenignWordStaysInconclusive() {
        val result = LocalRiskEngine.check(CheckKind.SCREENSHOT, "hello")
        assertEquals(RiskBand.UNKNOWN, result.riskBand)
        assertEquals("inconclusive", result.status)
    }
}
