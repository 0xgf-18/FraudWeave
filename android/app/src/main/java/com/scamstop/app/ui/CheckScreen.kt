package com.scamstop.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.Crossfade
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.core.CheckKind
import com.scamstop.app.data.remote.ImageForensicsUiState
import com.scamstop.app.ui.theme.ScamStopColors

@Composable
fun CheckScreen(
    state: CheckUiState,
    imageForensicsState: ImageForensicsUiState,
    forensicsConfigured: Boolean,
    onKindSelected: (CheckKind) -> Unit,
    onInputChanged: (String) -> Unit,
    onScreenshotPicked: (String) -> Unit,
    onAnalyzeImage: (String) -> Unit,
    onSubmit: () -> Unit,
) {
    val screenshotPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent(),
    ) { uri -> if (uri != null) onScreenshotPicked(uri.toString()) }

    Column(
        modifier = Modifier.fillMaxWidth().imePadding().verticalScroll(rememberScrollState())
            .padding(start = 20.dp, end = 20.dp, top = 4.dp, bottom = 26.dp),
    ) {
        Box(
            modifier = Modifier.glassSurface(
                shape = CircleShape,
                topAlpha = 0.16f,
                bottomAlpha = 0.06f,
                borderTopAlpha = 0.3f,
            ),
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.size(6.dp).clip(CircleShape).background(ScamStopColors.Peach))
                Spacer(Modifier.width(7.dp))
                Text(stringResource(R.string.hero_eyebrow), style = MaterialTheme.typography.labelMedium, color = ScamStopColors.Peach, fontWeight = FontWeight.SemiBold)
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(stringResource(R.string.hero_title), style = MaterialTheme.typography.displaySmall, color = ScamStopColors.White)
        Spacer(Modifier.height(8.dp))
        Text(
            stringResource(R.string.hero_subtitle),
            style = MaterialTheme.typography.bodyMedium,
            color = ScamStopColors.White.copy(alpha = 0.72f),
            modifier = Modifier.fillMaxWidth(0.94f),
        )
        Spacer(Modifier.height(18.dp))
        CreamCard(
            modifier = Modifier.fillMaxWidth().animateContentSize(
                animationSpec = spring(dampingRatio = 0.82f, stiffness = 380f),
            ),
        ) {
            Column(modifier = Modifier.fillMaxWidth().padding(18.dp)) {
                Column(modifier = Modifier.fillMaxWidth()) {
                    Text(
                        stringResource(R.string.check_title),
                        style = MaterialTheme.typography.titleLarge,
                        color = ScamStopColors.Ink,
                        modifier = Modifier.semantics { heading() },
                    )
                    Spacer(Modifier.height(2.dp))
                    Text(stringResource(R.string.check_subtitle), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
                }
                Spacer(Modifier.height(14.dp))
                KindSelector(selected = state.kind, onKindSelected = onKindSelected)
                Spacer(Modifier.height(14.dp))
                Crossfade(
                    targetState = state.kind,
                    animationSpec = tween(190),
                    label = "inputMode",
                ) { kind ->
                    if (kind == CheckKind.SCREENSHOT) {
                        ScreenshotInput(state = state, onInputChanged = onInputChanged, onPick = { screenshotPicker.launch("image/*") })
                    } else {
                        TextInput(state = state, onInputChanged = onInputChanged)
                    }
                }
                if (
                    state.kind == CheckKind.SCREENSHOT &&
                    forensicsConfigured &&
                    state.screenshotEvidenceId != null &&
                    state.screenshotUri != null
                ) {
                    Spacer(Modifier.height(10.dp))
                    ForensicsActionButton(
                        loading = imageForensicsState == ImageForensicsUiState.Loading,
                        enabled = !state.isImportingScreenshot && !state.isChecking &&
                            imageForensicsState != ImageForensicsUiState.Loading,
                        onClick = { state.screenshotUri?.let(onAnalyzeImage) },
                    )
                }
                state.errorKey?.let { key ->
                    Spacer(Modifier.height(10.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
                        verticalAlignment = Alignment.Top,
                    ) {
                        Icon(Icons.Rounded.ErrorOutline, null, tint = ScamStopColors.Danger, modifier = Modifier.size(17.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(errorLabel(key), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.Danger)
                    }
                }
                Spacer(Modifier.height(14.dp))
                CheckButton(
                    loading = state.isChecking,
                    enabled = !state.isChecking && !state.isImportingScreenshot,
                    onClick = onSubmit,
                )
            }
        }
        AnimatedVisibility(
            visible = state.result != null,
            enter = fadeIn(tween(260)) + slideInVertically(tween(300)) { it / 12 },
            exit = fadeOut(tween(140)),
        ) {
            Column {
                Spacer(Modifier.height(18.dp))
                state.result?.let { ResultCard(it) }
            }
        }
        if (state.kind == CheckKind.SCREENSHOT && imageForensicsState != ImageForensicsUiState.Idle) {
            Spacer(Modifier.height(14.dp))
            ImageForensicsCard(imageForensicsState)
        }
        Spacer(Modifier.height(16.dp))
        Row(
            modifier = Modifier.fillMaxWidth()
                .glassSurface(
                    shape = RoundedCornerShape(18.dp),
                    topAlpha = 0.07f,
                    bottomAlpha = 0.025f,
                    borderTopAlpha = 0.14f,
                    borderBottomAlpha = 0.04f,
                )
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.Top,
        ) {
            Icon(Icons.Rounded.Lock, null, tint = ScamStopColors.Peach.copy(alpha = 0.72f), modifier = Modifier.size(14.dp))
            Spacer(Modifier.width(7.dp))
            Text(stringResource(R.string.disclaimer), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.White.copy(alpha = 0.62f))
        }
    }
}

@Composable
private fun ForensicsActionButton(loading: Boolean, enabled: Boolean, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        color = ScamStopColors.CreamHigh,
        border = BorderStroke(1.dp, ScamStopColors.PeachDeep.copy(alpha = 0.35f)),
    ) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (loading) {
                    CircularProgressIndicator(Modifier.size(18.dp), color = ScamStopColors.EmeraldDark, strokeWidth = 2.dp)
                } else {
                    Icon(Icons.Rounded.ImageSearch, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(19.dp))
                }
                Spacer(Modifier.width(8.dp))
                Text(
                    stringResource(if (loading) R.string.forensics_analyzing else R.string.forensics_button),
                    style = MaterialTheme.typography.labelLarge,
                    color = ScamStopColors.EmeraldDark,
                    fontWeight = FontWeight.Bold,
                )
            }
            Spacer(Modifier.height(4.dp))
            Text(
                stringResource(R.string.forensics_button_note),
                style = MaterialTheme.typography.bodySmall,
                color = ScamStopColors.InkMuted,
            )
        }
    }
}

