"""W17 Phase 1 acceptance tests: message/URL intelligence and evidence fields."""

from __future__ import annotations

from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import ReasonCode, RiskBand
from app.services.reputation import (
    CachedReputationAdapter,
    DictReputationAdapter,
    ReputationVerdict,
)
from app.services.risk_core import evaluate_risk_core
from app.services.url_intel import analyze_url, assess_redirect_chain


def msg(text: str):
    return evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text=text))


def link(url: str):
    return evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=url))


def test_legitimate_bank_notifications_stay_low() -> None:
    a = msg(
        "Your bank account requires verification. Please contact customer support using the official number on your card."
    )
    b = msg(
        "Transaction alert: Rs. 2,500 debited. Do not share your OTP with anyone. No action required."
    )
    c = msg("Your account will be blocked in 10 minutes. Send your OTP to this number immediately.")
    assert a.risk_band is RiskBand.LOW
    assert b.risk_band is RiskBand.LOW
    assert ReasonCode.OTP_REQUESTED not in [r.code for r in b.reasons]
    assert ReasonCode.IMPERSONATION_LANGUAGE not in [r.code for r in a.reasons]
    assert c.risk_band is RiskBand.HIGH
    chain = [f for f in c.findings if f.code is ReasonCode.INTENT_CHAIN_SOCIAL_ENGINEERING]
    assert chain and chain[0].confidence >= 0.8 and "intent_chain" in (chain[0].evidence_ref or "")


def test_multilingual_intent_chain_detection() -> None:
    roman = msg("Aap ka account block ho jaye ga, foran OTP bhejo")
    urdu = msg("فوری اپنا او ٹی پی شیئر کریں ورنہ اکاؤنٹ بلاک ہو جائے گا")
    benign_urdu = msg("آپ کے اکاؤنٹ سے 2500 روپے کٹ گئے ہیں۔ اپنا او ٹی پی کبھی شیئر نہ کریں۔")
    for result in (roman, urdu):
        assert result.risk_band is RiskBand.HIGH
        codes = {f.code for f in result.findings}
        assert ReasonCode.INTENT_CHAIN_SOCIAL_ENGINEERING in codes
        assert any(f.layer == "message_intent" and f.confidence > 0 for f in result.findings)
    assert benign_urdu.risk_band is RiskBand.LOW
    assert ReasonCode.INTENT_CHAIN_SOCIAL_ENGINEERING not in {r.code for r in benign_urdu.reasons}


def test_credential_request_and_obfuscation() -> None:
    spaced = msg("Plz s h a r e your c o d e now")
    cred = msg("Send your card number and CVV immediately to unblock account")
    assert spaced.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
    assert cred.risk_band is RiskBand.HIGH
    assert ReasonCode.CREDENTIAL_REQUEST in {r.code for r in cred.reasons}
    assert all(0.0 <= f.confidence <= 1.0 for f in cred.findings)


def test_url_homograph_brand_and_deceptive_structures() -> None:
    brand = link("http://hbl-secure-login.verify-account.example/")
    assert brand.risk_band is RiskBand.SUSPICIOUS
    assert ReasonCode.BRAND_IMPERSONATION_DOMAIN in {r.code for r in brand.reasons}
    assert any(f.layer == "url_intel" and f.evidence_ref for f in brand.findings)

    mixed = link("https://hbl.\u0441om/login")
    assert ReasonCode.HOMOGLYPH_MULTISCRIPT in {r.code for r in mixed.reasons}

    encoded = link("https://evil.example%2f@login-check.example/")
    assert ReasonCode.DECEPTIVE_URL_STRUCTURE in {r.code for r in encoded.reasons}

    visible = analyze_url(
        "https://evil.example/login", visible_text="[https://hbl.com](https://evil.example/login)"
    )
    assert ReasonCode.DECEPTIVE_URL_STRUCTURE in {h[0] for h in visible.hits}


def test_redirect_chain_assessment_records_cross_domain_and_length() -> None:
    chain = [
        {"url": "https://bit.ly/x", "host": "bit.ly", "status": 302},
        {"url": "https://track.example/a", "host": "track.example", "status": 302},
        {"url": "https://pay.example/b", "host": "pay.example", "status": 302},
        {"url": "https://bank-verify.example/", "host": "bank-verify.example", "status": 200},
    ]
    score, hits, findings = assess_redirect_chain(chain)
    codes = {h[0] for h in hits}
    assert score > 0
    assert {ReasonCode.REDIRECT_CROSS_DOMAIN, ReasonCode.REDIRECT_CHAIN_EXCESSIVE} <= codes
    assert findings and all(f.evidence_ref and 0 <= f.confidence <= 1 for f in findings)
    loop = assess_redirect_chain([{"host": "a.example"}, {"host": "a.example"}])
    assert ReasonCode.DECEPTIVE_URL_STRUCTURE in {h[0] for h in loop[1]}


def test_domain_reputation_adapters_and_cache() -> None:
    class CountingAdapter(DictReputationAdapter):
        calls = 0

        def lookup(self, host: str):
            CountingAdapter.calls += 1
            return super().lookup(host)

    inner = CountingAdapter({"evil.example": ReputationVerdict("fixture-feed", True, "phishing")})
    now = [100.0]
    cached = CachedReputationAdapter(inner, ttl_seconds=60, clock=lambda: now[0])
    assert cached.lookup("evil.example").listed is True
    assert cached.lookup("evil.example").listed is True
    assert CountingAdapter.calls == 1
    now[0] = 161.0
    cached.lookup("evil.example")
    assert CountingAdapter.calls == 2
    result = evaluate_risk_core(
        CheckRequest(kind=CheckKind.LINK, url="https://evil.example/login"),
        reputation_adapter=inner,
    )
    assert ReasonCode.DOMAIN_REPUTATION_MATCH in {r.code for r in result.reasons}
    assert result.risk_band is RiskBand.SUSPICIOUS
    finding = next(f for f in result.findings if f.code is ReasonCode.DOMAIN_REPUTATION_MATCH)
    assert finding.layer == "domain_reputation" and finding.confidence >= 0.8
    unlisted = evaluate_risk_core(
        CheckRequest(kind=CheckKind.LINK, url="https://clean.example/"),
        reputation_adapter=inner,
    )
    assert ReasonCode.DOMAIN_REPUTATION_MATCH not in {r.code for r in unlisted.reasons}
