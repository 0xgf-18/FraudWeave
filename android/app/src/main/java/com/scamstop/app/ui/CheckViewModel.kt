package com.scamstop.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.EvidenceRepository
import com.scamstop.app.data.evidence.ImportResult
import com.scamstop.app.data.evidence.ScreenshotImporter
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.statusKey
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CheckUiState(
    val kind: CheckKind = CheckKind.MESSAGE,
    val input: String = "",
    val isChecking: Boolean = false,
    val result: LocalCheckResult? = null,
    val errorKey: String? = null,
    val isImportingScreenshot: Boolean = false,
    val screenshotEvidenceId: String? = null,
    val screenshotUri: String? = null,
    val screenshotLabel: String? = null,
    val evidenceStatusKey: String? = null,
    val evidenceStatuses: Map<String, String> = emptyMap(),
    val history: List<CheckHistoryEntity> = emptyList(),
)

@HiltViewModel
class CheckViewModel @Inject constructor(
    private val repository: CheckRepository,
    private val evidenceRepository: EvidenceRepository,
    private val screenshotImporter: ScreenshotImporter,
) : ViewModel() {
    private val local = MutableStateFlow(CheckUiState())

    val uiState: StateFlow<CheckUiState> = combine(
        local,
        repository.observeHistory(),
        evidenceRepository.observeRecent(),
    ) { state, history, evidence ->
        state.copy(
            history = history,
            evidenceStatusKey = state.screenshotEvidenceId?.let { currentId ->
                evidence.firstOrNull { it.id == currentId }?.statusKey()
                    ?: state.evidenceStatusKey
            },
            evidenceStatuses = evidence.associate { it.id to it.status },
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), CheckUiState())

    fun onKindSelected(kind: CheckKind) {
        local.update {
            it.copy(
                kind = kind,
                errorKey = null,
                isChecking = false,
                result = if (kind == CheckKind.SCREENSHOT && it.kind != CheckKind.SCREENSHOT) {
                    null
                } else {
                    it.result
                },
            )
        }
    }

    fun onInputChanged(value: String) {
        local.update { it.copy(input = value.take(MAX_INPUT_CHARS), errorKey = null) }
    }

    fun onScreenshotPicked(uri: String) {
        if (local.value.isImportingScreenshot) return
        local.update { it.copy(isImportingScreenshot = true, errorKey = null) }
        viewModelScope.launch {
            when (val outcome = runCatching { screenshotImporter.import(uri) }.getOrNull()) {
                is ImportResult.Success -> local.update {
                    it.copy(
                        isImportingScreenshot = false,
                        screenshotEvidenceId = outcome.screenshot.id,
                        screenshotUri = uri,
                        screenshotLabel = outcome.screenshot.displayName,
                        errorKey = null,
                    )
                }
                is ImportResult.Failure -> local.update {
                    it.copy(
                        isImportingScreenshot = false,
                        errorKey = screenshotErrorKey(outcome.errorKey),
                    )
                }
                null -> local.update {
                    it.copy(isImportingScreenshot = false, errorKey = SCREENSHOT_FAILED)
                }
            }
        }
    }

    fun onSubmit() {
        val state = local.value
        if (state.isChecking || state.isImportingScreenshot) return
        if (state.kind == CheckKind.SCREENSHOT && state.screenshotEvidenceId == null) {
            local.update { it.copy(errorKey = SCREENSHOT_REQUIRED) }
            return
        }
        val text = state.input.trim()
        if (state.kind != CheckKind.SCREENSHOT && text.isEmpty()) {
            local.update { it.copy(errorKey = "input_required") }
            return
        }
        local.update { it.copy(isChecking = true, errorKey = null) }
        viewModelScope.launch {
            runCatching {
                repository.runCheck(
                    kind = state.kind,
                    input = text,
                    evidenceId = if (state.kind == CheckKind.SCREENSHOT) {
                        state.screenshotEvidenceId
                    } else {
                        null
                    },
                )
            }
                .onSuccess { result ->
                    local.update { it.copy(isChecking = false, result = result) }
                }
                .onFailure {
                    local.update { it.copy(isChecking = false, errorKey = "error_check_failed") }
                }
        }
    }

    fun clearHistory() {
        viewModelScope.launch { repository.clearHistory() }
    }

    private fun screenshotErrorKey(code: String): String = when (code) {
        "payload_too_large" -> "error_screenshot_too_large"
        "unsupported_media_type", "media_type_mismatch" -> "error_screenshot_type"
        else -> SCREENSHOT_FAILED
    }

    companion object {
        const val SCREENSHOT_FAILED = "error_screenshot_failed"
        const val SCREENSHOT_REQUIRED = "screenshot_required"
        private const val MAX_INPUT_CHARS = 4_000
    }
}
