package com.scamstop.app.ui

import android.content.res.Configuration
import androidx.activity.compose.LocalActivityResultRegistryOwner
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
    // Replacing LocalContext with a configuration context detaches the activity
    // owner; keep the activity-result registry reachable for screenshot pickers.
    val activityResultOwner = requireNotNull(LocalActivityResultRegistryOwner.current) {
        "Host activity must provide an ActivityResultRegistryOwner"
    }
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
        LocalActivityResultRegistryOwner provides activityResultOwner,
        LocalConfiguration provides configuration,
        LocalLayoutDirection provides direction,
        content = content,
    )
}

@StringRes
private fun nextStepRes(key: String): Int = when (key) {
    "do_not_share_codes_or_money" -> R.string.next_high
    "verify_official_app" -> R.string.next_suspicious
    "add_screenshot_text_or_verify" -> R.string.next_screenshot_inconclusive
    else -> R.string.next_low
}

@Composable
fun nextStepLabel(key: String): String = stringResource(nextStepRes(key))

@Composable
fun limitLabel(key: String): String = when (key) {
    "rule_based_not_proof" -> stringResource(R.string.limit_rule_based)
    else -> stringResource(R.string.limit_not_guarantee)
}

@StringRes
private fun errorRes(key: String): Int = when (key) {
    "input_required" -> R.string.input_required
    "screenshot_required" -> R.string.screenshot_required
    "error_screenshot_too_large" -> R.string.error_screenshot_too_large
    "error_screenshot_type" -> R.string.error_screenshot_type
    "error_screenshot_failed" -> R.string.error_screenshot_failed
    else -> R.string.error_check_failed
}

@Composable
fun errorLabel(key: String): String = stringResource(errorRes(key))

@StringRes
private fun evidenceStatusRes(key: String): Int = when (key) {
    "evidence_status_queued" -> R.string.evidence_status_queued
    "evidence_status_uploaded" -> R.string.evidence_status_uploaded
    "evidence_status_verified" -> R.string.evidence_status_verified
    "evidence_status_rejected" -> R.string.evidence_status_rejected
    else -> R.string.evidence_status_failed
}

@Composable
fun evidenceStatusLabel(key: String): String = stringResource(evidenceStatusRes(key))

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
        "insufficient_evidence" -> R.string.reason_insufficient_evidence
        else -> R.string.reason_short_message_abstain
    }
    return stringResource(res)
}
