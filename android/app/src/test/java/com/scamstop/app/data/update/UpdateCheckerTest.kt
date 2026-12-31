package com.scamstop.app.data.update

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UpdateCheckerTest {
    @Test
    fun newerPatchMinorAndMajorAreDetected() {
        assertTrue(UpdateChecker.isNewer("v0.2.2", "0.2.1"))
        assertTrue(UpdateChecker.isNewer("v0.3.0", "0.2.1"))
        assertTrue(UpdateChecker.isNewer("v1.0.0", "0.2.1"))
        assertTrue(UpdateChecker.isNewer("0.2.1", "0.2"))
    }

    @Test
    fun sameOrOlderVersionsAreNotNewer() {
        assertFalse(UpdateChecker.isNewer("v0.2.1", "0.2.1"))
        assertFalse(UpdateChecker.isNewer("v0.2.0", "0.2.1"))
        assertFalse(UpdateChecker.isNewer("v0.1.9", "0.2.1"))
        assertFalse(UpdateChecker.isNewer("0.2.1-rc1", "0.2.1"))
    }
}
