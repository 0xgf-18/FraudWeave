package com.scamstop.app.data.remote

import com.google.gson.Gson
import org.junit.Assert.assertTrue
import org.junit.Test

class ImageForensicsRepositoryTest {
    private val repo = ImageForensicsRepository(
        api = object : ImageForensicsApi {
            override suspend fun health(): ImageForensicsHealth = ImageForensicsHealth()
            override suspend fun models(): ImageForensicsModels = ImageForensicsModels()
            override suspend fun analyze(image: okhttp3.MultipartBody.Part): ImageForensicsResponse =
                ImageForensicsResponse()
        },
        gson = Gson(),
    )

    private fun response(category: String, aiAvailable: Boolean = true): ImageForensicsResponse =
        ImageForensicsResponse(
            assessment = ImageForensicsAssessment(category = category),
            moduleResults = ImageForensicsModules(
                aiDetection = ImageForensicsAiModule(available = aiAvailable),
            ),
        )

    @Test
    fun `available ai maps assessment categories`() {
        assertTrue(repo.mapResponse(response("likely_authentic")) is ImageForensicsOutcome.Success)
        assertTrue(repo.mapResponse(response("potentially_ai_generated")) is ImageForensicsOutcome.Success)
        assertTrue(repo.mapResponse(response("inconclusive")) is ImageForensicsOutcome.Inconclusive)
        assertTrue(repo.mapResponse(response("analysis_failed")) is ImageForensicsOutcome.Failed)
    }

    @Test
    fun `missing ai model is reported as model unavailable`() {
        val out = repo.mapResponse(response("inconclusive", aiAvailable = false))
        assertTrue(out is ImageForensicsOutcome.ModelUnavailable)
    }
}