@Composable
private fun KindSelector(selected: CheckKind, onKindSelected: (CheckKind) -> Unit) {
    val tabs = listOf(
        Triple(CheckKind.MESSAGE, Icons.Rounded.ChatBubble, R.string.kind_message),
        Triple(CheckKind.LINK, Icons.Rounded.Link, R.string.kind_link),
        Triple(CheckKind.SCREENSHOT, Icons.Rounded.Image, R.string.kind_screenshot),
    )
    val shape = RoundedCornerShape(18.dp)
    BoxWithConstraints(
        modifier = Modifier.fillMaxWidth()
            .clip(shape)
            .background(ScamStopColors.CreamMuted)
            .border(1.dp, ScamStopColors.Hairline.copy(alpha = 0.75f), shape)
            .padding(4.dp),
    ) {
        val gap = 4.dp
        val itemWidth = (maxWidth - gap * 2) / 3
        val selectedIndex = tabs.indexOfFirst { it.first == selected }.coerceAtLeast(0)
        val indicatorOffset by animateDpAsState(
            targetValue = itemWidth * selectedIndex + gap * selectedIndex,
            animationSpec = spring(dampingRatio = 0.78f, stiffness = 460f),
            label = "kindIndicator",
        )
        Box(
            modifier = Modifier
                .offset(x = indicatorOffset)
                .width(itemWidth)
                .height(56.dp)
                .shadow(
                    elevation = 8.dp,
                    shape = RoundedCornerShape(14.dp),
                    clip = false,
                    ambientColor = ScamStopColors.EmeraldDark.copy(alpha = 0.35f),
                    spotColor = Color.Black.copy(alpha = 0.18f),
                )
                .clip(RoundedCornerShape(14.dp))
                .background(Brush.verticalGradient(listOf(ScamStopColors.Emerald, ScamStopColors.EmeraldDark)))
                .border(
                    width = 1.dp,
                    brush = Brush.verticalGradient(
                        listOf(Color.White.copy(alpha = 0.38f), Color.White.copy(alpha = 0.04f)),
                    ),
                    shape = RoundedCornerShape(14.dp),
                ),
        )
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(gap)) {
            tabs.forEach { (kind, icon, labelRes) ->
                KindTab(
                    modifier = Modifier.weight(1f),
                    selected = selected == kind,
                    icon = icon,
                    label = stringResource(labelRes),
                    onClick = { onKindSelected(kind) },
                )
            }
        }
    }
}

