package com.scamstop.app.data.evidence

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.core.RiskBand

object ScamIntelEngine {
    fun report(text: String, fields: TransactionFields): EngineReport {
        if (text.isBlank()) {
            return EngineReport(
                engine = "scam_intelligence",
                status = EngineStatus.NO_FINDINGS,
                confidence = 0.30,
                summary = "No OCR text available; scam-intelligence rules could not score the image.",
                findings = emptyList(),
            )
        }
        val result = LocalRiskEngine.check(CheckKind.MESSAGE, text)
        val findings = mutableListOf<AnalysisFinding>()
        for (code in result.reasons) {
            findings += AnalysisFinding(
                "scam_$code", humanReason(code), "risk",
                "Local rule matched '$code' on text extracted from the image " +
                    "(rule score ${result.score}/100, not a probability).",
            )
        }
        val conflicting = "successful" in fields.statuses &&
            (fields.statuses.any { it in setOf("pending", "failed", "declined") })
        if (conflicting) {
            findings += AnalysisFinding(
                "scam_conflicting_status", "Conflicting status words in image", "risk",
                "Image text contains both success and pending/failed status words. Treat as unverified until checked in the official app.",
            )
        }
        if (fields.amounts.isNotEmpty() && result.riskBand == RiskBand.HIGH) {
            findings += AnalysisFinding(
                "scam_amount_at_risk", "High-risk text mentions a payment amount", "risk",
                "OCR read amount(s) ${fields.amounts.joinToString(", ")} alongside scam-pattern text. Do not send more money or codes.",
            )
        }
        val confidence = when (result.riskBand) {
            RiskBand.HIGH -> 0.85
            RiskBand.SUSPICIOUS -> 0.70
            RiskBand.LOW -> 0.40
            RiskBand.UNKNOWN -> 0.30
        }
        val summary = when (result.riskBand) {
            RiskBand.HIGH -> "High-risk scam indicators found in OCR text (score ${result.score}/100)."
            RiskBand.SUSPICIOUS -> "Suspicious scam indicators found in OCR text (score ${result.score}/100)."
            RiskBand.LOW -> "No scam rule matched OCR text (score 0/100). Rule silence is not proof of safety."
            RiskBand.UNKNOWN -> "OCR text is too sparse for a rule verdict (inconclusive)."
        }
        return EngineReport(
            engine = "scam_intelligence",
            status = if (findings.isNotEmpty()) EngineStatus.FINDINGS else EngineStatus.NO_FINDINGS,
            confidence = confidence,
            summary = summary,
            findings = findings,
        )
    }

    private fun humanReason(code: String): String = when (code) {
        "otp_requested" -> "Asks for a one-time code"
        "credential_request" -> "Asks for credentials or card details"
        "impersonation_language" -> "Impersonates a bank or official body"
        "prize_or_investment_lure" -> "Prize or investment lure"
        "job_or_loan_lure" -> "Job or loan lure"
        "parcel_or_bill_lure" -> "Parcel or bill lure"
        "urgency_language" -> "Creates urgency or threat"
        "shortener_chain" -> "Shortened link"
        "url_uses_http" -> "Unencrypted link"
        "ip_literal_url" -> "Raw IP-address link"
        "punycode_domain" -> "Lookalike punycode domain"
        "url_userinfo" -> "Misleading user-info link"
        "insufficient_evidence" -> "Not enough text for a verdict"
        else -> code.replace('_', ' ')
    }
}
