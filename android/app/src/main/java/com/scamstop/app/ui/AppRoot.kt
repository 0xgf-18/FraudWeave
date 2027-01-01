package com.scamstop.app.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.scamstop.app.BuildConfig
import com.scamstop.app.R
import com.scamstop.app.core.CheckKind
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.export.ComplaintSharer
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.remote.ImageForensicsUiState
import com.scamstop.app.ui.theme.ScamStopColors
import com.scamstop.app.ui.theme.ScamStopTheme

@Composable
fun ScamStopRoot(
    mainViewModel: MainViewModel = hiltViewModel(),
    checkViewModel: CheckViewModel = hiltViewModel(),
    imageForensicsViewModel: ImageForensicsViewModel = hiltViewModel(),
) {
    val mainState by mainViewModel.uiState.collectAsStateWithLifecycle()
    val checkState by checkViewModel.uiState.collectAsStateWithLifecycle()
    val imageForensicsState by imageForensicsViewModel.state.collectAsStateWithLifecycle()
    val updateState by mainViewModel.updateState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    ProvideAppLocale(mainState.language) {
        ScamStopTheme {
            Box(modifier = Modifier.fillMaxSize()) {
                BrandBackdrop(modifier = Modifier.matchParentSize())
                when {
                    mainState.loading -> Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        Box(
                            modifier = Modifier.size(86.dp)
                                .glassSurface(CircleShape, topAlpha = 0.14f, bottomAlpha = 0.05f)
                                .padding(7.dp),
                            contentAlignment = Alignment.Center,
                        ) {
                            CircularProgressIndicator(
                                modifier = Modifier.fillMaxSize(),
                                color = ScamStopColors.Peach,
                                strokeWidth = 2.5.dp,
                                trackColor = ScamStopColors.White.copy(alpha = 0.1f),
                            )
                            Image(
                                painter = painterResource(R.drawable.ic_launcher),
                                contentDescription = null,
                                modifier = Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)),
                            )
                        }
                    }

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
                        updateState = updateState,
                        imageForensicsState = imageForensicsState,
                        onLanguageSelected = mainViewModel::onLanguageSelected,
                        onImageForensicsUrlChanged = mainViewModel::onImageForensicsUrlChanged,
                        onCheckUpdates = mainViewModel::checkForUpdates,
                        onDownloadUpdate = mainViewModel::downloadAndInstallUpdate,
                        onOpenUrl = { url ->
                            runCatching {
                                context.startActivity(
                                    Intent(Intent.ACTION_VIEW, Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE),
                                )
                            }
                        },
                        onKindSelected = checkViewModel::onKindSelected,
                        onInputChanged = checkViewModel::onInputChanged,
                        onScreenshotPicked = { uri ->
                            imageForensicsViewModel.reset()
                            checkViewModel.onScreenshotPicked(uri)
                        },
                        onAnalyzeImage = imageForensicsViewModel::analyze,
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
}

@Composable
private fun MainScaffold(
    mainState: MainUiState,
    checkState: CheckUiState,
    updateState: UpdateUiState,
    imageForensicsState: ImageForensicsUiState,
    onLanguageSelected: (AppLanguage) -> Unit,
    onImageForensicsUrlChanged: (String?) -> Unit,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: () -> Unit,
    onOpenUrl: (String) -> Unit,
    onKindSelected: (CheckKind) -> Unit,
    onInputChanged: (String) -> Unit,
    onScreenshotPicked: (String) -> Unit,
    onAnalyzeImage: (String) -> Unit,
    onSubmit: () -> Unit,
    onClearHistory: () -> Unit,
    onExportComplaint: (CheckHistoryEntity) -> Unit,
) {
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    Column(modifier = Modifier.fillMaxSize()) {
        BrandHeader(
            language = mainState.language,
            onLanguageSelected = onLanguageSelected,
        )
        AnimatedContent(
            targetState = selectedTab,
            modifier = Modifier.weight(1f),
            transitionSpec = {
                val forward = targetState > initialState
                val enter = slideInHorizontally(tween(280)) { width -> if (forward) width / 12 else -width / 12 } +
                    fadeIn(tween(220, delayMillis = 30))
                val exit = slideOutHorizontally(tween(210)) { width -> if (forward) -width / 16 else width / 16 } +
                    fadeOut(tween(160))
                enter togetherWith exit
            },
            label = "screenTransition",
        ) { tab ->
            when (tab) {
                0 -> CheckScreen(
                    state = checkState,
                    imageForensicsState = imageForensicsState,
                    forensicsConfigured = BuildConfig.IMAGE_FORENSICS_CONFIGURED ||
                        !mainState.imageForensicsUrl.isNullOrBlank(),
                    onKindSelected = onKindSelected,
                    onInputChanged = onInputChanged,
                    onScreenshotPicked = onScreenshotPicked,
                    onAnalyzeImage = onAnalyzeImage,
                    onSubmit = onSubmit,
                )
                1 -> HistoryScreen(
                    history = checkState.history,
                    onClear = onClearHistory,
                    onExportComplaint = onExportComplaint,
                )
                else -> AboutScreen(
                    versionName = BuildConfig.VERSION_NAME,
                    updateState = updateState,
                    imageForensicsUrl = mainState.imageForensicsUrl,
                    onImageForensicsUrlChanged = onImageForensicsUrlChanged,
                    onCheckUpdates = onCheckUpdates,
                    onDownloadUpdate = onDownloadUpdate,
                    onOpenUrl = onOpenUrl,
                )
            }
        }
        BrandBottomBar(
            selectedTab = selectedTab,
            onTabSelected = { selectedTab = it },
        )
    }
}
