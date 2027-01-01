package com.scamstop.app.data.remote

import com.google.gson.Gson
import java.io.IOException
import java.io.InterruptedIOException
import java.net.SocketTimeoutException
import javax.inject.Inject
import javax.inject.Singleton
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException

@Singleton
class ImageForensicsRepository @Inject constructor(
    private val api: ImageForensicsApi,
    private val gson: Gson,
    private val serverConfig: ImageForensicsServerConfig,
) {
    suspend fun analyze(
        imageBytes: ByteArray,
        filename: String = "screenshot.jpg",
        mimeType: String = "image/jpeg",
    ): ImageForensicsOutcome {
        val baseUrl = serverConfig.resolveBaseUrl()
            ?: return ImageForensicsOutcome.ServerUnavailable(
                "Image-forensics service URL is not configured. Add an HTTPS server URL in About.",
            )
        if (imageBytes.isEmpty()) {
            return ImageForensicsOutcome.UnsupportedInput("empty_file", "Image is empty.")
        }
        val part = MultipartBody.Part.createFormData(
            "image",
            filename,
            imageBytes.toRequestBody(mimeType.toMediaTypeOrNull()),
        )
        return try {
            mapResponse(api.analyze("$baseUrl/analyze", part))
        } catch (error: HttpException) {
            mapHttpError(error)
        } catch (error: SocketTimeoutException) {
            ImageForensicsOutcome.Timeout("Image analysis timed out. Try again.")
        } catch (error: InterruptedIOException) {
            ImageForensicsOutcome.Timeout("Image analysis timed out. Try again.")
        } catch (error: IOException) {
            ImageForensicsOutcome.ServerUnavailable(
                "Image-forensics server is unavailable. Check your connection.",
            )
        } catch (error: Exception) {
            ImageForensicsOutcome.Failed("client_error", error.message ?: "Analysis failed.")
        }
    }

    internal fun mapResponse(response: ImageForensicsResponse): ImageForensicsOutcome {
        if (response.moduleResults?.aiDetection?.available == false) {
            return ImageForensicsOutcome.ModelUnavailable(
                "AI-image model is unavailable on the server; no score was fabricated.",
                response,
            )
        }
        return when (response.assessment.category) {
            "inconclusive" -> ImageForensicsOutcome.Inconclusive(response)
            "analysis_failed" -> ImageForensicsOutcome.Failed(
                "analysis_failed",
                response.warnings.firstOrNull() ?: "Server could not finish analysis.",
            )
            else -> ImageForensicsOutcome.Success(response)
        }
    }

    private fun mapHttpError(error: HttpException): ImageForensicsOutcome {
        val body = runCatching {
            error.response()?.errorBody()?.string()?.let {
                gson.fromJson(it, ImageForensicsErrorEnvelope::class.java)
            }
        }.getOrNull()
        val code = body?.error?.code ?: "http_${error.code()}"
        val message = body?.error?.message ?: "Server rejected the request (${error.code()})."
        return when {
            error.code() == 415 || error.code() == 413 || error.code() == 400 ||
                error.code() == 422 -> ImageForensicsOutcome.UnsupportedInput(code, message)
            error.code() == 503 || code == "model_unavailable" ->
                ImageForensicsOutcome.ModelUnavailable(message)
            error.code() == 504 || code == "analysis_timeout" ->
                ImageForensicsOutcome.Timeout(message)
            else -> ImageForensicsOutcome.Failed(code, message)
        }
    }
}
