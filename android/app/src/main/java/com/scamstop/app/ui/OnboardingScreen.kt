package com.scamstop.app.ui

import androidx.compose.animation.Crossfade
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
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
import androidx.compose.material.icons.automirrored.rounded.ArrowForward
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Shield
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
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.ui.theme.ScamStopColors

@Composable
fun OnboardingScreen(
    state: MainUiState,
    onNext: () -> Unit,
    onBack: () -> Unit,
    onLanguageSelected: (AppLanguage) -> Unit,
    onFinish: () -> Unit,
) {
    val titles = listOf(R.string.onboarding_title_1, R.string.onboarding_title_2, R.string.onboarding_title_3)
    val bodies = listOf(R.string.onboarding_body_1, R.string.onboarding_body_2, R.string.onboarding_body_3)
    val highlights = listOf(R.string.onboarding_highlight_1, R.string.onboarding_highlight_2, R.string.onboarding_highlight_3)
    val icons = listOf(Icons.Rounded.Shield, Icons.Rounded.Search, Icons.Rounded.CloudOff)
    val page = state.onboardingPage.coerceIn(0, MainViewModel.LAST_ONBOARDING_PAGE)

    Column(
        modifier = Modifier.fillMaxSize().systemBarsPadding()
            .padding(horizontal = 24.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(top = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier.size(40.dp)
                    .shadow(8.dp, RoundedCornerShape(13.dp), clip = false, ambientColor = ScamStopColors.Emerald.copy(alpha = 0.35f), spotColor = Color.Black.copy(alpha = 0.25f))
                    .glassSurface(RoundedCornerShape(13.dp), topAlpha = 0.2f, bottomAlpha = 0.05f)
                    .padding(2.dp),
            ) {
                Image(
                    painter = painterResource(R.drawable.ic_launcher),
                    contentDescription = null,
                    modifier = Modifier.fillMaxSize().clip(RoundedCornerShape(11.dp)),
                )
            }
            Spacer(Modifier.width(10.dp))
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold, color = ScamStopColors.White, modifier = Modifier.weight(1f))
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                LanguagePill(stringResource(R.string.language_english), state.language == AppLanguage.ENGLISH) { onLanguageSelected(AppLanguage.ENGLISH) }
                LanguagePill(stringResource(R.string.language_urdu), state.language == AppLanguage.URDU) { onLanguageSelected(AppLanguage.URDU) }
            }
        }
        Spacer(Modifier.height(22.dp))
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
            repeat(titles.size) { index ->
                val active = index == page
                val segmentHeight by animateDpAsState(
                    targetValue = if (active) 5.dp else 3.dp,
                    animationSpec = spring(dampingRatio = 0.72f, stiffness = 520f),
                    label = "progressHeight",
                )
                val segmentColor by animateColorAsState(
                    targetValue = if (active) ScamStopColors.Peach else if (index < page) ScamStopColors.Peach.copy(alpha = 0.5f) else ScamStopColors.White.copy(alpha = 0.14f),
                    animationSpec = tween(220),
                    label = "progressColor",
                )
                Box(
                    modifier = Modifier.weight(1f).height(segmentHeight).clip(CircleShape).background(segmentColor),
                )
            }
        }
        Spacer(Modifier.height(22.dp))
        Box(modifier = Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
            CreamCard(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(32.dp)) {
                Crossfade(targetState = page, animationSpec = tween(240), label = "onboardingPage") { current ->
                    Column(
                        modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(26.dp),
                    ) {
                        Box(
                            modifier = Modifier.size(86.dp)
                                .shadow(
                                    elevation = 14.dp,
                                    shape = RoundedCornerShape(27.dp),
                                    clip = false,
                                    ambientColor = ScamStopColors.Emerald.copy(alpha = 0.45f),
                                    spotColor = Color.Black.copy(alpha = 0.2f),
                                )
                                .clip(RoundedCornerShape(27.dp))
                                .background(Brush.verticalGradient(listOf(ScamStopColors.Emerald, ScamStopColors.EmeraldDark)))
                                .border(1.dp, Color.White.copy(alpha = 0.3f), RoundedCornerShape(27.dp)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(icons[current], null, tint = ScamStopColors.White, modifier = Modifier.size(40.dp))
                        }
                        Spacer(Modifier.height(22.dp))
                        Text(stringResource(R.string.onboarding_kicker), style = MaterialTheme.typography.labelLarge, color = ScamStopColors.EmeraldDark, fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(8.dp))
                        Text(
                            stringResource(titles[current]),
                            style = MaterialTheme.typography.headlineMedium,
                            fontWeight = FontWeight.Bold,
                            color = ScamStopColors.Ink,
                            modifier = Modifier.semantics { heading() },
                        )
                        Spacer(Modifier.height(12.dp))
                        Text(stringResource(bodies[current]), style = MaterialTheme.typography.bodyLarge, color = ScamStopColors.InkMuted)
                        Spacer(Modifier.height(24.dp))
                        Surface(
                            shape = RoundedCornerShape(20.dp),
                            color = ScamStopColors.PeachWash,
                            border = BorderStroke(1.dp, ScamStopColors.PeachDeep.copy(alpha = 0.16f)),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth().background(
                                    Brush.verticalGradient(listOf(ScamStopColors.CreamHigh.copy(alpha = 0.55f), ScamStopColors.PeachWash)),
                                ).padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Box(
                                    modifier = Modifier.size(34.dp).clip(RoundedCornerShape(11.dp)).background(ScamStopColors.EmeraldWash),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Icon(Icons.Rounded.CheckCircle, null, tint = ScamStopColors.EmeraldDark, modifier = Modifier.size(19.dp))
                                }
                                Spacer(Modifier.width(11.dp))
                                Text(stringResource(highlights[current]), style = MaterialTheme.typography.titleSmall, color = ScamStopColors.Ink)
                            }
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(18.dp))
        val backInteraction = remember { MutableInteractionSource() }
        val nextInteraction = remember { MutableInteractionSource() }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (page > 0) {
                Surface(
                    onClick = onBack,
                    modifier = Modifier.pressFeedback(backInteraction, pressedScale = 0.96f)
                        .glassSurface(RoundedCornerShape(18.dp), topAlpha = 0.15f, bottomAlpha = 0.06f),
                    shape = RoundedCornerShape(18.dp),
                    color = Color.Transparent,
                    interactionSource = backInteraction,
                ) {
                    Text(
                        stringResource(R.string.back),
                        style = MaterialTheme.typography.labelLarge,
                        color = ScamStopColors.White,
                        modifier = Modifier.padding(horizontal = 20.dp, vertical = 14.dp),
                    )
                }
            } else {
                Spacer(Modifier.width(8.dp))
            }
            val nextShape = RoundedCornerShape(18.dp)
            Surface(
                onClick = { if (page == MainViewModel.LAST_ONBOARDING_PAGE) onFinish() else onNext() },
                modifier = Modifier.pressFeedback(nextInteraction, pressedScale = 0.97f)
                    .shadow(
                        elevation = 12.dp,
                        shape = nextShape,
                        clip = false,
                        ambientColor = ScamStopColors.Peach.copy(alpha = 0.35f),
                        spotColor = Color.Black.copy(alpha = 0.24f),
                    )
                    .clip(nextShape)
                    .background(Brush.verticalGradient(listOf(ScamStopColors.PeachBright, ScamStopColors.Peach)))
                    .border(1.dp, Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.65f), Color.White.copy(alpha = 0.05f))), nextShape),
                shape = nextShape,
                color = Color.Transparent,
                contentColor = ScamStopColors.DeepTeal,
                interactionSource = nextInteraction,
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 22.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        stringResource(if (page == MainViewModel.LAST_ONBOARDING_PAGE) R.string.get_started else R.string.next),
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                    )
                    Spacer(Modifier.width(8.dp))
                    Icon(
                        if (page == MainViewModel.LAST_ONBOARDING_PAGE) Icons.Rounded.Check else Icons.AutoMirrored.Rounded.ArrowForward,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                }
            }
        }
        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun LanguagePill(label: String, selected: Boolean, onClick: () -> Unit) {
    val interaction = remember { MutableInteractionSource() }
    val background by animateColorAsState(
        targetValue = if (selected) ScamStopColors.Peach else Color.White.copy(alpha = 0.07f),
        animationSpec = tween(180),
        label = "languageBackground",
    )
    val contentColor by animateColorAsState(
        targetValue = if (selected) ScamStopColors.DeepTeal else ScamStopColors.White.copy(alpha = 0.78f),
        animationSpec = tween(180),
        label = "languageContent",
    )
    Box(
        modifier = Modifier
            .pressFeedback(interaction, pressedScale = 0.95f)
            .clip(CircleShape)
            .background(background)
            .border(
                width = 1.dp,
                color = if (selected) Color.White.copy(alpha = 0.45f) else Color.White.copy(alpha = 0.14f),
                shape = CircleShape,
            )
            .selectable(
                selected = selected,
                interactionSource = interaction,
                indication = null,
                role = Role.RadioButton,
                onClick = onClick,
            )
            .padding(horizontal = 12.dp, vertical = 7.dp),
    ) {
        Text(
            label,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
            color = contentColor,
        )
    }
}
