package com.scamstop.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.graphics.Brush
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/** Brand tokens for the deep-teal, emerald, and warm-peach visual system. */
object ScamStopColors {
    val DeepTeal = Color(0xFF042F2B)
    val DeepTealDeep = Color(0xFF021F1C)
    val DeepTealMid = Color(0xFF06433D)
    val DeepTealSoft = Color(0xFF0A5A50)
    val Emerald = Color(0xFF129B7D)
    val EmeraldBright = Color(0xFF4AD6B3)
    val EmeraldDark = Color(0xFF0B6B5B)
    val EmeraldPressed = Color(0xFF085A4C)
    val EmeraldWash = Color(0xFFE4F5EF)
    val Peach = Color(0xFFFFC6A3)
    val PeachBright = Color(0xFFFFD9C1)
    val PeachDeep = Color(0xFFFF9E72)
    val PeachWash = Color(0xFFFFE9DC)
    val Cream = Color(0xFFFFFAF4)
    val CreamHigh = Color(0xFFFFFDF9)
    val CreamMuted = Color(0xFFF5EEE5)
    val Ink = Color(0xFF08312D)
    val InkSoft = Color(0xFF284A45)
    val InkMuted = Color(0xFF5B6E6A)
    val Hairline = Color(0xFFE8DDD2)
    val White = Color(0xFFFFFFFF)
    val Danger = Color(0xFFB42318)
    val DangerContainer = Color(0xFFFFE4E0)
    val Warning = Color(0xFF9A4A0C)
    val WarningContainer = Color(0xFFFFE8D2)
    val GlassHighlight = Color(0xFFFFFFFF)
}

private val ScamStopColorScheme = lightColorScheme(
    primary = ScamStopColors.Emerald,
    onPrimary = ScamStopColors.White,
    primaryContainer = Color(0xFFD7F4EB),
    onPrimaryContainer = ScamStopColors.DeepTeal,
    secondary = ScamStopColors.PeachDeep,
    onSecondary = ScamStopColors.DeepTeal,
    secondaryContainer = ScamStopColors.PeachWash,
    onSecondaryContainer = Color(0xFF4A1E0A),
    tertiary = ScamStopColors.EmeraldBright,
    onTertiary = ScamStopColors.DeepTeal,
    background = ScamStopColors.DeepTeal,
    onBackground = ScamStopColors.White,
    surface = ScamStopColors.Cream,
    onSurface = ScamStopColors.Ink,
    surfaceVariant = ScamStopColors.CreamMuted,
    onSurfaceVariant = ScamStopColors.InkMuted,
    outline = ScamStopColors.Hairline,
    outlineVariant = Color(0xFFEDE3D9),
    error = ScamStopColors.Danger,
    onError = ScamStopColors.White,
    errorContainer = ScamStopColors.DangerContainer,
    onErrorContainer = Color(0xFF5B0A04),
)

private val ScamStopTypography = Typography(
    displaySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 34.sp,
        lineHeight = 39.sp,
        letterSpacing = (-0.7f).sp,
    ),
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 27.sp,
        lineHeight = 33.sp,
        letterSpacing = (-0.45f).sp,
    ),
    headlineSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        letterSpacing = (-0.3f).sp,
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 19.sp,
        lineHeight = 25.sp,
        letterSpacing = (-0.15f).sp,
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 15.5.sp,
        lineHeight = 21.sp,
        letterSpacing = (-0.05f).sp,
    ),
    titleSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 13.5.sp,
        lineHeight = 19.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 15.5.sp,
        lineHeight = 23.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 13.5.sp,
        lineHeight = 20.5.sp,
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 12.sp,
        lineHeight = 17.5.sp,
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 13.5.sp,
        lineHeight = 19.sp,
        letterSpacing = 0.1.sp,
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 11.5.sp,
        lineHeight = 15.5.sp,
        letterSpacing = 0.2.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 10.5.sp,
        lineHeight = 14.5.sp,
        letterSpacing = 0.3.sp,
    ),
)

val BrandBackgroundBrush = Brush.verticalGradient(
    colors = listOf(
        Color(0xFF0A4B41),
        ScamStopColors.DeepTeal,
        ScamStopColors.DeepTealDeep,
    ),
)

@Composable
fun ScamStopTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = ScamStopColorScheme,
        typography = ScamStopTypography,
        content = content,
    )
}
