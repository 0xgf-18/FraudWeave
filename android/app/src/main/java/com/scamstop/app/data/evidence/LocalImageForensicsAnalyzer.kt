package com.scamstop.app.data.evidence

import android.graphics.BitmapFactory
import com.scamstop.app.data.remote.ImageForensicsAi
import com.scamstop.app.data.remote.ImageForensicsAiModule
import com.scamstop.app.data.remote.ImageForensicsAssessment
import com.scamstop.app.data.remote.ImageForensicsFinding
import com.scamstop.app.data.remote.ImageForensicsInput
import com.scamstop.app.data.remote.ImageForensicsManipulation
import com.scamstop.app.data.remote.ImageForensicsModules
import com.scamstop.app.data.remote.ImageForensicsOutcome
import com.scamstop.app.data.remote.ImageForensicsResponse
import javax.inject.Inject
import javax.inject.Singleton

/**
 * On-device triage for screenshots and photos: container markers, EXIF tags,
 * JPEG recompression (ELA), noise residual and 8-pixel blockiness.
 * AI-image detection, OCR and payment verification are not bundled locally.
 */
@Singleton
class LocalImageForensicsAnalyzer @Inject constructor() {
    fun analyze(imageBytes: ByteArray, filename: String, mimeType: String): ImageForensicsOutcome {
        val started = System.currentTimeMillis()
        if (imageBytes.isEmpty()) {
            return ImageForensicsOutcome.UnsupportedInput("empty_file", "Image is empty.")
        }
        val container = ImageContainerInspector.inspect(imageBytes)
            ?: return ImageForensicsOutcome.UnsupportedInput(
                "unsupported_type",
                "Only PNG, JPEG and WebP images can be inspected.",
            )
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(imageBytes, 0, imageBytes.size, bounds)
        val width = bounds.outWidth
        val height = bounds.outHeight
        if (width <= 0 || height <= 0) {
            return ImageForensicsOutcome.UnsupportedInput("image_unreadable", "Image could not be decoded.")
        }
        if (width > 12_000 || height > 12_000 || width.toLong() * height > 40_000_000L) {
            return ImageForensicsOutcome.UnsupportedInput(
                "image_dimensions_exceed_limit",
                "Image dimensions exceed the 12,000 px / 40 MP safety limit.",
            )
        }
        val bitmap = LocalImageSignals.decodeBounded(imageBytes)
            ?: return ImageForensicsOutcome.UnsupportedInput("image_unreadable", "Image could not be decoded.")
        val metadata = LocalImageMetadata.read(imageBytes)
        val signals = try {
            LocalImageSignals.analyze(bitmap)
        } finally {
            bitmap.recycle()
        }

        val findings = mutableListOf<ImageForensicsFinding>()
        metadata.findings.forEach { f ->
            findings += ImageForensicsFinding(
                id = f.code,
                category = "metadata",
                code = f.code,
                severity = f.severity,
                message = f.message,
                source = "on_device",
            )
        }
        if (!container.valid) {
            findings += finding("structure", "container_warning", "medium",
                "Container check warning: ${container.reason ?: "unexpected structure"}.")
        }
        if (container.hasC2paMarker) {
            findings += finding("structure", "c2pa_marker", "info",
                "C2PA/JUMBF metadata marker present; signature was not verified on-device.")
        }
        if (container.trailingBytes > 0) {
            findings += finding("structure", "png_trailing_bytes", "medium",
                "PNG has ${container.trailingBytes} byte(s) after IEND; appended data is possible.")
        }
        val strongest = container.chunkOrMarkerCount
        findings += finding("structure", "container_ok", "info",
            "${container.format.uppercase()} container: $width×$height, $strongest chunk/marker entries.")

        val bothAnomalies = signals.elaOutliers > 0 && signals.noiseOutliers > 0
        findings += finding("ela", "ela_summary", if (signals.elaOutliers > 0) "low" else "info",
            "Error-level analysis (JPEG q90): mean %.2f, outlier cells %d of block grid."
                .format(signals.elaMean, signals.elaOutliers))
        findings += finding("noise", "noise_residual", if (signals.noiseOutliers > 0) "low" else "info",
            "Laplacian noise residual: mean %.2f, outlier cells %d of block grid."
                .format(signals.noiseMean, signals.noiseOutliers))
        findings += finding("compression", "blockiness", "info",
            "8-pixel blockiness indicator %.2f%s."
                .format(signals.blockiness, if (signals.blockiness > 1.25) " (ordinary JPEG compression possible)" else ""))
        findings += finding("ai", "ai_model_unavailable", "info",
            "AI-generated image detection is not bundled on-device; no AI score was produced. Configure a self-hosted server for that module.")
        findings += finding("ocr", "ocr_unavailable", "info",
            "OCR, receipt fields and payment verification require a configured server; local analysis uses container, metadata and pixel signals only.")

        val manipulation = ImageForensicsManipulation(
            valid = true,
            assessment = if (bothAnomalies) "localized_anomaly_hypothesis" else "classical_triage_only",
            suspected = bothAnomalies,
            likelihood = "low",
            confidence = "low",
            ordinaryProcessing = emptyList(),
        )
        val response = ImageForensicsResponse(
            schema = "local-image-forensics-1",
            apiVersion = "0.2.6-local",
            requestId = null,
            assessment = ImageForensicsAssessment(
                category = "inconclusive",
                label = "On-device triage only",
                basis = listOf("container", "metadata", "ela", "noise_residual", "blockiness"),
                isFraudConclusion = false,
            ),
            aiGeneratedImage = ImageForensicsAi(
                supported = false,
                score = null,
                classification = "not_available",
                note = "AI-image model not bundled on-device",
            ),
            manipulation = manipulation,
            metadataFindings = mapOf(
                "tags" to metadata.tags,
                "format" to container.format,
                "width" to width,
                "height" to height,
                "has_c2pa_marker" to container.hasC2paMarker,
                "analysis_width" to signals.analysisWidth,
                "analysis_height" to signals.analysisHeight,
            ),
            ocrFindings = null,
            paymentVerification = null,
            moduleResults = ImageForensicsModules(
                aiDetection = ImageForensicsAiModule(
                    status = "unavailable",
                    available = false,
                    reason = "not_bundled_on_device",
                ),
                metadata = mapOf("local" to true, "tags" to metadata.tags),
                forensics = mapOf(
                    "source" to "on_device",
                    "ela_mean" to signals.elaMean,
                    "ela_outliers" to signals.elaOutliers,
                    "noise_mean" to signals.noiseMean,
                    "noise_outliers" to signals.noiseOutliers,
                    "blockiness" to signals.blockiness,
                ),
            ),
            findings = findings,
            limitations = listOf(
                "Classical forensic signals are supporting only and miss clean or localized edits.",
                "Missing metadata is not proof of manipulation.",
                "AI-image detection, OCR and payment verification are unavailable without a server.",
            ),
            processingMs = System.currentTimeMillis() - started,
            input = ImageForensicsInput(mediaType = container.format, sizeBytes = imageBytes.size.toLong()),
        )
        return ImageForensicsOutcome.Inconclusive(response)
    }

    private fun finding(category: String, code: String, severity: String, message: String) =
        ImageForensicsFinding(
            id = code,
            category = category,
            code = code,
            severity = severity,
            message = message,
            source = "on_device",
        )
}
