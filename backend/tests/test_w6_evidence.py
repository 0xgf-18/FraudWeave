from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.core.config import Settings
from app.db.models import AuditEvent
from app.services.evidence_signing import load_signer, verify_bundle
from app.services.evidence_vault import BACKEND_ROOT, worker_env
from app.worker.evidence_analyzer import analyze_bytes, analyze_file
from app.worker.evidence_analyzer import main as worker_main
from tests.conftest import make_client


def register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def upload(
    client: TestClient,
    headers: dict[str, str],
    content: bytes,
    *,
    media_type: str = "text/plain",
    filename: str = "note.txt",
) -> Any:
    return client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": media_type,
            "X-Evidence-Filename": filename,
        },
        content=content,
    )


def png_bytes(width: int = 3, height: int = 2) -> bytes:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = (
        struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x02\x00\x00\x00"
    )
    return sig + ihdr + b"\x00" * 16


def test_upload_quarantines_and_audits_without_raw_pii(client: TestClient) -> None:
    headers = register(client)
    body = b"Payment receipt 12345"
    response = upload(client, headers, body, filename="../../secret receipt.txt")
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "quarantined"
    assert data["original_filename"] == "secret receipt.txt"
    assert data["sha256"] == hashlib.sha256(body).hexdigest()
    assert data["size_bytes"] == len(body)
    assert response.headers["Location"].endswith(f"/evidence/{data['id']}")
    assert client.get(f"/api/v1/evidence/{data['id']}", headers=headers).status_code == 200
    assert client.get("/api/v1/audit/verify", headers=headers).json()["ok"] is True
    events = asyncio.run(_audit_events(cast(Any, client.app)))
    upload_event = events[0]
    assert "secret receipt" not in json.dumps(upload_event.payload)
    assert "Payment receipt" not in json.dumps(upload_event.payload)
    assert set(upload_event.payload) <= {"actor_id", "sha256", "size_bytes", "media_type"}


def test_idor_matrix_blocks_other_tenant_and_anonymous(client: TestClient) -> None:
    owner, other = register(client), register(client)
    created = upload(client, owner, b"Invoice 99", filename="invoice.txt").json()
    eid = created["id"]
    assert client.get(f"/api/v1/evidence/{eid}", headers=owner).status_code == 200
    for method, suffix in (("get", ""), ("post", "/analyze"), ("get", "/export")):
        response = getattr(client, method)(f"/api/v1/evidence/{eid}{suffix}", headers=other)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"
        anon = getattr(client, method)(f"/api/v1/evidence/{eid}{suffix}")
        assert anon.status_code == 401
    assert client.get("/api/v1/evidence/not-a-uuid", headers=owner).status_code == 404
    assert client.get("/api/v1/evidence/not-a-uuid", headers=other).status_code == 404


def test_upload_limits_and_media_validation(tmp_path: Path) -> None:
    with make_client(tmp_path, evidence_max_upload_bytes=16) as small:
        headers = register(small)
        too_big = upload(small, headers, b"x" * 17)
        assert too_big.status_code == 413
        assert too_big.json()["error"]["code"] == "payload_too_large"
        assert upload(small, headers, b"x" * 16).status_code == 201
        assert upload(small, headers, b"", filename="empty.txt").status_code == 422
        bad_type = upload(small, headers, b"abc", media_type="text/html")
        assert bad_type.status_code == 415
        quarantine = tmp_path / "evidence" / "quarantine"
        assert len(list(quarantine.glob("*.bin"))) == 1


def test_isolated_analysis_export_and_signature_verification(client: TestClient) -> None:
    headers = register(client)
    created = upload(client, headers, png_bytes(3, 2), media_type="image/png", filename="p.png")
    eid = created.json()["id"]
    assert created.json()["status"] == "quarantined"
    assert client.get(f"/api/v1/evidence/{eid}/export", headers=headers).status_code == 409
    analyzed = client.post(f"/api/v1/evidence/{eid}/analyze", headers=headers)
    assert analyzed.status_code == 200
    body = analyzed.json()
    assert body["status"] == "verified"
    assert body["analysis"]["sha256"] == body["sha256"]
    assert body["analysis"]["metadata"] == {"width": 3, "height": 2}
    exported = client.get(f"/api/v1/evidence/{eid}/export", headers=headers)
    assert exported.status_code == 200
    envelope = exported.json()
    assert verify_bundle(envelope) == {
        "valid": True,
        "checks": {
            "signature": True,
            "file_hash": True,
            "size": True,
            "audit_entries": True,
        },
        "error": None,
    }
    assert len(envelope["bundle"]["audit_entries"]) >= 2
    assert client.get("/api/v1/audit/verify", headers=headers).json()["ok"] is True


