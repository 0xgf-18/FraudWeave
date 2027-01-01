"""Local protocol harness: Gradio Space queue behaviour without a live Space.

Proves the adapter's request/stream logic against a fake Hub, so the Android
contract is exercised end to end before any host exists. The fake implements the
Gradio 4/5 call API shape: POST /gradio_api/call/<fn> -> {"event_id"}, then
GET /gradio_api/call/<fn>/<event_id> -> SSE with "event: complete" + "data: ...".

Run:
    python hf_space/zerogpu/test_adapter_protocol.py
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hf_space" / "zerogpu"))

import adapter  # noqa: E402


def receipt_png(width: int = 320, height: int = 180) -> bytes:
    img = Image.new("RGB", (width, height), "white")
    ImageDraw.Draw(img).text((12, 12), "Amount 2500 TXN 123456", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


SAMPLE_PAYLOAD = {
    "schema": "fraudweave-image-analysis-1",
    "api_version": "v1",
    "request_id": None,
    "assessment": {
        "category": "potentially_ai_generated",
        "label": "Potentially AI-generated",
        "basis": ["detector score 0.91"],
        "is_fraud_conclusion": False,
        "composite_fraud_score": None,
    },
    "ai_generated_image": {"supported": True, "score": 0.91, "is_fraud_probability": False},
    "findings": [],
    "processing_ms": 1234,
}


class FakeSpace:
    """Minimal Gradio-shaped server: token upload, queue, SSE result."""

    def __init__(self, event_id: str = "evt-1", fail: str | None = None):
        self.event_id = event_id
        self.fail = fail
        self.uploads: list[bytes] = []
        self.calls: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/gradio_api/info":
            return httpx.Response(200, json={"named_endpoints": {"/analyze": {}}})
        if path == "/gradio_api/call/analyze" and request.method == "POST":
            body = request.read()
            self.uploads.append(body)
            self.calls.append({"content_type": request.headers.get("content-type", "")})
            if self.fail == "500":
                return httpx.Response(500, text="space exploded")
            return httpx.Response(200, json={"event_id": self.event_id})
        if path == f"/gradio_api/call/analyze/{self.event_id}":
            if self.fail == "queue":
                return httpx.Response(200, text="event: heartbeat\ndata: null\n\n")
            if self.fail == "error":
                return httpx.Response(200, text="event: error\ndata: detector crashed\n\n")
            body = (
                "event: complete\ndata: "
                + json.dumps({"data": ["summary md", SAMPLE_PAYLOAD]})
                + "\n\n"
            )
            return httpx.Response(200, text=body)
        return httpx.Response(404)


def make_client(space: FakeSpace) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(space.handler))


def run(coro):
    import asyncio

    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def wire(monkeypatch):
    monkeypatch.setattr(adapter, "SPACE_URL", "https://fake-space.hf.space")
    monkeypatch.setattr(adapter, "RATE_LIMIT_PER_MINUTE", 0)
    yield


def test_unwrap_picks_the_structured_payload():
    got = adapter._unwrap({"data": ["markdown", SAMPLE_PAYLOAD]})
    assert got["schema"] == "fraudweave-image-analysis-1"
    assert got["ai_generated_image"]["score"] == 0.91


def test_unwrap_rejects_unknown_shape():
    with pytest.raises(adapter.HTTPException) as exc:
        adapter._unwrap({"data": ["just markdown"]})
    assert exc.value.status_code == 503


def test_collect_returns_payload_from_sse(monkeypatch):
    space = FakeSpace()
    monkeypatch.setattr(adapter, "_CLIENT", make_client(space))
    got = run(adapter._collect("evt-1", None))
    assert got["schema"] == "fraudweave-image-analysis-1"


def test_collect_maps_error_event_to_503(monkeypatch):
    space = FakeSpace(fail="error")
    monkeypatch.setattr(adapter, "_CLIENT", make_client(space))
    with pytest.raises(adapter.HTTPException) as exc:
        run(adapter._collect("evt-1", None))
    assert exc.value.status_code == 503
    assert exc.value.detail["code"] == "space_error"


def test_collect_stream_without_payload_is_not_a_success(monkeypatch):
    space = FakeSpace(fail="queue")
    monkeypatch.setattr(adapter, "_CLIENT", make_client(space))
    with pytest.raises(adapter.HTTPException) as exc:
        run(adapter._collect("evt-1", None))
    assert exc.value.status_code == 503


def test_call_space_uploads_multipart_and_returns_payload(monkeypatch):
    space = FakeSpace()
    monkeypatch.setattr(adapter, "_CLIENT", make_client(space))
    got = run(adapter._call_space(receipt_png(), "receipt.png", "image/png", None))
    assert got["assessment"]["category"] == "potentially_ai_generated"
    assert space.uploads and b"image" in space.uploads[0]
    assert "multipart/form-data" in space.calls[0]["content_type"]


def test_call_space_500_is_unavailable_not_a_verdict(monkeypatch):
    space = FakeSpace(fail="500")
    monkeypatch.setattr(adapter, "_CLIENT", make_client(space))
    with pytest.raises(adapter.HTTPException) as exc:
        run(adapter._call_space(receipt_png(), "receipt.png", "image/png", None))
    assert exc.value.status_code == 503
    assert exc.value.detail["code"] == "space_unavailable"


def test_validation_rejects_oversize_before_any_upload(monkeypatch):
    monkeypatch.setattr(adapter, "MAX_UPLOAD_BYTES", 1024)
    with pytest.raises(adapter.HTTPException) as exc:
        adapter._validate(b"\x89PNG\r\n\x1a\n" + b"0" * 4096)
    assert exc.value.status_code == 413


def test_validation_rejects_corrupted_bytes():
    with pytest.raises(adapter.HTTPException) as exc:
        adapter._validate(b"\x89PNG\r\n\x1a\nbroken")
    assert exc.value.detail["code"] == "corrupted_image"


def test_validation_accepts_real_png():
    adapter._validate(receipt_png())
