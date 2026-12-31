from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, cast

from fastapi.testclient import TestClient
from sqlalchemy import update

from app.db.models import AuditEvent
from tests.conftest import make_client

REVIEWER_KEY = "reviewer-secret-key-0123456789abcdef"
APPROVER_KEY = "approver-secret-key-0123456789abcdef"
REVIEWER = {"X-Reviewer-Key": REVIEWER_KEY}
APPROVER = {"X-Approver-Key": APPROVER_KEY}
HIGH_RISK_TEXT = "URGENT! Your bank account block ho jayega. OTP bataye abhi."


def sec_client(tmp_path: Path, ok: bool = True, **overrides: object) -> TestClient:
    return make_client(
        tmp_path,
        ok=ok,
        reviewer_keys=json.dumps({"rev-1": REVIEWER_KEY, "rev-2": APPROVER_KEY}),
        **overrides,
    )


def register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def ingest(
    client: TestClient,
    event_type: str,
    *,
    severity: str = "low",
    source: str = "api",
    subject: str | None = "203.0.113.7",
    device_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> Any:
    body: dict[str, Any] = {
        "event_type": event_type,
        "severity": severity,
        "source": source,
        "payload": payload or {},
    }
    if subject is not None:
        body["subject"] = subject
    if device_id is not None:
        body["device_id"] = device_id
    return client.post("/api/v1/security/events", headers=REVIEWER, json=body)


def detections(client: TestClient, **params: str) -> list[dict[str, Any]]:
    response = client.get("/api/v1/security/detections", headers=REVIEWER, params=params)
    assert response.status_code == 200
    return cast(list[dict[str, Any]], response.json())


def test_reviewer_and_device_roles_are_separated(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)
        assert client.get("/api/v1/security/me", headers=REVIEWER).json() == {
            "reviewer_id": "rev-1"
        }
        assert client.get("/api/v1/security/me").status_code == 401
        assert (
            client.get("/api/v1/security/me", headers={"X-Reviewer-Key": "wrong"}).json()["error"][
                "code"
            ]
            == "invalid_reviewer_key"
        )
        assert client.get("/api/v1/security/me", headers=device).status_code == 403
        assert client.get("/api/v1/devices/me", headers=REVIEWER).status_code == 403
        assert client.get("/api/v1/devices/me", headers=device).status_code == 200


def test_ingest_hashes_subject_caps_payload_and_audits_cleanly(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        created = ingest(
            client,
            "custom.signal",
            severity="info",
            subject="203.0.113.7",
            payload={"count": 2},
        )
        assert created.status_code == 201
        body = created.json()
        assert body["subject_hash"].startswith("subject:v1:")
        assert "203.0.113.7" not in json.dumps(body)
        assert body["payload"] == {"count": 2}
        listed = client.get("/api/v1/security/events", headers=REVIEWER).json()
        assert listed[0]["event_type"] == "custom.signal"
        big = ingest(client, "custom.signal", payload={"blob": "x" * 5000})
        assert big.status_code == 422
        extra = client.post(
            "/api/v1/security/events",
            headers=REVIEWER,
            json={"event_type": "custom.signal", "severity": "info", "source": "api", "x": 1},
        )
        assert extra.status_code == 422
        device = register(client)
        assert client.get("/api/v1/audit/verify", headers=device).json()["ok"] is True


def test_auth_failure_burst_creates_and_updates_one_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        for _ in range(4):
            assert ingest(client, "auth.failure", subject="198.51.100.9").status_code == 201
        assert detections(client, rule_id="auth_failure_burst") == []
        assert ingest(client, "auth.failure", subject="198.51.100.9").status_code == 201
        found = detections(client, rule_id="auth_failure_burst")
        assert len(found) == 1
        item = found[0]
        assert item["severity"] == "high"
        assert item["status"] == "open"
        assert item["occurrence_count"] == 1
        assert item["summary"]["observed"] == 5
        assert item["summary"]["threshold"] == 5
        assert ingest(client, "auth.failure", subject="198.51.100.9").status_code == 201
        again = detections(client, rule_id="auth_failure_burst")
        assert len(again) == 1
        assert again[0]["id"] == item["id"]
        assert again[0]["occurrence_count"] == 2
        assert ingest(client, "auth.failure", subject="198.51.100.10").status_code == 201
        assert len(detections(client, rule_id="auth_failure_burst")) == 1
        audit = client.get("/api/v1/security/audit-check", headers=REVIEWER)
        assert audit.status_code == 404
        device = register(client)
        assert client.get("/api/v1/audit/verify", headers=device).json()["ok"] is True


def test_refresh_token_reuse_is_detected_as_critical(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        first = client.post("/api/v1/devices/register", json={"platform": "test"}).json()
        refreshed = client.post(
            "/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]}
        )
        assert refreshed.status_code == 200
        reused = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
        assert reused.status_code == 401
        assert reused.json()["error"]["code"] == "refresh_token_reused"
        found = detections(client, rule_id="refresh_token_reuse")
        assert len(found) == 1
        assert found[0]["severity"] == "critical"
        assert found[0]["subject_key"] == "global"
        assert found[0]["summary"]["observed"] == 1
        device = register(client)
        assert client.get("/api/v1/audit/verify", headers=device).json()["ok"] is True


def test_rate_limit_burst_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path, auth_rate_limit=2, auth_rate_window_seconds=60) as client:
        for _ in range(2):
            assert (
                client.post("/api/v1/devices/register", json={"platform": "test"}).status_code
                == 201
            )
        for _ in range(3):
            assert (
                client.post("/api/v1/devices/register", json={"platform": "test"}).status_code
                == 429
            )
        found = detections(client, rule_id="rate_limit_burst")
        assert len(found) == 1
        assert found[0]["severity"] == "medium"
        assert found[0]["summary"]["observed"] == 3


def test_evidence_upload_burst_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)
        for index in range(10):
            response = client.post(
                "/api/v1/evidence",
                headers={
                    **device,
                    "X-Evidence-Media-Type": "text/plain",
                    "X-Evidence-Filename": f"note-{index}.txt",
                },
                content=f"receipt {index}".encode(),
            )
            assert response.status_code == 201
        found = detections(client, rule_id="evidence_upload_burst")
        assert len(found) == 1
        assert found[0]["severity"] == "medium"
        assert found[0]["subject_key"].startswith("device:")
        assert found[0]["summary"]["observed"] == 10


def test_evidence_rejection_spree_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)
        for _ in range(3):
            upload = client.post(
                "/api/v1/evidence",
                headers={
                    **device,
                    "X-Evidence-Media-Type": "image/png",
                    "X-Evidence-Filename": "bad.png",
                },
                content=b"not a png",
            )
            assert upload.status_code == 201
            analyzed = client.post(
                f"/api/v1/evidence/{upload.json()['id']}/analyze", headers=device
            )
            assert analyzed.status_code == 200
            assert analyzed.json()["status"] == "rejected"
        found = detections(client, rule_id="evidence_rejection_spree")
        assert len(found) == 1
        assert found[0]["severity"] == "high"
        assert found[0]["summary"]["observed"] == 3


