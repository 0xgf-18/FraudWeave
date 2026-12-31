package com.scamstop.app.data.remote

import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import java.io.IOException
import javax.inject.Inject
import javax.inject.Singleton
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException

/**
 * Retrofit-backed gateway with one transparent 401 retry after a token refresh.
 * All transport, HTTP, and parsing failures normalize to RemoteCallException.
 */
@Singleton
class RetrofitRemoteGateway @Inject constructor(
    private val api: ScamStopApi,
    private val auth: AuthRepository,
    private val gson: Gson,
) : EvidenceRemoteGateway, CheckRemoteGateway {

    override suspend fun submit(request: RemoteCheckRequest): RemoteDecision =
        authorized { token -> api.createCheck("Bearer $token", request) }

    override suspend fun upload(
        mediaType: String,
        filename: String?,
        bytes: ByteArray,
        artifact: EvidenceArtifactMeta,
    ): RemoteEvidence = authorized { token ->
        api.uploadEvidence(
            authorization = "Bearer $token",
            mediaType = mediaType,
            filename = filename ?: "screenshot.bin",
            body = bytes.toRequestBody("application/octet-stream".toMediaType()),
            artifactRole = artifact.artifactRole,
            originalSha256 = artifact.originalSha256,
            originalMediaType = artifact.originalMediaType,
            originalSizeBytes = artifact.originalSizeBytes,
            normalization = artifact.normalization,
        )
    }

    override suspend fun analyze(remoteId: String): RemoteEvidenceVerdict =
        authorized { token -> api.analyzeEvidence("Bearer $token", remoteId) }.toVerdict()

    override suspend fun downloadExport(remoteId: String): ByteArray = authorized { token ->
        val body = api.exportEvidence("Bearer $token", remoteId)
        body.use { it.bytes() }
    }

    private fun RemoteEvidence.toVerdict(): RemoteEvidenceVerdict = RemoteEvidenceVerdict(
        status = status,
        analysisSummary = analysis?.let { gson.toJson(it) },
    )

    private suspend fun <T> authorized(block: suspend (String) -> T): T {
        val session = auth.ensureSession()
            ?: throw AuthUnavailableException("Device registration unavailable")
        return try {
            block(session.accessToken)
        } catch (error: HttpException) {
            if (error.code() != 401) throw error.toRemoteCall()
            val refreshed = auth.refreshSession()
                ?: throw AuthUnavailableException("Session refresh unavailable")
            try {
                block(refreshed.accessToken)
            } catch (retryError: HttpException) {
                throw retryError.toRemoteCall()
            } catch (retryError: IOException) {
                throw RemoteCallException("network_error", retryError.message ?: "Network error")
            }
        } catch (error: IOException) {
            throw RemoteCallException("network_error", error.message ?: "Network error")
        }
    }

    private fun HttpException.toRemoteCall(): RemoteCallException {
        val parsed = runCatching {
            val raw = response()?.errorBody()?.string().orEmpty()
            if (raw.isBlank()) return@runCatching null
            val type = object : TypeToken<Map<String, RemoteErrorBody>>() {}.type
            gson.fromJson<Map<String, RemoteErrorBody>>(raw, type)?.get("error")
        }.getOrNull()
        return RemoteCallException(
            code = parsed?.code ?: "http_${code()}",
            message = parsed?.message ?: "Request failed",
        )
    }
}
