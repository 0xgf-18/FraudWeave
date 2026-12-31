package com.scamstop.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.OpenInNew
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.History
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.SystemUpdate
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.scamstop.app.BuildConfig
import com.scamstop.app.R
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.ui.theme.ScamStopColors
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun HistoryScreen(
    history: List<CheckHistoryEntity>,
    onClear: () -> Unit,
    onExportComplaint: (CheckHistoryEntity) -> Unit,
    updateState: UpdateUiState,
    onCheckUpdates: () -> Unit,
    onOpenRelease: (String) -> Unit,
) {
    Column(modifier = Modifier.fillMaxSize().padding(start = 20.dp, end = 20.dp, top = 6.dp)) {
        Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    stringResource(R.string.history_title),
                    style = MaterialTheme.typography.headlineSmall,
                    color = ScamStopColors.White,
                    modifier = Modifier.semantics { heading() },
                )
                Spacer(Modifier.height(2.dp))
                Text(stringResource(R.string.history_subtitle), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.White.copy(alpha = 0.66f))
            }
            if (history.isNotEmpty()) {
                val clearInteraction = remember { MutableInteractionSource() }
                Surface(
                    onClick = onClear,
                    modifier = Modifier.pressFeedback(clearInteraction, pressedScale = 0.95f)
                        .glassSurface(CircleShape, topAlpha = 0.15f, bottomAlpha = 0.06f),
                    shape = CircleShape,
                    color = Color.Transparent,
                    interactionSource = clearInteraction,
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 11.dp, vertical = 7.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(Icons.Rounded.DeleteOutline, null, tint = ScamStopColors.Peach, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(5.dp))
                        Text(stringResource(R.string.history_clear), style = MaterialTheme.typography.labelMedium, color = ScamStopColors.Peach, fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }
        if (history.isEmpty()) {
            Spacer(Modifier.height(18.dp))
            CreamCard(modifier = Modifier.fillMaxWidth()) {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 32.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Box(
                        modifier = Modifier.size(68.dp)
                            .shadow(
                                elevation = 10.dp,
                                shape = RoundedCornerShape(22.dp),
                                clip = false,
                                ambientColor = ScamStopColors.Emerald.copy(alpha = 0.35f),
                                spotColor = Color.Black.copy(alpha = 0.16f),
                            )
                            .clip(RoundedCornerShape(22.dp))
                            .background(Brush.verticalGradient(listOf(ScamStopColors.CreamHigh, ScamStopColors.PeachWash)))
                            .border(1.dp, ScamStopColors.PeachDeep.copy(alpha = 0.22f), RoundedCornerShape(22.dp)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Rounded.History, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(30.dp))
                    }
                    Spacer(Modifier.height(18.dp))
                    Text(stringResource(R.string.history_empty_title), style = MaterialTheme.typography.titleLarge, color = ScamStopColors.Ink, textAlign = TextAlign.Center, modifier = Modifier.semantics { heading() })
                    Spacer(Modifier.height(6.dp))
                    Text(stringResource(R.string.history_empty_body), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.InkMuted, textAlign = TextAlign.Center)
                }
            }
            Spacer(Modifier.height(12.dp))
            UpdateCard(updateState, onCheckUpdates, onOpenRelease)
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(top = 14.dp, bottom = 20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                items(history, key = { it.id }) { item ->
                    HistoryCard(item = item, onExportComplaint = { onExportComplaint(item) })
                }
                item { UpdateCard(updateState, onCheckUpdates, onOpenRelease) }
            }
        }
    }
}

