package com.scamstop.app.data.remote

import com.scamstop.app.BuildConfig
import com.scamstop.app.data.AppPreferencesRepository
import java.net.URI
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.first

interface ImageForensicsServerConfig {
    suspend fun resolveBaseUrl(): String?
}

@Singleton
class PreferenceImageForensicsServerConfig @Inject constructor(
    private val preferences: AppPreferencesRepository,
) : ImageForensicsServerConfig {
    override suspend fun resolveBaseUrl(): String? {
        val saved = preferences.preferences.first().imageForensicsUrl
        val configured = saved?.takeIf { it.isNotBlank() }
            ?: BuildConfig.IMAGE_FORENSICS_BASE_URL.takeIf { it.isNotBlank() && BuildConfig.IMAGE_FORENSICS_CONFIGURED }
        return normalizeImageForensicsUrl(configured, allowHttp = BuildConfig.DEBUG)
    }
}

/** Keeps a saved server URL safe for Retrofit and the release cleartext policy. */
fun normalizeImageForensicsUrl(raw: String?, allowHttp: Boolean = false): String? {
    val trimmed = raw?.trim()?.trimEnd('/') ?: return null
    if (trimmed.isEmpty()) return null
    val uri = runCatching { URI(trimmed) }.getOrNull() ?: return null
    val schemeAllowed = uri.scheme == "https" || (allowHttp && uri.scheme == "http")
    if (!schemeAllowed || uri.host.isNullOrBlank() || uri.rawQuery != null || uri.rawFragment != null) {
        return null
    }
    return trimmed
}
