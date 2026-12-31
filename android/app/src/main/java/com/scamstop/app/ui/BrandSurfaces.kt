package com.scamstop.app.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.dp
import com.scamstop.app.ui.theme.BrandBackgroundBrush
import com.scamstop.app.ui.theme.ScamStopColors

/** Deep-teal backdrop with restrained emerald and peach light blooms. */
@Composable
fun BrandBackdrop(modifier: Modifier = Modifier) {
    Box(modifier = modifier.background(BrandBackgroundBrush)) {
        Canvas(modifier = Modifier.matchParentSize()) {
            drawRect(
                brush = Brush.radialGradient(
                    colors = listOf(
                        ScamStopColors.EmeraldBright.copy(alpha = 0.18f),
                        ScamStopColors.Emerald.copy(alpha = 0.05f),
                        Color.Transparent,
                    ),
                    center = Offset(size.width * 0.08f, size.height * 0.02f),
                    radius = size.width * 1.15f,
                ),
            )
            drawRect(
                brush = Brush.radialGradient(
                    colors = listOf(
                        ScamStopColors.PeachDeep.copy(alpha = 0.12f),
                        Color.Transparent,
                    ),
                    center = Offset(size.width * 0.96f, size.height * 0.78f),
                    radius = size.width * 0.82f,
                ),
            )
            drawRect(
                brush = Brush.verticalGradient(
                    colors = listOf(Color.White.copy(alpha = 0.055f), Color.Transparent),
                    startY = 0f,
                    endY = size.height * 0.28f,
                ),
            )
        }
    }
}

/** Translucent glass surface with a lit top edge and soft falloff. */
fun Modifier.glassSurface(
    shape: Shape,
    topAlpha: Float = 0.15f,
    bottomAlpha: Float = 0.055f,
    borderTopAlpha: Float = 0.34f,
    borderBottomAlpha: Float = 0.08f,
): Modifier = this
    .clip(shape)
    .background(
        Brush.verticalGradient(
            listOf(
                Color.White.copy(alpha = topAlpha),
                Color.White.copy(alpha = bottomAlpha),
            ),
        ),
    )
    .border(
        width = 1.dp,
        brush = Brush.verticalGradient(
            listOf(
                Color.White.copy(alpha = borderTopAlpha),
                Color.White.copy(alpha = borderBottomAlpha),
            ),
        ),
        shape = shape,
    )

/** Warm cream card with a soft shadow and a subtle top highlight. */
@Composable
fun CreamCard(
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(28.dp),
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .shadow(
                elevation = 22.dp,
                shape = shape,
                clip = false,
                ambientColor = ScamStopColors.DeepTeal.copy(alpha = 0.55f),
                spotColor = Color(0xFF001B17).copy(alpha = 0.38f),
            )
            .clip(shape)
            .background(
                Brush.verticalGradient(
                    listOf(
                        ScamStopColors.CreamHigh,
                        ScamStopColors.Cream,
                        Color(0xFFFFF4E9),
                    ),
                ),
            )
            .border(
                width = 1.dp,
                brush = Brush.verticalGradient(
                    listOf(
                        Color.White.copy(alpha = 0.95f),
                        ScamStopColors.Peach.copy(alpha = 0.22f),
                    ),
                ),
                shape = shape,
            ),
        content = content,
    )
}

/** Springy tactile press feedback for tappable surfaces. */
@Composable
fun Modifier.pressFeedback(
    interactionSource: MutableInteractionSource,
    pressedScale: Float = 0.97f,
): Modifier {
    val pressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (pressed) pressedScale else 1f,
        animationSpec = spring(dampingRatio = 0.68f, stiffness = 950f),
        label = "pressScale",
    )
    return graphicsLayer {
        scaleX = scale
        scaleY = scale
    }
}
