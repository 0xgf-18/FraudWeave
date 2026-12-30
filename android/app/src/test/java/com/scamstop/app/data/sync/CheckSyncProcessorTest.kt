package com.scamstop.app.data.sync

import com.scamstop.app.data.local.CheckHistoryDao
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.local.SyncStatus
import com.scamstop.app.data.remote.CheckRemoteGateway
import com.scamstop.app.data.remote.RemoteCallException
import com.scamstop.app.data.remote.RemoteCheckRequest
import com.scamstop.app.data.remote.RemoteDecision
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

internal class InMemoryCheckHistoryDao(initial: List<CheckHistoryEntity> = emptyList()) : CheckHistoryDao {
    val rows = initial.associateBy { it.id }.toMutableMap()
    private val changes = MutableStateFlow(rows.values.toList())

    override fun observeRecent(): Flow<List<CheckHistoryEntity>> = changes

    override suspend fun insert(entity: CheckHistoryEntity) {
        rows[entity.id] = entity
        changes.value = rows.values.toList()
    }

    override suspend fun pendingForSync(limit: Int): List<CheckHistoryEntity> =
        rows.values
            .filter { it.syncStatus == SyncStatus.LOCAL }
            .sortedBy { it.createdAt }
            .take(limit)

    override suspend fun markSynced(id: String, remoteId: String) {
        val row = rows.getValue(id)
        rows[id] = row.copy(
            remoteDecisionId = remoteId,
            syncStatus = SyncStatus.SYNCED,
            syncPayload = null,
        )
        changes.value = rows.values.toList()
    }

    override suspend fun markSyncFailed(id: String) {
        val row = rows.getValue(id)
        rows[id] = row.copy(syncStatus = SyncStatus.FAILED, syncPayload = null)
        changes.value = rows.values.toList()
    }

    override suspend fun clear() {
        rows.clear()
        changes.value = emptyList()
    }
}

internal class FakeCheckGateway : CheckRemoteGateway {
    val requests = mutableListOf<RemoteCheckRequest>()
    var error: RemoteCallException? = null
    var nextId = "remote-decision-1"

    override suspend fun submit(request: RemoteCheckRequest): RemoteDecision {
        requests += request
        error?.let { throw it }
        return RemoteDecision(
            decisionId = nextId,
            status = "provisional",
            riskBand = "high",
        )
    }
}

class CheckSyncProcessorTest {
    private fun history(
        id: String = "h-1",
        kind: String = "MESSAGE",
        syncPayload: String? = "full original message text",
        inputPreview: String = "full original",
        evidenceId: String? = null,
        createdAt: Long = 1L,
    ) = CheckHistoryEntity(
        id = id,
        kind = kind,
        inputPreview = inputPreview,
        riskBand = "HIGH",
        score = 60,
        reasonsCsv = "otp_requested",
        nextStepKey = "do_not_share_codes_or_money",
        createdAt = createdAt,
        evidenceId = evidenceId,
        syncStatus = SyncStatus.LOCAL,
        syncPayload = syncPayload,
    )

    private fun processor(
        dao: InMemoryCheckHistoryDao,
        gateway: FakeCheckGateway,
        evidenceRemote: Map<String, String> = emptyMap(),
    ) = CheckSyncProcessor(dao, gateway) { localId -> evidenceRemote[localId] }

    @Test
    fun messageSyncUsesFullPayloadAndClearsItAfterSync() = runTest {
        val dao = InMemoryCheckHistoryDao(listOf(history()))
        val gateway = FakeCheckGateway()
        val processed = processor(dao, gateway).syncPending()
        assertEquals(1, processed)
        assertEquals(
            RemoteCheckRequest(kind = "message", text = "full original message text"),
            gateway.requests.single(),
        )
        val row = dao.rows.getValue("h-1")
        assertEquals(SyncStatus.SYNCED, row.syncStatus)
        assertEquals("remote-decision-1", row.remoteDecisionId)
        assertNull(row.syncPayload)
    }

