package com.scamstop.app.data.evidence

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.OpenableColumns
import com.scamstop.app.data.local.EvidenceDao
import com.scamstop.app.data.local.EvidenceArtifactRole
import com.scamstop.app.data.local.EvidenceEntity
import com.scamstop.app.data.local.EvidenceStatus
import com.scamstop.app.data.sync.SyncScheduler
import java.io.File
import java.security.MessageDigest
import java.util.UUID
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class ImportedScreenshot(
    val id: String,
    val displayName: String,
    val mediaType: String,
    val sizeBytes: Long,
    val sha256: String,
)

sealed interface ImportResult {
    data class Success(val screenshot: ImportedScreenshot) : ImportResult
    data class Failure(val errorKey: String) : ImportResult
}

interface ScreenshotImporter {
    suspend fun import(uri: String): ImportResult
}

/** Pure byte-level validation shared with unit tests. */
object ScreenshotBytes {
    const val MAX_BYTES: Long = 5L * 1024 * 1024
    val ALLOWED_TYPES = setOf("image/png", "image/jpeg")
    private val SAFE_NAME = Regex("[^A-Za-z0-9._()\\- ]+")

    fun sniffMediaType(bytes: ByteArray): String? = when {
        bytes.size >= 8 && bytes[0] == 0x89.toByte() && bytes[1] == 0x50.toByte() &&
            bytes[2] == 0x4E.toByte() && bytes[3] == 0x47.toByte() -> "image/png"
        bytes.size >= 3 && bytes[0] == 0xFF.toByte() && bytes[1] == 0xD8.toByte() &&
            bytes[2] == 0xFF.toByte() -> "image/jpeg"
        else -> null
    }

