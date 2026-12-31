package com.scamstop.app.data.local

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(
    entities = [CheckHistoryEntity::class, EvidenceEntity::class, AppStateEntity::class],
    version = 3,
    exportSchema = false,
)
abstract class AppDatabase : RoomDatabase() {
    abstract fun checkHistoryDao(): CheckHistoryDao
    abstract fun evidenceDao(): EvidenceDao
    abstract fun appStateDao(): AppStateDao

    companion object {
        /**
         * v2 adds offline evidence uploads and remote sync columns for history.
         * Existing history rows keep their data; sync fields default to LOCAL.
         * No destructive fallback: local check history is user data.
         */
        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "ALTER TABLE check_history ADD COLUMN evidenceId TEXT",
                )
                db.execSQL(
                    "ALTER TABLE check_history ADD COLUMN remoteDecisionId TEXT",
                )
                db.execSQL(
                    "ALTER TABLE check_history ADD COLUMN syncStatus TEXT NOT NULL DEFAULT 'LOCAL'",
                )
                db.execSQL(
                    "ALTER TABLE check_history ADD COLUMN syncPayload TEXT",
                )
                db.execSQL(
                    "CREATE TABLE IF NOT EXISTS evidence_uploads (" +
                        "id TEXT NOT NULL PRIMARY KEY, " +
                        "remoteId TEXT, " +
                        "mediaType TEXT NOT NULL, " +
                        "originalFilename TEXT, " +
                        "localPath TEXT NOT NULL, " +
                        "sizeBytes INTEGER NOT NULL, " +
                        "sha256 TEXT, " +
                        "status TEXT NOT NULL, " +
                        "analysisSummary TEXT, " +
                        "attemptCount INTEGER NOT NULL, " +
                        "lastErrorKey TEXT, " +
                        "createdAt INTEGER NOT NULL, " +
                        "updatedAt INTEGER NOT NULL)",
                )
            }
        }

        /** v3 adds original-artifact preservation and provenance metadata. */
        val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                for (column in listOf(
                    "originalPath TEXT",
                    "originalSha256 TEXT",
                    "originalMediaType TEXT",
                    "originalSizeBytes INTEGER",
                    "normalization TEXT",
                )) {
                    db.execSQL("ALTER TABLE evidence_uploads ADD COLUMN $column")
                }
                db.execSQL(
                    "ALTER TABLE evidence_uploads ADD COLUMN artifactRole TEXT NOT NULL DEFAULT 'original'",
                )
                db.execSQL(
                    "UPDATE evidence_uploads SET originalPath = localPath, originalSha256 = sha256, " +
                        "originalMediaType = mediaType, originalSizeBytes = sizeBytes " +
                        "WHERE originalPath IS NULL",
                )
            }
        }
    }
}
