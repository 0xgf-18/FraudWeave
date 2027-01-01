"""FraudWeave Image Forensics — Gradio ZeroGPU Space (prototype).

Deployed state: NO SPACE IS HOSTED. Hugging Face rejects Gradio/ZeroGPU Space
creation for this account (HTTP 402) until it is 30 days old or PRO. This file,
``requirements.txt`` and ``README.md`` are the exact payload that gets uploaded
once hosting is permitted — nothing is stubbed for a demo, the analysis path is
the real Phase 4 pipeline plus a real PyTorch SigLIP2 detector.

Two runners for the same weights:

* ``torch`` — SigLIP2 via ``transformers``; the only runner that works on
  ZeroGPU, because ZeroGPU patches PyTorch and provides no ONNX Runtime GPU
  provider.
* ``onnx-cpu`` — the production ONNX Runtime path, kept as the honest fallback
  when torch weights are unavailable in the image.

The choice is reported in every response under ``model_information.ai_runtime``.
No score is invented when a runner is missing.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import platform
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gradio as gr  # noqa: E402
from PIL import Image  # noqa: E402

try:  # ZeroGPU decorator; a no-op outside ZeroGPU.
    import spaces
except Exception:  # pragma: no cover - local dev without the spaces package

    class _SpacesShim:
        @staticmethod
        def GPU(*_args: Any, **_kwargs: Any):
            def wrap(fn):
                return fn

            return wrap

    spaces = _SpacesShim()  # type: ignore[assignment]

import service  # noqa: E402
from fraudweave import ai_image_detector  # noqa: E402
from zerogpu import detector as torch_detector  # noqa: E402

SERVICE_VERSION = "1.1.0-zerogpu"
API_VERSION = "v1"
MODEL_REPO = torch_detector.MODEL_REPO
MAX_UPLOAD_BYTES = int(os.environ.get("FRAUDWEAVE_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
MAX_DIMENSION = int(os.environ.get("FRAUDWEAVE_MAX_DIMENSION", "12000"))
MAX_PIXELS = int(os.environ.get("FRAUDWEAVE_MAX_PIXELS", "40000000"))
ALLOWED_SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}
ZERO_GPU_SECONDS = float(os.environ.get("FRAUDWEAVE_ZEROGPU_SECONDS", "20"))
STARTED_AT = datetime.now(UTC).isoformat()

_TORCH_STATE: dict[str, Any] = {"loaded": False, "reason": "not_initialized"}
_ONNX_STATE: dict[str, Any] = {"loaded": False, "reason": "not_initialized"}
# Torch is allowed to serve only when the parity evidence says it matches the
# ONNX reference. Absent or failing evidence keeps the ONNX runner on CPU.
_GATE: dict[str, Any] = {"passed": False, "reason": "no_parity_evidence"}


# --------------------------------------------------------------------- startup
def _boot() -> None:
    """Load the torch detector at import (ZeroGPU needs module-level .to('cuda'))."""
    global _TORCH_STATE, _ONNX_STATE, _GATE
    try:
        _TORCH_STATE = torch_detector.load()
    except Exception as exc:  # pragma: no cover - host dependent
        _TORCH_STATE = {"loaded": False, "reason": f"load_failed:{type(exc).__name__}"}
    try:
        session, err = ai_image_detector._session(None)
        _ONNX_STATE = (
            {"loaded": True, "reason": None}
            if session is not None
            else {"loaded": False, "reason": err or "model_unavailable"}
        )
    except Exception:
        _ONNX_STATE = {"loaded": False, "reason": "load_failed"}
    _GATE = _load_parity_gate()


def _load_parity_gate() -> dict[str, Any]:
    """Read the parity evidence shipped beside the Space.

    The gate is data, not a flag: it records the sample count and worst delta so
    a stale report cannot be mistaken for a fresh one.
    """
    path = Path(__file__).resolve().parent / "parity_report.json"
    if not path.is_file():
        return {"passed": False, "reason": "no_parity_evidence"}
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"passed": False, "reason": "parity_report_unreadable"}
    samples = len(report.get("samples") or [])
    worst = report.get("worst_delta")
    ok = (
        bool(report.get("torch_state", {}).get("loaded"))
        and samples >= 100
        and report.get("mismatches") == 0
        and worst is not None
        and float(worst) <= 0.001
    )
    return {
        "passed": ok,
        "reason": None if ok else "parity_evidence_insufficient",
        "samples": samples,
        "worst_delta": worst,
        "tolerance": 0.001,
    }


_boot()


def _pkg(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def health() -> dict[str, Any]:
    torch_ok = bool(_TORCH_STATE.get("loaded"))
    onnx_ok = bool(_ONNX_STATE.get("loaded"))
    return {
        "status": "ok" if (torch_ok or onnx_ok) else "degraded",
        "service": "FraudWeave Image Forensics (ZeroGPU)",
        "version": SERVICE_VERSION,
        "api_version": API_VERSION,
        "started_at": STARTED_AT,
        "models": {
            "ai_image_detector": {
                "loaded": torch_ok or onnx_ok,
                "runner": _active_runner(),
                "parity_gate": dict(_GATE),
                "torch": dict(_TORCH_STATE),
                "onnx_cpu": dict(_ONNX_STATE),
            },
            "ocr": {
                "loaded": "rapidocr_onnxruntime"
                in {
                    d.metadata["Name"].lower()
                    for d in importlib.metadata.distributions()
                    if d.metadata and d.metadata.get("Name")
                }
            },
            "forensics": {"loaded": True},
            "metadata": {"loaded": True},
        },
        "modules": [
            "ai_generated_image_detection",
            "manipulation_forensics",
            "metadata_provenance",
            "ocr_payment_fields",
            "payment_verification",
        ],
        "runtime": {
            "python": platform.python_version(),
            "gradio": _pkg("gradio"),
            "torch": _pkg("torch"),
            "transformers": _pkg("transformers"),
            "onnxruntime": _pkg("onnxruntime"),
            "zerogpu_seconds": ZERO_GPU_SECONDS,
        },
        "limits": {
            "max_upload_bytes": MAX_UPLOAD_BYTES,
            "max_dimension": MAX_DIMENSION,
            "max_pixels": MAX_PIXELS,
        },
    }


def _active_runner() -> str:
    if _TORCH_STATE.get("loaded") and _GATE.get("passed"):
        return "torch"
    return "onnx-cpu"


def _sniff(path: Path) -> str | None:
    head = path.read_bytes()[:16]
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def _validate(path: Path) -> tuple[str, None] | tuple[None, str]:
    if not path.is_file():
        return None, "empty_file"
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        return None, "file_too_large"
    media = _sniff(path)
    if media is None:
        return None, "unsupported_format"
    try:
        with Image.open(path) as probe:
            width, height = probe.size
            probe.verify()
    except Exception:
        return None, "corrupted_image"
    if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
        return None, "image_dimensions_exceed_limit"
    if width * height > MAX_PIXELS:
        return None, "image_pixel_limit_exceeded"
    return media, None


# ----------------------------------------------------------------- analysis
@spaces.GPU(duration=ZERO_GPU_SECONDS)
def analyze(
    image_path: str,
    include_tiles: bool = True,
) -> dict[str, Any]:
    """Analyse one image. GPU time is requested only for the detector pass."""
    started = time.perf_counter()
    runner = _active_runner()
    if runner == "torch":
        ai_detection = torch_detector.predict(Path(image_path), include_tiles=include_tiles)
    else:
        ai_detection = ai_image_detector.analyze_ai_image(
            Path(image_path), None, include_tiles=include_tiles
        )
    # Remaining modules are CPU work; they run on the same call so the GPU holds
    # for one round trip instead of two.
    result = service.analyze_file(
        Path(image_path),
        _sniff(Path(image_path)) or "image/png",
        None,
        None,
        ai_override=ai_detection,
    )
    result["schema"] = "fraudweave-image-analysis-1"
    result["service_version"] = SERVICE_VERSION
    result["model_information"]["ai_runtime"] = ai_detection.get("runtime")
    result["model_information"]["ai_runner"] = runner
    result["processing_ms"] = int((time.perf_counter() - started) * 1000)
    return result


def analyze_payload(data: bytes, filename: str, declared: str | None = None) -> dict[str, Any]:
    """Validate an upload buffer and analyse it. Shared by the Gradio UI and API."""
    suffix = Path(filename or "upload").suffix.lower()
    if suffix not in ALLOWED_SUFFIX:
        return _failure(None, "unsupported_format", "Only JPEG, PNG and WebP images are supported.")
    declared = (declared or "").split(";")[0].strip().lower()
    if declared and declared not in {"image/jpeg", "image/png", "image/webp"}:
        return _failure(None, "unsupported_format", "Only JPEG, PNG and WebP images are supported.")
    if len(data) > MAX_UPLOAD_BYTES:
        return _failure(None, "file_too_large", "Image exceeds the configured upload limit.")
    if not data:
        return _failure(None, "empty_file", "Uploaded image is empty.")
    request_id = uuid.uuid4().hex
    temp_dir = Path(tempfile.gettempdir()) / "fraudweave_zerogpu"
    temp_dir.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="fw_", suffix=suffix, dir=str(temp_dir))
    path = Path(name)
    try:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        media, error = _validate(path)
        if error:
            return _failure(request_id, error, _ERROR_TEXT[error])
        actual = _sniff(path)
        if declared and declared != actual:
            return _failure(
                request_id, "declared_media_mismatch", "Declared Content-Type does not match bytes."
            )
        result = analyze(str(path))
        result["request_id"] = request_id
        result["input"] = {"media_type": actual, "size_bytes": len(data)}
        return result
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


_ERROR_TEXT = {
    "empty_file": "Uploaded image is empty.",
    "file_too_large": "Image exceeds the configured upload limit.",
    "unsupported_format": "Only JPEG, PNG and WebP images are supported.",
    "corrupted_image": "Image is corrupted or not a decodable JPEG/PNG/WebP.",
    "image_dimensions_exceed_limit": "Image dimensions exceed limits.",
    "image_pixel_limit_exceeded": "Image pixel count exceeds limits.",
}


def _failure(request_id: str | None, code: str, message: str) -> dict[str, Any]:
    return {
        "schema": "fraudweave-image-analysis-1",
        "api_version": API_VERSION,
        "service_version": SERVICE_VERSION,
        "request_id": request_id,
        "assessment": {
            "category": "analysis_failed",
            "label": "Analysis failed",
            "basis": [message],
            "is_fraud_conclusion": False,
            "composite_fraud_score": None,
        },
        "error": {"code": code, "message": message},
        "findings": [],
        "processing_ms": 0,
    }


# --------------------------------------------------------------------- Gradio
def _summary_text(payload: dict[str, Any]) -> str:
    if payload.get("error"):
        return f"**{payload['error']['code']}** — {payload['error']['message']}"
    assessment = payload.get("assessment") or {}
    ai = payload.get("ai_generated_image") or {}
    runtime = (payload.get("model_information") or {}).get("ai_runner")
    lines = [
        f"**{assessment.get('label')}** ({assessment.get('category')})",
        "",
        f"- AI-generation score: {ai.get('score')} — not a fraud probability",
        f"- Detector runner: {runtime}",
        f"- Manipulation suspected: {(payload.get('manipulation') or {}).get('suspected')}",
        f"- Payment status: {(payload.get('payment_verification') or {}).get('status')}",
        f"- Processing: {payload.get('processing_ms')} ms",
    ]
    for basis in assessment.get("basis") or []:
        lines.append(f"- Basis: {basis}")
    for limitation in payload.get("limitations") or []:
        lines.append(f"- Limitation: {limitation}")
    return "\n".join(lines)


def ui_analyze(file_obj: Any, include_tiles: bool) -> tuple[str, dict[str, Any]]:
    if file_obj is None:
        return "No file supplied.", {}
    name = getattr(file_obj, "name", "upload.png")
    data = Path(name).read_bytes()
    payload = analyze_payload(data, name)
    return _summary_text(payload), payload


def build_demo() -> gr.Blocks:
    info = health()
    with gr.Blocks(title="FraudWeave Image Forensics") as demo:
        gr.Markdown(
            "# FraudWeave image forensics\n"
            "AI-generation, manipulation, metadata and OCR signals. **Not a fraud verdict.**\n"
            f"Detector runner: `{info['models']['ai_image_detector']['runner']}` · "
            f"limit {MAX_UPLOAD_BYTES // (1024 * 1024)} MB · "
            f"{ZERO_GPU_SECONDS:.0f}s GPU budget per request"
        )
        with gr.Row():
            image_in = gr.File(label="Image (JPEG / PNG / WebP)", file_types=ALLOWED_SUFFIX_LIST)
            with gr.Column():
                tiles = gr.Checkbox(value=True, label="Include 3×3 tile triage (slower)")
                run = gr.Button("Analyse", variant="primary")
        summary = gr.Markdown()
        payload_out = gr.JSON(label="Full structured response")
        run.click(ui_analyze, [image_in, tiles], [summary, payload_out], api_name="analyze")
        gr.Markdown(
            "Uploads are written to a private temp file and deleted after each request. "
            "Image bytes and OCR fields are never logged. "
            "`composite_fraud_score` is always null: signals are reported separately."
        )
    return demo


ALLOWED_SUFFIX_LIST = sorted(ALLOWED_SUFFIX)

if __name__ == "__main__":
    build_demo().queue(max_size=int(os.environ.get("FRAUDWEAVE_QUEUE_SIZE", "16"))).launch()
