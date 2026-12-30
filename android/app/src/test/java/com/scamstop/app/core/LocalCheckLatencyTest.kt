package com.scamstop.app.core

import kotlin.math.ceil
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalCheckLatencyTest {
    private val samples = listOf(
        CheckKind.MESSAGE to "Dear customer, share your OTP code urgently or account blocked",
        CheckKind.MESSAGE to "Karachi weather is hot today, drink water",
        CheckKind.LINK to "http://xn--bank-xyz.com@1.2.3.4/login",
        CheckKind.LINK to "https://bit.ly/abc123",
        CheckKind.MESSAGE to "براہ کرم اپنا او ٹی پی کوڈ فوری شیئر کریں",
    )

    @Test
    fun localCheckP95IsUnder150Ms() {
        repeat(50) { index ->
            val (kind, input) = samples[index % samples.size]
            LocalRiskEngine.check(kind, input)
        }
        val timings = LongArray(300) { index ->
            val (kind, input) = samples[index % samples.size]
            val start = System.nanoTime()
            val result = LocalRiskEngine.check(kind, input)
            val elapsed = System.nanoTime() - start
            assertTrue(result.limitKeys.isNotEmpty())
            elapsed
        }.sortedArray()
        val p50Ms = timings[timings.size / 2] / 1_000_000.0
        val p95Ms = timings[ceil(timings.size * 0.95).toInt() - 1] / 1_000_000.0
        val maxMs = timings.last() / 1_000_000.0
        println("LOCAL_CHECK_LATENCY runs=300 p50Ms=%.3f p95Ms=%.3f maxMs=%.3f".format(p50Ms, p95Ms, maxMs))
        assertTrue("p95 ${p95Ms}ms must be < 150ms", p95Ms < 150.0)
    }
}
