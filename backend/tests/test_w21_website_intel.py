"""W21 website precision, taxonomy, dynamic-worker, and locked-set integrity tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import DecisionStatus, ReasonCode, RiskBand, transition
from app.domain.taxonomy import ThreatCategory as C
from app.services.browser_dynamic import analyze_dynamic, merge_site_intel
from app.services.deep_analysis import apply_job_result
from app.services.risk_core import evaluate_risk_core
from app.worker import website_intel as wi
from app.worker.browser_worker import find_browser

ROOT = Path(__file__).resolve().parents[2]


def _apply(url: str, html: str, chain: list | None = None):
    base = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=url))
    if base.pending_jobs:
        base = base.model_copy(update={"pending_jobs": []})
    site = wi.analyze_website(url, url, html, chain or [])
    result = {
        "valid": True,
        "ok": True,
        "final_url": url,
        "status_code": 200,
        "redirect_count": 0,
        "redirect_chain": chain or [],
        "used_http": url.startswith("http://"),
        "ip_literal": False,
        "punycode": False,
        "has_password_form": site["credential_fields"] > 0,
        "website_intel": site,
    }
    return apply_job_result(base, result), site


def _page(title: str, body: str, head: str = "") -> str:
    return f"<html><head><title>{title}</title>{head}</head><body>{body}</body></html>"


def test_hidden_code_and_csrf_inputs_are_not_credentials() -> None:
    html = _page(
        "Village Club Events",
        '<form action="/events"><input type="hidden" name="code" value="x"><input type="hidden" name="csrf_token" value="y"><input type="email" name="email"></form>',
    )
    rec, site = _apply("https://club-booking.example/events", html)
    assert site["credential_fields"] == 0 and rec.risk_band is RiskBand.LOW
    assert C.CREDENTIAL_HARVESTING not in {c.category for c in rec.threat_classifications}


def test_visually_hidden_password_field_is_harvesting_without_hidden_code_fp() -> None:
    html = _page(
        "Secure Portal",
        '<form action="/verify"><input type="password" name="password" style="display:none"></form>',
    )
    rec, site = _apply("https://secure-portal-check.example/verify", html)
    assert site["hidden_credential_fields"] == 1 and rec.risk_band in {
        RiskBand.SUSPICIOUS,
        RiskBand.HIGH,
    }
    assert C.CREDENTIAL_HARVESTING in {c.category for c in rec.threat_classifications}


def test_trusted_psp_checkout_form_not_flagged() -> None:
    html = _page(
        "Coffee Shop Checkout",
        '<form action="https://checkout.stripe.com/pay"><input type="text" name="card_number"><input type="password" name="cvv"></form><a href="https://www.paypal.com/checkoutnow">PayPal</a><p>Pay with card or PayPal.</p>',
    )
    rec, site = _apply("https://coffee-shop-checkout.example/pay", html)
    assert rec.risk_band is RiskBand.LOW and not site["findings"]


def test_benign_article_and_analytics_scripts_not_flagged() -> None:
    html = _page(
        "Investing Basics",
        '<p>Long-term investment means diversification and patience; learn how returns work.</p><script>window.dataLayer=[];gtag("js",new Date());window.location="https://cdn.adsninja.ca/loader.js";</script>',
    )
    rec, site = _apply("https://finance-news-article.example/learn", html)
    assert rec.risk_band is RiskBand.LOW
    cats = {c.category for c in rec.threat_classifications}
    assert cats == {C.BENIGN} and site["brands"]["mismatch"] == []


def test_self_refresh_and_promo_are_not_malicious() -> None:
    html = _page(
        "Winter Sale",
        "<p>Buy now 70% off limited offer coupon cashback.</p>",
        '<meta http-equiv="refresh" content="300">',
    )
    rec, site = _apply("https://outlet-deals-promo.example/sale", html)
    assert rec.risk_band is RiskBand.LOW
    assert {c.category for c in rec.threat_classifications} == {C.UNWANTED_PROMOTIONAL}


def test_strong_spam_lure_is_category_not_financial_phishing() -> None:
    html = _page("Free Robux Generator", "<p>Free robux generator free spins bonus.</p>")
    rec, site = _apply("https://robux-heaven-check.example/free", html)
    cats = {c.category for c in rec.threat_classifications}
    assert (
        C.SPAM_SEO in cats
        and C.FINANCIAL_PHISHING not in cats
        and C.BRAND_IMPERSONATION not in cats
    )


def test_financial_phishing_is_multilabel_with_provenance() -> None:
    html = _page(
        "Meezan Bank OTP Verification",
        '<form action="/verify"><input name="otp"></form><p>Enter the OTP sent to your phone to verify your bank account.</p>',
    )
    rec, site = _apply("https://meezan-otp-check.example/otp", html)
    cats = [c for c in rec.threat_classifications if c.category is not C.UNKNOWN]
    assert {c.category for c in cats} >= {
        C.FINANCIAL_PHISHING,
        C.OTP_HARVESTING,
        C.BRAND_IMPERSONATION,
    }
    assert C.CREDENTIAL_HARVESTING not in {c.category for c in cats}
    assert all(
        c.classifier_version == "threat-taxonomy-1.0.0" and c.source_label_preserved for c in cats
    )
    provisional = rec.model_copy(update={"status": DecisionStatus.PROVISIONAL})
    moved = transition(provisional, DecisionStatus.CONFIRMED, risk_band=provisional.risk_band)
    assert moved.threat_classifications == rec.threat_classifications


def test_external_meta_refresh_is_redirect_risk() -> None:
    html = _page(
        "Continue",
        "<p>Please wait.</p>",
        '<meta http-equiv="refresh" content="0;url=https://claim-center.example/reward">',
    )
    rec, site = _apply("https://link-forward-check.example/out", html)
    assert (
        site["redirects"]["suspicious"] is False
    )  # chain not followed statically; meta refresh is separate
    assert ReasonCode.WEBSITE_REDIRECT_RISK.value in {r.code.value for r in rec.reasons}
    assert rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
    assert C.MALICIOUS_REDIRECT in {c.category for c in rec.threat_classifications}


@pytest.mark.skipif(
    find_browser() is None, reason="no Chromium/Edge installed for optional dynamic worker"
)
def test_dynamic_worker_renders_inline_js_with_egress_blocked() -> None:
    html = _page(
        "Loading",
        '<div id="app"></div><script>document.title="HBL Internet Banking - Login";document.getElementById("app").innerHTML=\'<form action="/login"><input type="password" name="password"></form><p>Sign in to your bank account with your password.</p>\';</script>',
    )
    res = analyze_dynamic("https://dynamic-hbl-check.example/login", html, timeout_s=10.0)
    assert res["status"] == "rendered"
    assert res["dynamic"]["profile_disposed"] is True
    assert "credential_harvesting" in res["website_intel"]["signals"]
    assert res["dynamic"]["rendered_bytes"] > 0


def test_merge_site_intel_is_additive() -> None:
    static = {
        "signals": ["redirect_chain_risk"],
        "findings": [
            {
                "code": "website_redirect_risk",
                "evidence_ref": "website:meta_refresh_external",
                "confidence": 0.78,
            }
        ],
        "redirects": {"suspicious": False},
        "credential_fields": 0,
    }
    dynamic = {
        "signals": ["credential_harvesting"],
        "findings": [
            {
                "code": "website_credential_harvesting",
                "evidence_ref": "website:credential_form",
                "confidence": 0.72,
            }
        ],
        "redirects": {"suspicious": False},
        "credential_fields": 1,
    }
    merged = merge_site_intel(static, dynamic)
    assert set(merged["signals"]) == {"redirect_chain_risk", "credential_harvesting"}
    assert len(merged["findings"]) == 2 and merged["credential_fields"] == 1


def test_w21_locked_digest_and_curated_integrity() -> None:
    lock = json.loads(
        (ROOT / "corpus" / "w21" / "locked_eval.sha256.json").read_text(encoding="utf-8")
    )
    rows = [
        json.loads(x)
        for x in (ROOT / "corpus" / "w21" / "locked" / "websites.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if x.strip()
    ]
    canon = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    assert hashlib.sha256("\n".join(canon).encode("utf-8")).hexdigest() == lock["locked_digest"]
    assert {
        r["item_id"]: hashlib.sha256(c.encode()).hexdigest()
        for r, c in zip(rows, canon, strict=False)
    } == lock["items"]
    assert (
        lock["item_count"] == len(rows) == 183
        and lock["curated_count"] == 23
        and lock["real_count"] == 160
    )
    for r in rows:
        if r.get("source_id") == "w21_curated_fixtures":
            p = ROOT / r["html_path"]
            assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == r["html_sha256"]