    @Test
    fun linkSyncUsesUrlFieldOnly() = runTest {
        val dao = InMemoryCheckHistoryDao(
            listOf(history(kind = "LINK", syncPayload = "https://bit.ly/abc123")),
        )
        val gateway = FakeCheckGateway()
        processor(dao, gateway).syncPending()
        assertEquals(
            RemoteCheckRequest(kind = "link", url = "https://bit.ly/abc123"),
            gateway.requests.single(),
        )
    }

    @Test
    fun screenshotWaitsUntilEvidenceHasRemoteId() = runTest {
        val dao = InMemoryCheckHistoryDao(
            listOf(
                history(
                    id = "h-shot",
                    kind = "SCREENSHOT",
                    syncPayload = "Share your OTP",
                    evidenceId = "ev-1",
                ),
            ),
        )
        val gateway = FakeCheckGateway()
        assertEquals(0, processor(dao, gateway, emptyMap()).syncPending())
        assertTrue(gateway.requests.isEmpty())
        assertEquals(SyncStatus.LOCAL, dao.rows.getValue("h-shot").syncStatus)

        assertEquals(1, processor(dao, gateway, mapOf("ev-1" to "remote-ev-9")).syncPending())
        assertEquals(
            RemoteCheckRequest(
                kind = "screenshot",
                text = "Share your OTP",
                evidenceId = "remote-ev-9",
            ),
            gateway.requests.single(),
        )
        assertEquals(SyncStatus.SYNCED, dao.rows.getValue("h-shot").syncStatus)
    }

    @Test
    fun screenshotWithoutCaptionSendsNullText() = runTest {
        val dao = InMemoryCheckHistoryDao(
            listOf(
                history(
                    id = "h-shot",
                    kind = "SCREENSHOT",
                    syncPayload = null,
                    inputPreview = "",
                    evidenceId = "ev-1",
                ),
            ),
        )
        val gateway = FakeCheckGateway()
        processor(dao, gateway, mapOf("ev-1" to "remote-ev-9")).syncPending()
        assertEquals(
            RemoteCheckRequest(kind = "screenshot", text = null, evidenceId = "remote-ev-9"),
            gateway.requests.single(),
        )
    }

    @Test
    fun permanentValidationErrorMarksFailed() = runTest {
        val dao = InMemoryCheckHistoryDao(listOf(history()))
        val gateway = FakeCheckGateway().apply {
            error = RemoteCallException("validation_error", "bad request")
        }
        processor(dao, gateway).syncPending()
        assertEquals(SyncStatus.FAILED, dao.rows.getValue("h-1").syncStatus)
        assertNull(dao.rows.getValue("h-1").syncPayload)
    }

    @Test
    fun networkErrorLeavesLocalForRetry() = runTest {
        val dao = InMemoryCheckHistoryDao(listOf(history()))
        val gateway = FakeCheckGateway().apply {
            error = RemoteCallException("network_error", "offline")
        }
        processor(dao, gateway).syncPending()
        val row = dao.rows.getValue("h-1")
        assertEquals(SyncStatus.LOCAL, row.syncStatus)
        assertEquals("full original message text", row.syncPayload)

        gateway.error = null
        processor(dao, gateway).syncPending()
        assertEquals(SyncStatus.SYNCED, dao.rows.getValue("h-1").syncStatus)
        assertEquals(2, gateway.requests.size)
    }

    @Test
    fun alreadySyncedRowsAreNotResubmitted() = runTest {
        val dao = InMemoryCheckHistoryDao(
            listOf(history().copy(syncStatus = SyncStatus.SYNCED, remoteDecisionId = "d-1")),
        )
        val gateway = FakeCheckGateway()
        assertEquals(0, processor(dao, gateway).syncPending())
        assertTrue(gateway.requests.isEmpty())
    }
}
