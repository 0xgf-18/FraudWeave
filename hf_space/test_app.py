"""Local verification for the standalone FraudWeave image-forensics Space."""

from __future__ import annotations

import io
import os

os.environ.setdefault("FRAUDWEAVE_MODELS_DIR", str(__import__("pathlib").Path(__file__).parent / "models"))
os.environ["FRAUDWEAVE_RATE_LIMIT_PER_MINUTE"] = "1000"

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import app as app_module  # noqa: E402


def _image_bytes(fmt: str = "PNG") -> bytes:
    img = Image.new("RGB", (160, 160), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle((20, 20, 140, 60), fill=(30, 90, 180))
    draw.text((24, 80), "Payment Receipt\nAmount 2500\nTXN 123456", fill="black")
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_health_version_models() -> None:
    with TestClient(app_module.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["models"]["ai_image_detector"]["loaded"] is True
        version = client.get("/version").json()
        assert version["api_version"] == "v1"
        assert "potentially_ai_generated" in version["assessment_categories"]
        models = client.get("/models").json()
        ids = {m["id"] for m in models["models"]}
        assert {"ai_image_detector", "rapidocr_ppocr_onnx", "payment_verification"} <= ids


def test_analyze_valid_real_inference() -> None:
    with TestClient(app_module.app) as client:
        response = client.post("/analyze", files={"image": ("receipt.png", _image_bytes(), "image/png")})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["schema"] == "fraudweave-image-analysis-1"
        assert body["request_id"]
        assert body["assessment"]["category"] in version_categories()
        assert body["assessment"]["composite_fraud_score"] is None
        assert body["ai_generated_image"]["supported"] is True
        assert isinstance(body["ai_generated_image"]["score"], float)
        assert body["module_results"]["ai_detection"]["status"] == "ok"
        assert body["module_results"]["metadata"]["valid"] is True
        assert body["payment_verification"]["status"] == "not_verified"
        assert isinstance(body["findings"], list) and body["findings"]


def test_webp_and_jpeg_accepted() -> None:
    with TestClient(app_module.app) as client:
        for fmt, mime, name in (("JPEG", "image/jpeg", "a.jpg"), ("WEBP", "image/webp", "a.webp")):
            r = client.post("/analyze", files={"image": (name, _image_bytes(fmt), mime)})
            assert r.status_code == 200, r.text
            assert r.json()["input"]["media_type"] == mime


def test_invalid_corrupted_unsupported_oversized() -> None:
    with TestClient(app_module.app) as client:
        bad = client.post("/analyze", files={"image": ("x.txt", b"hello", "text/plain")})
        assert bad.status_code == 415
        assert bad.json()["error"]["code"] == "unsupported_format"
        corrupt = client.post("/analyze", files={"image": ("x.png", b"\x89PNG\r\n\x1a\nbroken", "image/png")})
        assert corrupt.status_code == 400
        assert corrupt.json()["error"]["code"] == "corrupted_image"
        mismatch = client.post("/analyze", files={"image": ("x.jpg", _image_bytes("PNG"), "image/jpeg")})
        assert mismatch.status_code == 415
        assert mismatch.json()["error"]["code"] == "declared_media_mismatch"
        old = app_module.MAX_UPLOAD_BYTES
        app_module.MAX_UPLOAD_BYTES = 100
        try:
            big = client.post("/analyze", files={"image": ("x.png", _image_bytes(), "image/png")})
            assert big.status_code == 413
            assert big.json()["error"]["code"] == "file_too_large"
        finally:
            app_module.MAX_UPLOAD_BYTES = old


def test_model_unavailable_reported_not_fabricated() -> None:
    state = service_state()
    try:
        assert service_warmup_missing()["loaded"] is False
    finally:
        assert service_warmup_real()["loaded"] is True
        assert state is not None


def version_categories() -> set[str]:
    return {"likely_authentic", "potentially_manipulated", "potentially_ai_generated",
            "inconclusive", "analysis_failed"}


def service_state():
    import service
    return service._AI_STATE


def service_warmup_missing():
    import service
    return service.warmup("/nonexistent/models")


def service_warmup_real():
    import service
    return service.warmup(str(__import__("pathlib").Path(__file__).parent / "models"))
