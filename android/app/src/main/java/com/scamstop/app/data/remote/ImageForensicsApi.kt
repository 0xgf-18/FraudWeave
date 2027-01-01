package com.scamstop.app.data.remote

import okhttp3.MultipartBody
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Url

/** FraudWeave image-forensics service API; each call supplies its resolved base URL. */
interface ImageForensicsApi {
    @GET
    suspend fun health(@Url url: String): ImageForensicsHealth

    @GET
    suspend fun models(@Url url: String): ImageForensicsModels

    @Multipart
    @POST
    suspend fun analyze(@Url url: String, @Part image: MultipartBody.Part): ImageForensicsResponse
}
