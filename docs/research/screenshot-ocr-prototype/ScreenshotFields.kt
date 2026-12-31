package com.scamstop.app.data.evidence

import java.util.Locale

object ScreenshotFieldsParser {
    private val amountRegex = Regex(
        """(?i)(?:rs\.?|pkr|inr|₹|\$|usd)\s*([0-9][0-9,.]*)|\bamount\b\s*[:=]?\s*([0-9][0-9,.]*)""",
    )
    private val statusRegex = Regex(
        """(?i)\b(successful|success|completed|paid|pending|failed|declined|processing|refunded)\b""",
    )
    private val bankRegex = Regex(
        """\b([A-Z][A-Za-z&.]*(?:\s+[A-Z][A-Za-z&.]+)?\s+Bank|EasyPaisa|JazzCash|NayaPay|SadaPay|HBL|Meezan)\b""",
    )
    private val refRegex = Regex(
        """(?i)\b(?:upi|txn|transaction|ref(?:erence)?|order|tracking)\s*(?:id|no\.?|number)?\s*[:#]?\s*([A-Za-z0-9-]{4,})""",
    )
    private val dateRegex = Regex("""\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}:\d{2}\b""")

    fun extract(text: String): TransactionFields {
        val amounts = amountRegex.findAll(text)
            .mapNotNull { it.groupValues[1].ifBlank { it.groupValues[2] } }
            .filter { it.isNotBlank() }
            .map { it.trimEnd('.', ',') }
            .distinct()
            .take(5)
            .toList()
        val statuses = statusRegex.findAll(text)
            .map { it.value.lowercase(Locale.ROOT) }
            .distinct()
            .take(5)
            .toList()
        val banks = bankRegex.findAll(text)
            .map { it.value.trim() }
            .distinctBy { it.lowercase(Locale.ROOT) }
            .take(5)
            .toList()
        val references = refRegex.findAll(text)
            .map { it.groupValues[1] }
            .filter { it.any(Char::isDigit) }
            .distinct()
            .take(5)
            .toList()
        val dates = dateRegex.findAll(text).map { it.value }.distinct().take(4).toList()
        return TransactionFields(amounts, statuses, banks, references, dates)
    }
}
