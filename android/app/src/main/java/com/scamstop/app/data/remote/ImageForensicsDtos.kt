package com.scamstop.app.data.remote

import com.google.gson.annotations.SerializedName

data class ImageForensicsAssessment(
    val category: String = "inconclusive",
    val label: String = "",
    val basis: List<String> = emptyList(),
    @SerializedName("is_fraud_conclusion") val isFraudConclusion: Boolean = false,
    @SerializedName("composite_fraud_score") val compositeFraudScore: Double? = null,
)

data class ImageForensicsAi(
    val supported: Boolean = false,
    val score: Double? = null,
    val classification: String? = null,
    @SerializedName("is_fraud_probability") val isFraudProbability: Boolean = false,
    val note: String? = null,
)

data class ImageForensicsManipulation(
    val valid: Boolean = false,
    val assessment: String? = null,
    val suspected: Boolean = false,
    val likelihood: String? = null,
    val confidence: String? = null,
    val regions: List<Map<String, Any>> = emptyList(),
    @SerializedName("ordinary_processing_indicators") val ordinaryProcessing: List<Any> = emptyList(),
)

data class ImageForensicsOcr(
    val available: Boolean = false,
    val reason: String? = null,
    val engines: List<Map<String, Any>> = emptyList(),
    val fields: Map<String, Any> = emptyMap(),
    val regions: List<Map<String, Any>> = emptyList(),
    @SerializedName("ocr_mean_confidence") val meanConfidence: Double? = null,
)

data class ImageForensicsPayment(
    val status: String = "not_verified",
    val provider: String? = null,
    val explanation: String? = null,
    val verified: Boolean = false,
)

data class ImageForensicsFinding(
    val id: String? = null,
    val category: String? = null,
    val code: String? = null,
    val severity: String? = null,
    val message: String? = null,
    val source: String? = null,
    val provenance: String? = null,
    @SerializedName("evidence_ref") val evidenceRef: String? = null,
    val corroborated: Boolean? = null,
)

data class ImageForensicsAiModule(
    val status: String? = null,
    val available: Boolean = false,
    val reason: String? = null,
    @SerializedName("ai_generated_probability") val probability: Double? = null,
    val classification: String? = null,
)

data class ImageForensicsModules(
    @SerializedName("ai_detection") val aiDetection: ImageForensicsAiModule? = null,
    val metadata: Map<String, Any>? = null,
    val forensics: Map<String, Any>? = null,
    val ocr: Map<String, Any>? = null,
)

data class ImageForensicsInput(
    @SerializedName("media_type") val mediaType: String? = null,
    @SerializedName("size_bytes") val sizeBytes: Long? = null,
)

data class ImageForensicsModels(
    @SerializedName("api_version") val apiVersion: String? = null,
    val models: List<Map<String, Any>> = emptyList(),
)

data class ImageForensicsHealth(
    val status: String = "degraded",
    val version: String? = null,
    @SerializedName("api_version") val apiVersion: String? = null,
    val models: Map<String, Any> = emptyMap(),
    val modules: List<String> = emptyList(),
    val runtime: Map<String, Any> = emptyMap(),
)

data class ImageForensicsResponse(
    val schema: String? = null,
    @SerializedName("api_version") val apiVersion: String? = null,
    @SerializedName("request_id") val requestId: String? = null,
    val assessment: ImageForensicsAssessment = ImageForensicsAssessment(),
    @SerializedName("ai_generated_image") val aiGeneratedImage: ImageForensicsAi = ImageForensicsAi(),
    val manipulation: ImageForensicsManipulation? = null,
    @SerializedName("metadata_findings") val metadataFindings: Map<String, Any>? = null,
    @SerializedName("ocr_findings") val ocrFindings: ImageForensicsOcr? = null,
    @SerializedName("payment_verification") val paymentVerification: ImageForensicsPayment? = null,
    @SerializedName("module_results") val moduleResults: ImageForensicsModules? = null,
    val findings: List<ImageForensicsFinding> = emptyList(),
    val summary: Map<String, Any>? = null,
    @SerializedName("model_information") val modelInformation: Map<String, Any>? = null,
    @SerializedName("processing_ms") val processingMs: Long? = null,
    val limitations: List<String> = emptyList(),
    val warnings: List<String> = emptyList(),
    val input: ImageForensicsInput? = null,
)

data class ImageForensicsErrorEnvelope(
    val error: ImageForensicsErrorBody? = null,
)

data class ImageForensicsErrorBody(
    val code: String? = null,
    val message: String? = null,
)
