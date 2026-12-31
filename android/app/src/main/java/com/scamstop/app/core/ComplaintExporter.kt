package com.scamstop.app.core

import java.time.Instant

data class ComplaintInput(
    val id: String,
    val kind: String,
    val riskBand: String,
    val score: Int,
    val reasons: List<String>,
    val inputPreview: String,
    val nextStepKey: String,
    val createdAtMs: Long,
    val syncStatus: String,
    val evidenceStatus: String? = null,
)

/**
 * Renders a plain-text complaint summary the user can attach to a police
 * cybercrime / bank dispute submission. Contains only what the user already
 * sees in the app: no hidden identifiers, no network metadata.
 */
object ComplaintExporter {
    private val reasonText = mapOf(
        "otp_requested" to "Asked for a one-time code (OTP)",
        "credential_request" to "Asked for password, PIN, or card details",
        "impersonation_language" to "Pretended to be an official organization",
        "prize_or_investment_lure" to "Prize, lottery, or investment lure",
        "job_or_loan_lure" to "Job, salary, or loan lure",
        "parcel_or_bill_lure" to "Parcel, bill, or fine lure",
        "urgency_language" to "Created urgency or threat",
        "shortener_chain" to "Used a shortened link",
        "url_uses_http" to "Link was unencrypted (http)",
        "ip_literal_url" to "Link used a raw IP address",
        "punycode_domain" to "Link used a lookalike (punycode) domain",
        "url_userinfo" to "Link hid its real destination",
        "short_message_abstain" to "Message too short to judge",
        "insufficient_evidence" to "Not enough evidence for a rule verdict",
    )

    private val nextStepText = mapOf(
        "do_not_share_codes_or_money" to
            "Do not share codes, passwords, or money. Verify through the official app or number.",
        "verify_official_app" to
            "Pause and verify through the official app or number before paying or sharing data.",
        "verify_before_paying" to
            "Low risk is not a guarantee. Verify before paying or sharing data.",
        "add_screenshot_text_or_verify" to
            "Add the text shown in the screenshot, or verify the sender independently.",
    )

    fun render(input: ComplaintInput, generatedAtMs: Long, appVersion: String): String {
        val status = if (input.riskBand == "UNKNOWN") "INCONCLUSIVE" else "PROVISIONAL"
        val lines = buildList {
            add("FraudWeave complaint summary")
            add("========================")
            add("Generated (UTC): ${Instant.ofEpochMilli(generatedAtMs)}")
            add("App version: $appVersion")
            add("Case ID: ${input.id}")
            add("Reported check time (UTC): ${Instant.ofEpochMilli(input.createdAtMs)}")
            add("Check type: ${input.kind.lowercase()}")
            add("Risk band: ${input.riskBand.lowercase()}")
            add("Status: $status")
            add("Score: ${input.score} / 100 (rule-based, not a probability)")
            add("")
            add("Submitted content preview:")
            add(input.inputPreview.ifBlank { "(screenshot only)" })
            add("")
            add("Warning signs found:")
            if (input.reasons.isEmpty()) {
                add("- None matched")
            } else {
                input.reasons.forEach { code ->
                    add("- ${reasonText[code] ?: code}")
                }
            }
            add("")
            add("Recommended next step:")
            add("- ${nextStepText[input.nextStepKey] ?: input.nextStepKey}")
            input.evidenceStatus?.let { statusValue ->
                add("")
                add("Screenshot evidence status: ${statusValue.lowercase()}")
            }
            add("")
            add("Limits: FraudWeave is a rule-based helper. It cannot guarantee safety,")
            add("cannot prove fraud, and does not identify any person as a criminal.")
        }
        return lines.joinToString("\n")
    }
}
