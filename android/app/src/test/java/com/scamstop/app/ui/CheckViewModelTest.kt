package com.scamstop.app.ui

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.EvidenceRepository
import com.scamstop.app.data.evidence.ImportResult
import com.scamstop.app.data.evidence.ImportedScreenshot
import com.scamstop.app.data.evidence.ScreenshotImporter
import com.scamstop.app.data.local.CheckHistoryEntity
import com.scamstop.app.data.local.EvidenceEntity
import com.scamstop.app.data.local.EvidenceStatus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class CheckViewModelTest {
    private val dispatcher = StandardTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(dispatcher)
    }

    @After
    fun tearDown() {
        Dispatchers.resetMain()
    }

    private class FakeRepository : CheckRepository {
        val history = MutableStateFlow<List<CheckHistoryEntity>>(emptyList())
        var calls = 0
        var fail = false
        var lastEvidenceId: String? = null

        override suspend fun runCheck(
            kind: CheckKind,
            input: String,
            evidenceId: String?,
        ): LocalCheckResult {
            calls += 1
            lastEvidenceId = evidenceId
            if (fail) throw IllegalStateException("boom")
            val result = LocalRiskEngine.check(kind, input)
            history.value = listOf(
                CheckHistoryEntity(
                    id = "1",
                    kind = kind.name,
                    inputPreview = input.take(120),
                    riskBand = result.riskBand.name,
                    score = result.score,
                    reasonsCsv = result.reasons.joinToString(","),
                    nextStepKey = result.nextStepKey,
                    createdAt = 1L,
                    evidenceId = evidenceId,
                ),
            )
            return result
        }

        override fun observeHistory(): Flow<List<CheckHistoryEntity>> = history

        override suspend fun clearHistory() {
            history.value = emptyList()
        }
    }

    private class FakeEvidenceRepository : EvidenceRepository {
        val evidence = MutableStateFlow<List<EvidenceEntity>>(emptyList())
        override fun observeRecent(): Flow<List<EvidenceEntity>> = evidence
    }

    private class FakeImporter : ScreenshotImporter {
        var result: ImportResult = ImportResult.Success(
            ImportedScreenshot(
                id = "ev-1",
                displayName = "shot.png",
                mediaType = "image/png",
                sizeBytes = 2048,
                sha256 = "abc",
            ),
        )
        var calls = 0
        override suspend fun import(uri: String): ImportResult {
            calls += 1
            return result
        }
    }

    @Test
    fun submitRunsLocalCheckAndUpdatesResultAndHistory() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), FakeImporter())
        vm.onKindSelected(CheckKind.MESSAGE)
        vm.onInputChanged("Please share your OTP code urgently")
        vm.onSubmit()
        advanceUntilIdle()
        val state = vm.uiState.first { it.result != null && it.history.isNotEmpty() }
        assertFalse(state.isChecking)
        assertNotNull(state.result)
        assertTrue("otp_requested" in state.result!!.reasons)
        assertEquals(1, repo.calls)
        assertEquals(1, state.history.size)

        vm.clearHistory()
        advanceUntilIdle()
        assertTrue(vm.uiState.first { it.history.isEmpty() }.history.isEmpty())
    }

    @Test
    fun emptyInputShowsValidationErrorWithoutCallingRepository() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), FakeImporter())
        vm.onSubmit()
        advanceUntilIdle()
        assertEquals("input_required", vm.uiState.first { it.errorKey != null }.errorKey)
        assertEquals(0, repo.calls)
    }

    @Test
    fun repositoryFailureShowsErrorAndStopsChecking() = runTest(dispatcher) {
        val repo = FakeRepository().apply { fail = true }
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), FakeImporter())
        vm.onInputChanged("hello there")
        vm.onSubmit()
        advanceUntilIdle()
        val state = vm.uiState.first { it.errorKey != null }
        assertEquals("error_check_failed", state.errorKey)
        assertFalse(state.isChecking)
    }

    @Test
    fun screenshotSubmitWithoutSelectionShowsRequiredError() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), FakeImporter())
        vm.onKindSelected(CheckKind.SCREENSHOT)
        vm.onSubmit()
        advanceUntilIdle()
        val state = vm.uiState.first { it.errorKey != null }
        assertEquals(CheckViewModel.SCREENSHOT_REQUIRED, state.errorKey)
        assertEquals(0, repo.calls)
    }

    @Test
    fun screenshotImportThenSubmitRunsInconclusiveWithoutCaption() = runTest(dispatcher) {
        val repo = FakeRepository()
        val evidenceRepo = FakeEvidenceRepository()
        val importer = FakeImporter()
        val vm = CheckViewModel(repo, evidenceRepo, importer)
        vm.onKindSelected(CheckKind.SCREENSHOT)
        vm.onScreenshotPicked("content://test/shot.png")
        advanceUntilIdle()
        val imported = vm.uiState.first { it.screenshotEvidenceId != null }
        assertEquals("shot.png", imported.screenshotLabel)
        assertEquals("content://test/shot.png", imported.screenshotUri)
        assertEquals(1, importer.calls)

        evidenceRepo.evidence.value = listOf(
            EvidenceEntity(
                id = "ev-1",
                mediaType = "image/png",
                originalFilename = "shot.png",
                localPath = "/tmp/ev-1.bin",
                sizeBytes = 2048,
                sha256 = "abc",
                status = EvidenceStatus.QUEUED,
                createdAt = 1L,
                updatedAt = 1L,
            ),
        )
        vm.onSubmit()
        advanceUntilIdle()
        val done = vm.uiState.first { it.result != null }
        assertEquals("ev-1", repo.lastEvidenceId)
        assertEquals("inconclusive", done.result!!.status)
        assertEquals("UNKNOWN", done.result!!.riskBand.name)
        assertEquals("evidence_status_queued", done.evidenceStatusKey)
    }

    @Test
    fun screenshotImportFailureMapsErrorKey() = runTest(dispatcher) {
        val repo = FakeRepository()
        val importer = FakeImporter().apply {
            result = ImportResult.Failure("payload_too_large")
        }
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), importer)
        vm.onKindSelected(CheckKind.SCREENSHOT)
        vm.onScreenshotPicked("content://test/big.png")
        advanceUntilIdle()
        val state = vm.uiState.first { it.errorKey != null }
        assertEquals("error_screenshot_too_large", state.errorKey)
        assertFalse(state.isImportingScreenshot)
    }

    @Test
    fun screenshotWithCaptionScoresTextAndQueuesEvidence() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo, FakeEvidenceRepository(), FakeImporter())
        vm.onKindSelected(CheckKind.SCREENSHOT)
        vm.onScreenshotPicked("content://test/shot.png")
        advanceUntilIdle()
        vm.onInputChanged("Share your OTP code urgently")
        vm.onSubmit()
        advanceUntilIdle()
        val state = vm.uiState.first { it.result != null }
        assertEquals("ev-1", repo.lastEvidenceId)
        assertTrue("otp_requested" in state.result!!.reasons)
        assertTrue(state.result!!.riskBand.name != "LOW")
    }

    @Test
    fun languageTagFallsBackToEnglish() {
        assertEquals(AppLanguage.URDU, AppLanguage.fromTag("ur"))
        assertEquals(AppLanguage.ENGLISH, AppLanguage.fromTag("fr"))
        assertEquals(AppLanguage.ENGLISH, AppLanguage.fromTag(null))
    }
}
