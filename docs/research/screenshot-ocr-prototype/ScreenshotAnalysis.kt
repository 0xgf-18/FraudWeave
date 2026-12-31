package com.scamstop.app.data.evidence

enum class EngineStatus { FINDINGS, NO_FINDINGS, UNAVAILABLE }

data class AnalysisFinding(
    val code: String,
    val title: String,
    val severity: String,
    val explanation: String,
)

data class EngineReport(
    val engine: String,
    val status: EngineStatus,
    val confidence: Double,
    val summary: String,
    val findings: List<AnalysisFinding>,
)

data class TransactionFields(
    val amounts: List<String>,
    val statuses: List<String>,
    val banks: List<String>,
    val references: List<String>,
    val dates: List<String>,
)

data class ScreenshotAnalysis(
    val ocrText: String,
    val fields: TransactionFields,
    val engines: List<EngineReport>,
)

interface ScreenshotAnalyzer {
    suspend fun analyze(localPath: String): ScreenshotAnalysis
}

object NoopScreenshotAnalyzer : ScreenshotAnalyzer {
    override suspend fun analyze(localPath: String): ScreenshotAnalysis = ScreenshotAnalysis(
        ocrText = "",
        fields = TransactionFields(emptyList(), emptyList(), emptyList(), emptyList(), emptyList()),
        engines = emptyList(),
    )
}
