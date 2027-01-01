package com.scamstop.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.ImageSearch
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.data.remote.ImageForensicsOutcome
import com.scamstop.app.data.remote.ImageForensicsResponse
import com.scamstop.app.data.remote.ImageForensicsUiState
import com.scamstop.app.ui.theme.ScamStopColors
import java.util.Locale

@Composable
fun ImageForensicsCard(state: ImageForensicsUiState) {
    when (state) {
        ImageForensicsUiState.Idle -> Unit
        ImageForensicsUiState.Loading -> CreamCard(modifier = Modifier.fillMaxWidth()) {
            Row(Modifier.fillMaxWidth().padding(18.dp), verticalAlignment = Alignment.CenterVertically) {
                CircularProgressIndicator(Modifier.size(22.dp), color = ScamStopColors.EmeraldDark, strokeWidth = 2.5.dp)
                Spacer(Modifier.width(12.dp))
                Text(stringResource(R.string.forensics_analyzing), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
            }
        }
        is ImageForensicsUiState.Done -> ImageForensicsOutcomeCard(state.outcome)
    }
}

@Composable
private fun ImageForensicsOutcomeCard(outcome: ImageForensicsOutcome) {
    val response = when (outcome) {
        is ImageForensicsOutcome.Success -> outcome.analysis
        is ImageForensicsOutcome.Inconclusive -> outcome.analysis
        is ImageForensicsOutcome.ModelUnavailable -> outcome.partialAnalysis
        else -> null
    }
    CreamCard(modifier = Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
        Column(Modifier.fillMaxWidth().padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(34.dp).clip(RoundedCornerShape(12.dp)).background(ScamStopColors.PeachWash), contentAlignment = Alignment.Center) {
                    Icon(Icons.Rounded.ImageSearch, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(20.dp))
                }
                Spacer(Modifier.width(10.dp))
                Text(stringResource(R.string.forensics_title), style = MaterialTheme.typography.titleLarge, color = ScamStopColors.Ink, modifier = Modifier.semantics { heading() })
            }
            Spacer(Modifier.height(12.dp))
            if (response != null) {
                ForensicsResponseBody(response, inconclusive = outcome is ImageForensicsOutcome.Inconclusive)
                if (outcome is ImageForensicsOutcome.ModelUnavailable) {
                    Spacer(Modifier.height(10.dp))
                    Text(stringResource(R.string.forensics_model_unavailable), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.Warning)
                }
            } else {
                ForensicsFailureBody(outcome)
            }
            Spacer(Modifier.height(12.dp))
            Text(stringResource(R.string.forensics_limits_note), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
        }
    }
}

@Composable
private fun ForensicsResponseBody(response: ImageForensicsResponse, inconclusive: Boolean) {
    val category = response.assessment.category
    Text(
        stringResource(categoryRes(category)),
        style = MaterialTheme.typography.titleMedium,
        color = if (category == "potentially_ai_generated" || category == "potentially_manipulated") ScamStopColors.Danger else ScamStopColors.EmeraldDark,
        fontWeight = FontWeight.SemiBold,
    )
    val aiScore = response.aiGeneratedImage.score ?: response.moduleResults?.aiDetection?.probability
    if (aiScore != null) {
        Spacer(Modifier.height(6.dp))
        Text(
            stringResource(R.string.forensics_ai_score, formatPercent(aiScore)),
            style = MaterialTheme.typography.bodyMedium,
            color = ScamStopColors.Ink,
        )
    }
    response.manipulation?.let { manipulation ->
        val state = manipulation.assessment ?: if (manipulation.suspected) {
            stringResource(R.string.forensics_manipulation_suspected)
        } else {
            stringResource(R.string.forensics_manipulation_none)
        }
        Spacer(Modifier.height(4.dp))
        Text(stringResource(R.string.forensics_manipulation, state), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
    }
    val fields = response.ocrFindings?.fields.orEmpty()
    val amount = fieldValue(fields, "amount")
    val currency = fieldValue(fields, "currency")
    if (amount != null || currency != null) {
        Spacer(Modifier.height(4.dp))
        Text(
            listOfNotNull(
                amount?.let { stringResource(R.string.forensics_amount, it) },
                currency?.let { stringResource(R.string.forensics_currency, it) },
            ).joinToString(" · "),
            style = MaterialTheme.typography.bodyMedium,
            color = ScamStopColors.Ink,
        )
    }
    response.paymentVerification?.let { payment ->
        Spacer(Modifier.height(4.dp))
        val status = if (payment.status == "not_verified") {
            stringResource(R.string.forensics_payment_not_verified)
        } else {
            payment.status
        }
        Text(stringResource(R.string.forensics_payment_status, status), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
    }
    if (response.findings.isNotEmpty()) {
        Spacer(Modifier.height(10.dp))
        Text(stringResource(R.string.forensics_findings), style = MaterialTheme.typography.labelLarge, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(4.dp))
        response.findings.mapNotNull { it.message }.distinct().take(12).forEach { message ->
            Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.Top) {
                Box(Modifier.padding(top = 7.dp).size(5.dp).clip(CircleShape).background(ScamStopColors.PeachDeep))
                Spacer(Modifier.width(7.dp))
                Text(message, style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
            }
        }
    }
    if (inconclusive) {
        Spacer(Modifier.height(8.dp))
        Text(stringResource(R.string.forensics_inconclusive_note), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
    }
}

private fun categoryRes(category: String): Int = when (category) {
    "likely_authentic" -> R.string.forensics_category_likely_authentic
    "potentially_manipulated" -> R.string.forensics_category_potentially_manipulated
    "potentially_ai_generated" -> R.string.forensics_category_potentially_ai_generated
    "analysis_failed" -> R.string.forensics_category_analysis_failed
    else -> R.string.forensics_category_inconclusive
}

private fun formatPercent(score: Double): String =
    String.format(Locale.US, "%.0f%%", score.coerceIn(0.0, 1.0) * 100.0)

private fun fieldValue(fields: Map<String, Any>, key: String): String? {
    val raw = fields[key] ?: return null
    val value = if (raw is Map<*, *>) raw["value"] else raw
    return value?.toString()?.takeIf { it.isNotBlank() }
}

@Composable
private fun ForensicsFailureBody(outcome: ImageForensicsOutcome) {
    val message = when (outcome) {
        is ImageForensicsOutcome.UnsupportedInput -> outcome.message
        is ImageForensicsOutcome.ServerUnavailable -> outcome.message
        is ImageForensicsOutcome.Timeout -> outcome.message
        is ImageForensicsOutcome.Failed -> outcome.message
        is ImageForensicsOutcome.ModelUnavailable -> outcome.message
        else -> ""
    }
    Row(verticalAlignment = Alignment.Top) {
        Icon(Icons.Rounded.WarningAmber, null, tint = ScamStopColors.Warning, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(8.dp))
        Text(message.ifBlank { stringResource(R.string.forensics_unavailable) }, style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
    }
}
