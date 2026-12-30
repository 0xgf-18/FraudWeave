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
)

@Entity(tableName = "app_state")
data class AppStateEntity(
    @PrimaryKey val key: String,
    val value: String,
)
