package com.scamstop.app.data.evidence

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.ByteArrayOutputStream
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt

internal data class LocalPixelSignals(
    val analysisWidth: Int,
    val analysisHeight: Int,
    val elaMean: Double,
    val elaOutliers: Int,
    val noiseMean: Double,
    val noiseOutliers: Int,
    val blockiness: Double,
)

internal object LocalImageSignals {
    const val MAX_ANALYSIS_SIDE = 1024

    fun analyze(bitmap: Bitmap): LocalPixelSignals {
        val width = bitmap.width
        val height = bitmap.height
        val pixels = IntArray(width * height)
        bitmap.getPixels(pixels, 0, width, 0, 0, width, height)
        val gray = IntArray(width * height)
        val grayFloat = FloatArray(width * height)
        for (i in pixels.indices) {
            val p = pixels[i]
            val r = (p shr 16) and 0xFF
            val g = (p shr 8) and 0xFF
            val b = p and 0xFF
            val y = (0.299 * r + 0.587 * g + 0.114 * b).roundToInt().coerceIn(0, 255)
            gray[i] = y
            grayFloat[i] = y.toFloat()
        }

        val ela = elaDiff(bitmap, pixels)
        val (elaCells, _) = ImageSignalMath.blockMeans(ela, width, height)
        val elaSummary = ImageSignalMath.summarize(elaCells, madK = 4.0, minAbs = 1.2, maxFraction = 0.15)

        val residual = FloatArray(width * height)
        for (y in 1 until height - 1) {
            val row = y * width
            for (x in 1 until width - 1) {
                val idx = row + x
                val lap = 4f * grayFloat[idx] - grayFloat[idx - 1] - grayFloat[idx + 1] -
                    grayFloat[idx - width] - grayFloat[idx + width]
                residual[idx] = abs(lap)
            }
        }
        val (noiseCells, _) = ImageSignalMath.blockMeans(residual, width, height)
        val noiseSummary = ImageSignalMath.summarize(noiseCells, madK = 4.5, minAbs = 0.8, maxFraction = 0.15)

        return LocalPixelSignals(
            analysisWidth = width,
            analysisHeight = height,
            elaMean = elaSummary.globalMean,
            elaOutliers = elaSummary.outlierCells,
            noiseMean = noiseSummary.globalMean,
            noiseOutliers = noiseSummary.outlierCells,
            blockiness = ImageSignalMath.blockiness(gray, width, height),
        )
    }

    private fun elaDiff(bitmap: Bitmap, originalPixels: IntArray): FloatArray {
        val width = bitmap.width
        val height = bitmap.height
        val recompressed = runCatching {
            val out = ByteArrayOutputStream()
            if (!bitmap.compress(Bitmap.CompressFormat.JPEG, 90, out)) return FloatArray(width * height)
            val decoded = BitmapFactory.decodeByteArray(out.toByteArray(), 0, out.size()) ?: return FloatArray(width * height)
            val scaled = if (decoded.width == width && decoded.height == height) {
                decoded
            } else {
                Bitmap.createScaledBitmap(decoded, width, height, true).also {
                    if (it !== decoded) decoded.recycle()
                }
            }
            val rePixels = IntArray(width * height)
            scaled.getPixels(rePixels, 0, width, 0, 0, width, height)
            scaled.recycle()
            rePixels
        }.getOrNull() ?: return FloatArray(width * height)
        val diff = FloatArray(width * height)
        for (i in originalPixels.indices) {
            val a = originalPixels[i]
            val b = recompressed[i]
            val dr = abs(((a shr 16) and 0xFF) - ((b shr 16) and 0xFF))
            val dg = abs(((a shr 8) and 0xFF) - ((b shr 8) and 0xFF))
            val db = abs((a and 0xFF) - (b and 0xFF))
            diff[i] = maxOf(dr, dg, db).toFloat()
        }
        return diff
    }

    fun decodeBounded(bytes: ByteArray): Bitmap? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        val width = bounds.outWidth
        val height = bounds.outHeight
        if (width <= 0 || height <= 0) return null
        var sample = 1
        while (max(width / sample, height / sample) > MAX_ANALYSIS_SIDE) sample *= 2
        val options = BitmapFactory.Options().apply {
            inSampleSize = sample
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
    }
}
