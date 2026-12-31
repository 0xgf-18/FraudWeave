package com.scamstop.app.data.remote

import com.google.gson.annotations.SerializedName

data class DeviceRegisterRequest(
    val platform: String = "android",
    @SerializedName("app_version") val appVersion: String? = null,
)

data class RefreshRequest(
    @SerializedName("refresh_token") val refreshToken: String,
)

data class TokenResponse(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("expires_in") val expiresIn: Int,
    @SerializedName("refresh_token") val refreshToken: String,
    @SerializedName("refresh_expires_in") val refreshExpiresIn: Int,
)

data class RemoteCheckRequest(
    val kind: String,
    val text: String? = null,
    val url: String? = null,
    @SerializedName("evidence_id") val evidenceId: String? = null,
)

data class RemoteReason(
    val code: String,
    @SerializedName("evidence_ref") val evidenceRef: String? = null,
)

data class RemoteDecision(
    @SerializedName("decision_id") val decisionId: String,
    val status: String,
    @SerializedName("risk_band") val riskBand: String,
    val reasons: List<RemoteReason> = emptyList(),
    @SerializedName("recommended_next_step") val recommendedNextStep: String? = null,
    val limits: List<String> = emptyList(),
    @SerializedName("evidence_refs") val evidenceRefs: List<String> = emptyList(),
    @SerializedName("pending_jobs") val pendingJobs: List<String> = emptyList(),
)

data class RemoteEvidence(
    val id: String,
    @SerializedName("media_type") val mediaType: String,
    @SerializedName("original_filename") val originalFilename: String? = null,
    @SerializedName("size_bytes") val sizeBytes: Long,
    val sha256: String,
    val status: String,
    val analysis: Map<String, Any>? = null,
    @SerializedName("created_at") val createdAt: String? = null,
    @SerializedName("analyzed_at") val analyzedAt: String? = null,
)

/** Result of a remote evidence analyze call after status mapping. */
data class RemoteEvidenceVerdict(
    val status: String,
    val analysisSummary: String?,
)

data class RemoteErrorBody(
    val code: String,
    val message: String,
)

class RemoteCallException(
    val code: String,
    override val message: String,
) : Exception(message)

class AuthUnavailableException(message: String) : Exception(message)

/**
 * Wire-level gateway so sync processors can be unit tested without Retrofit.
 * Implementations never throw raw HttpException leaks: transport and HTTP errors
 * are normalized to RemoteCallException with a stable code.
 */
data class EvidenceArtifactMeta(
    val artifactRole: String = "original",
    val originalSha256: String? = null,
    val originalMediaType: String? = null,
    val originalSizeBytes: Long? = null,
    val normalization: String? = null,
)

interface EvidenceRemoteGateway {
    suspend fun upload(
        mediaType: String,
        filename: String?,
        bytes: ByteArray,
        artifact: EvidenceArtifactMeta = EvidenceArtifactMeta(),
    ): RemoteEvidence
    suspend fun analyze(remoteId: String): RemoteEvidenceVerdict
    suspend fun downloadExport(remoteId: String): ByteArray
}

interface CheckRemoteGateway {
    suspend fun submit(request: RemoteCheckRequest): RemoteDecision
}
