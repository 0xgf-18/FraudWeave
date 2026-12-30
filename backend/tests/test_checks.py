from __future__ import annotations

import time
from typing import Any, cast

from fastapi.testclient import TestClient

from app.domain.checks import CheckRequest
from app.domain.decisions import DecisionStatus, ReasonCode, RiskBand
from app.services.risk_fastpath import evaluate_fast_path


def register(client: TestClient) -> dict[str, Any]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def post_check(
    client: TestClient, headers: dict[str, str], payload: dict[str, str]
) -> dict[str, Any]:
    response = client.post("/api/v1/checks", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return cast(dict[str, Any], response.json())


def test_high_risk_message_returns_explained_provisional_decision(client: TestClient) -> None:
    headers = register(client)
    record = post_check(
        client,
        headers,
        {
            "kind": "message",
            "text": "URGENT! Your bank account block ho jayega. OTP bataye abhi.",
        },
    )
    assert record["status"] == DecisionStatus.PROVISIONAL.value
    assert record["risk_band"] == RiskBand.HIGH.value
    codes = {reason["code"] for reason in record["reasons"]}
    assert {ReasonCode.OTP_REQUESTED.value, ReasonCode.IMPERSONATION_LANGUAGE.value} <= codes
    assert record["confidence"] is None
    assert str(record["artifact_hash"]).startswith("sha256:")
    assert record["pending_jobs"] == []
    assert record["limits"]
    assert record["recommended_next_step"]


def test_benign_message_is_low_risk_but_never_a_guarantee(client: TestClient) -> None:
    headers = register(client)
    record = post_check(
        client, headers, {"kind": "message", "text": "Karachi weather is hot today"}
    )
    assert record["risk_band"] == RiskBand.LOW.value
    assert record["status"] == DecisionStatus.PROVISIONAL.value
    assert record["reasons"] == []
    assert any("not a guarantee" in item for item in record["limits"])


def test_shortener_link_is_suspicious_with_reason(client: TestClient) -> None:
    headers = register(client)
    record = post_check(client, headers, {"kind": "link", "url": "https://bit.ly/abc123"})
    assert record["risk_band"] == RiskBand.SUSPICIOUS.value
    codes = {reason["code"] for reason in record["reasons"]}
    assert ReasonCode.SHORTENER_CHAIN.value in codes


def test_malicious_link_combination_is_high_risk(client: TestClient) -> None:
    headers = register(client)
    record = post_check(
        client, headers, {"kind": "link", "url": "http://xn--bank-xyz.com@1.2.3.4/login"}
    )
    assert record["risk_band"] == RiskBand.HIGH.value
    codes = {reason["code"] for reason in record["reasons"]}
    assert {
        ReasonCode.URL_USES_HTTP.value,
        ReasonCode.PUNYCODE_DOMAIN.value,
        ReasonCode.IP_LITERAL_URL.value,
        ReasonCode.URL_USERINFO.value,
    } <= codes


def test_check_requires_authentication(client: TestClient) -> None:
    response = client.post("/api/v1/checks", json={"kind": "message", "text": "hello"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "missing_token"


def test_check_validation_rejects_extra_fields(client: TestClient) -> None:
    headers = register(client)
    response = client.post(
        "/api/v1/checks",
        headers=headers,
        json={"kind": "message", "text": "hello", "url": "https://example.com"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_other_device_cannot_read_check(client: TestClient) -> None:
    alice = register(client)
    bob = register(client)
    record = post_check(client, alice, {"kind": "message", "text": "hello there"})
    own = client.get(f"/api/v1/checks/{record['decision_id']}", headers=alice)
    assert own.status_code == 200
    assert own.json()["decision_id"] == record["decision_id"]
    foreign = client.get(f"/api/v1/checks/{record['decision_id']}", headers=bob)
    assert foreign.status_code == 404
    assert foreign.json()["error"]["code"] == "not_found"


def test_check_is_persisted_once(client: TestClient) -> None:
    headers = register(client)
    record = post_check(client, headers, {"kind": "message", "text": "hello there"})
    row = client.get(f"/api/v1/checks/{record['decision_id']}", headers=headers)
    assert row.status_code == 200
    assert row.json() == record


def test_fast_path_local_p95_under_50ms() -> None:
    request = CheckRequest(kind="message", text="Your bank account will block, share OTP now")
    timings: list[float] = []
    for _ in range(200):
        started = time.perf_counter()
        evaluate_fast_path(request)
        timings.append((time.perf_counter() - started) * 1000)
    timings.sort()
    p95 = timings[int(len(timings) * 0.95) - 1]
    assert p95 < 50.0, f"fast-path p95 too slow: {p95:.2f}ms"


def test_http_check_p95_under_250ms(client: TestClient) -> None:
    headers = register(client)
    payload = {"kind": "message", "text": "Your bank account will block, share OTP now"}
    for _ in range(5):
        post_check(client, headers, payload)
    timings: list[float] = []
    for _ in range(40):
        started = time.perf_counter()
        post_check(client, headers, payload)
        timings.append((time.perf_counter() - started) * 1000)
    timings.sort()
    p95 = timings[int(len(timings) * 0.95) - 1]
    assert p95 < 250.0, f"HTTP check p95 too slow: {p95:.2f}ms"