def test_high_risk_check_burst_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)
        for _ in range(10):
            response = client.post(
                "/api/v1/checks",
                headers=device,
                json={"kind": "message", "text": HIGH_RISK_TEXT},
            )
            assert response.status_code == 201
            assert response.json()["risk_band"] == "high"
        found = detections(client, rule_id="high_risk_check_burst")
        assert len(found) == 1
        assert found[0]["severity"] == "medium"
        assert found[0]["summary"]["observed"] == 10


def test_ssrf_blocked_job_creates_immediate_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)

        async def fake_analyzer(url: str, **kwargs: Any) -> dict[str, Any]:
            return {"valid": False, "ok": False, "error": "ssrf_blocked"}

        cast(Any, client.app).state.link_analyzer = fake_analyzer
        check = client.post(
            "/api/v1/checks",
            headers=device,
            json={"kind": "link", "url": "https://example.com/offer"},
        )
        assert check.status_code == 201
        job_id = check.json()["pending_jobs"][0].split(":", 1)[1]
        run = client.post(f"/api/v1/analyses/{job_id}/run", headers=device)
        assert run.status_code == 200
        assert run.json()["status"] == "failed"
        found = detections(client, rule_id="ssrf_attempt_blocked")
        assert len(found) == 1
        assert found[0]["severity"] == "high"
        assert found[0]["device_id"] is not None
        assert found[0]["summary"]["observed"] == 1


async def _tamper_first_audit_event(app: Any) -> None:
    async with app.state.session_factory() as db, db.begin():
        await db.execute(
            update(AuditEvent).where(AuditEvent.id == 1).values(payload={"tampered": True})
        )


