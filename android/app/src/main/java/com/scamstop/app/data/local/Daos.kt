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

    @Query("DELETE FROM check_history")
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
