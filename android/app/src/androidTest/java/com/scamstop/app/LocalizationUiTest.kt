package com.scamstop.app

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.LayoutDirection
import com.scamstop.app.data.AppLanguage
import com.scamstop.app.ui.ProvideAppLocale
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LocalizationUiTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun urduLocaleUsesRtlAndTranslatedStrings() {
        var direction: LayoutDirection? = null
        compose.setContent {
            ProvideAppLocale(AppLanguage.URDU) {
                direction = LocalLayoutDirection.current
                Text(stringResource(R.string.check_title))
            }
        }
        compose.onNodeWithText("ہم کیا جانچیں؟").assertIsDisplayed()
        assertEquals(LayoutDirection.Rtl, direction)
    }

    @Test
    fun englishLocaleUsesLtr() {
        var direction: LayoutDirection? = null
        compose.setContent {
            ProvideAppLocale(AppLanguage.ENGLISH) {
                direction = LocalLayoutDirection.current
                Text(stringResource(R.string.check_title))
            }
        }
        compose.onNodeWithText("What should we check?").assertIsDisplayed()
        assertEquals(LayoutDirection.Ltr, direction)
    }
}
