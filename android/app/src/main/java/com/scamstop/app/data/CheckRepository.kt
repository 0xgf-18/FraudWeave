package com.scamstop.app.data

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.data.local.CheckHistoryDao
import com.scamstop.app.data.local.CheckHistoryEntity
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext

interface CheckRepository {
    suspend fun runCheck(kind: CheckKind, input: String): LocalCheckResult
    fun observeHistory(): Flow<List<CheckHistoryEntity>>
    suspend fun clearHistory()
}

@Singleton
class LocalCheckRepository @Inject constructor(
    private val dao: CheckHistoryDao,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Default,
) : CheckRepository {
    override suspend fun runCheck(kind: CheckKind, input: String): LocalCheckResult =
        withContext(dispatcher) {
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
                ),
            )
            result
        }

    override fun observeHistory(): Flow<List<CheckHistoryEntity>> = dao.observeRecent()

    override suspend fun clearHistory() = dao.clear()

    private fun safePreview(input: String): String =
        input.trim().replace(Regex("\\s+"), " ").take(120)
}
