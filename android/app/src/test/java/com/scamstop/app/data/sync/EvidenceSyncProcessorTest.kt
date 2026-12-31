package com.scamstop.app.data.sync

import com.scamstop.app.data.local.EvidenceDao
import com.scamstop.app.data.local.EvidenceEntity
import com.scamstop.app.data.local.EvidenceStatus
import com.scamstop.app.data.remote.EvidenceArtifactMeta
import com.scamstop.app.data.remote.EvidenceRemoteGateway
import com.scamstop.app.data.remote.RemoteCallException
import com.scamstop.app.data.remote.RemoteEvidence
import com.scamstop.app.data.remote.RemoteEvidenceVerdict
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

internal class InMemoryEvidenceDao(initial: List<EvidenceEntity> = emptyList()) : EvidenceDao {
    val rows = initial.associateBy { it.id }.toMutableMap()
    private val changes = MutableStateFlow(rows.values.toList())

    override fun observeRecent(): Flow<List<EvidenceEntity>> = changes

    override suspend fun getById(id: String): EvidenceEntity? = rows[id]

    override suspend fun pendingForSync(limit: Int): List<EvidenceEntity> =
        rows.values
            .filter { it.status == EvidenceStatus.QUEUED || it.status == EvidenceStatus.UPLOADED }
            .sortedBy { it.createdAt }
            .take(limit)

    override suspend fun upsert(entity: EvidenceEntity) {
        rows[entity.id] = entity
        changes.value = rows.values.toList()
    }

    override suspend fun clear() {
        rows.clear()
        changes.value = emptyList()
    }
}

internal class FakeEvidenceGateway : EvidenceRemoteGateway {
    var uploadCalls = 0
    var analyzeCalls = 0
    var uploadError: RemoteCallException? = null
    var analyzeError: RemoteCallException? = null
    var analyzeStatus = "verified"
    val uploaded = mutableListOf<Pair<String, ByteArray>>()
    val uploadedArtifacts = mutableListOf<EvidenceArtifactMeta>()

    override suspend fun upload(
        mediaType: String,
        filename: String?,
        bytes: ByteArray,
        artifact: EvidenceArtifactMeta,
    ): RemoteEvidence {
        uploadCalls += 1
        uploaded += mediaType to bytes
        uploadedArtifacts += artifact
        uploadError?.let { throw it }
        return RemoteEvidence(
            id = "remote-$uploadCalls",
            mediaType = mediaType,
            originalFilename = filename,
            sizeBytes = bytes.size.toLong(),
            sha256 = "abc",
            status = "quarantined",
        )
    }

    override suspend fun analyze(remoteId: String): RemoteEvidenceVerdict {
        analyzeCalls += 1
        analyzeError?.let { throw it }
        return RemoteEvidenceVerdict(status = analyzeStatus, analysisSummary = "{\"valid\":true}")
    }

    override suspend fun downloadExport(remoteId: String): ByteArray = ByteArray(0)
}

class EvidenceSyncProcessorTest {
    private fun queued(
        id: String = "ev-1",
        attempts: Int = 0,
        status: String = EvidenceStatus.QUEUED,
        remoteId: String? = null,
    ) = EvidenceEntity(
        id = id,
        remoteId = remoteId,
        mediaType = "image/png",
        originalFilename = "shot.png",
        localPath = "/virtual/$id.bin",
        sizeBytes = 4,
        sha256 = "abc",
        status = status,
        attemptCount = attempts,
        createdAt = 1L,
        updatedAt = 1L,
    )

    private fun processor(
        dao: InMemoryEvidenceDao,
        gateway: FakeEvidenceGateway,
        files: Map<String, ByteArray> = mapOf("/virtual/ev-1.bin" to byteArrayOf(1, 2, 3, 4)),
        maxAttempts: Int = 3,
    ) = EvidenceSyncProcessor(
        dao = dao,
        gateway = gateway,
        readFile = { files[it] },
        clock = { 100L },
        maxAttempts = maxAttempts,
    )

