package com.scamstop.app.data.evidence

data class StructureScan(
    val trailingBytes: Int,
    val embeddedKeywords: List<String>,
    val hasEndMarker: Boolean,
)

object ScreenshotForensics {
    private const val MAX_CHUNKS = 1024
    private val editorPattern = Regex(
        """(?i)(photoshop|snapseed|picsart|canva|gimp|lightroom|pixlr|photo editor|inshot|mspaint|paint\.net|facetune|meitu)""",
    )
    private val metadataPattern = Regex("""(?i)(software|parameters|comment|generator|history|saved by)""")

    fun editingSoftware(value: String?): String? {
        val trimmed = value?.trim().orEmpty()
        return if (trimmed.isNotEmpty() && editorPattern.containsMatchIn(trimmed)) trimmed else null
    }

    fun scan(data: ByteArray): StructureScan {
        if (data.size >= 3 && data[0] == 0xFF.toByte() && data[1] == 0xD8.toByte()) return scanJpeg(data)
        if (data.size >= 8 && data[0] == 0x89.toByte() && data[1] == 0x50.toByte()) return scanPng(data)
        return StructureScan(0, emptyList(), false)
    }

    private fun scanJpeg(data: ByteArray): StructureScan {
        var pos = data.size - 2
        while (pos >= 1) {
            if (data[pos] == 0xFF.toByte() && data[pos + 1] == 0xD9.toByte()) {
                return StructureScan(data.size - pos - 2, jpegComments(data), true)
            }
            pos -= 1
        }
        return StructureScan(0, emptyList(), false)
    }

    private fun jpegComments(data: ByteArray): List<String> {
        val found = mutableListOf<String>()
        var pos = 2
        var steps = 0
        while (pos + 4 <= data.size && steps < 256) {
            steps += 1
            if (data[pos] != 0xFF.toByte()) break
            val marker = data[pos + 1].toInt() and 0xFF
            if (marker == 0xD8 || marker == 0xD9 || marker in 0xD0..0xD7 || marker == 0xDA) break
            val length = ((data[pos + 2].toInt() and 0xFF) shl 8) or (data[pos + 3].toInt() and 0xFF)
            if (length < 2 || pos + 2 + length > data.size) break
            if (marker == 0xFE || marker == 0xE1) {
                val text = String(data, pos + 4, length - 2, Charsets.ISO_8859_1)
                if (text.any { it in ' '..'~' }) {
                    val readable = text.filter { it in ' '..'~' }.take(200)
                    if (metadataPattern.containsMatchIn(readable)) found += readable
                }
            }
            pos += 2 + length
        }
        return found
    }

    private fun scanPng(data: ByteArray): StructureScan {
        var pos = 8
        var chunks = 0
        val keywords = mutableListOf<String>()
        while (pos + 12 <= data.size && chunks < MAX_CHUNKS) {
            chunks += 1
            val length = beInt(data, pos)
            val type = String(data, pos + 4, 4, Charsets.ISO_8859_1)
            val dataEnd = pos + 8 + length
            if (length < 0 || dataEnd + 4 > data.size) return StructureScan(0, keywords, false)
            if (type == "tEXt" || type == "iTXt" || type == "zTXt") {
                val raw = String(data, pos + 8, length, Charsets.ISO_8859_1)
                val keyword = raw.substringBefore('\u0000').take(64)
                if (metadataPattern.containsMatchIn(keyword)) keywords += keyword
            }
            if (type == "IEND") {
                return StructureScan(data.size - (dataEnd + 4), keywords.distinct(), true)
            }
            pos = dataEnd + 4
        }
        return StructureScan(0, keywords.distinct(), false)
    }

    private fun beInt(data: ByteArray, pos: Int): Int =
        ((data[pos].toInt() and 0xFF) shl 24) or
            ((data[pos + 1].toInt() and 0xFF) shl 16) or
            ((data[pos + 2].toInt() and 0xFF) shl 8) or
            (data[pos + 3].toInt() and 0xFF)
}
