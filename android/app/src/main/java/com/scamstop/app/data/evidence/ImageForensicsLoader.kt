package com.scamstop.app.data.evidence

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import dagger.hilt.android.qualifiers.ApplicationContext
import java.io.ByteArrayOutputStream
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class ForensicsImage(
    val bytes: ByteArray,
    val filename: String,
    val mimeType: String,
)

sealed interface ForensicsImageLoadResult {
    data class Success(val image: ForensicsImage) : ForensicsImageLoadResult
    data class Failure(val code: String, val message: String) : ForensicsImageLoadResult
}

interface ImageForensicsLoader {
    suspend fun load(uri: String): ForensicsImageLoadResult
}

/** Pure byte-level validation for the remote image-forensics upload contract. */
object ImageForensicsBytes {
    const val MAX_BYTES: Long = 10L * 1024 * 1024
    val ALLOWED_TYPES = setOf("image/png", "image/jpeg", "image/webp")
    private val SAFE_NAME = Regex("[^A-Za-z0-9._()\\- ]+")

    fun sniffMediaType(bytes: ByteArray): String? = when {
        bytes.size >= 8 && bytes[0] == 0x89.toByte() && bytes[1] == 0x50.toByte() &&
            bytes[2] == 0x4E.toByte() && bytes[3] == 0x47.toByte() -> "image/png"
        bytes.size >= 3 && bytes[0] == 0xFF.toByte() && bytes[1] == 0xD8.toByte() &&
            bytes[2] == 0xFF.toByte() -> "image/jpeg"
        bytes.size >= 12 && bytes[0] == 'R'.code.toByte() && bytes[1] == 'I'.code.toByte() &&
            bytes[2] == 'F'.code.toByte() && bytes[3] == 'F'.code.toByte() &&
            bytes[8] == 'W'.code.toByte() && bytes[9] == 'E'.code.toByte() &&
            bytes[10] == 'B'.code.toByte() && bytes[11] == 'P'.code.toByte() -> "image/webp"
        else -> null
    }

    fun validate(declaredType: String?, bytes: ByteArray): Result<String> {
        if (bytes.isEmpty()) return Result.failure(IllegalArgumentException("empty_file"))
        if (bytes.size.toLong() > MAX_BYTES) return Result.failure(IllegalArgumentException("file_too_large"))
        val sniffed = sniffMediaType(bytes)
        val declared = declaredType?.substringBefore(';')?.trim()?.lowercase()
        val resolved = sniffed ?: declared?.takeIf { it in ALLOWED_TYPES }
            ?: return Result.failure(IllegalArgumentException("unsupported_media_type"))
        if (declared != null && declared in ALLOWED_TYPES && sniffed != null && declared != sniffed) {
            return Result.failure(IllegalArgumentException("declared_media_mismatch"))
        }
        return Result.success(resolved)
    }

    fun safeFilename(name: String?): String? {
        val base = name?.substringAfterLast('/')?.substringAfterLast('\\')?.trim().orEmpty()
        if (base.isEmpty()) return null
        val cleaned = SAFE_NAME.replace(base, "_").trim(' ', '.').take(120)
        return cleaned.ifEmpty { null }
    }
}

@Singleton
class AndroidImageForensicsLoader @Inject constructor(
    @ApplicationContext private val context: Context,
) : ImageForensicsLoader {

    override suspend fun load(uri: String): ForensicsImageLoadResult = withContext(Dispatchers.IO) {
        val parsed = runCatching { Uri.parse(uri) }.getOrNull()
            ?: return@withContext ForensicsImageLoadResult.Failure(
                "image_unreadable",
                "Could not read that image.",
            )
        val declaredType = context.contentResolver.getType(parsed)
        val bytes = try {
            context.contentResolver.openInputStream(parsed)?.use { stream ->
                readBounded(stream, (ImageForensicsBytes.MAX_BYTES + 1).toInt())
            } ?: return@withContext ForensicsImageLoadResult.Failure(
                "image_unreadable",
                "Could not read that image.",
            )
        } catch (error: IllegalStateException) {
            return@withContext ForensicsImageLoadResult.Failure(
                error.message ?: "image_unreadable",
                "Could not read that image.",
            )
        } catch (_: Exception) {
            return@withContext ForensicsImageLoadResult.Failure(
                "image_unreadable",
                "Could not read that image.",
            )
        }
        val validated = ImageForensicsBytes.validate(declaredType, bytes)
        val mediaType = validated.getOrElse { error ->
            val code = error.message ?: "unsupported_media_type"
            return@withContext ForensicsImageLoadResult.Failure(
                code,
                if (code == "file_too_large") {
                    "Image exceeds the 10 MB upload limit."
                } else {
                    "Only JPEG, PNG and WebP images are supported."
                },
            )
        }
        val rawName = queryDisplayName(parsed)
        val fallbackExt = when (mediaType) {
            "image/png" -> "png"
            "image/webp" -> "webp"
            else -> "jpg"
        }
        val safeName = ImageForensicsBytes.safeFilename(rawName) ?: "image.$fallbackExt"
        ForensicsImageLoadResult.Success(
            ForensicsImage(bytes = bytes, filename = safeName, mimeType = mediaType),
        )
    }

    private fun queryDisplayName(uri: Uri): String? = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
            ?.use { cursor ->
                if (cursor.moveToFirst()) cursor.getString(0) else null
            }
    }.getOrNull()

    private fun readBounded(stream: java.io.InputStream, limit: Int): ByteArray {
        val out = ByteArrayOutputStream()
        val buffer = ByteArray(8 * 1024)
        while (true) {
            val read = stream.read(buffer)
            if (read < 0) break
            if (out.size() + read > limit) throw IllegalStateException("file_too_large")
            out.write(buffer, 0, read)
        }
        return out.toByteArray()
    }
}
