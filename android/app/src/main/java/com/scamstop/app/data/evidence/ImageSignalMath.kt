package com.scamstop.app.data.evidence

import kotlin.math.abs
import kotlin.math.max

internal object ImageSignalMath {
    const val GRID_BLOCK = 16

    data class BlockSignal(
        val cells: Int,
        val median: Double,
        val mad: Double,
        val threshold: Double,
        val outlierCells: Int,
        val globalMean: Double,
    )

    fun blockMeans(values: FloatArray, width: Int, height: Int, block: Int = GRID_BLOCK): Pair<FloatArray, Int> {
        val cols = max(1, width / block)
        val rows = max(1, height / block)
        val means = FloatArray(cols * rows)
        var idx = 0
        for (row in 0 until rows) {
            for (col in 0 until cols) {
                var sum = 0.0
                var count = 0
                val y0 = row * block
                val x0 = col * block
                val yEnd = minOf(y0 + block, height)
                val xEnd = minOf(x0 + block, width)
                for (y in y0 until yEnd) {
                    val base = y * width
                    for (x in x0 until xEnd) {
                        sum += values[base + x].toDouble()
                        count++
                    }
                }
                means[idx++] = (sum / max(1, count)).toFloat()
            }
        }
        return means to cols
    }

    fun summarize(cells: FloatArray, madK: Double, minAbs: Double, maxFraction: Double): BlockSignal {
        if (cells.isEmpty()) return BlockSignal(0, 0.0, 0.0, 0.0, 0, 0.0)
        val sorted = cells.sortedArray()
        val median = percentile(sorted, 0.5)
        val deviations = FloatArray(sorted.size) { abs(sorted[it] - median).toFloat() }.sortedArray()
        val mad = percentile(deviations, 0.5)
        val threshold = max(median + madK * max(mad * 1.4826, 1e-6), median + minAbs)
        val rawCount = cells.count { it > threshold }
        val maxCount = max(1, (cells.size * maxFraction).toInt())
        val outlierCount = if (rawCount > maxCount) maxCount else rawCount
        return BlockSignal(
            cells = cells.size,
            median = median,
            mad = mad,
            threshold = threshold,
            outlierCells = outlierCount,
            globalMean = cells.average(),
        )
    }

    fun blockiness(gray: IntArray, width: Int, height: Int): Double {
        if (width < 9 || height < 9) return 1.0
        var bSumX = 0.0
        var iSumX = 0.0
        var bCountX = 0
        var iCountX = 0
        for (y in 0 until height) {
            val base = y * width
            for (x in 0 until width - 1) {
                val diff = abs(gray[base + x + 1] - gray[base + x]).toDouble()
                if ((x % 8) == 7) {
                    bSumX += diff
                    bCountX++
                } else {
                    iSumX += diff
                    iCountX++
                }
            }
        }
        var bSumY = 0.0
        var iSumY = 0.0
        var bCountY = 0
        var iCountY = 0
        for (y in 0 until height - 1) {
            val base = y * width
            for (x in 0 until width) {
                val diff = abs(gray[base + width + x] - gray[base + x]).toDouble()
                if ((y % 8) == 7) {
                    bSumY += diff
                    bCountY++
                } else {
                    iSumY += diff
                    iCountY++
                }
            }
        }
        fun ratio(boundarySum: Double, boundaryCount: Int, innerSum: Double, innerCount: Int): Double {
            if (boundaryCount == 0 || innerCount == 0) return 1.0
            val inner = innerSum / innerCount
            return if (inner <= 1e-6) 1.0 else (boundarySum / boundaryCount) / inner
        }
        return max(
            ratio(bSumX, bCountX, iSumX, iCountX),
            ratio(bSumY, bCountY, iSumY, iCountY),
        )
    }

    private fun percentile(sorted: FloatArray, fraction: Double): Double {
        if (sorted.isEmpty()) return 0.0
        val idx = ((sorted.size - 1) * fraction).toInt().coerceIn(0, sorted.size - 1)
        return sorted[idx].toDouble()
    }
}
