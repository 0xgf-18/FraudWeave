package com.scamstop.app.ui

import com.scamstop.app.core.CheckKind
import com.scamstop.app.core.LocalCheckResult
import com.scamstop.app.core.LocalRiskEngine
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.data.CheckRepository
import com.scamstop.app.data.local.CheckHistoryEntity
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

        override suspend fun runCheck(kind: CheckKind, input: String): LocalCheckResult {
            calls += 1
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
                ),
            )
            return result
        }

        override fun observeHistory(): Flow<List<CheckHistoryEntity>> = history

        override suspend fun clearHistory() {
            history.value = emptyList()
        }
    }

    @Test
    fun submitRunsLocalCheckAndUpdatesResultAndHistory() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo)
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
        val vm = CheckViewModel(repo)
        vm.onSubmit()
        advanceUntilIdle()
        assertEquals("input_required", vm.uiState.first { it.errorKey != null }.errorKey)
        assertEquals(0, repo.calls)
    }

    @Test
    fun repositoryFailureShowsErrorAndStopsChecking() = runTest(dispatcher) {
        val repo = FakeRepository().apply { fail = true }
        val vm = CheckViewModel(repo)
        vm.onInputChanged("hello there")
        vm.onSubmit()
        advanceUntilIdle()
        val state = vm.uiState.first { it.errorKey != null }
        assertEquals("error_check_failed", state.errorKey)
        assertFalse(state.isChecking)
    }

    @Test
    fun screenshotKindShowsNoticeAndDoesNotCallRepository() = runTest(dispatcher) {
        val repo = FakeRepository()
        val vm = CheckViewModel(repo)
        vm.onKindSelected(CheckKind.SCREENSHOT)
        vm.onSubmit()
        advanceUntilIdle()
        assertTrue(vm.uiState.first { it.screenshotNotice }.screenshotNotice)
        assertEquals(0, repo.calls)
    }

    @Test
    fun languageTagFallsBackToEnglish() {
        assertEquals(AppLanguage.URDU, AppLanguage.fromTag("ur"))
        assertEquals(AppLanguage.ENGLISH, AppLanguage.fromTag("fr"))
        assertEquals(AppLanguage.ENGLISH, AppLanguage.fromTag(null))
    }
}
