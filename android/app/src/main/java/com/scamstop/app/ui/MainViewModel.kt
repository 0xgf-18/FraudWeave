package com.scamstop.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.AppPreferencesRepository
import com.scamstop.app.data.sync.SyncScheduler
import com.scamstop.app.data.update.ApkDownloadResult
import com.scamstop.app.data.update.UpdateCheckResult
import com.scamstop.app.data.update.UpdateChecker
import com.scamstop.app.data.update.UpdateDownloader
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class MainUiState(
    val loading: Boolean = true,
    val onboardingCompleted: Boolean = false,
    val language: AppLanguage = AppLanguage.ENGLISH,
    val onboardingPage: Int = 0,
    val imageForensicsUrl: String? = null,
)

enum class UpdateDownloadError { NO_APK, CHECKSUM, NETWORK, INSTALLER }

data class UpdateUiState(
    val checking: Boolean = false,
    val upToDate: Boolean = false,
    val availableVersion: String? = null,
    val releaseUrl: String? = null,
    val canInstallDirectly: Boolean = false,
    val downloading: Boolean = false,
    val progress: Int? = null,
    val installReady: Boolean = false,
    val downloadError: UpdateDownloadError? = null,
    val failed: Boolean = false,
)

@HiltViewModel
class MainViewModel @Inject constructor(
    private val preferencesRepository: AppPreferencesRepository,
    syncScheduler: SyncScheduler,
    private val updateChecker: UpdateChecker,
    private val updateDownloader: UpdateDownloader,
) : ViewModel() {
    private val page = MutableStateFlow(0)
    private var pendingApkUrl: String? = null
    private var pendingSha256: String? = null
    private var pendingVersion: String? = null
    private val _update = MutableStateFlow(UpdateUiState())
    val updateState: StateFlow<UpdateUiState> = _update.asStateFlow()

    init {
        runCatching { syncScheduler.ensurePeriodicSync() }
    }

    fun checkForUpdates() {
        val state = _update.value
        if (state.checking || state.downloading) return
        _update.value = UpdateUiState(checking = true)
        viewModelScope.launch {
            val result = withContext(Dispatchers.IO) { updateChecker.check() }
            _update.value = when (result) {
                is UpdateCheckResult.Available -> {
                    pendingApkUrl = result.apkUrl
                    pendingSha256 = result.apkSha256
                    pendingVersion = result.version
                    UpdateUiState(
                        availableVersion = result.version,
                        releaseUrl = result.url,
                        canInstallDirectly = result.apkUrl != null,
                    )
                }
                UpdateCheckResult.UpToDate -> UpdateUiState(upToDate = true)
                UpdateCheckResult.Failed -> UpdateUiState(failed = true)
            }
        }
    }

    fun downloadAndInstallUpdate() {
        val state = _update.value
        if (state.downloading) return
        val version = pendingVersion ?: return
        if (state.installReady) {
            launchInstaller(version)
            return
        }
        val url = pendingApkUrl
        if (url == null) {
            _update.value = state.copy(downloadError = UpdateDownloadError.NO_APK)
            return
        }
        val cached = updateDownloader.cachedApk(version)
        if (cached != null) {
            _update.value = state.copy(progress = 100, installReady = true, downloadError = null)
            launchInstaller(version)
            return
        }
        _update.value = state.copy(
            downloading = true,
            progress = 0,
            installReady = false,
            downloadError = null,
        )
        viewModelScope.launch {
            val result = withContext(Dispatchers.IO) {
                updateDownloader.download(url, pendingSha256, version) { percent ->
                    _update.value = _update.value.copy(progress = percent)
                }
            }
            when (result) {
                is ApkDownloadResult.Success -> {
                    _update.value = _update.value.copy(
                        downloading = false,
                        progress = 100,
                        installReady = true,
                    )
                    launchInstaller(version)
                }
                ApkDownloadResult.ChecksumMismatch -> _update.value = _update.value.copy(
                    downloading = false,
                    downloadError = UpdateDownloadError.CHECKSUM,
                )
                ApkDownloadResult.Failed -> _update.value = _update.value.copy(
                    downloading = false,
                    downloadError = UpdateDownloadError.NETWORK,
                )
            }
        }
    }

    private fun launchInstaller(version: String) {
        val file = updateDownloader.cachedApk(version) ?: return
        updateDownloader.install(file).onFailure {
            _update.value = _update.value.copy(
                installReady = false,
                downloadError = UpdateDownloadError.INSTALLER,
            )
        }
    }

    val uiState: StateFlow<MainUiState> = combine(
        preferencesRepository.preferences,
        page,
    ) { prefs, currentPage ->
        MainUiState(
            loading = false,
            onboardingCompleted = prefs.onboardingCompleted,
            language = prefs.language,
            onboardingPage = currentPage,
            imageForensicsUrl = prefs.imageForensicsUrl,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MainUiState())

    fun onboardingNext() {
        page.value = (page.value + 1).coerceAtMost(LAST_ONBOARDING_PAGE)
    }

    fun onboardingBack() {
        page.value = (page.value - 1).coerceAtLeast(0)
    }

    fun onLanguageSelected(language: AppLanguage) {
        viewModelScope.launch { preferencesRepository.setLanguage(language) }
    }

    fun onImageForensicsUrlChanged(url: String?) {
        viewModelScope.launch { preferencesRepository.setImageForensicsUrl(url) }
    }

    fun finishOnboarding() {
        viewModelScope.launch {
            preferencesRepository.completeOnboarding(uiState.value.language)
        }
    }

    companion object {
        const val LAST_ONBOARDING_PAGE = 2
    }
}
