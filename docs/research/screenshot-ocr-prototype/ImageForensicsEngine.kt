package com.scamstop.app.data.evidence

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import androidx.exifinterface.media.ExifInterface
import java.io.ByteArrayOutputStream
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

object ImageForensicsEngine {
    fun analyze(localPath: String, bytes: ByteArray?, bitmap: Bitmap?): EngineReport {
        val findings = mutableListOf<AnalysisFinding>()
        if (bytes == null) {
            return EngineReport(
                engine = "image_forensics", status = EngineStatus.UNAVAILABLE,
                confidence = 0.0, summary = "Image file could not be read for forensics.", findings = emptyList(),
            )
        }
        val scan = ScreenshotForensics.scan(bytes)
        if (!scan.hasEndMarker) {
            findings += AnalysisFinding(
                "forensics_no_end_marker", "Image end marker missing or malformed", "medium",
                "The JPEG/PNG end marker could not be located; file may be truncated, re-encoded, or non-standard. Heuristic, not proof.",
            )
        }
        if (scan.trailingBytes > 0) {
            findings += AnalysisFinding(
                "forensics_trailing_bytes", "Data appended after image end", "medium",
                "${scan.trailingBytes} byte(s) exist after the JPEG EOI / PNG IEND marker. Could be benign metadata or appended payload; heuristic, not proof.",
            )
        }
        for (keyword in scan.embeddedKeywords) {
            findings += AnalysisFinding(
                "forensics_embedded_metadata", "Image metadata carries software/edit fields", "info",
                "Embedded metadata keyword/value: ${keyword.take(80)}.",
            )
        }
        val exif = runCatching { ExifInterface(localPath) }.getOrNull()
        val software = exif?.let { runCatching { it.getAttribute(ExifInterface.TAG_SOFTWARE) }.getOrNull() }
        val userComment = exif?.let { runCatching { it.getAttribute(ExifInterface.TAG_USER_COMMENT) }.getOrNull() }
        for (value in listOfNotNull(software, userComment)) {
            val editor = ScreenshotForensics.editingSoftware(value)
            if (editor != null) {
                findings += AnalysisFinding(
                    "forensics_editor_metadata", "Editing-software metadata present", "medium",
                    "EXIF names an image editor ('${editor.take(80)}'). Photos can pass through editors normally; this is an indicator to verify the original, not proof of fraud.",
                )
            }
        }
        val ela = elaMetric(bitmap)
        if (ela != null) {
            findings += AnalysisFinding(
                "forensics_ela_metric", "Error-level recompression metric (ELA)", "info",
                "Mean recompression difference %.2f, sample max %.2f on a 0-255 scale (bounded sample). ELA varies with text, PNG source and resaving; not proof of editing.".format(ela.first, ela.second),
            )
        }
        val summary = if (findings.any { it.severity == "medium" }) {
            "Structural or metadata indicators found; heuristics only, not proof of manipulation."
        } else {
            "No structural tamper indicator found; absence of indicators is not proof the screenshot is authentic."
        }
        return EngineReport(
            engine = "image_forensics",
            status = if (findings.any { it.severity == "medium" }) EngineStatus.FINDINGS else EngineStatus.NO_FINDINGS,
            confidence = if (findings.any { it.severity == "medium" }) 0.55 else 0.40,
            summary = summary,
            findings = findings,
        )
    }

    private fun elaMetric(bitmap: Bitmap?): Pair<Double, Double>? {
        if (bitmap == null || bitmap.width <= 0 || bitmap.height <= 0) return null
        val stream = ByteArrayOutputStream()
        if (!bitmap.compress(Bitmap.CompressFormat.JPEG, 75, stream)) return null
        val recompressed = BitmapFactory.decodeByteArray(stream.toByteArray(), 0, stream.size()) ?: return null
        try {
            val w = min(bitmap.width, recompressed.width)
            val h = min(bitmap.height, recompressed.height)
            val step = max(1, max(w, h) / 128)
            var total = 0.0
            var peak = 0.0
            var count = 0
            var y = 0
            while (y < h) {
                var x = 0
                while (x < w) {
                    val a = bitmap.getPixel(x, y)
                    val b = recompressed.getPixel(x, y)
                    val diff = (abs(Color.red(a) - Color.red(b)) + abs(Color.green(a) - Color.green(b)) +
                        abs(Color.blue(a) - Color.blue(b))) / 3.0
                    total += diff
                    peak = max(peak, diff)
                    count++
                    x += step
                }
                y += step
            }
            return if (count == 0) null else (total / count) to peak
        } finally {
            recompressed.recycle()
        }
    }
}
