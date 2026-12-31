"""Phase 4 image evidence analysis: workers, payment adapter, API integration."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.services.payment_verification import (
    PaymentClaim,
    PaymentVerificationStatus,
    normalize_provider_response,
    verify_payment_claim,
)
from app.worker.ai_image_detector import analyze_ai_image
from app.worker.image_forensics import analyze_forensics
from app.worker.image_metadata import analyze_image, write_normalized_copy
from app.worker.image_ocr import analyze_ocr
from tests.conftest import make_client

ROOT = Path(__file__).resolve().parents[2]
PAYMENTS = ROOT / "corpus" / "data" / "payments"
MODELS = ROOT / "models"
AI_MODEL = MODELS / "ai_image" / "tamarillo-ai-image-forensics-guard-small" / "model.onnx"
EASY_WEIGHTS = MODELS / "ocr" / "easyocr" / "arabic.pth"
URDU_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "urdu_receipt_sample.png"


def _receipt() -> Path:
    return PAYMENTS / "originals" / "pay_template_0.png"


def test_metadata_worker_real_png_and_safe_invalid(tmp_path: Path) -> None:
    meta = analyze_image(_receipt(), "image/png")
    assert meta["valid"] is True
    assert meta["format"] == "PNG" and meta["width"] == 640 and meta["height"] == 900
    assert meta["sha256"] == hashlib.sha256(_receipt().read_bytes()).hexdigest()
    assert meta["c2pa"]["status"] == "missing"
    assert meta["c2pa"]["signature_verified"] is False
    assert meta["metadata_absence_is_not_fraud"] is True
    assert meta["editing_metadata"]["metadata_absence_is_not_fraud"] is True
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 24)
    assert analyze_image(bad, "image/png")["valid"] is False
    mismatch = analyze_image(_receipt(), "image/jpeg")
    assert mismatch["valid"] is False and mismatch["reason"] == "declared_media_mismatch"


def test_metadata_worker_rejects_decompression_bomb(tmp_path: Path) -> None:
    bomb = tmp_path / "bomb.png"
    img = Image.new("RGB", (1, 1), "white")
    img.save(bomb, format="PNG")
    data = bytearray(bomb.read_bytes())
    # IHDR width/height bytes: 16..24 after signature+len+type
    import struct

    data[16:24] = struct.pack(">II", 20000, 20000)
    bomb.write_bytes(bytes(data))
    result = analyze_image(bomb, "image/png")
    assert result["valid"] is False
    assert result["reason"] in {
        "image_dimensions_exceed_limit",
        "decompression_bomb",
        "decode_failed",
    }


def test_normalized_derivative_is_separate_bytes(tmp_path: Path) -> None:
    src = _receipt()
    before = hashlib.sha256(src.read_bytes()).hexdigest()
    out = tmp_path / "normalized.png"
    norm = write_normalized_copy(src, out)
    assert norm["written"] is True and out.is_file()
    assert hashlib.sha256(src.read_bytes()).hexdigest() == before
    assert norm["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    assert norm["sha256"] != before


def test_ocr_english_fields_coordinates_and_confidence_kind() -> None:
    result = analyze_ocr(_receipt(), "en")
    assert result["available"] is True
    assert result["engines"][0]["status"] == "rapidocr"
    fields = result["fields"]
    assert fields["amount"]["value"] == "2500.00"
    assert fields["currency"]["value"] == "PKR"
    assert fields["status"]["normalized"] == "successful"
    assert fields["transaction_id"]["value"] == "SIM-20250376"
    assert fields["sender"]["value"] == "Ali Demo"
    assert fields["receiver"]["value"] == "Bazaar Pay"
    bbox = fields["amount"]["bbox"]
    assert 0 <= bbox[0] < bbox[2] <= 640 and 0 <= bbox[1] < bbox[3] <= 900
    assert fields["amount"]["confidence_kind"] == "ocr_only_not_fraud"
    assert 0.0 < result["ocr_mean_confidence"] <= 1.0
    assert "fraud_confidence" not in result


@pytest.mark.skipif(
    not EASY_WEIGHTS.is_file() or not URDU_FIXTURE.is_file(),
    reason="Urdu OCR weights/fixture not installed",
)
def test_ocr_urdu_mixed_fields() -> None:
    result = analyze_ocr(URDU_FIXTURE, "mixed")
    assert result["available"] is True
    assert any(
        e["engine"] == "easyocr-arabic-urdu" and e["status"] == "easyocr" for e in result["engines"]
    )
    texts = " ".join(r["text"] for r in result["regions"])
    assert (
        "\u0627\u062f\u0627\u0626\u06cc\u06af\u06cc" in texts
        or result["fields"].get("status", {}).get("normalized") == "successful"
    )
    assert result["fields"]["amount"]["value"] == "2500.00"


@pytest.mark.skipif(not AI_MODEL.is_file(), reason="AI detector weights not installed")
def test_ai_detector_real_weights_and_license() -> None:
    ai = analyze_ai_image(
        PAYMENTS.parents[1] / "raw" / "w181_real" / "synthbuster" / "dalle3" / "r000da54ft.png",
        str(MODELS),
        include_tiles=False,
    )
    assert ai["available"] is True and ai["status"] == "ok"
    assert ai["model"]["license"] == "Apache-2.0" and ai["model"]["commercial_use"] is True
    assert len(ai["model"]["weights_sha256"]) == 64
    assert 0.0 <= ai["ai_generated_probability"] <= 1.0
    assert ai["not_fraud_by_itself"] is True
    assert ai["classification"] in {"ai_generated_likely", "human_or_non_ai_likely", "inconclusive"}


def test_ai_detector_absent_weights_never_guesses(tmp_path: Path) -> None:
    ai = analyze_ai_image(_receipt(), str(tmp_path), include_tiles=False)
    assert ai["available"] is False
    assert ai["ai_generated_probability"] is None
    assert ai["classification"] == "not_available"
    assert ai["reason"] == "model_weights_not_installed"


def test_forensics_outputs_real_signals_without_fraud_verdict() -> None:
    result = analyze_forensics(_receipt())
    assert result["valid"] is True
    assert result["schema"] == "image-forensics-1"
    assert "ela" in result["signals"] and "noise_residual" in result["signals"]
    assert result["signals"]["ela"]["role"] == "supporting_only_never_independent_proof"
    assert result["manipulation_suspected"] is False
    assert result["assessment"] in {"no_manipulation_evidence", "inconclusive_localized_anomaly"}
    compressed = analyze_forensics(PAYMENTS / "variants" / "pay_template_0_jpeg_q35.jpg")
    resized = analyze_forensics(PAYMENTS / "variants" / "pay_template_0_resized_50.png")
    assert compressed["valid"] and resized["valid"]
    assert compressed["manipulation_suspected"] is False
    assert resized["manipulation_suspected"] is False
    assert (
        compressed["ordinary_processing_indicators"]
        or resized["ordinary_processing_indicators"] is not None
    )


def test_payment_default_never_verified_and_provider_states() -> None:
    claim = PaymentClaim(transaction_id="SIM-1", amount="2500.00", currency="PKR")
    default = asyncio.run(verify_payment_claim(claim))
    assert default.status is PaymentVerificationStatus.NOT_VERIFIED
    assert default.screenshot_appearance_used is False
    assert default.requires_authorized_provider is True
    verified = normalize_provider_response("bank-x", "verified", claim, provider_reference="PROV-1")
    assert verified.status is PaymentVerificationStatus.VERIFIED
    assert verified.provider_reference == "PROV-1" and verified.confidence == "high"
    no_ref = normalize_provider_response("bank-x", "verified", claim)
    assert no_ref.status is PaymentVerificationStatus.NOT_VERIFIED
    assert (
        normalize_provider_response("bank-x", "mismatch", claim).status
        is PaymentVerificationStatus.MISMATCH
    )
    assert (
        normalize_provider_response("bank-x", "not_found", claim).status
        is PaymentVerificationStatus.NOT_FOUND
    )
    assert (
        normalize_provider_response("bank-x", "unavailable", claim).status
        is PaymentVerificationStatus.UNAVAILABLE
    )
    assert (
        normalize_provider_response("bank-x", "garbage", claim).status
        is PaymentVerificationStatus.NOT_VERIFIED
    )

    class BrokenAdapter:
        name = "broken"

        async def verify(self, claim: PaymentClaim) -> Any:
            raise RuntimeError("provider down")

    failed = asyncio.run(verify_payment_claim(claim, BrokenAdapter()))
    assert failed.status is PaymentVerificationStatus.UNAVAILABLE


def _register(client: TestClient) -> dict[str, str]:
    response = client.post("/api/v1/devices/register", json={"platform": "test"})
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_image_analysis_api_provenance_payment_and_decision_findings(tmp_path: Path) -> None:
    client = make_client(tmp_path)
    headers = _register(client)
    other = _register(client)
    raw = _receipt().read_bytes()
    response = client.post(
        "/api/v1/evidence",
        headers={
            **headers,
            "X-Evidence-Media-Type": "image/png",
            "X-Evidence-Filename": "receipt.png",
        },
        content=raw,
    )
    assert response.status_code == 201
    evidence = response.json()
    eid = evidence["id"]
    assert evidence["sha256"] == hashlib.sha256(raw).hexdigest()
    assert evidence["provenance"]["source"] == "device_upload"

    analyzed = client.post(
        f"/api/v1/evidence/{eid}/image/analyze",
        headers=headers,
        json={"ocr_languages": "en", "include_ai_tiles": False},
    )
    assert analyzed.status_code == 200, analyzed.text
    run = analyzed.json()
    assert run["status"] == "completed" and run["ruleset_version"] == "image-1.0.0"
    codes = {f["code"] for f in run["findings"]}
    assert {"provenance.c2pa_missing", "ocr.field.amount", "payment.not_verified"}.issubset(codes)
    for finding in run["findings"]:
        assert {
            "evidence_ref",
            "confidence",
            "explanation",
            "provenance",
            "detector_version",
            "analysis_timestamp",
        } <= set(finding)
    assert run["summary"]["separate_conclusions"]["composite_fraud_score"] is None
    assert (
        run["summary"]["separate_conclusions"]["fraud_conclusion"]
        == "not_determined_from_image_alone"
    )
    assert run["summary"]["transaction_authenticity"]["status"] == "not_verified"
    assert run["summary"]["transaction_authenticity"]["screenshot_appearance_used"] is False
    # Model weights (343 MB) are not stored in git; CI reports unavailable instead of fabricating.
    if run["summary"]["ai_generation_likelihood"]["available"]:
        assert isinstance(
            run["summary"]["ai_generation_likelihood"]["ai_generated_probability"], float
        )
    else:
        assert "ai_image.detector_unavailable" in codes
    assert run["summary"]["ocr"]["confidence_kind"] == "ocr_only_not_fraud"

    artifacts = client.get(f"/api/v1/evidence/{eid}/artifacts", headers=headers).json()
    assert artifacts["root"]["id"] == eid and len(artifacts["artifacts"]) == 1
    derived = artifacts["artifacts"][0]
    assert derived["artifact_role"] == "derived"
    assert derived["parent_artifact_id"] == eid
    assert derived["original_sha256"] == evidence["sha256"]
    assert derived["provenance"]["parent_artifact_id"] == eid
    assert derived["transformation_metadata"]["transformations"]
    assert len(derived["processing_history"]) >= 2
    assert derived["id"] in run["derived_artifact_ids"]
    # Original artifact bytes and hash are unchanged; derivative is separately stored.
    stored_original = client.get(f"/api/v1/evidence/{eid}", headers=headers).json()
    assert stored_original["sha256"] == evidence["sha256"]
    assert derived["sha256"] != evidence["sha256"]

    latest = client.get(f"/api/v1/evidence/{eid}/image/analysis", headers=headers)
    assert latest.status_code == 200 and latest.json()["id"] == run["id"]
    for method, suffix in (
        ("post", "/image/analyze"),
        ("get", "/image/analysis"),
        ("get", "/artifacts"),
    ):
        assert (
            getattr(client, method)(f"/api/v1/evidence/{eid}{suffix}", headers=other).status_code
            == 404
        )
        assert getattr(client, method)(f"/api/v1/evidence/{eid}{suffix}").status_code == 401

    payment = client.post(
        f"/api/v1/evidence/{eid}/payment/verify",
        headers=headers,
        json={"transaction_id": "SIM-20250376", "amount": "2500.00", "currency": "PKR"},
    )
    assert payment.status_code == 200
    assert payment.json()["status"] == "not_verified"
    assert payment.json()["screenshot_appearance_used"] is False

    check = client.post(
        "/api/v1/checks",
        headers=headers,
        json={
            "kind": "screenshot",
            "evidence_id": eid,
            "text": "Payment successful PKR 2500.00",
        },
    )
    assert check.status_code == 201, check.text
    decision = check.json()
    assert f"image:{run['id']}" in decision["evidence_refs"]
    decision_codes = {f["code"] for f in decision["findings"]}
    assert {
        "image_c2pa_provenance",
        "image_ocr_fields_extracted",
        "image_ai_generation_signal",
        "image_payment_not_verified",
    } <= decision_codes
    assert client.get("/api/v1/audit/verify", headers=headers).json()["ok"] is True

    # Payment adapter seam: authorized provider result is surfaced only with provider reference.
    class FakeProvider:
        name = "sandbox-provider"

        async def verify(self, claim: PaymentClaim) -> Any:
            return normalize_provider_response(
                self.name, "mismatch", claim, explanation="Amount differs at provider"
            )

    previous = getattr(client.app.state, "payment_adapter", None)
    client.app.state.payment_adapter = FakeProvider()
    try:
        mismatch = client.post(
            f"/api/v1/evidence/{eid}/payment/verify",
            headers=headers,
            json={"transaction_id": "SIM-20250376", "amount": "999999.00"},
        )
        assert mismatch.status_code == 200
        assert mismatch.json()["status"] == "mismatch"
        assert mismatch.json()["screenshot_appearance_used"] is False
    finally:
        client.app.state.payment_adapter = previous


# END_P4T3
