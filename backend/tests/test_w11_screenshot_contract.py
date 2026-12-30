"""W11-12 mobile contract: SCREENSHOT check kind, evidence link, regression."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient

from app.domain.checks import CheckKind, CheckRequest
from app.services.risk_core import decision_cache_key, evaluate_risk_core


def register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "android"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def upload_png(client: TestClient, headers: dict[str, str], content: bytes) -> Any:
    return client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": "image/png",
            "X-Evidence-Filename": "screenshot.png",
        },
        content=content,
    )


def png_bytes() -> bytes:
    import struct

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 3, 2) + b"\x08\x02\x00\x00\x00"
    return sig + ihdr + b"\x00" * 16


def test_screenshot_request_requires_evidence_id() -> None:
    CheckRequest(kind=CheckKind.SCREENSHOT, evidence_id=uuid4())
    bad_payloads = [
        {"kind": "screenshot"},
        {"kind": "screenshot", "evidence_id": str(uuid4()), "url": "https://a.b"},
    ]
    for payload in bad_payloads:
        try:
            CheckRequest.model_validate(payload)
        except ValueError:
            continue
        raise AssertionError(f"expected validation failure for {payload}")


def test_screenshot_without_text_is_inconclusive() -> None:
    evidence_id = uuid4()
    record = evaluate_risk_core(CheckRequest(kind=CheckKind.SCREENSHOT, evidence_id=evidence_id))
    assert record.status.value == "inconclusive"
    assert record.risk_band.value == "unknown"
    assert [r.code.value for r in record.reasons] == ["insufficient_evidence"]


def test_screenshot_with_text_scores_like_message() -> None:
    evidence_id = uuid4()
    record = evaluate_risk_core(
        CheckRequest(
            kind=CheckKind.SCREENSHOT,
            evidence_id=evidence_id,
            text="Your bank account is blocked. Share your OTP code urgent now.",
        )
    )
    assert record.status.value == "provisional"
    codes = {r.code.value for r in record.reasons}
    assert "otp_requested" in codes
    assert "urgency_language" in codes
    assert record.risk_band.value == "high"


def test_screenshot_urdu_text_hits_extra_rules() -> None:
    record = evaluate_risk_core(
        CheckRequest(
            kind=CheckKind.SCREENSHOT,
            evidence_id=uuid4(),
            text="ہماری بینک ٹیم کال کر رہی ہے، اپنا پاس ورڈ بتائیں",
        )
    )
    codes = {r.code.value for r in record.reasons}
    assert "credential_request" in codes
    assert record.risk_band.value in ("suspicious", "high")


def test_decision_cache_key_is_deterministic_for_screenshot() -> None:
    evidence_id = uuid4()
    request = CheckRequest(kind=CheckKind.SCREENSHOT, evidence_id=evidence_id)
    assert decision_cache_key(request) == decision_cache_key(request)
    other = CheckRequest(kind=CheckKind.SCREENSHOT, evidence_id=uuid4())
    assert decision_cache_key(request) != decision_cache_key(other)


def test_message_and_link_kinds_unchanged() -> None:
    message = evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text="hello there friend"))
    assert message.status.value == "provisional"
    assert message.risk_band.value == "low"
    link = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url="https://bit.ly/abc123"))
    codes = {r.code.value for r in link.reasons}
    assert "shortener_chain" in codes


def test_screenshot_check_endpoint_links_owned_evidence(client: TestClient) -> None:
    headers = register(client)
    upload = upload_png(client, headers, png_bytes())
    assert upload.status_code == 201
    evidence_id = upload.json()["id"]
    response = client.post(
        "/api/v1/checks",
        headers=headers,
        json={
            "kind": "screenshot",
            "evidence_id": evidence_id,
            "text": "Share your OTP now, account will be blocked.",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "provisional"
    assert f"evidence:{evidence_id}" in body["evidence_refs"]


def test_screenshot_check_endpoint_rejects_foreign_evidence(client: TestClient) -> None:
    owner = register(client)
    upload = upload_png(client, owner, png_bytes())
    assert upload.status_code == 201
    evidence_id = upload.json()["id"]

    other = register(client)
    response = client.post(
        "/api/v1/checks",
        headers=other,
        json={"kind": "screenshot", "evidence_id": evidence_id},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_screenshot_check_endpoint_validates_shape(client: TestClient) -> None:
    headers = register(client)
    missing_evidence = client.post("/api/v1/checks", headers=headers, json={"kind": "screenshot"})
    assert missing_evidence.status_code == 422
    with_url = client.post(
        "/api/v1/checks",
        headers=headers,
        json={"kind": "screenshot", "evidence_id": str(uuid4()), "url": "https://a.b"},
    )
    assert with_url.status_code == 422
