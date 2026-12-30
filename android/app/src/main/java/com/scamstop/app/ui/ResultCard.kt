package com.scamstop.app.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.core.RiskBand

@Composable
fun ResultCard(result: LocalCheckResult) {
    val container = when (result.riskBand) {
        RiskBand.HIGH -> MaterialTheme.colorScheme.errorContainer
        RiskBand.SUSPICIOUS -> MaterialTheme.colorScheme.secondaryContainer
        RiskBand.LOW -> MaterialTheme.colorScheme.primaryContainer
        RiskBand.UNKNOWN -> MaterialTheme.colorScheme.surfaceVariant
    }
    val title = when (result.riskBand) {
        RiskBand.HIGH -> R.string.result_high_title
        RiskBand.SUSPICIOUS -> R.string.result_suspicious_title
        RiskBand.LOW -> R.string.result_low_title
        RiskBand.UNKNOWN -> R.string.result_inconclusive_title
    }
    val statusLabel = if (result.status == "inconclusive") {
        R.string.status_inconclusive
    } else {
        R.string.status_provisional
    }
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        colors = CardDefaults.cardColors(containerColor = container),
    ) {
        Column(Modifier.padding(16.dp)) {
            Row {
                Text(
                    text = stringResource(title),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier
                        .weight(1f)
                        .semantics { heading() },
                )
                Text(
                    text = stringResource(statusLabel),
                    style = MaterialTheme.typography.labelMedium,
                )
            }
            if (result.riskBand == RiskBand.LOW) {
                Spacer(Modifier.height(4.dp))
                Text(
                    text = stringResource(R.string.result_low_note),
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            if (result.riskBand == RiskBand.UNKNOWN) {
                Spacer(Modifier.height(4.dp))
                Text(
                    text = stringResource(R.string.result_inconclusive_note),
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.result_reasons),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            if (result.reasons.isEmpty()) {
                Text(
                    text = stringResource(R.string.no_reasons),
                    style = MaterialTheme.typography.bodyMedium,
                )
            } else {
                result.reasons.forEach { code ->
                    Text(
                        text = "• ${reasonLabel(code)}",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.result_next_step),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = nextStepLabel(result.nextStepKey),
                style = MaterialTheme.typography.bodyMedium,
            )
            Spacer(Modifier.height(12.dp))
            Text(
                text = stringResource(R.string.result_limits),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            result.limitKeys.forEach { key ->
                Text(
                    text = "• ${limitLabel(key)}",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
    }
}
