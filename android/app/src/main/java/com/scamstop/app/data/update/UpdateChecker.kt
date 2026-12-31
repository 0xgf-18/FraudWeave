package com.scamstop.app.data.update

import com.google.gson.JsonParser
import com.scamstop.app.BuildConfig
import javax.inject.Inject
import javax.inject.Singleton
import okhttp3.OkHttpClient
import okhttp3.Request

sealed interface UpdateCheckResult {
    data class Available(
        val version: String,
        val url: String,
        val apkUrl: String?,
        val apkSha256: String?,
    ) : UpdateCheckResult
    data object UpToDate : UpdateCheckResult
    data object Failed : UpdateCheckResult
}

/**
 * Reads the latest public GitHub release: version, APK asset URL and its published SHA-256 digest.
 * Downloading and installation are handled by UpdateDownloader with Android's system installer.
 */
@Singleton
class UpdateChecker @Inject constructor(
    private val client: OkHttpClient,
) {
    fun check(): UpdateCheckResult = runCatching {
        val request = Request.Builder()
            .url(LATEST_RELEASE_URL)
            .header("Accept", "application/vnd.github+json")
            .header("User-Agent", "FraudWeave/${BuildConfig.VERSION_NAME}")
            .build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) return UpdateCheckResult.Failed
            val body = response.body?.string().orEmpty()
            parseRelease(body)
        }
    }.getOrDefault(UpdateCheckResult.Failed)

    private fun parseRelease(body: String): UpdateCheckResult {
        val json = JsonParser.parseString(body).asJsonObject
        val tag = json.get("tag_name")?.takeIf { !it.isJsonNull }?.asString?.trim().orEmpty()
        val url = json.get("html_url")?.takeIf { !it.isJsonNull }?.asString?.trim().orEmpty()
        if (tag.isEmpty() || url.isEmpty()) return UpdateCheckResult.Failed
        if (!isNewer(tag, BuildConfig.VERSION_NAME)) return UpdateCheckResult.UpToDate
        val assets = json.get("assets")?.takeIf { it.isJsonArray }?.asJsonArray
        var apkUrl: String? = null
        var digest: String? = null
        if (assets != null) {
            for (element in assets) {
                val asset = element.asJsonObject
                val name = asset.get("name")?.takeIf { !it.isJsonNull }?.asString.orEmpty()
                if (!name.endsWith(".apk", ignoreCase = true)) continue
                val download = asset.get("browser_download_url")
                    ?.takeIf { !it.isJsonNull }?.asString?.trim().orEmpty()
                if (download.startsWith("https://")) {
                    apkUrl = download
                    digest = asset.get("digest")?.takeIf { !it.isJsonNull }?.asString
                        ?.trim()?.removePrefix("sha256:")?.takeIf { it.length == 64 }
                    break
                }
            }
        }
        return UpdateCheckResult.Available(
            version = tag.removePrefix("v").removePrefix("V"),
            url = url,
            apkUrl = apkUrl,
            apkSha256 = digest,
        )
    }

    companion object {
        const val LATEST_RELEASE_URL =
            "https://api.github.com/repos/0xgf-18/FraudWeave/releases/latest"

        /** Compares dotted numeric versions; pre-release suffixes are ignored. */
        fun isNewer(candidate: String, current: String): Boolean {
            val a = parse(candidate)
            val b = parse(current)
            for (i in 0 until maxOf(a.size, b.size)) {
                val x = a.getOrElse(i) { 0 }
                val y = b.getOrElse(i) { 0 }
                if (x != y) return x > y
            }
            return false
        }

        private fun parse(version: String): List<Int> = version.trim()
            .removePrefix("v")
            .removePrefix("V")
            .substringBefore('-')
            .substringBefore('+')
            .split('.')
            .mapNotNull { it.toIntOrNull() }
    }
}
