from __future__ import annotations

from pathlib import Path

from app.domain.checks import CheckRequest
from app.domain.decisions import DecisionRecord, Reason, ReasonCode, RiskBand
from app.security.identifiers import HmacIdentifierService, HmacKeyring
from app.services.blocklist import BlocklistStore
from app.services.risk_core import evaluate_risk_core
from app.services.rule_diagnostics import (
    contradiction_codes,
    overlap_report,
    rule_catalog,
)

ROOT = Path(__file__).resolve().parents[1]


def test_rule_catalog_ids_unique_and_overlaps_reported() -> None:
    catalog = rule_catalog()
    ids = [rule["id"] for rule in catalog["rules"]]
    assert len(ids) == len(set(ids)) == catalog["count"]
    overlaps = overlap_report()
    assert {
        "otp_requested",
        "credential_request",
        "impersonation_language",
        "prize_or_investment_lure",
        "urgency_language",
    } <= set(overlaps)
    assert all(len(rule_ids) > 1 for rule_ids in overlaps.values())


def test_overlapping_rules_do_not_double_count_or_duplicate_reasons() -> None:
    record = evaluate_risk_core(CheckRequest(kind="message", text="Share the OTP code now"))
    assert record.risk_band is RiskBand.SUSPICIOUS
    otp_reasons = [r for r in record.reasons if r.code is ReasonCode.OTP_REQUESTED]
    assert len(otp_reasons) == 1


def test_variants_do_not_inflate_score_or_change_reason_codes() -> None:
    plain = evaluate_risk_core(CheckRequest(kind="message", text="Share the OTP code with me"))
    obfuscated = evaluate_risk_core(
        CheckRequest(kind="message", text="S h a r e  t h e  O.T.P c0de with me")
    )
    assert plain.risk_band is obfuscated.risk_band
    assert {r.code for r in plain.reasons} == {r.code for r in obfuscated.reasons}


def test_consistency_checks_accept_clean_records_and_flag_violations() -> None:
    benign = evaluate_risk_core(CheckRequest(kind="message", text="Bring tea tomorrow please."))
    assert contradiction_codes(benign) == []
    inconclusive = evaluate_risk_core(CheckRequest(kind="message", text="Ok"))
    assert contradiction_codes(inconclusive) == []
    bad_inconclusive = inconclusive.model_copy(update={"risk_band": RiskBand.SUSPICIOUS})
    assert "inconclusive_non_unknown_band" in contradiction_codes(bad_inconclusive)
    bad_unknown = benign.model_copy(update={"risk_band": RiskBand.UNKNOWN})
    assert "non_inconclusive_unknown_band" in contradiction_codes(bad_unknown)
    bad_positive = benign.model_copy(update={"risk_band": RiskBand.SUSPICIOUS})
    assert "positive_band_without_reasons" in contradiction_codes(bad_positive)
    weak = benign.model_copy(
        update={
            "risk_band": RiskBand.HIGH,
            "reasons": [Reason(code=ReasonCode.URGENCY_LANGUAGE, evidence_ref="text:rule")],
        }
    )
    assert "high_band_single_weak_reason" in contradiction_codes(weak)
    duplicated = weak.model_copy(update={"reasons": weak.reasons * 2})
    assert "duplicate_reason_entry" in contradiction_codes(duplicated)


def test_blocklist_hit_low_band_is_flagged_as_contradiction() -> None:
    keyring = HmacKeyring(keys={"t": bytes(range(32))}, active_version="t")
    ids = HmacIdentifierService(keyring, purpose="intel_blocklist")
    store = BlocklistStore.from_seed(ROOT / "data" / "seed_intel.json", ids)
    hit: DecisionRecord = evaluate_risk_core(
        CheckRequest(kind="link", url="https://easypaisa-verify.example/kyc"),
        blocklist=store,
        identifiers=ids,
    )
    assert contradiction_codes(hit) == []
    tampered = hit.model_copy(update={"risk_band": RiskBand.LOW})
    assert "blocklist_hit_low_band" in contradiction_codes(tampered)
