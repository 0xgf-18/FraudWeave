"""Compare the Torch SigLIP2 runner against the production ONNX runner.

Runs both runners on the same validated image files and writes a JSON report.
The ZeroGPU prototype is only allowed to replace the ONNX GPU path when the
full-image scores agree within ``--tolerance`` on every sample.

Usage:
    python scripts/verify_torch_onnx_parity.py --images <dir> [--limit 20] [--tolerance 0.02]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hf_space"))

from fraudweave import ai_image_detector  # noqa: E402
from zerogpu import detector as torch_detector  # noqa: E402

EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def collect(folder: Path, limit: int | None) -> list[Path]:
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in EXTS)
    if limit:
        files = files[:limit]
    return files


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", default=str(ROOT / "corpus" / "phase4b_image"))
    parser.add_argument("--onnx-models-dir", default=str(ROOT / "hf_space" / "models"))
    parser.add_argument("--weights-dir", default=str(ROOT / "hf_space" / "zerogpu" / "weights"))
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--tolerance", type=float, default=0.02)
    parser.add_argument("--out", default=str(ROOT / "docs" / "hf-zerogpu-parity.json"))
    args = parser.parse_args()

    model_path = Path(args.onnx_models_dir) / ai_image_detector.MODEL_REL
    if not model_path.is_file():
        print(json.dumps({"ok": False, "reason": "onnx_weights_missing", "path": str(model_path)}))
        return 2

    torch_state = torch_detector.load(args.weights_dir)
    report: dict[str, object] = {
        "schema": "fraudweave-parity-1",
        "onnx_model": str(ai_image_detector.MODEL_META["name"]),
        "onnx_detector_version": ai_image_detector.MODEL_META["detector_version"],
        "torch_state": torch_state,
        "tolerance": args.tolerance,
        "samples": [],
    }
    if not torch_state.get("loaded"):
        report["ok"] = False
        report["reason"] = f"torch_runner_unavailable:{torch_state.get('reason')}"
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"ok": False, "torch_state": torch_state}))
        return 1

    samples = collect(Path(args.images), args.limit)
    worst = 0.0
    mismatches = 0
    for path in samples:
        onnx_out = ai_image_detector.analyze_ai_image(
            path, args.onnx_models_dir, include_tiles=False
        )
        torch_out = torch_detector.predict(path, include_tiles=False)
        a = onnx_out.get("ai_generated_probability")
        b = torch_out.get("ai_generated_probability")
        delta = None if a is None or b is None else abs(float(a) - float(b))
        if delta is not None:
            worst = max(worst, delta)
        if (
            delta is None
            or delta > args.tolerance
            or (onnx_out.get("classification") != torch_out.get("classification"))
        ):
            mismatches += 1
        report["samples"].append(
            {
                "file": path.name,
                "onnx_score": a,
                "torch_score": b,
                "delta": delta,
                "onnx_classification": onnx_out.get("classification"),
                "torch_classification": torch_out.get("classification"),
                "onnx_ms": onnx_out.get("elapsed_ms"),
                "torch_ms": torch_out.get("elapsed_ms"),
            }
        )
    report["sample_count"] = len(samples)
    report["worst_delta"] = round(worst, 6)
    report["mismatches"] = mismatches
    report["ok"] = bool(samples) and mismatches == 0
    Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": report["ok"],
                "sample_count": report["sample_count"],
                "worst_delta": report["worst_delta"],
                "mismatches": mismatches,
            }
        )
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
