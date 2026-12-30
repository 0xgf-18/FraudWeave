package com.scamstop.app.worker

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.scamstop.app.data.sync.CheckSyncProcessor
import com.scamstop.app.data.sync.EvidenceSyncProcessor
import com.scamstop.app.data.sync.SyncScheduler
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

@HiltWorker
class EvidenceSyncWorker @AssistedInject constructor(
    @Assisted context: Context,
    @Assisted params: WorkerParameters,
    private val processor: EvidenceSyncProcessor,
    private val scheduler: SyncScheduler,
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = runCatching {
        val touched = processor.syncPending()
        if (touched > 0) scheduler.requestCheckSync()
    }.fold(onSuccess = { Result.success() }, onFailure = { Result.retry() })
}

@HiltWorker
class CheckSyncWorker @AssistedInject constructor(
    @Assisted context: Context,
    @Assisted params: WorkerParameters,
    private val processor: CheckSyncProcessor,
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = runCatching {
        processor.syncPending()
    }.fold(onSuccess = { Result.success() }, onFailure = { Result.retry() })
}
