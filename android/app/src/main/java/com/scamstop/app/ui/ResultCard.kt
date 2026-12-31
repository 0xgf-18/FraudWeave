package com.scamstop.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.HelpOutline
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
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
import com.scamstop.app.ui.theme.ScamStopColors

@Composable
fun ResultCard(result: LocalCheckResult) {
    val accent: Color
    val tint: Color
    val icon: ImageVector
    when (result.riskBand) {
        RiskBand.HIGH -> { accent = ScamStopColors.Danger; tint = ScamStopColors.DangerContainer; icon = Icons.Rounded.Warning }
        RiskBand.SUSPICIOUS -> { accent = ScamStopColors.Warning; tint = ScamStopColors.WarningContainer; icon = Icons.Rounded.ErrorOutline }
        RiskBand.LOW -> { accent = ScamStopColors.EmeraldDark; tint = Color(0xFFDDF4EC); icon = Icons.Rounded.CheckCircle }
        RiskBand.UNKNOWN -> { accent = ScamStopColors.InkMuted; tint = ScamStopColors.CreamMuted; icon = Icons.AutoMirrored.Rounded.HelpOutline }
    }
    val title = when (result.riskBand) {
        RiskBand.HIGH -> R.string.result_high_title
        RiskBand.SUSPICIOUS -> R.string.result_suspicious_title
        RiskBand.LOW -> R.string.result_low_title
        RiskBand.UNKNOWN -> R.string.result_inconclusive_title
    }
    val statusLabel = if (result.status == "inconclusive") R.string.status_inconclusive else R.string.status_provisional
    CreamCard(
        modifier = Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
        shape = RoundedCornerShape(28.dp),
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier.fillMaxWidth()
                    .background(Brush.verticalGradient(listOf(tint, tint.copy(alpha = 0.66f))))
                    .padding(18.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    modifier = Modifier.size(46.dp)
                        .shadow(
                            elevation = 8.dp,
                            shape = RoundedCornerShape(15.dp),
                            clip = false,
                            ambientColor = accent.copy(alpha = 0.35f),
                            spotColor = Color.Black.copy(alpha = 0.2f),
                        )
                        .clip(RoundedCornerShape(15.dp))
                        .background(Brush.verticalGradient(listOf(accent.copy(alpha = 0.92f), accent)))
                        .border(1.dp, Color.White.copy(alpha = 0.3f), RoundedCornerShape(15.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(icon, null, tint = ScamStopColors.White, modifier = Modifier.size(24.dp))
                }
                Spacer(Modifier.width(13.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        stringResource(title),
                        style = MaterialTheme.typography.titleLarge,
                        color = ScamStopColors.Ink,
                        modifier = Modifier.semantics { heading() },
                    )
                    Spacer(Modifier.height(5.dp))
                    Surface(shape = CircleShape, color = ScamStopColors.White.copy(alpha = 0.58f)) {
                        Text(
                            stringResource(statusLabel),
                            style = MaterialTheme.typography.labelSmall,
                            color = accent,
                            fontWeight = FontWeight.Bold,
                            modifier = Modifier.padding(horizontal = 9.dp, vertical = 3.dp),
                        )
                    }
                }
            }
            Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
                if (result.riskBand == RiskBand.LOW) {
                    Text(stringResource(R.string.result_low_note), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.InkMuted)
                    Spacer(Modifier.height(14.dp))
                }
                if (result.riskBand == RiskBand.UNKNOWN) {
                    Text(stringResource(R.string.result_inconclusive_note), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.InkMuted)
                    Spacer(Modifier.height(14.dp))
                }
                SectionTitle(stringResource(R.string.result_reasons))
                Spacer(Modifier.height(8.dp))
                if (result.reasons.isEmpty()) {
                    Text(stringResource(R.string.no_reasons), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.InkMuted)
                } else {
                    result.reasons.forEach { code ->
                        Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.Top) {
                            Box(Modifier.padding(top = 7.dp).size(6.dp).clip(CircleShape).background(accent))
                            Spacer(Modifier.width(9.dp))
                            Text(reasonLabel(code), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
                        }
                    }
                }
                Spacer(Modifier.height(14.dp))
                Surface(
                    shape = RoundedCornerShape(18.dp),
                    color = ScamStopColors.PeachWash,
                    border = BorderStroke(1.dp, ScamStopColors.PeachDeep.copy(alpha = 0.16f)),
                ) {
                    Column(modifier = Modifier.fillMaxWidth().background(
                        Brush.verticalGradient(listOf(ScamStopColors.CreamHigh.copy(alpha = 0.55f), ScamStopColors.PeachWash)),
                    ).padding(14.dp)) {
                        Text(stringResource(R.string.result_next_step), style = MaterialTheme.typography.labelLarge, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(4.dp))
                        Text(nextStepLabel(result.nextStepKey), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
                    }
                }
                Spacer(Modifier.height(14.dp))
                SectionTitle(stringResource(R.string.result_limits))
                Spacer(Modifier.height(6.dp))
                result.limitKeys.forEach { key ->
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.Top) {
                        Text("•", style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
                        Spacer(Modifier.width(6.dp))
                        Text(limitLabel(key), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
                    }
                }
            }
        }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, color = ScamStopColors.Ink, fontWeight = FontWeight.SemiBold)
}