def test_export_bundle_tamper_is_detected(client: TestClient) -> None:
    headers = register(client)
    eid = upload(client, headers, b"Evidence text body", filename="e.txt").json()["id"]
    assert (
        client.post(f"/api/v1/evidence/{eid}/analyze", headers=headers).json()["status"]
        == "verified"
    )
    envelope = client.get(f"/api/v1/evidence/{eid}/export", headers=headers).json()
    tampered = json.loads(json.dumps(envelope))
    tampered["bundle"]["file"]["content_b64"] = "VEFNUEVSRUQ"
    bad = verify_bundle(tampered)
    assert bad["valid"] is False and bad["checks"]["signature"] is False
    bad_sig = json.loads(json.dumps(envelope))
    bad_sig["signature"] = "AAAA"
    assert verify_bundle(bad_sig)["valid"] is False
    other_key = load_signer(cast(Any, client.app).state.settings).public_key_b64
    assert verify_bundle(envelope, trusted_public_key=other_key)["valid"] is False


def test_quarantine_file_tamper_and_media_mismatch_are_rejected(client: TestClient) -> None:
    headers = register(client)
    eid = upload(client, headers, b"original body", filename="o.txt").json()["id"]
    quarantine = Path(cast(Any, client.app).state.settings.evidence_dir) / "quarantine"
    stored = next(quarantine.glob("*.bin"))
    stored.write_bytes(b"tampered body")
    analyzed = client.post(f"/api/v1/evidence/{eid}/analyze", headers=headers).json()
    assert analyzed["status"] == "rejected"
    assert analyzed["analysis"]["reason"] == "quarantine_integrity_mismatch"
    assert client.get(f"/api/v1/evidence/{eid}/export", headers=headers).status_code == 409
    bad = upload(client, headers, b"not a png", media_type="image/png", filename="bad.png").json()
    rejected = client.post(f"/api/v1/evidence/{bad['id']}/analyze", headers=headers).json()
    assert rejected["status"] == "rejected"
    assert rejected["analysis"]["reason"] == "invalid_png_signature"


async def _audit_events(app: Any) -> list[AuditEvent]:
    async with app.state.session_factory() as session:
        return list(await session.scalars(select(AuditEvent).order_by(AuditEvent.id.asc())))


async def _corrupt_event(app: Any, *, field: str) -> None:
    async with app.state.session_factory() as session:
        event = await session.scalar(select(AuditEvent).order_by(AuditEvent.id.asc()).limit(1))
        assert event is not None
        if field == "payload":
            await session.execute(
                update(AuditEvent).where(AuditEvent.id == event.id).values(payload={"evil": True})
            )
        else:
            await session.execute(
                update(AuditEvent).where(AuditEvent.id == event.id).values(prev_hash="f" * 64)
            )
        await session.commit()


def test_audit_chain_detects_payload_tamper(client: TestClient) -> None:
    headers = register(client)
    upload(client, headers, b"first", filename="one.txt")
    upload(client, headers, b"second", filename="two.txt")
    assert client.get("/api/v1/audit/verify", headers=headers).json()["ok"] is True
    asyncio.run(_corrupt_event(cast(Any, client.app), field="payload"))
    result = client.get("/api/v1/audit/verify", headers=headers).json()
    assert result["ok"] is False and result["reason"] == "entry_hash_mismatch"
    assert result["broken_at"] is not None


def test_audit_chain_detects_prev_hash_tamper(tmp_path: Path) -> None:
    with make_client(tmp_path) as fresh:
        headers = register(fresh)
        upload(fresh, headers, b"first", filename="one.txt")
        asyncio.run(_corrupt_event(cast(Any, fresh.app), field="prev"))
        result = fresh.get("/api/v1/audit/verify", headers=headers).json()
        assert result["ok"] is False and result["reason"] == "prev_hash_mismatch"


