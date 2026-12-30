package com.scamstop.app.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.History
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.scamstop.app.R
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.export.ComplaintSharer
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.ui.theme.ScamStopTheme

@Composable
fun ScamStopRoot(
    mainViewModel: MainViewModel = hiltViewModel(),
    checkViewModel: CheckViewModel = hiltViewModel(),
) {
    val mainState by mainViewModel.uiState.collectAsStateWithLifecycle()
    val checkState by checkViewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    ProvideAppLocale(mainState.language) {
        ScamStopTheme {
            when {
                mainState.loading -> Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center,
                ) { CircularProgressIndicator() }

                !mainState.onboardingCompleted -> OnboardingScreen(
                    state = mainState,
                    onNext = mainViewModel::onboardingNext,
                    onBack = mainViewModel::onboardingBack,
                    onLanguageSelected = mainViewModel::onLanguageSelected,
                    onFinish = mainViewModel::finishOnboarding,
                )

                else -> MainScaffold(
                    mainState = mainState,
                    checkState = checkState,
                    onLanguageSelected = mainViewModel::onLanguageSelected,
                    onKindSelected = checkViewModel::onKindSelected,
                    onInputChanged = checkViewModel::onInputChanged,
                    onScreenshotPicked = checkViewModel::onScreenshotPicked,
                    onSubmit = checkViewModel::onSubmit,
                    onClearHistory = checkViewModel::clearHistory,
                    onExportComplaint = { item ->
                        ComplaintSharer.share(
                            context = context,
                            items = listOf(item),
                            evidenceStatusByLocalId = checkState.evidenceStatuses,
                        )
                    },
                )
            }
        }
    }
}

@Composable
private fun MainScaffold(
    mainState: MainUiState,
    checkState: CheckUiState,
    onLanguageSelected: (AppLanguage) -> Unit,
    onKindSelected: (com.scamstop.app.core.CheckKind) -> Unit,
    onInputChanged: (String) -> Unit,
    onScreenshotPicked: (String) -> Unit,
    onSubmit: () -> Unit,
    onClearHistory: () -> Unit,
    onExportComplaint: (CheckHistoryEntity) -> Unit,
) {
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    Scaffold(
        topBar = {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .statusBarsPadding()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = stringResource(R.string.app_name),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f),
                )
                val nextLanguage = if (mainState.language == AppLanguage.ENGLISH) {
                    AppLanguage.URDU
                } else {
                    AppLanguage.ENGLISH
                }
                TextButton(onClick = { onLanguageSelected(nextLanguage) }) {
                    Text(
                        stringResource(
                            if (nextLanguage == AppLanguage.URDU) R.string.language_urdu
                            else R.string.language_english,
                        ),
                    )
                }
            }
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.CheckCircle, contentDescription = null) },
                    label = { Text(stringResource(R.string.nav_check)) },
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.History, contentDescription = null) },
                    label = { Text(stringResource(R.string.nav_history)) },
                )
            }
        },
    ) { innerPadding ->
        Box(Modifier.padding(innerPadding)) {
            if (selectedTab == 0) {
                CheckScreen(
                    state = checkState,
                    onKindSelected = onKindSelected,
                    onInputChanged = onInputChanged,
                    onScreenshotPicked = onScreenshotPicked,
                    onSubmit = onSubmit,
                )
            } else {
                HistoryScreen(
                    history = checkState.history,
                    onClear = onClearHistory,
                    onExportComplaint = onExportComplaint,
                )
            }
        }
    }
}
