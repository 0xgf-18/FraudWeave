package com.scamstop.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.OpenInNew
import androidx.compose.material.icons.rounded.BugReport
import androidx.compose.material.icons.rounded.Code
import androidx.compose.material.icons.rounded.Policy
import androidx.compose.material.icons.rounded.Public
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.SystemUpdate
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.scamstop.app.R
import com.scamstop.app.ui.theme.ScamStopColors

private object AboutLinks {
    const val GITHUB_PROFILE = "https://github.com/0xgf-18"
    const val REPOSITORY = "https://github.com/0xgf-18/FraudWeave"
    const val ISSUES = "https://github.com/0xgf-18/FraudWeave/issues"
    const val PRIVACY = "https://0xgf-18.github.io/FraudWeave/privacy.html"
}

@Composable
fun AboutScreen(
    versionName: String,
    updateState: UpdateUiState,
    imageForensicsUrl: String?,
    onImageForensicsUrlChanged: (String?) -> Unit,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: () -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(start = 20.dp, end = 20.dp, top = 6.dp, bottom = 26.dp),
    ) {
        Text(
            stringResource(R.string.about_title),
            style = MaterialTheme.typography.headlineSmall,
            color = ScamStopColors.White,
            modifier = Modifier.semantics { heading() },
        )
        Spacer(Modifier.height(2.dp))
        Text(
            stringResource(R.string.about_subtitle),
            style = MaterialTheme.typography.bodySmall,
            color = ScamStopColors.White.copy(alpha = 0.66f),
        )
        Spacer(Modifier.height(16.dp))
        AboutProductCard(versionName)
        Spacer(Modifier.height(14.dp))
        DeveloperCard(onOpenUrl)
        Spacer(Modifier.height(14.dp))
        UpdateCard(updateState, onCheckUpdates, onDownloadUpdate, onOpenUrl)
        Spacer(Modifier.height(14.dp))
        ImageForensicsSettingsCard(imageForensicsUrl, onImageForensicsUrlChanged)
        Spacer(Modifier.height(14.dp))
        LicensingCard(onOpenUrl)
    }
}
@Composable
private fun AboutProductCard(versionName: String) {
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(26.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        stringResource(R.string.app_name),
                        style = MaterialTheme.typography.titleLarge,
                        color = ScamStopColors.Ink,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        stringResource(R.string.tagline),
                        style = MaterialTheme.typography.bodySmall,
                        color = ScamStopColors.InkMuted,
                    )
                }
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = ScamStopColors.EmeraldWash,
                    border = BorderStroke(1.dp, ScamStopColors.Emerald.copy(alpha = 0.2f)),
                ) {
                    Text(
                        stringResource(R.string.about_version, versionName),
                        style = MaterialTheme.typography.labelMedium,
                        color = ScamStopColors.EmeraldDark,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                    )
                }
            }
            Spacer(Modifier.height(14.dp))
            SectionLabel(stringResource(R.string.about_mission_title))
            Spacer(Modifier.height(4.dp))
            Text(stringResource(R.string.about_mission_body), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
            Spacer(Modifier.height(12.dp))
            SectionLabel(stringResource(R.string.about_release_title))
            Spacer(Modifier.height(4.dp))
            Text(stringResource(R.string.about_release_body), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
        }
    }
}

@Composable
private fun SectionLabel(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.labelMedium,
        color = ScamStopColors.EmeraldDark,
        fontWeight = FontWeight.Bold,
        letterSpacing = 0.4.sp,
        modifier = Modifier.semantics { heading() },
    )
}

