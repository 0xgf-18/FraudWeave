package com.scamstop.app.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [CheckHistoryEntity::class, AppStateEntity::class],
    version = 1,
    exportSchema = false,
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun checkHistoryDao(): CheckHistoryDao
    abstract fun appStateDao(): AppStateDao
}
