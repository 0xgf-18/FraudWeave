package com.scamstop.app.data.remote

import okhttp3.MultipartBody
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part

/** FraudWeave image-forensics Space API (base URL ends with /). */
interface ImageForensicsApi {
    @GET("health")
    suspend fun health(): ImageForensicsHealth

    @GET("models")
    suspend fun models(): ImageForensicsModels

    @Multipart
    @POST("analyze")
    suspend fun analyze(@Part image: MultipartBody.Part): ImageForensicsResponse
}
