from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from fastapi.testclient import TestClient

from app.domain.checks import CheckRequest
from app.domain.decisions import DecisionStatus, ReasonCode, RiskBand
from app.security.identifiers import HmacIdentifierService, HmacKeyring
from app.services.blocklist import BlocklistStore
from app.services.decision_cache import InMemoryDecisionCache
from app.services.risk_core import evaluate_risk_core

SEED = Path(__file__).resolve().parents[1] / "data" / "seed_intel.json"


def intel() -> tuple[BlocklistStore, HmacIdentifierService]:
    keyring = HmacKeyring(keys={"t1": bytes(range(32))}, active_version="t1")
    ids = HmacIdentifierService(keyring, purpose="intel_blocklist")
    return BlocklistStore.from_seed(SEED, ids), ids


def test_blocklisted_domain_is_flagged_without_leaking_raw_value() -> None:
    store, ids = intel()
    request = CheckRequest(kind="link", url="https://easypaisa-verify.example/kyc")
    record = evaluate_risk_core(request, blocklist=store, identifiers=ids)
    assert record.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
    assert ReasonCode.REPORTED_INDICATOR.value in {r.code.value for r in record.reasons}
    dumped = record.model_dump_json()
    assert "easypaisa-verify.example" not in dumped
    assert "intel:blocklist" in dumped


def test_blocklisted_phone_in_message_is_flagged() -> None:
    store, ids = intel()
    request = CheckRequest(kind="message", text="Call 03000000001 for your refund status.")
    record = evaluate_risk_core(request, blocklist=store, identifiers=ids)
    assert record.risk_band is RiskBand.SUSPICIOUS
    assert ReasonCode.REPORTED_INDICATOR.value in {r.code.value for r in record.reasons}
    assert "03000000001" not in record.model_dump_json()


def test_clean_domain_has_no_blocklist_reason() -> None:
    store, ids = intel()
    record = evaluate_risk_core(
        CheckRequest(kind="link", url="https://www.wikipedia.org/"),
        blocklist=store,
        identifiers=ids,
    )
    assert record.risk_band is RiskBand.LOW
    assert ReasonCode.REPORTED_INDICATOR.value not in {r.code.value for r in record.reasons}


def test_short_message_abstains() -> None:
    record = evaluate_risk_core(CheckRequest(kind="message", text="Ok"))
    assert record.status is DecisionStatus.INCONCLUSIVE
    assert record.risk_band is RiskBand.UNKNOWN
    assert record.reasons[0].code is ReasonCode.SHORT_MESSAGE_ABSTAIN
    assert record.pending_jobs == []


def test_urdu_and_roman_rules_fire() -> None:
    urdu = evaluate_risk_core(
        CheckRequest(kind="message", text="فوری او ٹی پی شیئر کریں، بینک اکاؤنٹ بلاک ہو جائے گا")
    )
    assert urdu.risk_band is RiskBand.HIGH
    assert ReasonCode.OTP_REQUESTED in {r.code for r in urdu.reasons}
    roman = evaluate_risk_core(
        CheckRequest(kind="message", text="Part time job available, advance fee bhejein")
    )
    assert roman.risk_band is RiskBand.SUSPICIOUS
    assert ReasonCode.JOB_OR_LOAN_LURE in {r.code for r in roman.reasons}


def test_cache_returns_copy_and_expires() -> None:
    record = evaluate_risk_core(CheckRequest(kind="message", text="Share the OTP now please"))
    cache = InMemoryDecisionCache(ttl_seconds=60)
    cache.set("k", record)
    first = cache.get("k")
    assert first is not None and first == record
    assert first is not record
    expired = InMemoryDecisionCache(ttl_seconds=-1)
    expired.set("k", record)
    assert expired.get("k") is None


def register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_api_blocklist_match_and_cache_duplicate_checks(client: TestClient) -> None:
    headers = register(client)
    body = {"kind": "message", "text": "Call 03000000001 regarding your account."}
    first = cast(dict[str, Any], client.post("/api/v1/checks", headers=headers, json=body).json())
    second = cast(dict[str, Any], client.post("/api/v1/checks", headers=headers, json=body).json())
    assert first["risk_band"] == RiskBand.SUSPICIOUS.value
    assert ReasonCode.REPORTED_INDICATOR.value in {r["code"] for r in first["reasons"]}
    assert first["decision_id"] != second["decision_id"]
    assert first["reasons"] == second["reasons"]
    for decision_id in (first["decision_id"], second["decision_id"]):
        assert client.get(f"/api/v1/checks/{decision_id}", headers=headers).status_code == 200


def test_blocklist_delta_endpoint_requires_auth_and_is_pseudonymous(client: TestClient) -> None:
    assert client.get("/api/v1/intel/blocklist/delta").status_code == 401
    headers = register(client)
    current = client.get("/api/v1/intel/blocklist/delta", headers=headers)
    assert current.status_code == 200
    assert current.json()["full"] is True
    assert len(current.json()["added"]) == 6
    assert "easypaisa-verify.example" not in current.text
    partial = client.get(
        "/api/v1/intel/blocklist/delta",
        params={"since": "seed-2026.12.0"},
        headers=headers,
    ).json()
    assert partial["full"] is False
    assert len(partial["added"]) == 6 and len(partial["removed"]) == 1
    same = client.get(
        "/api/v1/intel/blocklist/delta",
        params={"since": "seed-2026.12.1"},
        headers=headers,
    ).json()
    assert same["added"] == [] and same["removed"] == [] and same["full"] is False
