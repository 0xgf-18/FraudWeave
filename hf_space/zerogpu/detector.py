"""Torch runner for the Tamarillo SigLIP2 AI-image detector (ZeroGPU-compatible).

The production service runs the ONNX export through ONNX Runtime on CPU. ZeroGPU
only patches PyTorch (CUDA emulation outside ``@spaces.GPU``, real CUDA inside),
so the GPU path loads the *same weights* from ``model.safetensors`` through
``transformers``. No model is substituted and no score is manufactured: if the
torch stack is absent the module reports unavailable and the caller keeps the
ONNX/CPU result.

Parity with the ONNX runner is measured, not assumed. See
``scripts/verify_torch_onnx_parity.py``.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

MODEL_REPO = "Tamarillo/ai-image-forensics-guard-small"
MODEL_LICENSE = "Apache-2.0"
DETECTOR_VERSION = "tamarillo-guard-small-v4-torch"
ONNX_DETECTOR_VERSION = "tamarillo-guard-small-v4-onnx-fp32"
# onnx/model.onnx from the upstream repo, committed by the project as a LFS asset.
ONNX_EXPECTED_SHA256 = "0042783507f5cb48365b19304ef09b09a218c32661d398b0ad5d71af120720ba"
AI_THRESHOLD = 0.65
HUMAN_THRESHOLD = 0.35
MAX_TILES = 9
MAX_BYTES = 32 * 1024 * 1024
MAX_DIM = 12_000
MAX_PIXELS = 40_000_000
DEFAULT_WEIGHTS_DIR = Path(os.environ.get("FRAUDWEAVE_TORCH_WEIGHTS_DIR", "/app/weights"))

_STATE: dict[str, Any] = {
    "loaded": False,
    "reason": "not_initialized",
    "device": None,
    "dtype": None,
}


def torch_available() -> bool:
    """True only when the torch/transformers stack can actually be imported."""
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except Exception:
        return False
    return True


def load(weights_dir: str | Path | None = None) -> dict[str, Any]:
    """Load the SigLIP2 classifier once. Multi-GPU safe, honest on failure."""
    global _MODEL, _PROCESSOR, _STATE
    root = Path(weights_dir or DEFAULT_WEIGHTS_DIR)
    started = time.perf_counter()
    _STATE = {"loaded": False, "reason": "load_failed", "device": None, "dtype": None}
    try:
        import torch
        from transformers import AutoImageProcessor, AutoModelForImageClassification

        if not (root / "config.json").is_file():
            _STATE = {
                "loaded": False,
                "reason": "weights_not_installed",
                "device": None,
                "dtype": None,
                "weights_dir": str(root),
            }
            return dict(_STATE)

        processor = AutoImageProcessor.from_pretrained(str(root))
        model = AutoModelForImageClassification.from_pretrained(str(root))
        use_cuda = torch.cuda.is_available()
        # ZeroGPU: module-level .to("cuda") is emulated, real CUDA inside @spaces.GPU.
        if use_cuda:
            model = model.to("cuda")
            model = model.half() if _cuda_fp16_ok() else model
        model.eval()
        _MODEL, _PROCESSOR = model, processor
        _STATE = {
            "loaded": True,
            "reason": None,
            "device": "cuda" if use_cuda else "cpu",
            "dtype": "fp16" if (use_cuda and _cuda_fp16_ok()) else "fp32",
            "model": MODEL_REPO,
            "detector_version": DETECTOR_VERSION,
            "load_ms": int((time.perf_counter() - started) * 1000),
        }
    except Exception as exc:  # pragma: no cover - depends on host stack
        _STATE = {
            "loaded": False,
            "reason": f"load_failed:{type(exc).__name__}",
            "device": None,
            "dtype": None,
        }
    return dict(_STATE)


_MODEL: Any = None
_PROCESSOR: Any = None


def _cuda_fp16_ok() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available()) and torch.cuda.get_device_capability()[0] >= 7
    except Exception:
        return False


def state() -> dict[str, Any]:
    return dict(_STATE)


def _prob_ai(logits: Any) -> list[float]:
    """Class index 0 is ``artificial`` in the upstream model card."""
    import torch

    row = logits.float()
    probs = torch.softmax(row, dim=-1)
    return [float(p) for p in probs[:, 0].tolist()]


def _tiles(img: Any) -> list[Any]:
    if img.width < 96 or img.height < 96:
        return []
    tw, th = img.width // 3, img.height // 3
    out = []
    for gy in range(3):
        for gx in range(3):
            out.append(img.crop((gx * tw, gy * th, (gx + 1) * tw, (gy + 1) * th)))
    return out[:MAX_TILES]


def predict(path: Path, include_tiles: bool = True) -> dict[str, Any]:
    """Run the classifier on a validated image file. Returns the ONNX-shaped dict."""
    from PIL import Image, ImageFile

    ImageFile.LOAD_TRUNCATED_IMAGES = False
    result: dict[str, Any] = {
        "schema": "ai-image-detection-1",
        "status": "unavailable",
        "available": False,
        "ai_generated_probability": None,
        "classification": "not_available",
        "thresholds": {"ai_generated": AI_THRESHOLD, "human": HUMAN_THRESHOLD},
        "model": {
            "name": MODEL_REPO,
            "license": MODEL_LICENSE,
            "detector_version": DETECTOR_VERSION,
            "runner": "torch-transformers-siglip2",
        },
        "runtime": None,
        "tiles": None,
        "not_fraud_by_itself": True,
        "reason": None,
        "elapsed_ms": None,
    }
    started = time.perf_counter()
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        result["reason"] = "file_missing_or_too_large"
        return result
    try:
        with Image.open(path) as probe:
            w, h = probe.size
            if w <= 0 or h <= 0 or w > MAX_DIM or h > MAX_DIM or w * h > MAX_PIXELS:
                result["reason"] = "image_dimensions_exceed_limit"
                return result
            probe.verify()
        img = Image.open(path).convert("RGB")
    except Exception:
        result["reason"] = "invalid_or_unsafe_image"
        return result
    if _MODEL is None or _PROCESSOR is None:
        result["reason"] = _STATE.get("reason") or "model_unavailable"
        return result
    try:
        import torch

        frames = [img]
        meta: list[dict[str, Any]] = []
        if include_tiles:
            tw, th = img.width // 3, img.height // 3
            for gy in range(3):
                for gx in range(3):
                    meta.append(
                        {"grid": [gx, gy], "bbox": [gx * tw, gy * th, (gx + 1) * tw, (gy + 1) * th]}
                    )
            frames.extend(_tiles(img))
        device = next(_MODEL.parameters()).device
        inputs = _PROCESSOR(images=frames, return_tensors="pt")
        moved = {
            k: (v.half() if v.dtype.is_floating_point and _MODEL.dtype == torch.float16 else v).to(
                device
            )
            for k, v in inputs.items()
            if hasattr(v, "to")
        }
        with torch.inference_mode():
            logits = _MODEL(**moved).logits
        probs = _prob_ai(logits)
        prob = probs[0]
        result.update(
            {
                "status": "ok",
                "available": True,
                "ai_generated_probability": round(prob, 6),
                "classification": (
                    "ai_generated_likely"
                    if prob >= AI_THRESHOLD
                    else "human_or_non_ai_likely"
                    if prob <= HUMAN_THRESHOLD
                    else "inconclusive"
                ),
                "analysis_scope": "full_image_primary",
                "runtime": {
                    "name": "pytorch",
                    "version": getattr(torch, "__version__", None),
                    "device": str(device),
                    "dtype": str(_MODEL.dtype),
                },
            }
        )
        if meta:
            rows = [
                {"grid": m["grid"], "bbox": m["bbox"], "ai_generated_probability": round(p, 6)}
                for m, p in zip(meta, probs[1:], strict=True)
            ]
            high = [t for t in rows if t["ai_generated_probability"] >= 0.8]
            result["tiles"] = {
                "enabled": True,
                "grid_shape": [3, 3],
                "predictions": rows,
                "high_ai_like_tiles": high,
                "localized_ai_like_signal": bool(high and prob < 0.5),
                "interpretation": (
                    "Tile anomalies are a separate, weaker localized signal: the classifier was "
                    "trained for full images, so tiles can false-positive on clean crops. "
                    "Use for triage only; never equate with fraud."
                ),
            }
    except Exception:
        result["status"] = "error"
        result["reason"] = "inference_failed"
    result["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
    return result


def parity_record(path: Path) -> dict[str, Any]:
    """Compact record used by the parity harness and the Space status endpoint."""
    out = predict(path, include_tiles=False)
    return {
        "file": path.name,
        "available": out["available"],
        "score": out["ai_generated_probability"],
        "classification": out["classification"],
        "elapsed_ms": out["elapsed_ms"],
        "reason": out["reason"],
    }


def main() -> int:
    import sys

    if len(sys.argv) < 2:
        print(json.dumps({"usage": "python -m hf_space.zerogpu.detector <image>[...]"}))
        return 2
    print(json.dumps({"load": load()}, indent=1))
    for arg in sys.argv[1:]:
        print(json.dumps({"parity": parity_record(Path(arg))}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
