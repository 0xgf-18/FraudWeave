package com.scamstop.app.data.remote

import com.scamstop.app.BuildConfig
import com.scamstop.app.data.local.AppStateDao
import com.scamstop.app.data.local.AppStateEntity
import javax.inject.Singleton
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import retrofit2.HttpException

data class AuthSession(
    val deviceId: String,
    val accessToken: String,
    val refreshToken: String,
    val accessExpiresAtMs: Long,
    val refreshExpiresAtMs: Long,
)

interface AuthRepository {
    suspend fun ensureSession(): AuthSession?
    suspend fun refreshSession(): AuthSession?
    suspend fun clearSession()
}

/**
 * Device registration + rotating refresh tokens, persisted app-private in Room.
 * Tokens are never logged. Refresh reuse revokes the family server-side, so
 * a failed refresh falls back to a fresh device registration.
 */
@Singleton
class RemoteAuthRepository(
    private val api: ScamStopApi,
    private val stateDao: AppStateDao,
    private val clock: () -> Long = System::currentTimeMillis,
) : AuthRepository {
    private val mutex = Mutex()

    override suspend fun ensureSession(): AuthSession? = mutex.withLock {
        val stored = readSession()
        when {
            stored == null -> registerLocked()
            stored.accessExpiresAtMs - clock() < ACCESS_SKEW_MS -> refreshLocked(stored)
            else -> stored
        }
    }

    override suspend fun refreshSession(): AuthSession? = mutex.withLock {
        val stored = readSession() ?: return@withLock registerLocked()
        refreshLocked(stored)
    }

    override suspend fun clearSession() {
        mutex.withLock {
            for (key in ALL_KEYS) stateDao.put(AppStateEntity(key, ""))
        }
    }

    private suspend fun refreshLocked(stored: AuthSession): AuthSession? {
        if (stored.refreshExpiresAtMs <= clock()) return registerLocked()
        return try {
            val pair = api.refreshTokens(RefreshRequest(stored.refreshToken))
            persist(pair)
        } catch (_: HttpException) {
            registerLocked()
        } catch (_: Exception) {
            null
        }
    }

    private suspend fun registerLocked(): AuthSession? = try {
        val pair = api.registerDevice(
            DeviceRegisterRequest(platform = "android", appVersion = BuildConfig.VERSION_NAME),
        )
        persist(pair)
    } catch (_: Exception) {
        null
    }

    private suspend fun persist(pair: TokenResponse): AuthSession {
        val now = clock()
        val session = AuthSession(
            deviceId = pair.deviceId,
            accessToken = pair.accessToken,
            refreshToken = pair.refreshToken,
            accessExpiresAtMs = now + pair.expiresIn * 1000L,
            refreshExpiresAtMs = now + pair.refreshExpiresIn * 1000L,
        )
        stateDao.put(AppStateEntity(KEY_DEVICE_ID, session.deviceId))
        stateDao.put(AppStateEntity(KEY_ACCESS, session.accessToken))
        stateDao.put(AppStateEntity(KEY_REFRESH, session.refreshToken))
        stateDao.put(AppStateEntity(KEY_ACCESS_EXP, session.accessExpiresAtMs.toString()))
        stateDao.put(AppStateEntity(KEY_REFRESH_EXP, session.refreshExpiresAtMs.toString()))
        return session
    }

    private suspend fun readSession(): AuthSession? {
        val deviceId = stateDao.get(KEY_DEVICE_ID)?.takeIf { it.isNotBlank() } ?: return null
        val access = stateDao.get(KEY_ACCESS)?.takeIf { it.isNotBlank() } ?: return null
        val refresh = stateDao.get(KEY_REFRESH)?.takeIf { it.isNotBlank() } ?: return null
        val accessExp = stateDao.get(KEY_ACCESS_EXP)?.toLongOrNull() ?: return null
        val refreshExp = stateDao.get(KEY_REFRESH_EXP)?.toLongOrNull() ?: return null
        return AuthSession(deviceId, access, refresh, accessExp, refreshExp)
    }

    private companion object {
        const val ACCESS_SKEW_MS = 60_000L
        const val KEY_DEVICE_ID = "auth_device_id"
        const val KEY_ACCESS = "auth_access_token"
        const val KEY_REFRESH = "auth_refresh_token"
        const val KEY_ACCESS_EXP = "auth_access_expires_ms"
        const val KEY_REFRESH_EXP = "auth_refresh_expires_ms"
        val ALL_KEYS = listOf(
            KEY_DEVICE_ID,
            KEY_ACCESS,
            KEY_REFRESH,
            KEY_ACCESS_EXP,
            KEY_REFRESH_EXP,
        )
    }
}