@Composable
private fun DeveloperCard(onOpenUrl: (String) -> Unit) {
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(26.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier.size(60.dp).clip(RoundedCornerShape(18.dp))
                        .border(1.dp, ScamStopColors.EmeraldBright.copy(alpha = 0.45f), RoundedCornerShape(18.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    Image(
                        painter = painterResource(R.drawable.developer_avatar),
                        contentDescription = stringResource(R.string.about_developer_avatar),
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize(),
                    )
                }
                Spacer(Modifier.width(12.dp))
                Column(modifier = Modifier.weight(1f)) {
                    SectionLabel(stringResource(R.string.about_developer_title))
                    Spacer(Modifier.height(2.dp))
                    Text(
                        stringResource(R.string.about_developer_name),
                        style = MaterialTheme.typography.titleLarge,
                        color = ScamStopColors.Ink,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        stringResource(R.string.about_developer_handle),
                        style = MaterialTheme.typography.labelLarge,
                        color = ScamStopColors.EmeraldDark,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
            Spacer(Modifier.height(10.dp))
            Text(
                stringResource(R.string.about_developer_role),
                style = MaterialTheme.typography.titleSmall,
                color = ScamStopColors.Ink,
                fontWeight = FontWeight.SemiBold,
            )
            Spacer(Modifier.height(8.dp))
            Text(stringResource(R.string.about_developer_bio), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
            Spacer(Modifier.height(8.dp))
            Text(stringResource(R.string.about_developer_mission), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.InkSoft)
            Spacer(Modifier.height(14.dp))
            LinkButton(Icons.Rounded.Public, stringResource(R.string.about_link_github), AboutLinks.GITHUB_PROFILE, onOpenUrl, useGitHubMark = true)
            Spacer(Modifier.height(8.dp))
            LinkButton(Icons.Rounded.Code, stringResource(R.string.about_link_repo), AboutLinks.REPOSITORY, onOpenUrl)
            Spacer(Modifier.height(8.dp))
            LinkButton(Icons.Rounded.BugReport, stringResource(R.string.about_link_issues), AboutLinks.ISSUES, onOpenUrl)
        }
    }
}

@Composable
private fun ImageForensicsSettingsCard(
    currentUrl: String?,
    onSave: (String?) -> Unit,
) {
    var text by remember(currentUrl) { mutableStateOf(currentUrl.orEmpty()) }
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(26.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
            SectionLabel(stringResource(R.string.forensics_settings_title))
            Spacer(Modifier.height(4.dp))
            Text(stringResource(R.string.forensics_settings_body), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
            Spacer(Modifier.height(10.dp))
            OutlinedTextField(
                value = text,
                onValueChange = { text = it.take(300) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text(stringResource(R.string.forensics_settings_label)) },
                placeholder = { Text(stringResource(R.string.forensics_settings_hint)) },
                singleLine = true,
                shape = RoundedCornerShape(14.dp),
            )
            Spacer(Modifier.height(10.dp))
            Button(
                onClick = { onSave(text.trim().ifBlank { null }) },
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = ScamStopColors.EmeraldDark,
                    contentColor = ScamStopColors.White,
                ),
            ) {
                Text(stringResource(R.string.forensics_settings_save), fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun LicensingCard(onOpenUrl: (String) -> Unit) {
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(26.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
            SectionLabel(stringResource(R.string.about_licensing_title))
            Spacer(Modifier.height(6.dp))
            Text(stringResource(R.string.about_licensing_body), style = MaterialTheme.typography.bodyMedium, color = ScamStopColors.Ink)
            Spacer(Modifier.height(12.dp))
            LinkButton(Icons.Rounded.Policy, stringResource(R.string.about_link_privacy), AboutLinks.PRIVACY, onOpenUrl)
            Spacer(Modifier.height(12.dp))
            Text(stringResource(R.string.about_privacy_note), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
        }
    }
}

@Composable
private fun LinkButton(
    icon: ImageVector,
    label: String,
    url: String,
    onOpenUrl: (String) -> Unit,
    useGitHubMark: Boolean = false,
) {
    Surface(
        onClick = { onOpenUrl(url) },
        shape = RoundedCornerShape(14.dp),
        color = ScamStopColors.EmeraldWash,
        border = BorderStroke(1.dp, ScamStopColors.Emerald.copy(alpha = 0.2f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                painter = if (useGitHubMark) painterResource(R.drawable.ic_github) else rememberVectorPainter(icon),
                contentDescription = null,
                tint = ScamStopColors.EmeraldDark,
                modifier = Modifier.size(18.dp),
            )
            Spacer(Modifier.width(10.dp))
            Text(label, style = MaterialTheme.typography.labelLarge, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
            Icon(Icons.AutoMirrored.Rounded.OpenInNew, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(16.dp))
        }
    }
}

@Composable
private fun UpdateCard(
    updateState: UpdateUiState,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: () -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(26.dp)) {
        Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 16.dp)) {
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
                    stringResource(R.string.update_current_version, com.scamstop.app.BuildConfig.VERSION_NAME),
                    style = MaterialTheme.typography.labelSmall,
                    color = ScamStopColors.InkMuted,
                )
            }
            Spacer(Modifier.height(6.dp))
            val errorText = when (updateState.downloadError) {
                UpdateDownloadError.NO_APK -> stringResource(R.string.update_error_no_apk)
                UpdateDownloadError.CHECKSUM -> stringResource(R.string.update_error_checksum)
                UpdateDownloadError.NETWORK -> stringResource(R.string.update_error_network)
                UpdateDownloadError.INSTALLER -> stringResource(R.string.update_error_installer)
                null -> null
            }
            val status = when {
                updateState.downloading -> stringResource(R.string.update_downloading, updateState.progress ?: 0)
                errorText != null -> errorText
                updateState.installReady -> stringResource(R.string.update_ready_install, updateState.availableVersion.orEmpty())
                updateState.checking -> stringResource(R.string.update_checking)
                updateState.availableVersion != null -> stringResource(R.string.update_available, updateState.availableVersion)
                updateState.upToDate -> stringResource(R.string.update_up_to_date, com.scamstop.app.BuildConfig.VERSION_NAME)
                updateState.failed -> stringResource(R.string.update_failed)
                else -> stringResource(R.string.update_note)
            }
            Text(status, style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
            if (updateState.downloading) {
                Spacer(Modifier.height(8.dp))
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth().height(4.dp),
                    color = ScamStopColors.EmeraldDark,
                )
            }
            Spacer(Modifier.height(10.dp))
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (updateState.availableVersion != null && updateState.canInstallDirectly) {
                    Surface(
                        onClick = onDownloadUpdate,
                        enabled = !updateState.downloading,
                        shape = RoundedCornerShape(13.dp),
                        color = ScamStopColors.EmeraldDark,
                    ) {
                        Row(modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.SystemUpdate, null, tint = ScamStopColors.Cream, modifier = Modifier.size(15.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(
                                text = when {
                                    updateState.downloading -> stringResource(R.string.update_downloading, updateState.progress ?: 0)
                                    updateState.installReady -> stringResource(R.string.update_install)
                                    else -> stringResource(R.string.update_download_install)
                                },
                                style = MaterialTheme.typography.labelMedium,
                                color = ScamStopColors.Cream,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                }
                if (updateState.releaseUrl != null) {
                    Surface(
                        onClick = { onOpenUrl(updateState.releaseUrl) },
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
                    modifier = Modifier.fillMaxWidth(),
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
