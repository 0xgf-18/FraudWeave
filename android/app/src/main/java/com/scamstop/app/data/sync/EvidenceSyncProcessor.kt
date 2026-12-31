package com.scamstop.app.data.sync

import com.scamstop.app.data.local.EvidenceDao
import com.scamstop.app.data.local.EvidenceEntity
import com.scamstop.app.data.local.EvidenceStatus
import com.scamstop.app.data.remote.EvidenceArtifactMeta
import com.scamstop.app.data.remote.AuthUnavailableException
import com.scamstop.app.data.remote.EvidenceRemoteGateway
import com.scamstop.app.data.remote.RemoteCallException
import java.io.File

/**
 * Moves local evidence through QUEUED -> UPLOADED -> VERIFIED/REJECTED.
 * Pure orchestration over DAO + gateway so it is unit-testable without Android.
 * Failures are bounded: each failed attempt increments attemptCount; hitting
 * maxAttempts parks the row in FAILED (no infinite retry loop).
 */
class EvidenceSyncProcessor(
    private val dao: EvidenceDao,
    private val gateway: EvidenceRemoteGateway,
    private val readFile: (String) -> ByteArray? = { path ->
        File(path).takeIf { it.isFile }?.readBytes()
    },
    private val clock: () -> Long = System::currentTimeMillis,
    private val maxAttempts: Int = 5,
    private val maxBytes: Long = 5L * 1024 * 1024,
) {
    suspend fun syncPending(limit: Int = 3): Int {
        val pending = dao.pendingForSync(limit)
        var touched = 0
        for (entity in pending) {
            syncOne(entity)
            touched += 1
        }
        return touched
    }

    private suspend fun syncOne(initial: EvidenceEntity) {
        var current = initial
        if (current.status == EvidenceStatus.QUEUED) {
            val bytes = readFile(current.localPath)
            if (bytes == null) {
                fail(current, "evidence_file_missing", terminal = true)
                return
            }
            if (bytes.isEmpty()) {
                fail(current, "empty_upload", terminal = true)
                return
            }
            if (bytes.size.toLong() > maxBytes) {
                fail(current, "payload_too_large", terminal = true)
                return
            }
            current = try {
                val remote = gateway.upload(
                    mediaType = current.mediaType,
                    filename = current.originalFilename,
                    bytes = bytes,
                    artifact = EvidenceArtifactMeta(
                        artifactRole = current.artifactRole,
                        originalSha256 = current.originalSha256,
                        originalMediaType = current.originalMediaType,
                        originalSizeBytes = current.originalSizeBytes,
                        normalization = current.normalization,
                    ),
                )
                current.copy(
                    remoteId = remote.id,
                    status = EvidenceStatus.UPLOADED,
                    attemptCount = 0,
                    lastErrorKey = null,
                    updatedAt = clock(),
                )
            } catch (error: RemoteCallException) {
                fail(current, error.code)
                return
            } catch (_: AuthUnavailableException) {
                fail(current, "auth_unavailable")
                return
            }
            dao.upsert(current)
        }
        if (current.status == EvidenceStatus.UPLOADED && current.remoteId != null) {
            val updated = try {
                val verdict = gateway.analyze(current.remoteId)
                val mapped = when (verdict.status) {
                    "verified" -> EvidenceStatus.VERIFIED
                    "rejected" -> EvidenceStatus.REJECTED
                    else -> EvidenceStatus.UPLOADED
                }
                current.copy(
                    status = mapped,
                    analysisSummary = verdict.analysisSummary,
                    attemptCount = 0,
                    lastErrorKey = null,
                    updatedAt = clock(),
                )
            } catch (error: RemoteCallException) {
                fail(current, error.code)
                return
            } catch (_: AuthUnavailableException) {
                fail(current, "auth_unavailable")
                return
            }
            dao.upsert(updated)
        }
    }

    private suspend fun fail(current: EvidenceEntity, code: String, terminal: Boolean = false) {
        val attempts = current.attemptCount + 1
        val status = if (terminal || attempts >= maxAttempts) EvidenceStatus.FAILED else current.status
        dao.upsert(
            current.copy(
                status = status,
                attemptCount = attempts,
                lastErrorKey = code,
                updatedAt = clock(),
            ),
        )
    }
}
