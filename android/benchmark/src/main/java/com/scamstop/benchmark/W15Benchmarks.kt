package com.scamstop.benchmark

import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.UiDevice
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class W15Benchmarks {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun warmStartup() {
        benchmarkRule.measureRepeated(
            packageName = "com.scamstop.app",
            metrics = listOf(StartupTimingMetric()),
            compilationMode = CompilationMode.DEFAULT,
            startupMode = StartupMode.WARM,
            iterations = 5,
            setupBlock = {
                UiDevice.getInstance(InstrumentationRegistry.getInstrumentation()).pressHome()
            },
        ) {
            startActivityAndWait()
        }
    }

    @Test
    fun scrollFrameTiming() {
        benchmarkRule.measureRepeated(
            packageName = "com.scamstop.app",
            metrics = listOf(FrameTimingMetric()),
            compilationMode = CompilationMode.DEFAULT,
            iterations = 5,
            setupBlock = {
                startActivityAndWait()
            },
        ) {
            val device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation())
            repeat(3) {
                device.swipe(540, 1600, 540, 500, 20)
                device.swipe(540, 500, 540, 1600, 20)
            }
        }
    }
}
