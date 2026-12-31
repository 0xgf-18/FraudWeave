package com.scamstop.app.data.evidence

import android.graphics.Bitmap
import com.google.android.gms.tasks.Task
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.Text
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.suspendCancellableCoroutine

object OcrEngine {
    private suspend fun Task<Text>.awaitResult(): Text = suspendCancellableCoroutine { cont ->
        addOnSuccessListener { if (cont.isActive) cont.resume(it) }
        addOnFailureListener { if (cont.isActive) cont.resumeWithException(it) }
        addOnCanceledListener { cont.cancel() }
    }

    suspend fun recognize(bitmap: Bitmap): String {
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        return try {
            recognizer.process(InputImage.fromBitmap(bitmap, 0)).awaitResult().text.trim()
        } catch (_: Exception) {
            ""
        } finally {
            recognizer.close()
        }
    }

    fun report(text: String, fields: TransactionFields): EngineReport {
        if (text.isBlank()) {
            return EngineReport(
                engine = "ocr_visual",
                status = EngineStatus.NO_FINDINGS,
                confidence = 0.35,
                summary = "On-device OCR found no readable text in this image.",
                findings = emptyList(),
            )
        }
        val findings = mutableListOf<AnalysisFinding>()
        if (fields.amounts.isNotEmpty()) {
            findings += AnalysisFinding(
                "ocr_amount", "Payment amount read", "info",
                "OCR read amount value(s): ${fields.amounts.joinToString(", ")}. Value is extracted, not verified against a bank.",
            )
        }
        if (fields.statuses.isNotEmpty()) {
            findings += AnalysisFinding(
                "ocr_status", "Transaction status read", "info",
                "OCR read status word(s): ${fields.statuses.joinToString(", ")}. A screenshot can be edited or staged.",
            )
        }
        if (fields.banks.isNotEmpty()) {
            findings += AnalysisFinding(
                "ocr_institution", "Institution / wallet name read", "info",
                "Names detected: ${fields.banks.joinToString(", ")}. Text on a screenshot is not sender verification.",
            )
        }
        if (fields.references.isNotEmpty()) {
            findings += AnalysisFinding(
                "ocr_reference", "Reference / UPI / txn ID read", "info",
                "Reference candidate(s): ${fields.references.joinToString(", ")}. Verify inside the official app.",
            )
        }
        return EngineReport(
            engine = "ocr_visual",
            status = if (findings.isEmpty()) EngineStatus.NO_FINDINGS else EngineStatus.FINDINGS,
            confidence = 0.70,
            summary = "On-device ML Kit OCR read ${text.length} characters; " +
                "${fields.amounts.size} amount(s), ${fields.statuses.size} status word(s), " +
                "${fields.banks.size} institution name(s). No object recognition is performed.",
            findings = findings + AnalysisFinding(
                "ocr_text", "OCR text extracted", "info",
                "Extracted text: ${text.replace(Regex("\\s+"), " ").take(220)}",
            ),
        )
    }
}