    fun validate(declaredType: String?, bytes: ByteArray): Result<String> {
        if (bytes.isEmpty()) return Result.failure(IllegalArgumentException("empty_upload"))
        if (bytes.size.toLong() > MAX_BYTES) return Result.failure(IllegalArgumentException("payload_too_large"))
        val sniffed = sniffMediaType(bytes)
        val declared = declaredType?.substringBefore(';')?.trim()?.lowercase()
        val resolved = sniffed ?: declared?.takeIf { it in ALLOWED_TYPES }
            ?: return Result.failure(IllegalArgumentException("unsupported_media_type"))
        if (declared != null && declared in ALLOWED_TYPES && sniffed != null && declared != sniffed) {
            return Result.failure(IllegalArgumentException("media_type_mismatch"))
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
class AndroidScreenshotImporter(
    private val context: Context,
    private val evidenceDao: EvidenceDao,
    private val scheduler: SyncScheduler,
    private val dispatcher: CoroutineDispatcher = Dispatchers.IO,
    private val clock: () -> Long = System::currentTimeMillis,
) : ScreenshotImporter {

    override suspend fun import(uri: String): ImportResult = withContext(dispatcher) {
        val parsed = runCatching { Uri.parse(uri) }.getOrNull()
            ?: return@withContext ImportResult.Failure("screenshot_unreadable")
        val declaredType = context.contentResolver.getType(parsed)
        val bytes = try {
            context.contentResolver.openInputStream(parsed)?.use { stream ->
                readBounded(stream, (ScreenshotBytes.MAX_BYTES + 1).toInt())
            } ?: return@withContext ImportResult.Failure("screenshot_unreadable")
        } catch (error: IllegalStateException) {
            return@withContext ImportResult.Failure(error.message ?: "screenshot_unreadable")
        } catch (_: Exception) {
            return@withContext ImportResult.Failure("screenshot_unreadable")
        }
        if (bytes.size.toLong() > ScreenshotBytes.MAX_BYTES) {
            return@withContext ImportResult.Failure("payload_too_large")
        }
        val validated = ScreenshotBytes.validate(declaredType, bytes)
        val transcoded: ByteArray
        val mediaType: String
        if (validated.isSuccess) {
            transcoded = bytes
            mediaType = validated.getOrThrow()
        } else {
            val failureCode = validated.exceptionOrNull()?.message ?: "unsupported_media_type"
            if (failureCode != "unsupported_media_type" && failureCode != "media_type_mismatch") {
                return@withContext ImportResult.Failure(failureCode)
            }
            // Gallery photos arrive as HEIC/WebP/AVIF/BMP/GIF; normalize to JPEG
            // so the evidence pipeline keeps its PNG/JPEG-only contract.
            val normalized = normalizeToJpeg(bytes)
                ?: return@withContext ImportResult.Failure("unsupported_media_type")
            transcoded = normalized
            mediaType = "image/jpeg"
        }
        val rawName = queryDisplayName(parsed) ?: "screenshot.${if (mediaType == "image/png") "png" else "jpg"}"
        val safeName = ScreenshotBytes.safeFilename(rawName) ?: "screenshot.bin"
        val displayName = if (transcoded === bytes) {
            safeName
        } else {
            "${safeName.substringBeforeLast('.', safeName)}.jpg"
        }
        val id = UUID.randomUUID().toString()
        val dir = File(context.filesDir, "evidence").apply { mkdirs() }
        val target = File(dir, "$id.bin")
        val normalized = transcoded !== bytes
        val originalTarget = if (normalized) File(dir, "$id.original.bin") else target
        val sha256 = sha256Hex(transcoded)
        val originalSha = sha256Hex(bytes)
        val originalMedia = (declaredType?.substringBefore(';')?.trim()?.lowercase()
            ?.takeIf { it.isNotBlank() } ?: if (normalized) "application/octet-stream" else mediaType).take(64)
        val stored = runCatching {
            target.writeBytes(transcoded)
            if (normalized) originalTarget.writeBytes(bytes)
        }.isSuccess
        if (!stored) {
            target.delete()
            if (normalized) originalTarget.delete()
            return@withContext ImportResult.Failure("screenshot_storage_failed")
        }
        val now = clock()
        evidenceDao.upsert(
            EvidenceEntity(
                id = id,
                mediaType = mediaType,
                originalFilename = displayName,
                localPath = target.absolutePath,
                sizeBytes = transcoded.size.toLong(),
                sha256 = sha256,
                originalPath = originalTarget.absolutePath,
                originalSha256 = originalSha,
                originalMediaType = originalMedia,
                originalSizeBytes = bytes.size.toLong(),
                artifactRole = if (normalized) EvidenceArtifactRole.DERIVED else EvidenceArtifactRole.ORIGINAL,
                normalization = if (normalized) "jpeg_transcode_2048" else null,
                status = EvidenceStatus.QUEUED,
                createdAt = now,
                updatedAt = now,
            ),
        )
        scheduler.requestEvidenceSync()
        ImportResult.Success(
            ImportedScreenshot(
                id = id,
                displayName = displayName,
                mediaType = mediaType,
                sizeBytes = transcoded.size.toLong(),
                sha256 = sha256,
            ),
        )
    }

    private fun sha256Hex(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

    private fun normalizeToJpeg(bytes: ByteArray): ByteArray? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null
        var sample = 1
        while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 2048) sample *= 2
        val options = BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }
        val decoded = runCatching {
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
        }.getOrNull() ?: return null
        try {
            val maxDim = maxOf(decoded.width, decoded.height)
            val scaled = if (maxDim > 2048) {
                val ratio = 2048f / maxDim
                Bitmap.createScaledBitmap(
                    decoded,
                    (decoded.width * ratio).toInt().coerceAtLeast(1),
                    (decoded.height * ratio).toInt().coerceAtLeast(1),
                    true,
                )
            } else {
                decoded
            }
            try {
                for (quality in intArrayOf(86, 72, 55)) {
                    val stream = java.io.ByteArrayOutputStream()
                    if (scaled.compress(Bitmap.CompressFormat.JPEG, quality, stream)) {
                        val out = stream.toByteArray()
                        if (ScreenshotBytes.validate("image/jpeg", out).isSuccess) return out
                    }
                }
                return null
            } finally {
                if (scaled !== decoded) scaled.recycle()
            }
        } finally {
            decoded.recycle()
        }
    }

    private fun queryDisplayName(uri: Uri): String? = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
            ?.use { cursor ->
                if (cursor.moveToFirst()) cursor.getString(0) else null
            }
    }.getOrNull()

    private fun readBounded(stream: java.io.InputStream, limit: Int): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buffer = ByteArray(8 * 1024)
        while (true) {
            val read = stream.read(buffer)
            if (read < 0) break
            if (out.size() + read > limit) throw IllegalStateException("payload_too_large")
            out.write(buffer, 0, read)
        }
        return out.toByteArray()
    }
}
