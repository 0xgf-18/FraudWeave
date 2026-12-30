from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.domain.checks import CheckRequest
from app.security.identifiers import HmacIdentifierService, HmacKeyring, IdentifierKind
from app.services.blocklist import BlocklistStore
from app.services.decision_cache import InMemoryDecisionCache
from app.services.risk_core import decision_cache_key

SEED = Path(__file__).resolve().parents[1] / "data" / "seed_intel.json"


def _ids(purpose: str = "intel_blocklist") -> HmacIdentifierService:
    return HmacIdentifierService(
        HmacKeyring(keys={"k1": bytes(range(32)), "k2": bytes(range(1, 33))}, active_version="k1"),
        purpose=purpose,
    )


def test_hmac_identifiers_are_stable_normalized_and_purpose_separated() -> None:
    ids = _ids()
    assert ids.identifier(IdentifierKind.DOMAIN, "WWW.Example.COM.") == ids.identifier(
        IdentifierKind.DOMAIN, "example.com"
    )
    assert ids.identifier(IdentifierKind.PHONE, "0300-000 0001") == ids.identifier(
        IdentifierKind.PHONE, "03000000001"
    )
    base = ids.identifier(IdentifierKind.DOMAIN, "easypaisa-verify.example")
    assert base != _ids("other_purpose").identifier(
        IdentifierKind.DOMAIN, "easypaisa-verify.example"
    )
    assert base.startswith("domain:k1:") and "easypaisa" not in base
    with pytest.raises(ValueError):
        ids.identifier(IdentifierKind.DOMAIN, "x" * 257)
    with pytest.raises(ValueError):
        HmacKeyring(keys={"k1": b"short"}, active_version="k1")


def test_cache_keys_are_content_and_kind_addressed() -> None:
    message = CheckRequest(kind="message", text="Share the OTP now")
    link = CheckRequest(kind="link", url="Share the OTP now")
    key_message = decision_cache_key(message)
    key_link = decision_cache_key(link)
    assert key_message.startswith("rules-core-")
    assert key_message != key_link
    assert key_message == decision_cache_key(CheckRequest(kind="message", text="Share the OTP now"))
    assert key_message != decision_cache_key(
        CheckRequest(kind="message", text="Share the OTP later")
    )


def test_cache_bounded_eviction() -> None:
    from app.domain.decisions import DecisionRecord

    cache = InMemoryDecisionCache(ttl_seconds=60, max_entries=2)
    for index in range(3):
        record = DecisionRecord.model_validate(
            {
                "decision_id": "00000000-0000-0000-0000-000000000001",
                "artifact_hash": f"sha256:{index:064d}",
                "status": "provisional",
                "risk_band": "low",
                "confidence": None,
                "reasons": [],
                "recommended_next_step": "Verify independently.",
                "limits": ["not a guarantee"],
                "ruleset_version": "rules-core-0.3.0",
                "model_version": "none-rules-only",
                "policy_version": "pac-1.0",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
            }
        )
        cache.set(f"key-{index}", record)
    assert cache.get("key-0") is None
    assert cache.get("key-2") is not None


def _register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_tenant_isolation_across_cached_identical_checks(client: TestClient) -> None:
    headers_a, headers_b = _register(client), _register(client)
    body = {"kind": "message", "text": "Share the OTP code immediately for verification."}
    first = cast(dict[str, Any], client.post("/api/v1/checks", headers=headers_a, json=body).json())
    second = cast(
        dict[str, Any], client.post("/api/v1/checks", headers=headers_b, json=body).json()
    )
    assert first["decision_id"] != second["decision_id"]
    assert first["risk_band"] == second["risk_band"]
    assert (
        client.get(f"/api/v1/checks/{first['decision_id']}", headers=headers_a).status_code == 200
    )
    assert (
        client.get(f"/api/v1/checks/{second['decision_id']}", headers=headers_b).status_code == 200
    )
    foreign = client.get(f"/api/v1/checks/{first['decision_id']}", headers=headers_b)
    assert foreign.status_code == 404 and foreign.json()["error"]["code"] == "not_found"
    assert (
        client.get(f"/api/v1/checks/{second['decision_id']}", headers=headers_a).status_code == 404
    )


def test_cache_invalidates_on_blocklist_version_change(client: TestClient, tmp_path: Path) -> None:
    headers = _register(client)
    body = {"kind": "link", "url": "https://new-threat.example/claim"}
    before = client.post("/api/v1/checks", headers=headers, json=body).json()
    assert before["risk_band"] == "low"
    new_seed = tmp_path / "seed.json"
    new_seed.write_text(
        json.dumps(
            {
                "version": "seed-test.2",
                "previous_version": "seed-test.1",
                "indicators": [
                    {
                        "kind": "domain",
                        "value": "new-threat.example",
                        "category": "test",
                        "weight": 55,
                    }
                ],
                "removed_raw": [],
            }
        ),
        encoding="utf-8",
    )
    ids = cast(HmacIdentifierService, cast(Any, client.app).state.intel_identifiers)
    cast(Any, client.app).state.blocklist = BlocklistStore.from_seed(new_seed, ids)
    after = client.post("/api/v1/checks", headers=headers, json=body).json()
    assert after["risk_band"] == "suspicious"
    assert after["decision_id"] != before["decision_id"]
    assert "reported_indicator" in {r["code"] for r in after["reasons"]}


def test_malformed_and_oversized_inputs_are_rejected_without_echo(client: TestClient) -> None:
    headers = _register(client)
    too_long_text = client.post(
        "/api/v1/checks", headers=headers, json={"kind": "message", "text": "x" * 5001}
    )
    assert too_long_text.status_code == 422 and "xxxx" not in too_long_text.text
    too_long_url = client.post(
        "/api/v1/checks", headers=headers, json={"kind": "link", "url": "https://" + "a" * 2049}
    )
    assert too_long_url.status_code == 422
    extra = client.post(
        "/api/v1/checks",
        headers=headers,
        json={"kind": "message", "text": "hello there", "LEAK_SECRET": "TOP_SECRET_VALUE"},
    )
    assert extra.status_code == 422 and "TOP_SECRET_VALUE" not in extra.text
    malformed = client.post(
        "/api/v1/checks",
        headers={**headers, "Content-Type": "application/json"},
        content=b"{not-json",
    )
    assert malformed.status_code in {400, 422}
    control = client.post(
        "/api/v1/checks", headers=headers, json={"kind": "message", "text": "\u200b\u0000"}
    )
    assert control.status_code in {201, 422}
