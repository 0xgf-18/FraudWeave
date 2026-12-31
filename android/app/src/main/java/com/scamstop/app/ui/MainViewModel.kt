package com.scamstop.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.AppPreferencesRepository
import com.scamstop.app.data.sync.SyncScheduler
import com.scamstop.app.data.update.UpdateCheckResult
import com.scamstop.app.data.update.UpdateChecker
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
)

data class UpdateUiState(
    val checking: Boolean = false,
    val upToDate: Boolean = false,
    val availableVersion: String? = null,
    val releaseUrl: String? = null,
    val failed: Boolean = false,
)

@HiltViewModel
class MainViewModel @Inject constructor(
    private val preferencesRepository: AppPreferencesRepository,
    syncScheduler: SyncScheduler,
    private val updateChecker: UpdateChecker,
) : ViewModel() {
    private val page = MutableStateFlow(0)
    private val _update = MutableStateFlow(UpdateUiState())
    val updateState: StateFlow<UpdateUiState> = _update.asStateFlow()

    init {
        runCatching { syncScheduler.ensurePeriodicSync() }
    }

    fun checkForUpdates() {
        if (_update.value.checking) return
        _update.value = UpdateUiState(checking = true)
        viewModelScope.launch {
            val result = withContext(Dispatchers.IO) { updateChecker.check() }
            _update.value = when (result) {
                is UpdateCheckResult.Available -> UpdateUiState(
                    availableVersion = result.version,
                    releaseUrl = result.url,
                )
                UpdateCheckResult.UpToDate -> UpdateUiState(upToDate = true)
                UpdateCheckResult.Failed -> UpdateUiState(failed = true)
            }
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

    fun finishOnboarding() {
        viewModelScope.launch {
            preferencesRepository.completeOnboarding(uiState.value.language)
        }
    }

    companion object {
        const val LAST_ONBOARDING_PAGE = 2
    }
}
