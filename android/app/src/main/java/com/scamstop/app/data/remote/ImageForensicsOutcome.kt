package com.scamstop.app.data.remote

/** Distinct outcomes the UI must keep separate; no fabricated success on errors. */
sealed interface ImageForensicsOutcome {
    data class Success(val analysis: ImageForensicsResponse) : ImageForensicsOutcome
    data class Inconclusive(val analysis: ImageForensicsResponse) : ImageForensicsOutcome
    data class UnsupportedInput(val code: String, val message: String) : ImageForensicsOutcome
    data class ModelUnavailable(
        val message: String,
        val partialAnalysis: ImageForensicsResponse? = null,
    ) : ImageForensicsOutcome
    data class ServerUnavailable(val message: String) : ImageForensicsOutcome
    data class Timeout(val message: String) : ImageForensicsOutcome
    data class Failed(val code: String, val message: String) : ImageForensicsOutcome
}

sealed interface ImageForensicsUiState {
    data object Idle : ImageForensicsUiState
    data object Loading : ImageForensicsUiState
    data class Done(val outcome: ImageForensicsOutcome) : ImageForensicsUiState
}