def test_worker_env_and_import_isolation(tmp_path: Path) -> None:
    path = tmp_path / "job.txt"
    path.write_text("hello worker", encoding="utf-8")
    env = worker_env()
    assert set(env) == {"PATH", "PYTHONPATH", "PYTHONNOUSERSITE", "PYTHONDONTWRITEBYTECODE"}
    for forbidden in ("DATABASE_URL", "SCAMSTOP_JWT_SECRET", "SCAMSTOP_HMAC_KEYS", "REDIS_URL"):
        assert forbidden not in env
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.worker.evidence_analyzer", str(path), "text/plain"],
        cwd=str(BACKEND_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 0
    result = json.loads(run.stdout)
    assert (
        result["valid"] is True and result["sha256"] == hashlib.sha256(b"hello worker").hexdigest()
    )
    probe = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys, app.worker.evidence_analyzer; print(sorted(m for m in sys.modules if "
            "m.startswith(('sqlalchemy','app.db','app.api','app.services','app.core','redis'))))",
        ],
        cwd=str(BACKEND_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert probe.returncode == 0 and probe.stdout.strip() == "[]"


def test_verifier_cli_valid_and_tampered(client: TestClient, tmp_path: Path) -> None:
    headers = register(client)
    eid = upload(client, headers, b"cli export body", filename="cli.txt").json()["id"]
    client.post(f"/api/v1/evidence/{eid}/analyze", headers=headers)
    envelope = client.get(f"/api/v1/evidence/{eid}/export", headers=headers).json()
    good = tmp_path / "good.json"
    good.write_text(json.dumps(envelope), encoding="utf-8")
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.services.evidence_signing", str(good)],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 0 and json.loads(run.stdout)["valid"] is True
    envelope["bundle"]["evidence"]["media_type"] = "application/pdf"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(envelope), encoding="utf-8")
    run_bad = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.services.evidence_signing", str(bad)],
        cwd=str(BACKEND_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run_bad.returncode == 1 and json.loads(run_bad.stdout)["valid"] is False


def test_signer_configuration_and_ephemeral_dev_key() -> None:
    seed = base64.b64encode(bytes(range(32))).decode()
    first = load_signer(Settings(environment="test", evidence_signing_key=seed))
    second = load_signer(Settings(environment="test", evidence_signing_key=seed))
    assert first.key_id == second.key_id and first.public_key_b64 == second.public_key_b64
    assert verify_bundle(first.sign_bundle({"a": 1}))["checks"]["signature"] is True
    ephemeral = load_signer(Settings(environment="dev"))
    assert verify_bundle(ephemeral.sign_bundle({"a": 1}))["checks"]["signature"] is True
    with pytest.raises(RuntimeError):
        load_signer(Settings(environment="staging"))
    with pytest.raises(RuntimeError):
        load_signer(Settings(environment="test", evidence_signing_key="not-base64"))


def test_worker_parsers_cover_all_supported_formats(tmp_path: Path) -> None:
    png = analyze_bytes(png_bytes(5, 4), "image/png")
    assert png["valid"] is True and png["metadata"] == {"width": 5, "height": 4}
    assert analyze_bytes(b"bad", "image/png")["reason"] == "invalid_png_signature"
    jpeg = b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x02\x00\x03" + b"\x00" * 32
    parsed_jpeg = analyze_bytes(jpeg, "image/jpeg")
    assert parsed_jpeg["valid"] is True and parsed_jpeg["metadata"] == {"width": 3, "height": 2}
    assert analyze_bytes(b"nope", "image/jpeg")["reason"] == "invalid_jpeg_signature"
    pdf = b"%PDF-1.4\nbody\n%%EOF\n"
    assert analyze_bytes(pdf, "application/pdf")["valid"] is True
    assert analyze_bytes(b"not pdf", "application/pdf")["reason"] == "invalid_pdf_structure"
    text = analyze_bytes(b"hello\nworld", "text/plain")
    assert text["valid"] is True and text["metadata"] == {"chars": 11, "lines": 2}
    assert analyze_bytes(b"\xff\xfe", "text/plain")["reason"] == "text_not_utf8"
    assert analyze_bytes(b"abc\x00", "text/plain")["reason"] == "binary_nul_in_text"
    assert analyze_bytes(b"x", "application/zip")["reason"] == "unsupported_media_type"
    assert analyze_file(tmp_path / "missing.bin", "text/plain")["reason"] == "file_missing"
    assert worker_main(["only-one-arg"]) == 2


def test_phase0_artifact_provenance_backward_compatible(client: TestClient) -> None:
    headers = register(client)
    legacy = upload(client, headers, b"Invoice 99", filename="invoice.txt")
    assert legacy.status_code == 201
    legacy_body = legacy.json()
    assert legacy_body["artifact_role"] == "original"
    assert legacy_body["original_sha256"] == legacy_body["sha256"]
    assert legacy_body["original_media_type"] == "text/plain"
    assert legacy_body["original_size_bytes"] == len(b"Invoice 99")
    assert legacy_body["normalization"] is None

    original = b"RIFF\x00\x00\x00\x00WEBP-LIKE-ORIGINAL"
    derived = b"derived-jpeg-bytes"
    response = client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": "text/plain",
            "X-Evidence-Filename": "photo.jpg",
            "X-Evidence-Artifact-Role": "derived",
            "X-Evidence-Original-Sha256": hashlib.sha256(original).hexdigest(),
            "X-Evidence-Original-Media-Type": "image/webp",
            "X-Evidence-Original-Size-Bytes": str(len(original)),
            "X-Evidence-Normalization": "jpeg_transcode_2048",
        },
        content=derived,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["sha256"] == hashlib.sha256(derived).hexdigest()
    assert body["artifact_role"] == "derived"
    assert body["original_sha256"] == hashlib.sha256(original).hexdigest()
    assert body["original_media_type"] == "image/webp"
    assert body["original_size_bytes"] == len(original)
    assert body["normalization"] == "jpeg_transcode_2048"
    assert (
        client.get(f"/api/v1/evidence/{body['id']}", headers=headers).json()["artifact_role"]
        == "derived"
    )

    bad = client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": "text/plain",
            "X-Evidence-Artifact-Role": "derived",
            "X-Evidence-Original-Sha256": hashlib.sha256(derived).hexdigest(),
        },
        content=derived,
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "invalid_artifact_metadata"
    invalid_role = client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": "text/plain",
            "X-Evidence-Artifact-Role": "proxy",
        },
        content=b"x",
    )
    assert invalid_role.status_code == 422
