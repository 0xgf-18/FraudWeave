"""REST adapter in front of the Gradio ZeroGPU Space (Android-facing contract).

The Gradio Space exposes ``POST /gradio_api/call/analyze`` plus an SSE stream.
Android already speaks the REST contract below, so this adapter translates:

    GET  /health
    GET  /version
    GET  /models
    POST /analyze            multipart field ``image``

Nothing else about the Android client changes, and the adapter never invents a
result: if the Space queues for too long or returns an error the adapter maps it
to the same error envelope the Android repository already handles.

Run (free tier, any host that can reach huggingface.co):

    FRAUDWEAVE_SPACE_URL=https://<owner>-fraudweave.hf.space \\
    uvicorn adapter:app --host 0.0.0.0 --port 7860
"""

from __future__ import annotations

import asyncio
import importlib.metadata
import io
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import httpx
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image

SPACE_URL = os.environ.get("FRAUDWEAVE_SPACE_URL", "").rstrip("/")
SPACE_TIMEOUT = float(os.environ.get("FRAUDWEAVE_SPACE_TIMEOUT", "180"))
QUEUE_TIMEOUT = float(os.environ.get("FRAUDWEAVE_QUEUE_TIMEOUT", "150"))
MAX_UPLOAD_BYTES = int(os.environ.get("FRAUDWEAVE_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_DIMENSION = int(os.environ.get("FRAUDWEAVE_MAX_DIMENSION", "12000"))
MAX_PIXELS = int(os.environ.get("FRAUDWEAVE_MAX_PIXELS", "40000000"))
RATE_LIMIT_PER_MINUTE = int(os.environ.get("FRAUDWEAVE_RATE_LIMIT_PER_MINUTE", "30"))
ALLOWED_MEDIA = {"image/jpeg", "image/png", "image/webp"}
ADAPTER_VERSION = "1.0.0"
_HITS: dict[str, deque[float]] = {}
_RATE_LOCK = asyncio.Lock()
_CLIENT: httpx.AsyncClient | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _CLIENT
    _CLIENT = httpx.AsyncClient(timeout=httpx.Timeout(SPACE_TIMEOUT, connect=20.0))
    try:
        yield
    finally:
        await _CLIENT.aclose()
        _CLIENT = None


app = FastAPI(
    title="FraudWeave ZeroGPU Adapter",
    description="REST bridge to the FraudWeave Gradio ZeroGPU Space. Not a fraud verdict.",
    version=ADAPTER_VERSION,
    lifespan=lifespan,
)


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


@app.exception_handler(HTTPException)
async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
    detail = (
        exc.detail
        if isinstance(exc.detail, dict)
        else {"code": "http_error", "message": str(exc.detail)}
    )
    return JSONResponse(
        status_code=exc.status_code, content={"error": detail, "request_id": uuid4().hex}
    )


@app.exception_handler(Exception)
async def _unhandled(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": {"code": "internal_error", "message": "Adapter failed unexpectedly."},
            "request_id": uuid4().hex,
        },
    )


def _client(request: Request) -> httpx.AsyncClient:
    if _CLIENT is None:  # pragma: no cover - lifespan not started
        raise _error(503, "adapter_not_ready", "Adapter is starting up.")
    return _CLIENT


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() if forwarded else "") or (
        request.client.host if request.client else "unknown"
    )


async def _allow(request: Request) -> None:
    if RATE_LIMIT_PER_MINUTE <= 0:
        return
    ip = _client_ip(request)
    now = time.monotonic()
    async with _RATE_LOCK:
        hits = _HITS.setdefault(ip, deque())
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= RATE_LIMIT_PER_MINUTE:
            raise _error(429, "rate_limited", "Too many analysis requests; retry shortly.")
        hits.append(now)
        if len(_HITS) > 2048:
            for key in [k for k, v in _HITS.items() if not v][:512]:
                _HITS.pop(key, None)


def _sniff(data: bytes) -> tuple[str | None, str | None]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg", ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None, None


