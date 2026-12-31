package com.scamstop.app.data.update

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import com.scamstop.app.BuildConfig
import dagger.hilt.android.qualifiers.ApplicationContext
import java.io.File
import java.security.MessageDigest
import javax.inject.Inject
import javax.inject.Singleton
import okhttp3.OkHttpClient
import okhttp3.Request

sealed interface ApkDownloadResult {
    data class Success(val file: File) : ApkDownloadResult
    data object ChecksumMismatch : ApkDownloadResult
    data object Failed : ApkDownloadResult
}

/** Downloads a release APK into the private cache and hands it to Android's package installer. */
@Singleton
class UpdateDownloader @Inject constructor(
    private val client: OkHttpClient,
    @ApplicationContext private val context: Context,
) {
    private val updatesDir: File
        get() = File(context.cacheDir, "updates").apply { mkdirs() }

    fun cachedApk(version: String): File? = File(updatesDir, fileName(version))
        .takeIf { it.isFile && it.length() > 0 }

    fun download(
        apkUrl: String,
        expectedSha256: String?,
        version: String,
        onProgress: (Int?) -> Unit,
    ): ApkDownloadResult {
        val target = File(updatesDir, fileName(version))
        val temp = File(updatesDir, "${target.name}.part")
        return try {
            updatesDir.listFiles()?.forEach { if (it != target) it.delete() }
            temp.delete()
            val request = Request.Builder()
                .url(apkUrl)
                .header("User-Agent", "FraudWeave/${BuildConfig.VERSION_NAME}")
                .build()
            client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) return ApkDownloadResult.Failed
                val body = response.body ?: return ApkDownloadResult.Failed
                val total = body.contentLength().takeIf { it > 0 }
                onProgress(if (total != null) 0 else null)
                val digest = MessageDigest.getInstance("SHA-256")
                var read = 0L
                var lastPercent = -1
                temp.outputStream().use { output ->
                    body.byteStream().use { input ->
                        val buffer = ByteArray(16 * 1024)
                        while (true) {
                            val count = input.read(buffer)
                            if (count < 0) break
                            read += count
                            if (read > MAX_APK_BYTES) return ApkDownloadResult.Failed
                            output.write(buffer, 0, count)
                            digest.update(buffer, 0, count)
                            if (total != null) {
                                val percent = ((read * 100) / total).toInt().coerceIn(0, 100)
                                if (percent != lastPercent) {
                                    lastPercent = percent
                                    onProgress(percent)
                                }
                            }
                        }
                    }
                }
                val actual = digest.digest().joinToString("") { "%02x".format(it) }
                if (!expectedSha256.isNullOrBlank() && !actual.equals(expectedSha256, ignoreCase = true)) {
                    temp.delete()
                    return ApkDownloadResult.ChecksumMismatch
                }
            }
            if (target.exists()) target.delete()
            if (!temp.renameTo(target)) {
                temp.copyTo(target, overwrite = true)
                temp.delete()
            }
            onProgress(100)
            ApkDownloadResult.Success(target)
        } catch (_: Exception) {
            temp.delete()
            ApkDownloadResult.Failed
        }
    }

    fun install(apk: File): Result<Unit> = runCatching {
        val uri = FileProvider.getUriForFile(
            context,
            "${BuildConfig.APPLICATION_ID}.fileprovider",
            apk,
        )
        val intent = Intent(Intent.ACTION_VIEW)
            .setDataAndType(uri, APK_MIME)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
    }

    private fun fileName(version: String): String =
        "FraudWeave-${version.filter { it.isLetterOrDigit() || it == '.' || it == '-' }}.apk"

    companion object {
        const val APK_MIME = "application/vnd.android.package-archive"
        const val MAX_APK_BYTES = 64L * 1024 * 1024
    }
}