@Composable
private fun KindTab(modifier: Modifier, selected: Boolean, icon: ImageVector, label: String, onClick: () -> Unit) {
    val interaction = remember { MutableInteractionSource() }
    val fg by animateColorAsState(
        targetValue = if (selected) ScamStopColors.White else ScamStopColors.InkMuted,
        animationSpec = tween(180),
        label = "kindTint",
    )
    Column(
        modifier = modifier.height(56.dp)
            .pressFeedback(interaction, pressedScale = 0.97f)
            .clip(RoundedCornerShape(14.dp))
            .selectable(
                selected = selected,
                interactionSource = interaction,
                indication = null,
                role = Role.Tab,
                onClick = onClick,
            )
            .padding(horizontal = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(
            icon,
            null,
            tint = fg,
            modifier = Modifier.size(19.dp).graphicsLayer { scaleX = if (selected) 1.04f else 1f; scaleY = if (selected) 1.04f else 1f },
        )
        Spacer(Modifier.height(3.dp))
        Text(label, style = MaterialTheme.typography.labelSmall, color = fg, fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun CheckButton(loading: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val interaction = remember { MutableInteractionSource() }
    val shape = RoundedCornerShape(18.dp)
    Surface(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth().height(54.dp)
            .pressFeedback(interaction, pressedScale = 0.98f)
            .shadow(
                elevation = if (enabled) 12.dp else 0.dp,
                shape = shape,
                clip = false,
                ambientColor = ScamStopColors.Emerald.copy(alpha = 0.45f),
                spotColor = Color.Black.copy(alpha = 0.28f),
            )
            .clip(shape)
            .background(
                if (enabled) Brush.verticalGradient(listOf(ScamStopColors.Emerald, ScamStopColors.EmeraldDark))
                else Brush.verticalGradient(listOf(ScamStopColors.CreamMuted, ScamStopColors.CreamMuted)),
            )
            .border(
                width = 1.dp,
                brush = Brush.verticalGradient(
                    listOf(Color.White.copy(alpha = 0.35f), Color.White.copy(alpha = 0.03f)),
                ),
                shape = shape,
            ),
        shape = shape,
        color = Color.Transparent,
        contentColor = if (enabled) ScamStopColors.White else ScamStopColors.InkMuted,
        interactionSource = interaction,
    ) {
        Crossfade(targetState = loading, animationSpec = tween(160), label = "checkButton") { checking ->
            Row(
                modifier = Modifier.fillMaxSize(),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (checking) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), color = ScamStopColors.White, strokeWidth = 2.dp)
                    Spacer(Modifier.width(10.dp))
                    Text(stringResource(R.string.checking), style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
                } else {
                    Icon(Icons.Rounded.Search, null, modifier = Modifier.size(19.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(stringResource(R.string.check_button), style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

@Composable
private fun fieldColors() = OutlinedTextFieldDefaults.colors(
    focusedTextColor = ScamStopColors.Ink,
    unfocusedTextColor = ScamStopColors.Ink,
    focusedContainerColor = ScamStopColors.CreamHigh,
    unfocusedContainerColor = ScamStopColors.CreamHigh,
    disabledContainerColor = ScamStopColors.CreamHigh,
    cursorColor = ScamStopColors.Emerald,
    focusedBorderColor = ScamStopColors.Emerald,
    unfocusedBorderColor = ScamStopColors.Hairline,
    focusedLabelColor = ScamStopColors.EmeraldDark,
    unfocusedLabelColor = ScamStopColors.InkMuted,
    focusedPlaceholderColor = ScamStopColors.InkMuted.copy(alpha = 0.72f),
    unfocusedPlaceholderColor = ScamStopColors.InkMuted.copy(alpha = 0.72f),
    focusedLeadingIconColor = ScamStopColors.EmeraldDark,
    unfocusedLeadingIconColor = ScamStopColors.InkMuted,
)

@Composable
private fun TextInput(state: CheckUiState, onInputChanged: (String) -> Unit) {
    val isLink = state.kind == CheckKind.LINK
    OutlinedTextField(
        value = state.input,
        onValueChange = onInputChanged,
        modifier = Modifier.fillMaxWidth(),
        textStyle = MaterialTheme.typography.bodyMedium.copy(color = ScamStopColors.Ink),
        placeholder = {
            Text(
                stringResource(if (isLink) R.string.input_link_hint else R.string.input_message_hint),
                style = MaterialTheme.typography.bodyMedium,
            )
        },
        leadingIcon = if (isLink) {
            {
                Box(
                    modifier = Modifier.size(32.dp).clip(RoundedCornerShape(10.dp)).background(ScamStopColors.EmeraldWash),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Rounded.Link, null, modifier = Modifier.size(17.dp), tint = ScamStopColors.EmeraldDark)
                }
            }
        } else {
            null
        },
        minLines = if (isLink) 1 else 3,
        maxLines = if (isLink) 1 else 6,
        singleLine = isLink,
        shape = RoundedCornerShape(18.dp),
        colors = fieldColors(),
    )
}

@Composable
private fun ScreenshotInput(state: CheckUiState, onInputChanged: (String) -> Unit, onPick: () -> Unit) {
    val hasImage = state.screenshotEvidenceId != null
    val enabled = !state.isImportingScreenshot && !state.isChecking
    val interaction = remember { MutableInteractionSource() }
    val container by animateColorAsState(
        targetValue = if (hasImage) ScamStopColors.EmeraldWash else ScamStopColors.CreamMuted,
        animationSpec = tween(220),
        label = "screenshotContainer",
    )
    val borderColor by animateColorAsState(
        targetValue = if (hasImage) ScamStopColors.Emerald.copy(alpha = 0.5f) else ScamStopColors.Hairline,
        animationSpec = tween(220),
        label = "screenshotBorder",
    )
    Column(modifier = Modifier.fillMaxWidth()) {
    Surface(
        onClick = onPick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth()
            .pressFeedback(interaction, pressedScale = 0.985f)
            .shadow(
                elevation = 8.dp,
                shape = RoundedCornerShape(20.dp),
                clip = false,
                ambientColor = ScamStopColors.DeepTeal.copy(alpha = 0.25f),
                spotColor = Color.Black.copy(alpha = 0.16f),
            ),
        shape = RoundedCornerShape(20.dp),
        color = container,
        border = BorderStroke(1.dp, borderColor),
        interactionSource = interaction,
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 18.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            when {
                state.isImportingScreenshot -> {
                    CircularProgressIndicator(modifier = Modifier.size(26.dp), color = ScamStopColors.EmeraldDark, strokeWidth = 2.5.dp)
                    Spacer(Modifier.height(10.dp))
                    Text(stringResource(R.string.screenshot_importing), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
                }
                hasImage -> {
                    Box(
                        modifier = Modifier.size(48.dp)
                            .shadow(6.dp, RoundedCornerShape(16.dp), clip = false, ambientColor = ScamStopColors.Emerald.copy(alpha = 0.4f), spotColor = Color.Black.copy(alpha = 0.2f))
                            .clip(RoundedCornerShape(16.dp))
                            .background(Brush.verticalGradient(listOf(ScamStopColors.Emerald, ScamStopColors.EmeraldDark)))
                            .border(1.dp, Color.White.copy(alpha = 0.25f), RoundedCornerShape(16.dp)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Rounded.Image, null, tint = ScamStopColors.White, modifier = Modifier.size(24.dp))
                    }
                    Spacer(Modifier.height(10.dp))
                    Text(
                        stringResource(R.string.screenshot_selected, state.screenshotLabel ?: ""),
                        style = MaterialTheme.typography.titleSmall,
                        color = ScamStopColors.Ink,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        textAlign = TextAlign.Center,
                    )
                    Spacer(Modifier.height(2.dp))
                    Text(stringResource(R.string.screenshot_change), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.SemiBold)
                }
                else -> {
                    Box(
                        modifier = Modifier.size(48.dp)
                            .clip(RoundedCornerShape(16.dp))
                            .background(Brush.verticalGradient(listOf(ScamStopColors.PeachWash, ScamStopColors.Peach.copy(alpha = 0.45f))))
                            .border(1.dp, ScamStopColors.PeachDeep.copy(alpha = 0.25f), RoundedCornerShape(16.dp)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Rounded.UploadFile, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(24.dp))
                    }
                    Spacer(Modifier.height(10.dp))
                    Text(stringResource(R.string.screenshot_drop_title), style = MaterialTheme.typography.titleSmall, color = ScamStopColors.Ink)
                    Spacer(Modifier.height(4.dp))
                    Text(stringResource(R.string.screenshot_choose_hint), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted, textAlign = TextAlign.Center)
                }
            }
        }
    }
    state.evidenceStatusKey?.let { key ->
        Spacer(Modifier.height(8.dp))
        Row(modifier = Modifier.padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(6.dp).clip(CircleShape).background(ScamStopColors.PeachDeep))
            Spacer(Modifier.width(6.dp))
            Text(evidenceStatusLabel(key), style = MaterialTheme.typography.bodySmall, color = ScamStopColors.InkMuted)
        }
    }
    Spacer(Modifier.height(10.dp))
    OutlinedTextField(
        value = state.input,
        onValueChange = onInputChanged,
        modifier = Modifier.fillMaxWidth(),
        textStyle = MaterialTheme.typography.bodyMedium.copy(color = ScamStopColors.Ink),
        label = { Text(stringResource(R.string.screenshot_caption_hint), style = MaterialTheme.typography.labelMedium) },
        leadingIcon = { Icon(Icons.Rounded.Description, null, modifier = Modifier.size(19.dp)) },
        minLines = 2,
        maxLines = 4,
        shape = RoundedCornerShape(18.dp),
        colors = fieldColors(),
    )
    }
}