@Composable
private fun UpdateCard(
    updateState: UpdateUiState,
    onCheckUpdates: () -> Unit,
    onOpenRelease: (String) -> Unit,
) {
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.SystemUpdate, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(
                    stringResource(R.string.update_title),
                    style = MaterialTheme.typography.titleSmall,
                    color = ScamStopColors.Ink,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    stringResource(R.string.update_current_version, BuildConfig.VERSION_NAME),
                    style = MaterialTheme.typography.labelSmall,
                    color = ScamStopColors.InkMuted,
                )
            }
            Spacer(Modifier.height(6.dp))
            val status = when {
                updateState.checking -> stringResource(R.string.update_checking)
                updateState.availableVersion != null -> stringResource(R.string.update_available, updateState.availableVersion)
                updateState.upToDate -> stringResource(R.string.update_up_to_date, BuildConfig.VERSION_NAME)
                updateState.failed -> stringResource(R.string.update_failed)
                else -> stringResource(R.string.update_note)
            }
            Text(status, style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (updateState.releaseUrl != null) {
                    Surface(
                        onClick = { onOpenRelease(updateState.releaseUrl) },
                        shape = RoundedCornerShape(13.dp),
                        color = ScamStopColors.EmeraldDark,
                    ) {
                        Row(modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.AutoMirrored.Rounded.OpenInNew, null, tint = ScamStopColors.Cream, modifier = Modifier.size(15.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(stringResource(R.string.update_open), style = MaterialTheme.typography.labelMedium, color = ScamStopColors.Cream, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
                Surface(
                    onClick = onCheckUpdates,
                    enabled = !updateState.checking,
                    shape = RoundedCornerShape(13.dp),
                    color = ScamStopColors.EmeraldWash,
                    border = BorderStroke(1.dp, ScamStopColors.Emerald.copy(alpha = 0.18f)),
                ) {
                    Row(modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Refresh, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(15.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(stringResource(R.string.update_check), style = MaterialTheme.typography.labelMedium, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }
    }
}

@Composable
private fun HistoryCard(item: CheckHistoryEntity, onExportComplaint: () -> Unit) {
    val accent: Color
    val tint: Color
    when (item.riskBand) {
        "HIGH" -> { accent = ScamStopColors.Danger; tint = ScamStopColors.DangerContainer }
        "SUSPICIOUS" -> { accent = ScamStopColors.Warning; tint = ScamStopColors.WarningContainer }
        "UNKNOWN" -> { accent = ScamStopColors.InkMuted; tint = ScamStopColors.CreamMuted }
        else -> { accent = ScamStopColors.EmeraldDark; tint = Color(0xFFDDF4EC) }
    }
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(24.dp)) {
        Row(modifier = Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
            Box(
                modifier = Modifier.width(4.dp).fillMaxHeight().background(
                    Brush.verticalGradient(listOf(accent, accent.copy(alpha = 0.35f))),
                ),
            )
            Column(modifier = Modifier.weight(1f).padding(start = 14.dp, end = 16.dp, top = 15.dp, bottom = 10.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Surface(shape = CircleShape, color = tint, border = BorderStroke(1.dp, accent.copy(alpha = 0.14f))) {
                    Row(modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(6.dp).clip(CircleShape).background(accent))
                        Spacer(Modifier.width(6.dp))
                        Text(bandLabel(item.riskBand), style = MaterialTheme.typography.labelMedium, color = accent, fontWeight = FontWeight.SemiBold)
                    }
                }
                Spacer(Modifier.weight(1f))
                Text(
                    SimpleDateFormat("MMM d, HH:mm", Locale.getDefault()).format(Date(item.createdAt)),
                    style = MaterialTheme.typography.labelSmall,
                    color = ScamStopColors.InkMuted,
                )
            }
            Spacer(Modifier.height(10.dp))
            Text(
                item.inputPreview.ifBlank { item.kind.lowercase() },
                style = MaterialTheme.typography.bodyMedium,
                color = ScamStopColors.Ink,
                maxLines = 3,
                overflow = TextOverflow.Ellipsis,
            )
            Spacer(Modifier.height(6.dp))
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                val exportInteraction = remember { MutableInteractionSource() }
                Surface(
                    onClick = onExportComplaint,
                    modifier = Modifier.pressFeedback(exportInteraction, pressedScale = 0.96f),
                    shape = RoundedCornerShape(13.dp),
                    color = ScamStopColors.EmeraldWash,
                    border = BorderStroke(1.dp, ScamStopColors.Emerald.copy(alpha = 0.18f)),
                    interactionSource = exportInteraction,
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 11.dp, vertical = 7.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(Icons.Rounded.Share, null, modifier = Modifier.size(15.dp), tint = ScamStopColors.EmeraldDark)
                        Spacer(Modifier.width(6.dp))
                        Text(stringResource(R.string.export_complaint), style = MaterialTheme.typography.labelMedium, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.SemiBold)
                    }
                }
            }
            }
        }
    }
}

@Composable
private fun bandLabel(band: String): String = stringResource(
    when (band) {
        "HIGH" -> R.string.band_high
        "SUSPICIOUS" -> R.string.band_suspicious
        "UNKNOWN" -> R.string.band_unknown
        else -> R.string.band_low
    },
)
