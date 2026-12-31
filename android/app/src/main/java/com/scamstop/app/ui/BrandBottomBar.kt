package com.scamstop.app.ui

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.History
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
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
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.ui.theme.ScamStopColors

@Composable
fun BrandBottomBar(selectedTab: Int, onTabSelected: (Int) -> Unit) {
    val shape = RoundedCornerShape(26.dp)
    Box(
        modifier = Modifier.fillMaxWidth().navigationBarsPadding()
            .padding(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 10.dp),
    ) {
        BoxWithConstraints(
            modifier = Modifier.fillMaxWidth().height(62.dp)
                .shadow(
                    elevation = 18.dp,
                    shape = shape,
                    clip = false,
                    ambientColor = ScamStopColors.DeepTealDeep.copy(alpha = 0.6f),
                    spotColor = Color.Black.copy(alpha = 0.35f),
                )
                .glassSurface(shape, topAlpha = 0.17f, bottomAlpha = 0.07f, borderTopAlpha = 0.3f)
                .padding(5.dp),
        ) {
            val gap = 4.dp
            val tabWidth = (maxWidth - gap * 2) / 3
            val indicatorOffset by animateDpAsState(
                targetValue = (tabWidth + gap) * selectedTab.coerceIn(0, 2),
                animationSpec = spring(dampingRatio = 0.78f, stiffness = 420f),
                label = "navIndicator",
            )
            Box(
                modifier = Modifier
                    .offset(x = indicatorOffset)
                    .width(tabWidth)
                    .fillMaxHeight()
                    .shadow(
                        elevation = 10.dp,
                        shape = RoundedCornerShape(21.dp),
                        clip = false,
                        ambientColor = ScamStopColors.Peach.copy(alpha = 0.35f),
                        spotColor = Color.Black.copy(alpha = 0.22f),
                    )
                    .clip(RoundedCornerShape(21.dp))
                    .background(Brush.verticalGradient(listOf(ScamStopColors.PeachBright, ScamStopColors.Peach)))
                    .border(
                        width = 1.dp,
                        brush = Brush.verticalGradient(
                            listOf(Color.White.copy(alpha = 0.7f), Color.White.copy(alpha = 0.05f)),
                        ),
                        shape = RoundedCornerShape(21.dp),
                    ),
            )
            Row(modifier = Modifier.fillMaxSize(), horizontalArrangement = Arrangement.spacedBy(gap)) {
                BrandTab(Modifier.weight(1f), selectedTab == 0, Icons.Rounded.CheckCircle, stringResource(R.string.nav_check)) { onTabSelected(0) }
                BrandTab(Modifier.weight(1f), selectedTab == 1, Icons.Rounded.History, stringResource(R.string.nav_history)) { onTabSelected(1) }
                BrandTab(Modifier.weight(1f), selectedTab == 2, Icons.Rounded.Info, stringResource(R.string.nav_about)) { onTabSelected(2) }
            }
        }
    }
}

@Composable
private fun BrandTab(modifier: Modifier, selected: Boolean, icon: ImageVector, label: String, onClick: () -> Unit) {
    val interaction = remember { MutableInteractionSource() }
    val tint by animateColorAsState(
        targetValue = if (selected) ScamStopColors.DeepTeal else ScamStopColors.White.copy(alpha = 0.7f),
        animationSpec = tween(180),
        label = "navTint",
    )
    val iconScale by animateFloatAsState(
        targetValue = if (selected) 1.08f else 1f,
        animationSpec = spring(dampingRatio = 0.6f, stiffness = 600f),
        label = "navIconScale",
    )
    Box(
        modifier = modifier
            .fillMaxHeight()
            .pressFeedback(interaction, pressedScale = 0.97f)
            .clip(RoundedCornerShape(21.dp))
            .selectable(
                selected = selected,
                interactionSource = interaction,
                indication = null,
                role = Role.Tab,
                onClick = onClick,
            ),
        contentAlignment = Alignment.Center,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
            Icon(
                icon,
                contentDescription = null,
                tint = tint,
                modifier = Modifier.size(19.dp).graphicsLayer { scaleX = iconScale; scaleY = iconScale },
            )
            Text(
                label,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                color = tint,
            )
        }
    }
}
