package com.scamstop.app.data.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import com.scamstop.app.BuildConfig
import com.scamstop.app.worker.CheckSyncWorker
import com.scamstop.app.worker.EvidenceSyncWorker
import dagger.hilt.android.qualifiers.ApplicationContext
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

interface SyncScheduler {
    fun requestEvidenceSync()
    fun requestCheckSync()
    fun ensurePeriodicSync()
}

@Singleton
class WorkManagerSyncScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
) : SyncScheduler {
    override fun requestEvidenceSync() {
        if (!BuildConfig.BACKEND_CONFIGURED) return
        val request = OneTimeWorkRequestBuilder<EvidenceSyncWorker>()
            .setConstraints(CONNECTED)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            WORK_EVIDENCE,
            ExistingWorkPolicy.KEEP,
            request,
        )
    }

    override fun requestCheckSync() {
        if (!BuildConfig.BACKEND_CONFIGURED) return
        val request = OneTimeWorkRequestBuilder<CheckSyncWorker>()
            .setConstraints(CONNECTED)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            WORK_CHECKS,
            ExistingWorkPolicy.KEEP,
            request,
        )
    }

    override fun ensurePeriodicSync() {
        if (!BuildConfig.BACKEND_CONFIGURED) return
        val evidence = PeriodicWorkRequestBuilder<EvidenceSyncWorker>(15, TimeUnit.MINUTES)
            .setConstraints(CONNECTED)
            .build()
        val checks = PeriodicWorkRequestBuilder<CheckSyncWorker>(15, TimeUnit.MINUTES)
            .setConstraints(CONNECTED)
            .build()
        val manager = WorkManager.getInstance(context)
        manager.enqueueUniquePeriodicWork(
            PERIODIC_EVIDENCE,
            ExistingPeriodicWorkPolicy.KEEP,
            evidence,
        )
        manager.enqueueUniquePeriodicWork(
            PERIODIC_CHECKS,
            ExistingPeriodicWorkPolicy.KEEP,
            checks,
        )
    }

    private companion object {
        const val WORK_EVIDENCE = "evidence-sync"
        const val WORK_CHECKS = "check-sync"
        const val PERIODIC_EVIDENCE = "evidence-sync-periodic"
        const val PERIODIC_CHECKS = "check-sync-periodic"
        val CONNECTED = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    }
}
