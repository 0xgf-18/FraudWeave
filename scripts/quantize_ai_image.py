"""Build FP16 and INT8 variants of the Tamarillo AI-image detector.

The FP32 ONNX model is the reference and is never modified. Outputs land beside
it in the ignored models tree:

* ``model.fp16.onnx``  - FP16 weights with FP32 I/O via the ONNX Runtime
  transformer converter (loads and runs on CPU ORT)
* ``model.int8.onnx``  - dynamic INT8 weight quantization of MatMul/Gemm,
  per-channel QInt8 weights

A manifest with SHA-256 and size is written next to the artifacts. The Android
model manager downloads exactly these artifacts and verifies the digest before
loading. Quantization is a build step, not a runtime guess.

Usage:
    python scripts/quantize_ai_image.py
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import onnx
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.transformers.float16 import convert_float_to_float16

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "ai_image" / "tamarillo-ai-image-forensics-guard-small"
SRC = MODEL_DIR / "model.onnx"
FP16 = MODEL_DIR / "model.fp16.onnx"
INT8 = MODEL_DIR / "model.int8.onnx"
MANIFEST = MODEL_DIR / "quant-manifest.json"

EXPECTED_FP32_SHA256 = (
    "0042783507f5cb48365b19304ef09b09a218c32661d398b0ad5d71af120720ba"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_fp16() -> dict:
    started = time.perf_counter()
    model = onnx.load(str(SRC))
    converted = convert_float_to_float16(
        model,
        keep_io_types=True,
        disable_shape_infer=False,
    )
    onnx.save(converted, str(FP16))
    return {
        "file": FP16.name,
        "bytes": FP16.stat().st_size,
        "sha256": sha256_file(FP16),
        "method": "onnxruntime.transformers.float16, keep_io_types",
        "build_seconds": round(time.perf_counter() - started, 2),
    }


def build_int8() -> dict:
    started = time.perf_counter()
    quantize_dynamic(
        model_input=str(SRC),
        model_output=str(INT8),
        weight_type=QuantType.QInt8,
        per_channel=True,
        reduce_range=False,
        op_types_to_quantize=["MatMul", "Gemm"],
        extra_options={
            "MatMulConstBOnly": True,
            "WeightSymmetric": True,
            "ActivationSymmetric": False,
        },
    )
    return {
        "file": INT8.name,
        "bytes": INT8.stat().st_size,
        "sha256": sha256_file(INT8),
        "method": "dynamic INT8, per-channel QInt8 weights, MatMul/Gemm only",
        "build_seconds": round(time.perf_counter() - started, 2),
    }


def main() -> int:
    if not SRC.is_file():
        raise SystemExit(f"missing FP32 model: {SRC}")
    fp32_sha = sha256_file(SRC)
    if fp32_sha != EXPECTED_FP32_SHA256:
        raise SystemExit(
            "FP32 reference hash mismatch; refusing to quantize an unverified model"
        )
    fp16_meta = build_fp16()
    int8_meta = build_int8()
    manifest = {
        "schema": "fraudweave-ai-model-manifest-1",
        "model_id": "tamarillo-guard-small",
        "source_repo": "Tamarillo/ai-image-forensics-guard-small",
        "license": "Apache-2.0",
        "input": {
            "name": "pixel_values",
            "shape": [1, 3, 224, 224],
            "dtype": "float32",
        },
        "output": {
            "name": "logits",
            "shape": [1, 2],
            "class0": "artificial",
            "class1": "human",
        },
        "preprocessing": {
            "resize": [224, 224],
            "resample": "bilinear",
            "rescale": 1 / 255,
            "mean": [0.5, 0.5, 0.5],
            "std": [0.5, 0.5, 0.5],
            "layout": "NCHW RGB",
        },
        "variants": {
            "fp32": {
                "file": SRC.name,
                "bytes": SRC.stat().st_size,
                "sha256": fp32_sha,
                "detector_version": "tamarillo-guard-small-v4-onnx-fp32",
            },
            "fp16": {
                **fp16_meta,
                "detector_version": "tamarillo-guard-small-v4-onnx-fp16-mixed",
            },
            "int8": {
                **int8_meta,
                "detector_version": "tamarillo-guard-small-v4-onnx-int8-dynamic",
            },
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "fp32_mb": round(SRC.stat().st_size / 1e6, 1),
                "fp16_mb": round(FP16.stat().st_size / 1e6, 1),
                "int8_mb": round(INT8.stat().st_size / 1e6, 1),
                "manifest": str(MANIFEST),
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
