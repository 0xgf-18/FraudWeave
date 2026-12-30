package com.scamstop.app.ui

import android.content.res.Configuration
import androidx.annotation.StringRes
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.LayoutDirection
import com.scamstop.app.R
import com.scamstop.app.data.AppLanguage
import java.util.Locale

@Composable
fun ProvideAppLocale(language: AppLanguage, content: @Composable () -> Unit) {
    val baseContext = LocalContext.current
    val locale = remember(language) { Locale.forLanguageTag(language.tag) }
    val configuration = remember(language, baseContext) {
        Configuration(baseContext.resources.configuration).apply { setLocale(locale) }
    }
    val localizedContext = remember(language, baseContext) {
        baseContext.createConfigurationContext(configuration)
    }
    val direction = if (language == AppLanguage.URDU) LayoutDirection.Rtl else LayoutDirection.Ltr
    CompositionLocalProvider(
        LocalContext provides localizedContext,
        LocalConfiguration provides configuration,
        LocalLayoutDirection provides direction,
        content = content,
    )
}

@StringRes
private fun nextStepRes(key: String): Int = when (key) {
    "do_not_share_codes_or_money" -> R.string.next_high
    "verify_official_app" -> R.string.next_suspicious
    else -> R.string.next_low
}

@Composable
fun nextStepLabel(key: String): String = stringResource(nextStepRes(key))

@Composable
fun limitLabel(key: String): String = when (key) {
    "rule_based_not_proof" -> stringResource(R.string.limit_rule_based)
    else -> stringResource(R.string.limit_not_guarantee)
}

@Composable
fun reasonLabel(code: String): String {
    val res = when (code) {
        "otp_requested" -> R.string.reason_otp_requested
        "credential_request" -> R.string.reason_credential_request
        "impersonation_language" -> R.string.reason_impersonation_language
        "prize_or_investment_lure" -> R.string.reason_prize_or_investment_lure
        "job_or_loan_lure" -> R.string.reason_job_or_loan_lure
        "parcel_or_bill_lure" -> R.string.reason_parcel_or_bill_lure
        "urgency_language" -> R.string.reason_urgency_language
        "shortener_chain" -> R.string.reason_shortener_chain
        "url_uses_http" -> R.string.reason_url_uses_http
        "ip_literal_url" -> R.string.reason_ip_literal_url
        "punycode_domain" -> R.string.reason_punycode_domain
        "url_userinfo" -> R.string.reason_url_userinfo
        else -> R.string.reason_short_message_abstain
    }
    return stringResource(res)
}
