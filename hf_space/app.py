"""FraudWeave Image Forensics API for Hugging Face Docker Spaces."""

from __future__ import annotations

import asyncio
import io
import os
import tempfile
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image

import service

MAX_UPLOAD_BYTES = int(os.environ.get("FRAUDWEAVE_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_DIMENSION = int(os.environ.get("FRAUDWEAVE_MAX_DIMENSION", "12000"))
MAX_PIXELS = int(os.environ.get("FRAUDWEAVE_MAX_PIXELS", "40000000"))
ANALYSIS_TIMEOUT_SECONDS = float(os.environ.get("FRAUDWEAVE_ANALYSIS_TIMEOUT", "120"))
RATE_LIMIT_PER_MINUTE = int(os.environ.get("FRAUDWEAVE_RATE_LIMIT_PER_MINUTE", "30"))
ALLOWED_MEDIA = {"image/jpeg", "image/png", "image/webp"}
_HITS: dict[str, deque[float]] = {}
_RATE_LOCK = asyncio.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(service.warmup)
    yield


app = FastAPI(
    title="FraudWeave Image Forensics",
    description="Explainable AI-image, manipulation, metadata and OCR analysis. Not a fraud verdict.",
    version=service.SERVICE_VERSION,
    lifespan=lifespan,
)


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


@app.exception_handler(HTTPException)
async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {
        "code": "http_error",
        "message": str(exc.detail),
    }
    return JSONResponse(status_code=exc.status_code,
                        content={"error": detail, "request_id": uuid4().hex})


@app.exception_handler(Exception)
async def _unhandled(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={
        "error": {"code": "internal_error", "message": "Analysis failed unexpectedly."},
        "request_id": uuid4().hex,
    })


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() if forwarded else "") or (
        request.client.host if request.client else "unknown"
    )


async def _allow_request(request: Request) -> None:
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


def _sniff_media(data: bytes) -> tuple[str | None, str | None]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg", ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None, None


def _validate_image(data: bytes) -> None:
    if len(data) > MAX_UPLOAD_BYTES:
        raise _error(413, "file_too_large", "Image exceeds the configured upload limit.")
    if not data:
        raise _error(400, "empty_file", "Uploaded image is empty.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            width, height = probe.size
            if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
                raise _error(413, "image_dimensions_exceed_limit", "Image dimensions exceed limits.")
            if width * height > MAX_PIXELS:
                raise _error(413, "image_pixel_limit_exceeded", "Image pixel count exceeds limits.")
            probe.verify()
        with Image.open(io.BytesIO(data)) as check:
            check.load()
    except HTTPException:
        raise
    except Image.DecompressionBombError:
        raise _error(413, "decompression_bomb", "Image pixel count exceeds limits.") from None
    except Exception:
        raise _error(400, "corrupted_image", "Image is corrupted or not a decodable JPEG/PNG/WebP.") from None


@app.get("/health")
async def health() -> dict[str, Any]:
    return service.health()


@app.get("/version")
async def version() -> dict[str, Any]:
    return service.version()


@app.get("/models")
async def models() -> dict[str, Any]:
    return service.models()


@app.post("/analyze")
async def analyze(request: Request, image: UploadFile = File(...)) -> dict[str, Any]:
    await _allow_request(request)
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
    actual, suffix = _sniff_media(data)
    if actual is None:
        raise _error(415, "unsupported_format", "Only JPEG, PNG and WebP images are supported.")
    if declared and declared != actual:
        raise _error(415, "declared_media_mismatch", "Declared Content-Type does not match file bytes.")
    _validate_image(data)
    temp_dir = Path(tempfile.gettempdir()) / "fraudweave_uploads"
    temp_dir.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="fw_", suffix=suffix, dir=str(temp_dir))
    path = Path(temp_name)
    try:
        os.chmod(path, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(service.analyze_file, path, actual, None, None),
                timeout=ANALYSIS_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            raise _error(504, "analysis_timeout", "Analysis exceeded the configured timeout.") from None
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    result["request_id"] = uuid4().hex
    result["input"] = {"media_type": actual, "size_bytes": len(data)}
    return result
