package com.scamstop.app.core

import java.text.Normalizer
import java.util.Locale

enum class RiskBand { UNKNOWN, LOW, SUSPICIOUS, HIGH }

enum class CheckKind { MESSAGE, LINK, SCREENSHOT }

data class LocalCheckResult(
    val riskBand: RiskBand,
    val score: Int,
    val reasons: List<String>,
    val nextStepKey: String,
    val limitKeys: List<String> = listOf("rule_based_not_proof", "not_a_guarantee"),
    val status: String = "provisional",
)

object LocalRiskEngine {
    private val zeroWidth = Regex("[\u200B-\u200F\u2060\uFEFF]")
    private val urlRegex = Regex("""https?://[^\s<>"']+""", RegexOption.IGNORE_CASE)
    private val shorteners = setOf(
        "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "cutt.ly",
        "rb.gy", "shorturl.at", "is.gd", "buff.ly",
    )

    private fun normalize(input: String): String {
        val folded = Normalizer.normalize(input, Normalizer.Form.NFKC)
            .replace(zeroWidth, "")
            .lowercase(Locale.ROOT)
        val mapped = buildString(folded.length) {
            for (ch in folded) {
                append(
                    when (ch) {
                        '0' -> 'o'
                        '1' -> 'i'
                        '3' -> 'e'
                        '4' -> 'a'
                        '5' -> 's'
                        '7' -> 't'
                        '$' -> 's'
                        else -> ch
                    },
                )
            }
        }
        return mapped.replace(Regex("""(.)\1{2,}"""), "$1$1")
    }

    private fun hasAny(text: String, vararg terms: String): Boolean = terms.any { text.contains(it) }

    private fun urlScore(raw: String): Pair<Int, List<String>> {
        val reasons = mutableListOf<String>()
        var score = 0
        val url = raw.trim()
        val lower = url.lowercase(Locale.ROOT)
        val schemeEnd = lower.indexOf("://")
        if (schemeEnd < 0) return 0 to emptyList()
        if (lower.startsWith("http://")) {
            score += 10
            reasons += "url_uses_http"
        }
        val authority = lower.substring(schemeEnd + 3).substringBefore('/').substringBefore('?').substringBefore('#')
        if ('@' in authority) {
            score += 25
            reasons += "url_userinfo"
        }
        val hostPort = authority.substringAfterLast('@')
        val host = if (hostPort.startsWith("[")) hostPort.substringBefore(']') + "]" else hostPort.substringBefore(':')
        if (Regex("""^\d{1,3}(\.\d{1,3}){3}$""").matches(host) || host.startsWith("[")) {
            score += 25
            reasons += "ip_literal_url"
        }
        if (authority.startsWith("xn--") || ".xn--" in authority) {
            score += 20
            reasons += "punycode_domain"
        }
        if (host in shorteners) {
            score += 30
            reasons += "shortener_chain"
        }
        return score to reasons
    }

    private val urlWeights = mapOf(
        "url_uses_http" to 10,
        "url_userinfo" to 25,
        "ip_literal_url" to 25,
        "punycode_domain" to 20,
        "shortener_chain" to 30,
    )

    fun check(kind: CheckKind, input: String): LocalCheckResult {
        val raw = input.trim()
        if (raw.isEmpty()) {
            return if (kind == CheckKind.SCREENSHOT) {
                LocalCheckResult(
                    riskBand = RiskBand.UNKNOWN,
                    score = 0,
                    reasons = listOf("insufficient_evidence"),
                    nextStepKey = "add_screenshot_text_or_verify",
                    status = "inconclusive",
                )
            } else {
                LocalCheckResult(RiskBand.LOW, 0, emptyList(), "verify_before_paying")
            }
        }
        val text = normalize(raw)
        var score = 0
        val reasons = linkedSetOf<String>()
        fun add(points: Int, code: String) {
            if (reasons.add(code)) score += points
        }
        if (kind != CheckKind.LINK) {
            val sendWords = arrayOf("share", "send", "forward", "tell", "bata", "bhej", "شیئر", "بھیج", "بتائیں")
            if (hasAny(text, "otp", "one time code", "verification code", "او ٹی پی", "کوڈ") &&
                hasAny(text, *sendWords)
            ) {
                add(30, "otp_requested")
            }
            if (hasAny(text, "password", "pin", "cvv", "cnic", "card number", "پاس ورڈ", "شناختی کارڈ") &&
                hasAny(text, "enter", "send", "share", "confirm", "verify", "بھیج", "شیئر", "درج")
            ) {
                add(30, "credential_request")
            }
            if (hasAny(text, "bank", "easypaisa", "jazzcash", "nayapay", "sadapay", "fbr", "nadra", "police", "courier", "بینک", "اکاؤنٹ") &&
                hasAny(text, "official", "notice", "alert", "team", "support", "blocked", "suspend", "انتباہ", "بلاک")
            ) {
                add(15, "impersonation_language")
            }
            if (hasAny(text, "prize", "winner", "lottery", "bonus", "investment", "profit", "crypto", "bitcoin", "انعام", "جیت", "سرمایہ", "منافع")) {
                add(20, "prize_or_investment_lure")
            }
            if (hasAny(text, "job", "salary", "hiring", "loan", "work from home", "نوکری", "تنخواہ", "قرض", "ملازمت")) {
                add(15, "job_or_loan_lure")
            }
            if (hasAny(text, "parcel", "courier", "delivery", "customs", "bill", "challan", "پارسل", "ڈیلیوری", "بل")) {
                add(15, "parcel_or_bill_lure")
            }
            if (hasAny(text, "urgent", "immediately", "today only", "last chance", "within 24", "expire", "suspend", "blocked", "فوری", "آج ہی", "بند")) {
                add(15, "urgency_language")
            }
            if (raw.length < 4) reasons += "short_message_abstain"
        }
        val urls = if (kind == CheckKind.LINK) listOf(raw) else urlRegex.findAll(raw).map { it.value }.take(2).toList()
        for (url in urls) {
            val (_, flags) = urlScore(url)
            for (flag in flags) add(urlWeights[flag] ?: 0, flag)
        }
        if (kind == CheckKind.SCREENSHOT && score == 0 && raw.split(Regex("\\s+")).size < 2) {
            return LocalCheckResult(
                riskBand = RiskBand.UNKNOWN,
                score = 0,
                reasons = listOf("insufficient_evidence"),
                nextStepKey = "add_screenshot_text_or_verify",
                status = "inconclusive",
            )
        }
        val band = when {
            score >= 60 -> RiskBand.HIGH
            score >= 30 -> RiskBand.SUSPICIOUS
            else -> RiskBand.LOW
        }
        val nextStep = when (band) {
            RiskBand.HIGH -> "do_not_share_codes_or_money"
            RiskBand.SUSPICIOUS -> "verify_official_app"
            RiskBand.LOW -> "verify_before_paying"
            RiskBand.UNKNOWN -> "add_screenshot_text_or_verify"
        }
        return LocalCheckResult(band, score, reasons.toList(), nextStep)
    }
}
