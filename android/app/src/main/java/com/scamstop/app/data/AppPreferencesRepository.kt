package com.scamstop.app.data

import com.scamstop.app.data.local.AppStateDao
import com.scamstop.app.data.local.AppStateEntity
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

enum class AppLanguage(val tag: String) {
    ENGLISH("en"),
    URDU("ur");

    companion object {
        fun fromTag(tag: String?): AppLanguage = entries.firstOrNull { it.tag == tag } ?: ENGLISH
    }
}

data class AppPreferences(
    val onboardingCompleted: Boolean = false,
    val language: AppLanguage = AppLanguage.ENGLISH,
    val imageForensicsUrl: String? = null,
)

interface AppPreferencesRepository {
    val preferences: Flow<AppPreferences>
    suspend fun completeOnboarding(language: AppLanguage)
    suspend fun setLanguage(language: AppLanguage)
    suspend fun setImageForensicsUrl(url: String?)
}

@Singleton
class RoomAppPreferencesRepository @Inject constructor(
    private val dao: AppStateDao,
) : AppPreferencesRepository {
    override val preferences: Flow<AppPreferences> = dao.observeAll().map { rows ->
        val values = rows.associate { it.key to it.value }
        AppPreferences(
            onboardingCompleted = values[KEY_ONBOARDING] == "true",
            language = AppLanguage.fromTag(values[KEY_LANGUAGE]),
            imageForensicsUrl = values[KEY_FORENSICS_URL]?.takeIf { it.isNotBlank() },
        )
    }

    override suspend fun completeOnboarding(language: AppLanguage) {
        dao.put(AppStateEntity(KEY_ONBOARDING, "true"))
        dao.put(AppStateEntity(KEY_LANGUAGE, language.tag))
    }

    override suspend fun setLanguage(language: AppLanguage) {
        dao.put(AppStateEntity(KEY_LANGUAGE, language.tag))
    }

    override suspend fun setImageForensicsUrl(url: String?) {
        dao.put(AppStateEntity(KEY_FORENSICS_URL, url?.trim().orEmpty()))
    }

    private companion object {
        const val KEY_ONBOARDING = "onboarding_completed"
        const val KEY_LANGUAGE = "language"
        const val KEY_FORENSICS_URL = "image_forensics_url"
    }
}
