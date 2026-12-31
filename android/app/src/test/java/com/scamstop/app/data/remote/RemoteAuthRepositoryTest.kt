package com.scamstop.app.data.remote

import com.scamstop.app.data.local.AppStateDao
import com.scamstop.app.data.local.AppStateEntity
import java.io.IOException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import retrofit2.HttpException
import retrofit2.Response

private class InMemoryAppStateDao : AppStateDao {
    private val values = mutableMapOf<String, String>()
    private val changes = MutableStateFlow<List<AppStateEntity>>(emptyList())

    override fun observeAll(): Flow<List<AppStateEntity>> = changes

    override suspend fun get(key: String): String? = values[key]

    override suspend fun put(entity: AppStateEntity) {
        values[entity.key] = entity.value
        changes.value = values.map { AppStateEntity(it.key, it.value) }
    }
}

private class FakeApi : ScamStopApi {
    var registerCalls = 0
    var refreshCalls = 0
    var failRegister = false
    var refreshFailure: Exception? = null
    var counter = 0

    override suspend fun registerDevice(body: DeviceRegisterRequest): TokenResponse {
        registerCalls += 1
        if (failRegister) throw IOException("offline")
        counter += 1
        return TokenResponse(
            deviceId = "device-$counter",
            accessToken = "access-$counter",
            expiresIn = 900,
            refreshToken = "refresh-$counter",
            refreshExpiresIn = 86400,
        )
    }

    override suspend fun refreshTokens(body: RefreshRequest): TokenResponse {
        refreshCalls += 1
        refreshFailure?.let { throw it }
        counter += 1
        return TokenResponse(
            deviceId = "device-original",
            accessToken = "access-$counter",
            expiresIn = 900,
            refreshToken = "refresh-$counter",
            refreshExpiresIn = 86400,
        )
    }

    override suspend fun createCheck(
        authorization: String,
        body: RemoteCheckRequest,
    ): RemoteDecision = throw UnsupportedOperationException()

    override suspend fun uploadEvidence(
        authorization: String,
        mediaType: String,
        filename: String,
        artifactRole: String?,
        originalSha256: String?,
        originalMediaType: String?,
        originalSizeBytes: Long?,
        normalization: String?,
        body: okhttp3.RequestBody,
    ): RemoteEvidence = throw UnsupportedOperationException()

    override suspend fun analyzeEvidence(authorization: String, id: String): RemoteEvidence =
        throw UnsupportedOperationException()

    override suspend fun exportEvidence(authorization: String, id: String): ResponseBody =
        throw UnsupportedOperationException()
}

class RemoteAuthRepositoryTest {
    private val now = 1_000_000L

    @Test
    fun registersOnceAndReusesSession() = runTest {
        val api = FakeApi()
        val repo = RemoteAuthRepository(api, InMemoryAppStateDao()) { now }
        val first = repo.ensureSession()!!
        val second = repo.ensureSession()!!
        assertEquals(1, api.registerCalls)
        assertEquals("device-1", first.deviceId)
        assertEquals("access-1", second.accessToken)
        assertEquals(now + 900_000L, first.accessExpiresAtMs)
    }

    @Test
    fun expiringAccessTokenRefreshesAndRotatesTokens() = runTest {
        val api = FakeApi()
        var clock = now
        val repo = RemoteAuthRepository(api, InMemoryAppStateDao()) { clock }
        repo.ensureSession()
        clock = now + 860_000L // inside the 60s skew window
        val refreshed = repo.ensureSession()!!
        assertEquals(1, api.refreshCalls)
        assertEquals("access-2", refreshed.accessToken)
        assertEquals("refresh-2", refreshed.refreshToken)
        assertEquals("device-original", refreshed.deviceId)
    }

    @Test
    fun rejectedRefreshFallsBackToFreshRegistration() = runTest {
        val api = FakeApi()
        var clock = now
        val repo = RemoteAuthRepository(api, InMemoryAppStateDao()) { clock }
        repo.ensureSession()
        api.refreshFailure = HttpException(
            Response.error<TokenResponse>(401, "{}".toResponseBody("application/json".toMediaType())),
        )
        clock = now + 860_000L
        val session = repo.ensureSession()!!
        assertEquals(1, api.refreshCalls)
        assertEquals(2, api.registerCalls)
        assertEquals("device-2", session.deviceId)
    }

    @Test
    fun transportRefreshErrorReturnsNullInsteadOfCrashing() = runTest {
        val api = FakeApi()
        var clock = now
        val repo = RemoteAuthRepository(api, InMemoryAppStateDao()) { clock }
        repo.ensureSession()
        api.refreshFailure = IOException("no route")
        clock = now + 860_000L
        assertNull(repo.ensureSession())
    }

    @Test
    fun expiredRefreshTokenRegistersInsteadOfCallingRefresh() = runTest {
        val api = FakeApi()
        var clock = now
        val repo = RemoteAuthRepository(api, InMemoryAppStateDao()) { clock }
        repo.ensureSession()
        clock = now + 86400_000L + 1
        val session = repo.ensureSession()!!
        assertEquals(0, api.refreshCalls)
        assertEquals(2, api.registerCalls)
        assertEquals("device-2", session.deviceId)
    }

    @Test
    fun registrationFailureReturnsNullAndClearSessionBlanksStoredTokens() = runTest {
        val api = FakeApi().apply { failRegister = true }
        val dao = InMemoryAppStateDao()
        val repo = RemoteAuthRepository(api, dao) { now }
        assertNull(repo.ensureSession())
        assertEquals("no stored token", null, dao.get("auth_access_token"))
        api.failRegister = false
        repo.ensureSession()
        repo.clearSession()
        assertEquals("", dao.get("auth_access_token"))
        assertEquals("", dao.get("auth_refresh_token"))
    }
}
