package com.scamstop.app.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.data.evidence.EngineStatus
import com.scamstop.app.data.evidence.ScreenshotAnalysis

@Composable
fun ScreenshotAnalysisCard(analysis: ScreenshotAnalysis) {
    Surface(
        modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surfaceVariant,
    ) {
        Column(Modifier.padding(12.dp)) {
            Text(
                text = stringResource(R.string.screenshot_analysis_title),
                style = MaterialTheme.typography.titleSmall,
            )
            analysis.fields.let { fields ->
                val parts = buildList {
                    if (fields.amounts.isNotEmpty()) add("Amount: ${fields.amounts.joinToString(", ")}")
                    if (fields.statuses.isNotEmpty()) add("Status: ${fields.statuses.joinToString(", ")}")
                    if (fields.banks.isNotEmpty()) add("Institution: ${fields.banks.joinToString(", ")}")
                    if (fields.references.isNotEmpty()) add("Ref: ${fields.references.joinToString(", ")}")
                }
                if (parts.isNotEmpty()) {
                    Spacer(Modifier.height(6.dp))
                    Text(parts.joinToString(" · "), style = MaterialTheme.typography.bodySmall)
                }
            }
            for (report in analysis.engines) {
                Spacer(Modifier.height(10.dp))
                val status = when (report.status) {
                    EngineStatus.FINDINGS -> "findings"
                    EngineStatus.NO_FINDINGS -> "no findings"
                    EngineStatus.UNAVAILABLE -> "unavailable"
                }
                Text(
                    text = "${engineLabel(report.engine)} — $status · confidence ${(report.confidence * 100).toInt()}%",
                    style = MaterialTheme.typography.labelLarge,
                    color = if (report.status == EngineStatus.FINDINGS) {
                        MaterialTheme.colorScheme.error
                    } else {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    },
                )
                Text(report.summary, style = MaterialTheme.typography.bodySmall)
                for (finding in report.findings) {
                    Text(
                        text = "• ${finding.title}: ${finding.explanation}",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }
        }
    }
}

private fun engineLabel(engine: String): String = when (engine) {
    "ocr_visual" -> "OCR & visual fields"
    "image_forensics" -> "Image forensics"
    "scam_intelligence" -> "Scam intelligence"
    else -> engine
}
