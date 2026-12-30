package com.scamstop.app.data.sync

import com.scamstop.app.data.local.CheckHistoryDao
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.remote.AuthUnavailableException
import com.scamstop.app.data.remote.CheckRemoteGateway
import com.scamstop.app.data.remote.RemoteCallException
import com.scamstop.app.data.remote.RemoteCheckRequest

/**
 * Syncs locally decided checks to the backend for a server-side DecisionRecord.
 * - message/link: payload from syncPayload (full input, cleared after sync).
 * - screenshot: waits until the linked evidence has a remote id; then submits
 *   kind=screenshot with evidence_id and the optional caption as text.
 * Retryable failures leave the row LOCAL; permanent rejections mark FAILED.
 */
class CheckSyncProcessor(
    private val dao: CheckHistoryDao,
    private val gateway: CheckRemoteGateway,
    private val evidenceRemoteId: suspend (String) -> String?,
) {
    suspend fun syncPending(limit: Int = 10): Int {
        var processed = 0
        for (item in dao.pendingForSync(limit)) {
            val request = buildRequest(item) ?: continue
            processed += 1
            try {
                val decision = gateway.submit(request)
                dao.markSynced(item.id, decision.decisionId)
            } catch (_: AuthUnavailableException) {
                return processed
            } catch (error: RemoteCallException) {
                if (error.code in PERMANENT_ERRORS) dao.markSyncFailed(item.id)
            }
        }
        return processed
    }

    private suspend fun buildRequest(item: CheckHistoryEntity): RemoteCheckRequest? {
        val payload = item.syncPayload ?: item.inputPreview
        return when (item.kind) {
            "MESSAGE" -> if (payload.isBlank()) null else RemoteCheckRequest(
                kind = "message",
                text = payload,
            )
            "LINK" -> if (payload.isBlank()) null else RemoteCheckRequest(
                kind = "link",
                url = payload,
            )
            "SCREENSHOT" -> {
                val localEvidence = item.evidenceId ?: return null
                val remoteEvidence = evidenceRemoteId(localEvidence) ?: return null
                RemoteCheckRequest(
                    kind = "screenshot",
                    evidenceId = remoteEvidence,
                    text = payload.takeIf { it.isNotBlank() },
                )
            }
            else -> null
        }
    }

    private companion object {
        val PERMANENT_ERRORS = setOf("validation_error", "not_found", "unsupported_media_type")
    }
}