def _validate(data: bytes) -> None:
    if len(data) > MAX_UPLOAD_BYTES:
        raise _error(413, "file_too_large", "Image exceeds the configured upload limit.")
    if not data:
        raise _error(400, "empty_file", "Uploaded image is empty.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            width, height = probe.size
            if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
                raise _error(
                    413, "image_dimensions_exceed_limit", "Image dimensions exceed limits."
                )
            if width * height > MAX_PIXELS:
                raise _error(413, "image_pixel_limit_exceeded", "Image pixel count exceeds limits.")
            probe.verify()
    except HTTPException:
        raise
    except Image.DecompressionBombError:
        raise _error(413, "decompression_bomb", "Image pixel count exceeds limits.") from None
    except Exception:
        raise _error(
            400, "corrupted_image", "Image is corrupted or not a decodable JPEG/PNG/WebP."
        ) from None


async def _space_json(path: str, request: Request) -> dict[str, Any]:
    if not SPACE_URL:
        raise _error(503, "space_not_configured", "FRAUDWEAVE_SPACE_URL is not set.")
    try:
        response = await _client(request).get(f"{SPACE_URL}{path}")
    except httpx.TimeoutException:
        raise _error(504, "space_timeout", "Hugging Face Space did not respond in time.") from None
    except httpx.HTTPError:
        raise _error(503, "space_unavailable", "Hugging Face Space is unreachable.") from None
    if response.status_code != 200:
        raise _error(503, "space_unavailable", f"Space returned HTTP {response.status_code}.")
    try:
        return response.json()
    except json.JSONDecodeError:
        raise _error(503, "space_bad_response", "Space returned a non-JSON body.") from None


async def _call_space(data: bytes, filename: str, mime: str, request: Request) -> dict[str, Any]:
    """Push an image through the Gradio queue endpoint and collect the SSE result."""
    if not SPACE_URL:
        raise _error(503, "space_not_configured", "FRAUDWEAVE_SPACE_URL is not set.")
    upload = {"image": (filename, data, mime)}
    try:
        response = await _client(request).post(
            f"{SPACE_URL}/gradio_api/call/analyze",
            data={"data": json.dumps([None, True])},
            files=upload,
        )
    except httpx.TimeoutException:
        raise _error(504, "space_timeout", "Upload to the Space timed out.") from None
    except httpx.HTTPError:
        raise _error(503, "space_unavailable", "Hugging Face Space is unreachable.") from None
    if response.status_code >= 500:
        raise _error(503, "space_unavailable", f"Space returned HTTP {response.status_code}.")
    if response.status_code >= 400:
        raise _error(400, "space_rejected", response.text[:200] or "Space rejected the request.")
    try:
        event_id = response.json().get("event_id")
    except json.JSONDecodeError:
        raise _error(503, "space_bad_response", "Space did not return an event id.") from None
    if not event_id:
        raise _error(503, "space_bad_response", "Space did not return an event id.")
    return await _collect(event_id, request)


async def _collect(event_id: str, request: Request) -> dict[str, Any]:
    deadline = time.monotonic() + QUEUE_TIMEOUT
    url = f"{SPACE_URL}/gradio_api/call/analyze/{event_id}"
    try:
        async with _client(request).stream("GET", url, timeout=QUEUE_TIMEOUT) as stream:
            if stream.status_code != 200:
                raise _error(503, "space_unavailable", f"Space stream HTTP {stream.status_code}.")
            event = None
            async for line in stream.aiter_lines():
                if time.monotonic() > deadline:
                    raise _error(504, "analysis_timeout", "Analysis exceeded the queue timeout.")
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:") and event in (None, "complete"):
                    payload = json.loads(line[5:].strip())
                    return _unwrap(payload)
                elif line.startswith("data:") and event == "error":
                    text = line[5:].strip()
                    raise _error(503, "space_error", text[:200] or "Space analysis failed.")
    except httpx.TimeoutException:
        raise _error(504, "analysis_timeout", "Analysis exceeded the queue timeout.") from None
    except httpx.HTTPError:
        raise _error(503, "space_unavailable", "Lost the Space response stream.") from None
    raise _error(503, "space_bad_response", "Space stream ended without a payload.")


def _unwrap(payload: Any) -> dict[str, Any]:
    """The Gradio function returns (summary_markdown, payload_dict)."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and item.get("schema") == "fraudweave-image-analysis-1":
                return item
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict) and item.get("schema") == "fraudweave-image-analysis-1":
                return item
    raise _error(503, "space_bad_response", "Space returned an unrecognised payload.")


@app.get("/health")
async def health(request: Request) -> dict[str, Any]:
    space = await _space_json("/gradio_api/info", request)
    return {
        "status": "ok",
        "service": "FraudWeave ZeroGPU Adapter",
        "version": ADAPTER_VERSION,
        "space_url": SPACE_URL,
        "runtime": {"client": importlib.metadata.version("httpx")},
        "space": {
            "reachable": True,
            "named_endpoints": sorted((space.get("named_endpoints") or {}).keys()),
        },
    }


@app.get("/version")
async def version() -> dict[str, Any]:
    return {
        "service": "FraudWeave ZeroGPU Adapter",
        "version": ADAPTER_VERSION,
        "api_version": "v1",
        "schema": "fraudweave-image-analysis-1",
    }


@app.get("/models")
async def models(request: Request) -> dict[str, Any]:
    return await _space_json("/gradio_api/info", request)


@app.post("/analyze")
async def analyze(  # noqa: B008 - FastAPI dependency marker, not a mutable default
    request: Request, image: UploadFile = File(...)
) -> dict[str, Any]:
    await _allow(request)
    declared = (image.content_type or "").split(";")[0].strip().lower()
    if declared and declared not in ALLOWED_MEDIA:
        raise _error(415, "unsupported_format", "Only JPEG, PNG and WebP images are supported.")
    chunks = bytearray()
    while True:
        chunk = await image.read(64 * 1024)
        if not chunk:
            break
        chunks.extend(chunk)
        if len(chunks) > MAX_UPLOAD_BYTES:
            raise _error(413, "file_too_large", "Image exceeds the configured upload limit.")
    data = bytes(chunks)
    actual, suffix = _sniff(data)
    if actual is None:
        raise _error(415, "unsupported_format", "Only JPEG, PNG and WebP images are supported.")
    if declared and declared != actual:
        raise _error(415, "declared_media_mismatch", "Declared Content-Type does not match bytes.")
    _validate(data)
    payload = await _call_space(data, f"upload{suffix}", actual, request)
    payload.setdefault("request_id", uuid4().hex)
    payload.setdefault("input", {"media_type": actual, "size_bytes": len(data)})
    return payload
