package com.scamstop.app.data.evidence

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class AndroidScreenshotAnalyzer(private val context: Context) : ScreenshotAnalyzer {
    override suspend fun analyze(localPath: String): ScreenshotAnalysis = withContext(Dispatchers.Default) {
        val bytes = runCatching { File(localPath).readBytes() }.getOrNull()
        val bitmap = decodeBounded(bytes, 2048)
        try {
            val ocrText = if (bitmap != null) OcrEngine.recognize(bitmap) else ""
            val fields = ScreenshotFieldsParser.extract(ocrText)
            val engines = listOf(
                OcrEngine.report(ocrText, fields),
                ImageForensicsEngine.analyze(localPath, bytes, bitmap),
                ScamIntelEngine.report(ocrText, fields),
            )
            ScreenshotAnalysis(ocrText, fields, engines)
        } finally {
            bitmap?.recycle()
        }
    }

    private fun decodeBounded(bytes: ByteArray?, maxDim: Int): Bitmap? {
        if (bytes == null) return null
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null
        var sample = 1
        while (maxOf(bounds.outWidth, bounds.outHeight) / sample > maxDim) sample *= 2
        val opts = BitmapFactory.Options().apply { inSampleSize = sample }
        return runCatching { BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts) }.getOrNull()
    }
}
