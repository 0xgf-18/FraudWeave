package com.scamstop.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "check_history")
data class CheckHistoryEntity(
    @PrimaryKey val id: String,
    val kind: String,
    val inputPreview: String,
    val riskBand: String,
    val score: Int,
    val reasonsCsv: String,
    val nextStepKey: String,
    val createdAt: Long,
    val evidenceId: String? = null,
    val remoteDecisionId: String? = null,
    val syncStatus: String = SyncStatus.LOCAL,
    val syncPayload: String? = null,
)

object SyncStatus {
    const val LOCAL = "LOCAL"
    const val SYNCED = "SYNCED"
    const val FAILED = "FAILED"
}

@Entity(tableName = "evidence_uploads")
data class EvidenceEntity(
    @PrimaryKey val id: String,
    val remoteId: String? = null,
    val mediaType: String,
    val originalFilename: String?,
    val localPath: String,
    val sizeBytes: Long,
    val sha256: String?,
    val originalPath: String? = null,
    val originalSha256: String? = null,
    val originalMediaType: String? = null,
    val originalSizeBytes: Long? = null,
    val artifactRole: String = EvidenceArtifactRole.ORIGINAL,
    val normalization: String? = null,
    val status: String = EvidenceStatus.QUEUED,
    val analysisSummary: String? = null,
    val attemptCount: Int = 0,
    val lastErrorKey: String? = null,
    val createdAt: Long,
    val updatedAt: Long,
)

object EvidenceArtifactRole {
    const val ORIGINAL = "original"
    const val DERIVED = "derived"
}

object EvidenceStatus {
    const val QUEUED = "QUEUED"
    const val UPLOADED = "UPLOADED"
    const val VERIFIED = "VERIFIED"
    const val REJECTED = "REJECTED"
    const val FAILED = "FAILED"
}

@Entity(tableName = "app_state")
data class AppStateEntity(
    @PrimaryKey val key: String,
    val value: String,
)
