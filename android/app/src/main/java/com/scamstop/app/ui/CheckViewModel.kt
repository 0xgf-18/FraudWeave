package com.scamstop.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.local.CheckHistoryEntity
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
    val screenshotNotice: Boolean = false,
    val history: List<CheckHistoryEntity> = emptyList(),
)

@HiltViewModel
class CheckViewModel @Inject constructor(
    private val repository: CheckRepository,
) : ViewModel() {
    private val local = MutableStateFlow(CheckUiState())

    val uiState: StateFlow<CheckUiState> = combine(
        local,
        repository.observeHistory(),
    ) { state, history ->
        state.copy(history = history)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), CheckUiState())

    fun onKindSelected(kind: CheckKind) {
        local.update {
            it.copy(
                kind = kind,
                errorKey = null,
                screenshotNotice = kind == CheckKind.SCREENSHOT,
                result = if (kind == CheckKind.SCREENSHOT) null else it.result,
            )
        }
    }

    fun onInputChanged(value: String) {
        local.update { it.copy(input = value.take(MAX_INPUT_CHARS), errorKey = null) }
    }

    fun onSubmit() {
        val state = local.value
        if (state.kind == CheckKind.SCREENSHOT) {
            local.update { it.copy(screenshotNotice = true) }
            return
        }
        val text = state.input.trim()
        if (text.isEmpty()) {
            local.update { it.copy(errorKey = "input_required") }
            return
        }
        if (state.isChecking) return
        local.update { it.copy(isChecking = true, errorKey = null) }
        viewModelScope.launch {
            runCatching { repository.runCheck(state.kind, text) }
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

    private companion object {
        const val MAX_INPUT_CHARS = 4_000
    }
}
