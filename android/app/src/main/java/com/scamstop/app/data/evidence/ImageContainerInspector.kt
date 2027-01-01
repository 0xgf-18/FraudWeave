package com.scamstop.app.data.evidence

/** Pure container-level inspection with no Android dependencies, used for local triage. */
internal object ImageContainerInspector {
    private const val MAX_CHUNKS = 256
    private const val MAX_BYTES = 10 * 1024 * 1024

    data class ContainerInfo(
        val format: String,
        val valid: Boolean,
        val reason: String? = null,
        val width: Int? = null,
        val height: Int? = null,
        val chunkOrMarkerCount: Int = 0,
        val hasC2paMarker: Boolean = false,
        val trailingBytes: Int = 0,
    )

    fun inspect(bytes: ByteArray): ContainerInfo? = when {
        bytes.isPng() -> inspectPng(bytes)
        bytes.isJpeg() -> inspectJpeg(bytes)
        bytes.isWebp() -> ContainerInfo(format = "webp", valid = true)
        else -> null
    }

    private fun ByteArray.isPng(): Boolean {
        val sig = intArrayOf(0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A)
        return size >= sig.size && sig.indices.all { (this[it].toInt() and 0xFF) == sig[it] }
    }

    private fun ByteArray.isJpeg(): Boolean =
        size >= 2 && (this[0].toInt() and 0xFF) == 0xFF && (this[1].toInt() and 0xFF) == 0xD8

    private fun ByteArray.isWebp(): Boolean =
        size >= 12 && String(this, 0, 4, Charsets.US_ASCII) == "RIFF" &&
            String(this, 8, 4, Charsets.US_ASCII) == "WEBP"

    private fun inspectPng(data: ByteArray): ContainerInfo {
        var pos = 8
        var chunks = 0
        var width: Int? = null
        var height: Int? = null
        var hasCabx = false
        var seenIend = false
        while (pos + 12 <= data.size && chunks < MAX_CHUNKS) {
            val length = readUInt32(data, pos)
            if (length > MAX_BYTES || pos + 12L + length > data.size) {
                return ContainerInfo("png", false, "png_chunk_truncated", width, height, chunks, hasCabx)
            }
            val type = String(data, pos + 4, 4, Charsets.ISO_8859_1)
            if (type == "IHDR" && length >= 13) {
                width = readUInt32(data, pos + 8).toInt()
                height = readUInt32(data, pos + 12).toInt()
            }
            if (type == "caBX") hasCabx = true
            chunks++
            pos += 12 + length.toInt()
            if (type == "IEND") {
                seenIend = true
                break
            }
        }
        return ContainerInfo(
            format = "png",
            valid = seenIend,
            reason = if (seenIend) null else "png_missing_iend",
            width = width,
            height = height,
            chunkOrMarkerCount = chunks,
            hasC2paMarker = hasCabx,
            trailingBytes = maxOf(0, data.size - pos),
        )
    }

    private fun inspectJpeg(data: ByteArray): ContainerInfo {
        var pos = 2
        var markers = 0
        var width: Int? = null
        var height: Int? = null
        var seenSof = false
        var seenSos = false
        var seenEoi = false
        var hasApp11 = false
        while (pos + 2 <= data.size && markers < MAX_CHUNKS) {
            if ((data[pos].toInt() and 0xFF) != 0xFF) break
            val marker = data[pos + 1].toInt() and 0xFF
            if (marker == 0xFF) {
                pos++
                continue
            }
            if (marker == 0xD8 || marker == 0xD9 || marker in 0xD0..0xD7) {
                markers++
                pos += 2
                if (marker == 0xD9) {
                    seenEoi = true
                    break
                }
                continue
            }
            if (pos + 4 > data.size) break
            val segLen = readUInt16(data, pos + 2)
            if (segLen < 2 || pos + 2L + segLen > data.size) {
                return ContainerInfo("jpeg", false, "jpeg_segment_truncated", width, height, markers, hasApp11)
            }
            markers++
            if (marker in 0xC0..0xC3 && segLen >= 7) {
                height = readUInt16(data, pos + 5)
                width = readUInt16(data, pos + 7)
                seenSof = true
            }
            if (marker == 0xEB) hasApp11 = true
            if (marker == 0xDA) {
                seenSos = true
                break
            }
            pos += 2 + segLen
        }
        if (!seenEoi && data.size >= 4) {
            seenEoi = (data[data.size - 2].toInt() and 0xFF) == 0xFF &&
                (data[data.size - 1].toInt() and 0xFF) == 0xD9
        }
        return ContainerInfo(
            format = "jpeg",
            valid = seenSof && seenSos,
            reason = if (seenSof && seenSos) null else "jpeg_missing_scan",
            width = width,
            height = height,
            chunkOrMarkerCount = markers,
            hasC2paMarker = hasApp11,
            trailingBytes = if (seenEoi) 0 else 0,
        )
    }

    private fun readUInt16(data: ByteArray, offset: Int): Int =
        ((data[offset].toInt() and 0xFF) shl 8) or (data[offset + 1].toInt() and 0xFF)

    private fun readUInt32(data: ByteArray, offset: Int): Long =
        ((data[offset].toLong() and 0xFF) shl 24) or
            ((data[offset + 1].toLong() and 0xFF) shl 16) or
            ((data[offset + 2].toLong() and 0xFF) shl 8) or
            (data[offset + 3].toLong() and 0xFF)
}