def test_tampered_audit_chain_raises_critical_detection(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        device = register(client)
        upload = client.post(
            "/api/v1/evidence",
            headers={
                **device,
                "X-Evidence-Media-Type": "text/plain",
                "X-Evidence-Filename": "note.txt",
            },
            content=b"receipt",
        )
        assert upload.status_code == 201
        asyncio.run(_tamper_first_audit_event(cast(Any, client.app)))
        result = client.get("/api/v1/audit/verify", headers=device)
        assert result.status_code == 200
        assert result.json()["ok"] is False
        found = detections(client, rule_id="audit_integrity_failure")
        assert len(found) == 1
        assert found[0]["severity"] == "critical"
        assert found[0]["subject_key"] == "global"


def test_detection_status_lifecycle_and_audit(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        for _ in range(5):
            ingest(client, "auth.failure", subject="198.51.100.20")
        item = detections(client, rule_id="auth_failure_burst")[0]
        detail = client.get(f"/api/v1/security/detections/{item['id']}", headers=REVIEWER)
        assert detail.status_code == 200
        assert (
            client.patch(
                f"/api/v1/security/detections/{item['id']}/status",
                headers=REVIEWER,
                json={"status": "acknowledged"},
            ).json()["status"]
            == "acknowledged"
        )
        same = client.patch(
            f"/api/v1/security/detections/{item['id']}/status",
            headers=REVIEWER,
            json={"status": "acknowledged"},
        )
        assert same.status_code == 200
        resolved = client.patch(
            f"/api/v1/security/detections/{item['id']}/status",
            headers=REVIEWER,
            json={"status": "resolved"},
        )
        assert resolved.status_code == 200
        assert resolved.json()["status_updated_by"] == "rev-1"
        assert resolved.json()["status_updated_at"] is not None
        bad = client.patch(
            f"/api/v1/security/detections/{item['id']}/status",
            headers=REVIEWER,
            json={"status": "ignored"},
        )
        assert bad.status_code == 422
        missing = client.patch(
            "/api/v1/security/detections/not-a-uuid/status",
            headers=REVIEWER,
            json={"status": "resolved"},
        )
        assert missing.status_code == 404
        for _ in range(5):
            ingest(client, "auth.failure", subject="198.51.100.20")
        reopened = detections(client, rule_id="auth_failure_burst")[0]
        assert reopened["status"] == "open"
        device = register(client)
        assert client.get("/api/v1/audit/verify", headers=device).json()["ok"] is True


def test_integrity_and_reviewer_device_revocation(tmp_path: Path) -> None:
    with sec_client(tmp_path) as client:
        first = client.post("/api/v1/devices/register", json={"platform": "test"}).json()
        second = client.post("/api/v1/devices/register", json={"platform": "test"}).json()
        first_headers = {"Authorization": f"Bearer {first['access_token']}"}
        second_headers = {"Authorization": f"Bearer {second['access_token']}"}
        integrity = client.get("/api/v1/security/integrity", headers=REVIEWER)
        assert integrity.status_code == 200
        body = integrity.json()
        assert body["ok"] is True
        assert body["detection_rule_count"] == 8
        assert {check["name"] for check in body["checks"]} == {
            "audit_chain",
            "detection_rules",
            "evidence_signer",
            "blocklist",
        }
        devices = client.get("/api/v1/security/devices", headers=REVIEWER).json()
        assert len(devices) == 2
        revoked = client.post(
            f"/api/v1/security/devices/{first['device_id']}/revoke",
            headers={**REVIEWER, **APPROVER},
        )
        assert revoked.status_code == 200
        assert revoked.json()["revoked_sessions"] >= 1
        assert client.get("/api/v1/devices/me", headers=first_headers).status_code == 401
        assert client.get("/api/v1/devices/me", headers=second_headers).status_code == 200
        missing = client.post(
            "/api/v1/security/devices/00000000-0000-0000-0000-000000000000/revoke",
            headers={**REVIEWER, **APPROVER},
        )
        assert missing.status_code == 404
        events = client.get(
            "/api/v1/security/events",
            headers=REVIEWER,
            params={"event_type": "session.revoked"},
        ).json()
        assert any(event["payload"].get("reviewer_id") == "rev-1" for event in events)
        assert client.get("/api/v1/audit/verify", headers=second_headers).json()["ok"] is True