    @Test
    fun queuedEvidenceUploadsThenVerifies() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway()
        val processed = processor(dao, gateway).syncPending()
        assertEquals(1, processed)
        val row = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.VERIFIED, row.status)
        assertEquals("remote-1", row.remoteId)
        assertEquals(0, row.attemptCount)
        assertNull(row.lastErrorKey)
        assertTrue(row.analysisSummary!!.contains("valid"))
        assertEquals(1, gateway.uploadCalls)
        assertEquals(1, gateway.analyzeCalls)
    }

    @Test
    fun rejectedAnalysisMarksRejected() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway().apply { analyzeStatus = "rejected" }
        processor(dao, gateway).syncPending()
        assertEquals(EvidenceStatus.REJECTED, dao.rows.getValue("ev-1").status)
    }

    @Test
    fun uploadFailureCountsAttemptsAndKeepsQueued() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway().apply {
            uploadError = RemoteCallException("network_error", "offline")
        }
        processor(dao, gateway).syncPending()
        val row = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.QUEUED, row.status)
        assertEquals(1, row.attemptCount)
        assertEquals("network_error", row.lastErrorKey)
        assertNull(row.remoteId)
    }

    @Test
    fun uploadFailureAtMaxAttemptsParksFailed() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued(attempts = 2)))
        val gateway = FakeEvidenceGateway().apply {
            uploadError = RemoteCallException("server_error", "500")
        }
        processor(dao, gateway, maxAttempts = 3).syncPending()
        val row = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.FAILED, row.status)
        assertEquals(3, row.attemptCount)
        assertEquals("server_error", row.lastErrorKey)
    }

    @Test
    fun analyzeFailureKeepsUploadedRemoteIdForRetry() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway().apply {
            analyzeError = RemoteCallException("analyzer_unavailable", "worker")
        }
        processor(dao, gateway).syncPending()
        val row = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.UPLOADED, row.status)
        assertEquals("remote-1", row.remoteId)
        assertEquals(1, row.attemptCount)
        assertEquals("analyzer_unavailable", row.lastErrorKey)

        gateway.analyzeError = null
        processor(dao, gateway).syncPending()
        val retried = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.VERIFIED, retried.status)
        assertEquals(1, gateway.uploadCalls)
        assertEquals(2, gateway.analyzeCalls)
    }

    @Test
    fun missingLocalFileFailsTerminallyWithoutNetworkCall() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway()
        processor(dao, gateway, files = emptyMap()).syncPending()
        val row = dao.rows.getValue("ev-1")
        assertEquals(EvidenceStatus.FAILED, row.status)
        assertEquals("evidence_file_missing", row.lastErrorKey)
        assertEquals(0, gateway.uploadCalls)
    }

    @Test
    fun oversizedLocalFileFailsWithoutUpload() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued()))
        val gateway = FakeEvidenceGateway()
        val big = ByteArray(16)
        val proc = EvidenceSyncProcessor(
            dao = dao,
            gateway = gateway,
            readFile = { big },
            maxBytes = 8,
        )
        proc.syncPending()
        assertEquals(EvidenceStatus.FAILED, dao.rows.getValue("ev-1").status)
        assertEquals("payload_too_large", dao.rows.getValue("ev-1").lastErrorKey)
        assertEquals(0, gateway.uploadCalls)
    }

    @Test
    fun derivedArtifactProvenanceIsForwarded() = runTest {
        val entity = queued().copy(
            artifactRole = "derived",
            originalSha256 = "orig-sha",
            originalMediaType = "image/heic",
            originalSizeBytes = 99L,
            normalization = "jpeg_transcode_2048",
        )
        val dao = InMemoryEvidenceDao(listOf(entity))
        val gateway = FakeEvidenceGateway()
        processor(dao, gateway).syncPending()
        val sent = gateway.uploadedArtifacts.single()
        assertEquals("derived", sent.artifactRole)
        assertEquals("orig-sha", sent.originalSha256)
        assertEquals("image/heic", sent.originalMediaType)
        assertEquals(99L, sent.originalSizeBytes)
        assertEquals("jpeg_transcode_2048", sent.normalization)
    }

    @Test
    fun noPendingReturnsZero() = runTest {
        val dao = InMemoryEvidenceDao(listOf(queued(status = EvidenceStatus.VERIFIED)))
        assertEquals(0, processor(dao, FakeEvidenceGateway()).syncPending())
    }
}
