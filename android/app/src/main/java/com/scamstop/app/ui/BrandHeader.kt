package com.scamstop.app.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Translate
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.scamstop.app.R
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.ui.theme.ScamStopColors

@Composable
fun BrandHeader(language: AppLanguage, onLanguageSelected: (AppLanguage) -> Unit) {
    val nextLanguage = if (language == AppLanguage.ENGLISH) AppLanguage.URDU else AppLanguage.ENGLISH
    val languageInteraction = remember { MutableInteractionSource() }
    Row(
        modifier = Modifier.fillMaxWidth().statusBarsPadding()
            .padding(start = 20.dp, end = 20.dp, top = 12.dp, bottom = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(46.dp)
                .shadow(
                    elevation = 12.dp,
                    shape = RoundedCornerShape(16.dp),
                    clip = false,
                    ambientColor = ScamStopColors.Emerald.copy(alpha = 0.4f),
                    spotColor = Color.Black.copy(alpha = 0.3f),
                )
                .glassSurface(RoundedCornerShape(16.dp), topAlpha = 0.2f, bottomAlpha = 0.05f)
                .padding(2.dp),
        ) {
            Image(
                painter = painterResource(R.drawable.ic_launcher),
                contentDescription = null,
                modifier = Modifier.fillMaxSize().clip(RoundedCornerShape(14.dp)),
            )
        }
        Spacer(Modifier.width(12.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                stringResource(R.string.app_name),
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                letterSpacing = (-0.2).sp,
                color = ScamStopColors.White,
            )
            Spacer(Modifier.height(1.dp))
            Text(
                stringResource(R.string.tagline),
                style = MaterialTheme.typography.labelSmall.copy(lineHeight = 13.sp),
                color = ScamStopColors.White.copy(alpha = 0.7f),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Spacer(Modifier.width(8.dp))
        Surface(
            onClick = { onLanguageSelected(nextLanguage) },
            modifier = Modifier
                .pressFeedback(languageInteraction, pressedScale = 0.95f)
                .glassSurface(CircleShape, topAlpha = 0.17f, bottomAlpha = 0.06f),
            shape = CircleShape,
            color = Color.Transparent,
            interactionSource = languageInteraction,
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Icon(
                    Icons.Rounded.Translate,
                    contentDescription = null,
                    tint = ScamStopColors.Peach,
                    modifier = Modifier.size(16.dp),
                )
                Text(
                    stringResource(if (nextLanguage == AppLanguage.URDU) R.string.language_urdu else R.string.language_english),
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = ScamStopColors.White,
                )
            }
        }
    }
}
