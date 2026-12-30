package com.scamstop.app.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface CheckHistoryDao {
    @Query("SELECT * FROM check_history ORDER BY createdAt DESC LIMIT 50")
    fun observeRecent(): Flow<List<CheckHistoryEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(entity: CheckHistoryEntity)

    @Query("SELECT * FROM check_history WHERE syncStatus = 'LOCAL' ORDER BY createdAt ASC LIMIT :limit")
    suspend fun pendingForSync(limit: Int): List<CheckHistoryEntity>

    @Query(
        "UPDATE check_history SET remoteDecisionId = :remoteId, syncStatus = 'SYNCED', " +
            "syncPayload = NULL WHERE id = :id",
    )
    suspend fun markSynced(id: String, remoteId: String)

    @Query("UPDATE check_history SET syncStatus = 'FAILED', syncPayload = NULL WHERE id = :id")
    suspend fun markSyncFailed(id: String)

    @Query("DELETE FROM check_history")
    suspend fun clear()
}

@Dao
interface EvidenceDao {
    @Query("SELECT * FROM evidence_uploads ORDER BY createdAt DESC LIMIT 20")
    fun observeRecent(): Flow<List<EvidenceEntity>>

    @Query("SELECT * FROM evidence_uploads WHERE id = :id LIMIT 1")
    suspend fun getById(id: String): EvidenceEntity?

    @Query("SELECT * FROM evidence_uploads WHERE status IN ('QUEUED', 'UPLOADED') ORDER BY createdAt ASC LIMIT :limit")
    suspend fun pendingForSync(limit: Int): List<EvidenceEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(entity: EvidenceEntity)

    @Query("DELETE FROM evidence_uploads")
    suspend fun clear()
}

@Dao
interface AppStateDao {
    @Query("SELECT * FROM app_state")
    fun observeAll(): Flow<List<AppStateEntity>>

    @Query("SELECT value FROM app_state WHERE `key` = :key LIMIT 1")
    suspend fun get(key: String): String?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun put(entity: AppStateEntity)
}
