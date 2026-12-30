from __future__ import annotations

import json
from pathlib import Path

from app.domain.checks import CheckRequest
from app.domain.decisions import ReasonCode, RiskBand
from app.security.identifiers import HmacIdentifierService, HmacKeyring
from app.services.blocklist import BlocklistStore
from app.services.risk_core import evaluate_risk_core
from app.services.text_normalizer import skeleton_text, strip_safe_context, variants
from app.services.url_normalizer import extract_urls, normalize_url_for_matching

ROOT = Path(__file__).resolve().parents[1]
ADV = ROOT / "eval" / "scamstop_adversarial_w5.jsonl"


def _intel() -> tuple[BlocklistStore, HmacIdentifierService]:
    keyring = HmacKeyring(keys={"t": bytes(range(32))}, active_version="t")
    ids = HmacIdentifierService(keyring, purpose="intel_blocklist")
    return BlocklistStore.from_seed(ROOT / "data" / "seed_intel.json", ids), ids


def test_adversarial_corpus_matches_expected_labels() -> None:
    store, ids = _intel()
    items = [json.loads(line) for line in ADV.read_text(encoding="utf-8").splitlines()]
    assert len(items) == 26
    failures: list[str] = []
    for item in items:
        record = evaluate_risk_core(
            CheckRequest(kind=item["kind"], text=item["text"]), blocklist=store, identifiers=ids
        )
        flagged = record.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
        if flagged != (item["label"] == "scam"):
            failures.append(f"{item['id']}:{item['category']}:{record.risk_band.value}")
        if item["label"] == "scam":
            assert record.reasons, item["id"]
            assert all(r.code.value in {c.value for c in ReasonCode} for r in record.reasons)
    assert failures == []


def test_homoglyph_and_leet_skeleton() -> None:
    assert "share" in skeleton_text("Ѕhаrе")
    assert "otp" in skeleton_text("0TP")
    assert "share your otp" in variants("S h a r e   y o u r   O T P")[-1]
    assert "otp" in variants("Share your O.T.P code")[-1]


def test_url_deobfuscation() -> None:
    assert extract_urls("pay at hxxp[:]//bit[.]ly/x") == ["http://bit.ly/x"]
    assert (
        normalize_url_for_matching("hxxps://easypaisa-verify[.]example/kyc")
        == "https://easypaisa-verify.example/kyc"
    )


def test_safe_context_strips_advice_but_not_a_request() -> None:
    advice = "Never share your OTP with anyone."
    assert "otp" not in strip_safe_context(advice).lower()
    assert evaluate_risk_core(CheckRequest(kind="message", text=advice)).risk_band is RiskBand.LOW
    mixed = "Never share your OTP with anyone. Now share the OTP with me."
    assert evaluate_risk_core(CheckRequest(kind="message", text=mixed)).risk_band in {
        RiskBand.SUSPICIOUS,
        RiskBand.HIGH,
    }
