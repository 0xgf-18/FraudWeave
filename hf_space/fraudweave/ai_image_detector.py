"""Real ONNX AI-image detector worker (Phase 4).

Model: Tamarillo/ai-image-forensics-guard-small (Apache-2.0, SigLIP2-base-224
exported to ONNX; weights verified by SHA-256). No placeholder verdict exists when
weights are absent. AI-generation is not fraud by itself.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = False
MAX_BYTES = 32 * 1024 * 1024
MAX_DIM = 12_000
MAX_PIXELS = 40_000_000
MAX_TILES = 9
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[3] / "models"
MODEL_REL = "ai_image/tamarillo-ai-image-forensics-guard-small/model.onnx"
EXPECTED_SHA256 = "0042783507f5cb48365b19304ef09b09a218c32661d398b0ad5d71af120720ba"
MODEL_META = {
    "name": "Tamarillo/ai-image-forensics-guard-small",
    "architecture": "SigLIP2 base patch16-224 image classifier (ONNX fp32, 224x224 RGB)",
    "source_url": "https://huggingface.co/Tamarillo/ai-image-forensics-guard-small",
    "license": "Apache-2.0",
    "license_url": "https://huggingface.co/Tamarillo/ai-image-forensics-guard-small",
    "weights_sha256": EXPECTED_SHA256,
    "detector_version": "tamarillo-guard-small-v4-onnx-fp32",
    "redistribution": "permitted under Apache-2.0 with attribution/license notice",
    "commercial_use": True,
    "labels": {"0": "artificial", "1": "human"},
}
_SESSION: Any = None
_SESSION_KEY: str | None = None


def _models_root(models_dir: str | None) -> Path:
    if models_dir:
        return Path(models_dir)
    return Path(os.environ.get("SCAMSTOP_MODELS_DIR", str(DEFAULT_MODELS_DIR)))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _session(models_dir: str | None) -> tuple[Any | None, str | None]:
    global _SESSION, _SESSION_KEY
    path = _models_root(models_dir) / MODEL_REL
    if not path.is_file():
        return None, "model_weights_not_installed"
    key = str(path.resolve())
    if _SESSION is not None and _SESSION_KEY == key:
        return _SESSION, None
    if _sha256_file(path) != EXPECTED_SHA256:
        return None, "model_weights_integrity_failed"
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
    _SESSION, _SESSION_KEY = session, key
    return session, None


def _preprocess(img: Image.Image) -> np.ndarray:
    rgb = img.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    arr = (arr - 0.5) / 0.5
    return np.ascontiguousarray(arr.transpose(2, 0, 1)[None, ...])


def _predict_batch(session: Any, images: list[Image.Image]) -> list[float]:
    batch = np.concatenate([_preprocess(im) for im in images], axis=0)
    input_name = session.get_inputs()[0].name
    logits = session.run(None, {input_name: batch})[0]
    probs = []
    for row in np.asarray(logits, dtype=np.float64):
        exp = np.exp(row - row.max())
        soft = exp / exp.sum()
        probs.append(float(soft[0]))
    return probs


def analyze_ai_image(
    path: Path, models_dir: str | None = None, include_tiles: bool = True
) -> dict[str, Any]:
    started = time.perf_counter()
    result: dict[str, Any] = {
        "schema": "ai-image-detection-1",
        "status": "unavailable",
        "available": False,
        "ai_generated_probability": None,
        "classification": "not_available",
        "thresholds": {"ai_generated": 0.65, "human": 0.35},
        "model": MODEL_META,
        "runtime": None,
        "tiles": None,
        "not_fraud_by_itself": True,
        "reason": None,
        "elapsed_ms": None,
    }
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
    session, err = _session(models_dir)
    if session is None:
        result["status"] = (
            "unavailable" if err == "model_weights_not_installed" else "integrity_failed"
        )
        result["reason"] = err
        return result
    try:
        import onnxruntime as ort

        result["runtime"] = {
            "name": "onnxruntime",
            "version": ort.__version__,
            "provider": "CPUExecutionProvider",
        }
        images = [img]
        tiles_meta = []
        if include_tiles and img.width >= 96 and img.height >= 96:
            tw, th = img.width // 3, img.height // 3
            for gy in range(3):
                for gx in range(3):
                    box = [gx * tw, gy * th, (gx + 1) * tw, (gy + 1) * th]
                    images.append(img.crop(tuple(box)))
                    tiles_meta.append({"grid": [gx, gy], "bbox": box})
        probs = _predict_batch(session, images)
        prob = probs[0]
        result.update(
            {
                "status": "ok",
                "available": True,
                "ai_generated_probability": round(prob, 6),
                "classification": (
                    "ai_generated_likely"
                    if prob >= 0.65
                    else "human_or_non_ai_likely"
                    if prob <= 0.35
                    else "inconclusive"
                ),
                "analysis_scope": "full_image_primary",
            }
        )
        if tiles_meta:
            tile_rows = [
                {
                    "grid": meta["grid"],
                    "bbox": meta["bbox"],
                    "ai_generated_probability": round(p, 6),
                }
                for meta, p in zip(tiles_meta, probs[1:], strict=True)
            ]
            high = [t for t in tile_rows if t["ai_generated_probability"] >= 0.8]
            result["tiles"] = {
                "enabled": True,
                "grid_shape": [3, 3],
                "predictions": tile_rows,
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


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    no_tiles = "--no-tiles" in args
    positional = [a for a in args if a != "--no-tiles"]
    if len(positional) not in (1, 2):
        print(json.dumps({"status": "error", "reason": "usage_path_models_dir"}))
        return 2
    print(
        json.dumps(
            analyze_ai_image(
                Path(positional[0]),
                positional[1] if len(positional) > 1 else None,
                include_tiles=not no_tiles,
            ),
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
# END_AI3
