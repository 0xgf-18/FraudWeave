package com.scamstop.app.data.remote

import okhttp3.RequestBody
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Path
import okhttp3.ResponseBody

/** Versioned API v1 contract, mirrors backend docs/openapi.json. */
interface ScamStopApi {
    @POST("devices/register")
    suspend fun registerDevice(@Body body: DeviceRegisterRequest): TokenResponse

    @POST("auth/refresh")
    suspend fun refreshTokens(@Body body: RefreshRequest): TokenResponse

    @POST("checks")
    suspend fun createCheck(
        @Header("Authorization") authorization: String,
        @Body body: RemoteCheckRequest,
    ): RemoteDecision

    @POST("evidence")
    suspend fun uploadEvidence(
        @Header("Authorization") authorization: String,
        @Header("X-Evidence-Media-Type") mediaType: String,
        @Header("X-Evidence-Filename") filename: String,
        @Header("X-Evidence-Artifact-Role") artifactRole: String?,
        @Header("X-Evidence-Original-Sha256") originalSha256: String?,
        @Header("X-Evidence-Original-Media-Type") originalMediaType: String?,
        @Header("X-Evidence-Original-Size-Bytes") originalSizeBytes: Long?,
        @Header("X-Evidence-Normalization") normalization: String?,
        @Body body: RequestBody,
    ): RemoteEvidence

    @POST("evidence/{id}/analyze")
    suspend fun analyzeEvidence(
        @Header("Authorization") authorization: String,
        @Path("id") id: String,
    ): RemoteEvidence

    @GET("evidence/{id}/export")
    suspend fun exportEvidence(
        @Header("Authorization") authorization: String,
        @Path("id") id: String,
    ): ResponseBody
}
