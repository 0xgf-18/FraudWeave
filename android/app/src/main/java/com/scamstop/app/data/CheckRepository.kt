package com.scamstop.app.data

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.data.local.CheckHistoryDao
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.local.EvidenceDao
import com.scamstop.app.data.local.EvidenceEntity
import com.scamstop.app.data.local.EvidenceStatus
import com.scamstop.app.data.local.SyncStatus
import com.scamstop.app.data.sync.SyncScheduler
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext

interface CheckRepository {
    suspend fun runCheck(
        kind: CheckKind,
        input: String,
        evidenceId: String? = null,
    ): LocalCheckResult

    fun observeHistory(): Flow<List<CheckHistoryEntity>>
    suspend fun clearHistory()
}

interface EvidenceRepository {
    fun observeRecent(): Flow<List<EvidenceEntity>>
}

@Singleton
class LocalCheckRepository @Inject constructor(
    private val dao: CheckHistoryDao,
    private val evidenceDao: EvidenceDao,
    private val scheduler: SyncScheduler,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Default,
) : CheckRepository, EvidenceRepository {
    override suspend fun runCheck(
        kind: CheckKind,
        input: String,
        evidenceId: String?,
    ): LocalCheckResult = withContext(dispatcher) {
        val result = LocalRiskEngine.check(kind, input)
        dao.insert(
            CheckHistoryEntity(
                id = UUID.randomUUID().toString(),
                kind = kind.name,
                inputPreview = safePreview(input),
                riskBand = result.riskBand.name,
                score = result.score,
                reasonsCsv = result.reasons.joinToString(","),
                nextStepKey = result.nextStepKey,
                createdAt = System.currentTimeMillis(),
                evidenceId = evidenceId,
                syncStatus = SyncStatus.LOCAL,
                syncPayload = input.takeIf { kind != CheckKind.SCREENSHOT || it.isNotBlank() },
            ),
        )
        // Screenshot checks wait inside CheckSyncProcessor until evidence has a remote id.
        scheduler.requestCheckSync()
        result
    }

    override fun observeHistory(): Flow<List<CheckHistoryEntity>> = dao.observeRecent()

    override fun observeRecent(): Flow<List<EvidenceEntity>> = evidenceDao.observeRecent()

    override suspend fun clearHistory() = dao.clear()

    private fun safePreview(input: String): String =
        input.trim().replace(Regex("\\s+"), " ").take(120)
}

/** Maps local evidence rows for complaint export without leaking file paths. */
suspend fun EvidenceDao.statusByLocalIds(ids: List<String>): Map<String, String> = buildMap {
    for (id in ids) {
        getById(id)?.let { put(id, it.status) }
    }
}

/** Status key fallback used when evidence rows are missing from memory. */
fun EvidenceEntity.statusKey(): String = when (status) {
    EvidenceStatus.QUEUED -> "evidence_status_queued"
    EvidenceStatus.UPLOADED -> "evidence_status_uploaded"
    EvidenceStatus.VERIFIED -> "evidence_status_verified"
    EvidenceStatus.REJECTED -> "evidence_status_rejected"
    else -> "evidence_status_failed"
}
