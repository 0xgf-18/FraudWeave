package com.scamstop.app.ui

import com.google.gson.Gson
import com.scamstop.app.data.evidence.ForensicsImage
import com.scamstop.app.data.evidence.ForensicsImageLoadResult
import com.scamstop.app.data.evidence.ImageForensicsLoader
import com.scamstop.app.data.evidence.LocalImageForensicsAnalyzer
import com.scamstop.app.data.remote.ImageForensicsApi
import com.scamstop.app.data.remote.ImageForensicsAssessment
import com.scamstop.app.data.remote.ImageForensicsHealth
import com.scamstop.app.data.remote.ImageForensicsModels
import com.scamstop.app.data.remote.ImageForensicsOutcome
import com.scamstop.app.data.remote.ImageForensicsRepository
import com.scamstop.app.data.remote.ImageForensicsResponse
import com.scamstop.app.data.remote.ImageForensicsServerConfig
import com.scamstop.app.data.remote.ImageForensicsUiState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ImageForensicsViewModelTest {
    private val dispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(dispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private class FakeLoader(var result: ForensicsImageLoadResult) : ImageForensicsLoader {
        override suspend fun load(uri: String): ForensicsImageLoadResult = result
    }

    private class FakeApi : ImageForensicsApi {
        override suspend fun health(url: String): ImageForensicsHealth = ImageForensicsHealth()
        override suspend fun models(url: String): ImageForensicsModels = ImageForensicsModels()
        override suspend fun analyze(url: String, image: okhttp3.MultipartBody.Part): ImageForensicsResponse =
            ImageForensicsResponse(assessment = ImageForensicsAssessment(category = "inconclusive"))
    }

    private val config = object : ImageForensicsServerConfig {
        override suspend fun resolveBaseUrl(): String = "https://forensics.invalid"
    }

    private fun viewModel(
        loader: ImageForensicsLoader,
        serverConfig: ImageForensicsServerConfig = config,
    ): ImageForensicsViewModel =
        ImageForensicsViewModel(
            ImageForensicsRepository(FakeApi(), Gson(), serverConfig),
            loader,
            LocalImageForensicsAnalyzer(),
        ).also { it.computeContext = dispatcher }

    @Test
    fun `analyze uri uploads loaded image and stores outcome`() = runTest(dispatcher) {
        val loader = FakeLoader(
            ForensicsImageLoadResult.Success(
                ForensicsImage(byteArrayOf(1, 2, 3), "receipt.png", "image/png"),
            ),
        )
        val vm = viewModel(loader)
        vm.analyze("content://test/receipt.png")
        advanceUntilIdle()
        val state = vm.state.value
        assertTrue(state is ImageForensicsUiState.Done)
        assertTrue((state as ImageForensicsUiState.Done).outcome is ImageForensicsOutcome.Inconclusive)
    }

    @Test
    fun `loader failure is reported without calling repository`() = runTest(dispatcher) {
        val vm = viewModel(FakeLoader(ForensicsImageLoadResult.Failure("file_too_large", "too big")))
        vm.analyze("content://test/huge.png")
        advanceUntilIdle()
        val state = vm.state.value as ImageForensicsUiState.Done
        val outcome = state.outcome as ImageForensicsOutcome.UnsupportedInput
        assertEquals("file_too_large", outcome.code)
    }

    @Test
    fun `unconfigured server falls back to on-device triage`() = runTest(dispatcher) {
        val noServer = object : ImageForensicsServerConfig {
            override suspend fun resolveBaseUrl(): String? = null
        }
        val loader = FakeLoader(
            ForensicsImageLoadResult.Success(
                ForensicsImage(byteArrayOf(1, 2, 3), "receipt.png", "image/png"),
            ),
        )
        val vm = viewModel(loader, noServer)
        vm.analyze("content://test/receipt.png")
        advanceUntilIdle()
        val state = vm.state.value as ImageForensicsUiState.Done
        val outcome = state.outcome as ImageForensicsOutcome.UnsupportedInput
        assertEquals("unsupported_type", outcome.code)
    }

    @Test
    fun `reset returns to idle`() = runTest(dispatcher) {
        val vm = viewModel(FakeLoader(ForensicsImageLoadResult.Failure("image_unreadable", "bad")))
        vm.analyze("content://test/bad.png")
        advanceUntilIdle()
        vm.reset()
        assertEquals(ImageForensicsUiState.Idle, vm.state.value)
    }
}
