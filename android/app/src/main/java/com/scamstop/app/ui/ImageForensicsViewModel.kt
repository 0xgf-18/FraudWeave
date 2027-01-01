package com.scamstop.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.scamstop.app.data.evidence.ForensicsImageLoadResult
import com.scamstop.app.data.evidence.ImageForensicsLoader
import com.scamstop.app.data.remote.ImageForensicsOutcome
import com.scamstop.app.data.remote.ImageForensicsRepository
import com.scamstop.app.data.remote.ImageForensicsUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

@HiltViewModel
class ImageForensicsViewModel @Inject constructor(
    private val repository: ImageForensicsRepository,
    private val loader: ImageForensicsLoader,
) : ViewModel() {
    private val _state = MutableStateFlow<ImageForensicsUiState>(ImageForensicsUiState.Idle)
    val state: StateFlow<ImageForensicsUiState> = _state.asStateFlow()

    fun analyze(uri: String) {
        if (_state.value == ImageForensicsUiState.Loading) return
        _state.value = ImageForensicsUiState.Loading
        viewModelScope.launch {
            val outcome = when (val loaded = loader.load(uri)) {
                is ForensicsImageLoadResult.Success -> repository.analyze(
                    loaded.image.bytes,
                    loaded.image.filename,
                    loaded.image.mimeType,
                )
                is ForensicsImageLoadResult.Failure -> ImageForensicsOutcome.UnsupportedInput(
                    loaded.code,
                    loaded.message,
                )
            }
            _state.value = ImageForensicsUiState.Done(outcome)
        }
    }

    fun analyze(imageBytes: ByteArray, filename: String, mimeType: String) {
        if (_state.value == ImageForensicsUiState.Loading) return
        _state.value = ImageForensicsUiState.Loading
        viewModelScope.launch {
            val outcome = repository.analyze(imageBytes, filename, mimeType)
            _state.value = ImageForensicsUiState.Done(outcome)
        }
    }

    fun reset() {
        _state.value = ImageForensicsUiState.Idle
    }
}
