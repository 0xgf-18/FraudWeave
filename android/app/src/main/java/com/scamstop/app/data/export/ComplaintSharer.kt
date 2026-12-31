package com.scamstop.app.data.export

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.content.FileProvider
import com.scamstop.app.BuildConfig
import com.scamstop.app.core.ComplaintExporter
import com.scamstop.app.core.ComplaintInput
import com.scamstop.app.data.local.CheckHistoryEntity
import java.io.File

/** Writes the complaint text into app-private exports/ and opens the share sheet. */
object ComplaintSharer {
    fun share(
        context: Context,
        items: List<CheckHistoryEntity>,
        evidenceStatusByLocalId: Map<String, String>,
        nowMs: Long = System.currentTimeMillis(),
    ): Boolean {
        val item = items.firstOrNull() ?: return false
        val text = ComplaintExporter.render(
            input = ComplaintInput(
                id = item.id,
                kind = item.kind,
                riskBand = item.riskBand,
                score = item.score,
                reasons = item.reasonsCsv.split(',').filter { it.isNotBlank() },
                inputPreview = item.inputPreview,
                nextStepKey = item.nextStepKey,
                createdAtMs = item.createdAt,
                syncStatus = item.syncStatus,
                evidenceStatus = item.evidenceId?.let { evidenceStatusByLocalId[it] },
            ),
            generatedAtMs = nowMs,
            appVersion = BuildConfig.VERSION_NAME,
        )
        val dir = File(context.filesDir, "exports").apply { mkdirs() }
        val file = File(dir, "fraudweave-complaint-${item.id}.txt")
        return runCatching {
            file.writeText(text)
            val uri: Uri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                file,
            )
            val send = Intent(Intent.ACTION_SEND).apply {
                type = "text/plain"
                putExtra(Intent.EXTRA_STREAM, uri)
                putExtra(Intent.EXTRA_SUBJECT, "FraudWeave complaint summary")
                putExtra(Intent.EXTRA_TEXT, text)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            context.startActivity(Intent.createChooser(send, "Share complaint summary"))
            true
        }.getOrDefault(false)
    }
}
