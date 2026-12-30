package com.scamstop.app.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.scamstop.app.R
import com.scamstop.app.data.AppLanguage

@Composable
fun OnboardingScreen(
    state: MainUiState,
    onNext: () -> Unit,
    onBack: () -> Unit,
    onLanguageSelected: (AppLanguage) -> Unit,
    onFinish: () -> Unit,
) {
    val titles = listOf(
        R.string.onboarding_title_1,
        R.string.onboarding_title_2,
        R.string.onboarding_title_3,
    )
    val bodies = listOf(
        R.string.onboarding_body_1,
        R.string.onboarding_body_2,
        R.string.onboarding_body_3,
    )
    val page = state.onboardingPage.coerceIn(0, MainViewModel.LAST_ONBOARDING_PAGE)
    Column(
        modifier = Modifier
            .fillMaxSize()
            .systemBarsPadding()
            .padding(24.dp),
        verticalArrangement = Arrangement.SpaceBetween,
    ) {
        Column {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = state.language == AppLanguage.ENGLISH,
                    onClick = { onLanguageSelected(AppLanguage.ENGLISH) },
                    label = { Text(stringResource(R.string.language_english)) },
                )
                FilterChip(
                    selected = state.language == AppLanguage.URDU,
                    onClick = { onLanguageSelected(AppLanguage.URDU) },
                    label = { Text(stringResource(R.string.language_urdu)) },
                )
            }
            Spacer(Modifier.height(40.dp))
            Text(
                text = stringResource(titles[page]),
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.semantics { heading() },
            )
            Spacer(Modifier.height(16.dp))
            Text(
                text = stringResource(bodies[page]),
                style = MaterialTheme.typography.bodyLarge,
            )
        }
        Column {
            val indicatorLabel = stringResource(
                R.string.onboarding_page_indicator,
                page + 1,
                titles.size,
            )
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.clearAndSetSemantics {
                    contentDescription = indicatorLabel
                },
            ) {
                repeat(titles.size) { index ->
                    Box(
                        modifier = Modifier
                            .size(if (index == page) 12.dp else 8.dp)
                            .clip(CircleShape)
                            .background(
                                if (index == page) MaterialTheme.colorScheme.primary
                                else MaterialTheme.colorScheme.outlineVariant,
                            ),
                    )
                }
            }
            Spacer(Modifier.height(20.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                if (page > 0) {
                    TextButton(onClick = onBack) { Text(stringResource(R.string.back)) }
                } else {
                    Spacer(Modifier.size(8.dp))
                }
                Button(
                    onClick = {
                        if (page == MainViewModel.LAST_ONBOARDING_PAGE) onFinish() else onNext()
                    },
                ) {
                    Text(
                        stringResource(
                            if (page == MainViewModel.LAST_ONBOARDING_PAGE) R.string.get_started
                            else R.string.next,
                        ),
                    )
                }
            }
        }
    }
}
