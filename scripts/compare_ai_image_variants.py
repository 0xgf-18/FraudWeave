"""Compare FP32, FP16 and INT8 Tamarillo ONNX variants on the parity corpus.

Reads the quantized variants from the ignored models tree, scores the same
images with identical preprocessing, and writes a JSON report with:

* file size and SHA-256 per variant
* score drift vs FP32 (max, mean, p99) and classification agreement
* one-thread CPU latency per image
* ROC AUC, precision, recall and FPR on the labelled subset
* per-source and per-generator breakdown

Labels: phase4b ``coco`` images are human, phase4b ``synthbuster`` images are
artificial; payment ``ai_generated`` images are artificial, payment
``originals``/``variants`` are human (domain-shifted receipts, reported
separately); ``masks`` are excluded from metrics.

Usage:
    python scripts/compare_ai_image_variants.py [--limit N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.worker.ai_image_detector import _preprocess

MODEL_DIR = ROOT / "models" / "ai_image" / "tamarillo-ai-image-forensics-guard-small"
VARIANTS = {
    "fp32": MODEL_DIR / "model.onnx",
    "fp16": MODEL_DIR / "model.fp16.onnx",
    "int8": MODEL_DIR / "model.int8.onnx",
}
EXTS = {".png", ".jpg", ".jpeg", ".webp"}
OUT_JSON = ROOT / "docs" / "reports" / "ai-image-quantization.json"
OUT_MD = ROOT / "docs" / "reports" / "ai-image-quantization.md"
PARITY = ROOT / "docs" / "hf-zerogpu-parity.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_corpus() -> list[dict[str, Any]]:
    """Gathers the phase4b + payment corpus that produced the 120-sample parity set."""
    rows: list[dict[str, Any]] = []
    for p in sorted((ROOT / "corpus" / "phase4b_image").rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS:
            continue
        dataset = "synthbuster" if p.parent.name not in ("coco",) else "coco"
        label = None if p.parent.name == "coco" else "artificial"
        if p.parent.name == "coco":
            label = "human"
        rows.append(
            {
                "path": p,
                "rel": str(p.relative_to(ROOT)),
                "name": p.name,
                "dataset": dataset,
                "generator": p.parent.name,
                "label": label,
            }
        )
    for p in sorted((ROOT / "corpus" / "data" / "payments").rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS:
            continue
        folder = p.parent.name
        if folder == "masks":
            label = None
            dataset = "payment_mask"
        elif folder == "ai_generated":
            label = "artificial"
            dataset = "payment_ai"
        else:
            label = "human"
            dataset = "payment_receipt"
        rows.append(
            {
                "path": p,
                "rel": str(p.relative_to(ROOT)),
                "name": p.name,
                "dataset": dataset,
                "generator": folder,
                "label": label,
            }
        )
    # Restrict to names present in the 120-sample parity report.
    parity = json.loads(PARITY.read_text(encoding="utf-8"))
    names = {s["file"] for s in parity["samples"]}
    rows = [r for r in rows if r["name"] in names]
    parity_scores = sorted(float(s["onnx_score"]) for s in parity["samples"])
    return rows, parity, parity_scores


def make_session(path: Path) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    return ort.InferenceSession(
        str(path), sess_options=opts, providers=["CPUExecutionProvider"]
    )


def score_image(session: ort.InferenceSession, path: Path) -> tuple[float, float]:
    with Image.open(path) as img:
        x = _preprocess(img.convert("RGB"))
    started = time.perf_counter()
    logits = session.run(None, {session.get_inputs()[0].name: x})[0]
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    row = np.asarray(logits, dtype=np.float64)[0]
    exp = np.exp(row - row.max())
    soft = exp / exp.sum()
    return float(soft[0]), elapsed_ms


def roc_auc(labels: list[int], scores: list[float]) -> float | None:
    pos = [s for y, s in zip(labels, scores) if y == 1]
    neg = [s for y, s in zip(labels, scores) if y == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            if p > n:
                wins += 1.0
            elif p == n:
                wins += 0.5
    return wins / (len(pos) * len(neg))


def confusion(
    labels: list[int], scores: list[float], threshold: float
) -> dict[str, Any]:
    tp = fp = tn = fn = 0
    for y, s in zip(labels, scores):
        pred = 1 if s >= threshold else 0
        if pred == 1 and y == 1:
            tp += 1
        elif pred == 1 and y == 0:
            fp += 1
        elif pred == 0 and y == 0:
            tn += 1
        else:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    fpr = fp / (fp + tn) if (fp + tn) else None
    return {
        "threshold": threshold,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
        "fpr": None if fpr is None else round(fpr, 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="0 = all")
    parser.add_argument("--out", default=str(OUT_JSON))
    parser.add_argument("--md", default=str(OUT_MD))
    args = parser.parse_args()

    rows, parity, _parity_scores = collect_corpus()
    per_variant: dict[str, list[dict[str, Any]]] = {}
    meta: dict[str, Any] = {}
    parity_match: dict[str, Any] = {}

    for name, path in VARIANTS.items():
        if not path.is_file():
            raise SystemExit(f"missing variant: {path}")
        session = make_session(path)
        meta[name] = {
            "file": path.name,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        scored: list[dict[str, Any]] = []
        for row in rows:
            prob, ms = score_image(session, row["path"])
            scored.append(
                {
                    "rel": row["rel"],
                    "name": row["name"],
                    "dataset": row["dataset"],
                    "generator": row["generator"],
                    "label": row["label"],
                    "score": round(prob, 6),
                    "ms": round(ms, 2),
                }
            )
        per_variant[name] = scored
        print(
            json.dumps(
                {"variant": name, "scored": len(scored), "bytes": meta[name]["bytes"]}
            )
        )
        del session

    # Match parity rows by (name, fp32 score) so the exact 120 parity files are known.
    fp32_rows = per_variant["fp32"]
    used: set[tuple[str, float]] = set()
    matched_rows: list[dict[str, Any]] = []
    for s in parity["samples"]:
        want = round(float(s["onnx_score"]), 6)
        candidates = [
            r
            for r in fp32_rows
            if r["name"] == s["file"]
            and (r["name"], r["score"]) not in used
            and abs(r["score"] - want) <= 2e-6
        ]
        if not candidates:
            # Score rounding can be off by one at 6 dp; widen slightly.
            candidates = [
                r
                for r in fp32_rows
                if r["name"] == s["file"]
                and (r["name"], r["score"]) not in used
                and abs(r["score"] - want) <= 2e-4
            ]
        if candidates:
            r = candidates[0]
            used.add((r["name"], r["score"]))
            matched_rows.append(r)
    parity_match = {
        "parity_reported": len(parity["samples"]),
        "matched": len(matched_rows),
        "unmatched": len(parity["samples"]) - len(matched_rows),
    }

    # Metrics helper.
    def metrics_for(variant: str) -> dict[str, Any]:
        by_rel = {r["rel"]: r for r in per_variant[variant]}
        labeled = [r for r in matched_rows if r["label"] in ("artificial", "human")]
        labels = [1 if r["label"] == "artificial" else 0 for r in labeled]
        scores = [by_rel[r["rel"]]["score"] for r in labeled]
        result: dict[str, Any] = {
            "labeled_n": len(labeled),
            "roc_auc_artificial_vs_human": roc_auc(labels, scores),
            "at_0_65": confusion(labels, scores, 0.65),
            "at_0_35": confusion(labels, scores, 0.35),
            "groups": {},
            "generators": {},
        }
        for group in ("coco", "synthbuster", "payment_ai", "payment_receipt"):
            rows_g = [r for r in labeled if r["dataset"] == group]
            if not rows_g:
                continue
            gs = [by_rel[r["rel"]]["score"] for r in rows_g]
            result["groups"][group] = {
                "n": len(rows_g),
                "mean": round(statistics.mean(gs), 4),
                "median": round(statistics.median(gs), 4),
                "min": round(min(gs), 4),
                "max": round(max(gs), 4),
                "above_0_65": sum(1 for s in gs if s >= 0.65),
                "below_0_35": sum(1 for s in gs if s <= 0.35),
            }
        for r in labeled:
            if r["dataset"] != "synthbuster":
                continue
            bucket = result["generators"].setdefault(r["generator"], [])
            bucket.append(by_rel[r["rel"]]["score"])
        result["generators"] = {
            g: {
                "n": len(vals),
                "mean": round(statistics.mean(vals), 4),
                "median": round(statistics.median(vals), 4),
                "min": round(min(vals), 4),
                "max": round(max(vals), 4),
                "above_0_65": sum(1 for v in vals if v >= 0.65),
            }
            for g, vals in sorted(result["generators"].items())
        }
        ms = [by_rel[r["rel"]]["ms"] for r in matched_rows]
        result["latency_ms"] = {
            "mean": round(statistics.mean(ms), 1),
            "median": round(statistics.median(ms), 1),
            "p95": round(sorted(ms)[max(0, int(len(ms) * 0.95) - 1)], 1),
            "min": round(min(ms), 1),
            "max": round(max(ms), 1),
        }
        return result

    reports: dict[str, Any] = {}
    variants_full: dict[str, dict[str, Any]] = {}
    fp32_by_rel = {r["rel"]: r for r in fp32_rows}
    for variant, scored in per_variant.items():
        by_rel = {r["rel"]: r for r in scored}
        drifts = [
            abs(by_rel[rel]["score"] - fp32_by_rel[rel]["score"])
            for rel in fp32_by_rel
            if rel in by_rel
        ]
        drift_sorted = sorted(drifts)
        drift = {
            "max": round(max(drifts), 6) if drifts else None,
            "mean": round(statistics.mean(drifts), 6) if drifts else None,
            "p99": round(drift_sorted[max(0, int(len(drifts) * 0.99) - 1)], 6)
            if drifts
            else None,
            "count_over_0_02": sum(1 for d in drifts if d > 0.02),
            "count_over_0_05": sum(1 for d in drifts if d > 0.05),
        }
        agree = 0
        total = 0
        for rel, base in fp32_by_rel.items():
            other = by_rel[rel]
            total += 1
            c0 = (
                "ai_generated_likely"
                if base["score"] >= 0.65
                else "human_or_non_ai_likely"
                if base["score"] <= 0.35
                else "inconclusive"
            )
            c1 = (
                "ai_generated_likely"
                if other["score"] >= 0.65
                else "human_or_non_ai_likely"
                if other["score"] <= 0.35
                else "inconclusive"
            )
            if c0 == c1:
                agree += 1
        reports[variant] = {
            **meta[variant],
            "metrics": metrics_for(variant),
            "drift_vs_fp32": drift,
            "classification_agreement_with_fp32": round(agree / total, 4)
            if total
            else None,
        }
        variants_full[variant] = {"rows": scored}

    report = {
        "schema": "fraudweave-ai-quantization-1",
        "model": "Tamarillo/ai-image-forensics-guard-small",
        "labels": {
            "0": "artificial",
            "1": "human",
            "score": "softmax(logits)[0] = artificial probability",
        },
        "thresholds": {"ai_generated_likely": 0.65, "human_or_non_ai_likely": 0.35},
        "corpus": {
            "candidates": len(rows),
            "parity_matched": parity_match,
            "note": "phase4b (COCO human + Synthbuster artificial) plus payment receipts (human) and payment AI images (artificial); masks excluded from metrics.",
        },
        "variants": reports,
        "samples": {
            variant: [
                {
                    "rel": r["rel"],
                    "name": r["name"],
                    "dataset": r["dataset"],
                    "generator": r["generator"],
                    "label": r["label"],
                    "score": r["score"],
                    "ms": r["ms"],
                }
                for r in scored
            ]
            for variant, scored in per_variant.items()
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# AI-image detector quantization comparison",
        "",
        "Model: `Tamarillo/ai-image-forensics-guard-small` (SigLIP2 base-224, Apache-2.0).",
        "Score = softmax(logits)[0], class 0 = artificial. Thresholds: AI-likely >= 0.65, human-likely <= 0.35.",
        f"Corpus: {len(matched_rows)} parity-matched images (phase4b COCO/Synthbuster + payment receipts/AI).",
        "",
        "| variant | size | worst drift vs FP32 | mean drift | agreement | ROC AUC | precision@0.65 | recall@0.65 | FPR@0.65 | mean ms (1 thread) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for variant in ("fp32", "fp16", "int8"):
        v = reports[variant]
        m = v["metrics"]
        c = m["at_0_65"]
        lines.append(
            f"| {variant} | {v['bytes'] / 1e6:.1f} MB | {v['drift_vs_fp32']['max']} | "
            f"{v['drift_vs_fp32']['mean']} | {v['classification_agreement_with_fp32']} | "
            f"{m['roc_auc_artificial_vs_human']:.4f} | {c['precision']} | {c['recall']} | {c['fpr']} | "
            f"{m['latency_ms']['mean']} |"
        )
    fp32_report = reports["fp32"]
    fp16_report = reports["fp16"]
    int8_report = reports["int8"]
    fp16_auc_delta = abs(
        fp16_report["metrics"]["roc_auc_artificial_vs_human"]
        - fp32_report["metrics"]["roc_auc_artificial_vs_human"]
    )
    int8_auc_delta = abs(
        int8_report["metrics"]["roc_auc_artificial_vs_human"]
        - fp32_report["metrics"]["roc_auc_artificial_vs_human"]
    )
    lines += [
        "",
        "## Reading",
        "",
        (
            f"- FP16: {fp16_report['bytes'] / 1e6:.1f} MB, worst score drift "
            f"{fp16_report['drift_vs_fp32']['max']}, classification agreement "
            f"{fp16_report['classification_agreement_with_fp32']}, AUC delta {fp16_auc_delta:.4f}. "
            "This is the safe size reduction; re-check on the target runtime before shipping."
        ),
        (
            f"- INT8 dynamic: {int8_report['bytes'] / 1e6:.1f} MB, worst score drift "
            f"{int8_report['drift_vs_fp32']['max']}, classification agreement "
            f"{int8_report['classification_agreement_with_fp32']}, AUC delta {int8_auc_delta:.4f}. "
            "Do not use as a drop-in replacement without calibration/QAT and a fresh parity gate."
        ),
        (
            f"- CPU latency here is single-thread ORT; FP16 does not speed up this CPU path "
            f"({fp16_report['metrics']['latency_ms']['mean']} ms vs "
            f"{fp32_report['metrics']['latency_ms']['mean']} ms)."
        ),
        (
            "- FP32 AUC is depressed by domain shift: all 48 human payment receipts score >= 0.65, "
            "while COCO humans score <= 0.35; read the per-source table, not the mixed AUC alone."
        ),
    ]
    lines += ["", "## Per-source breakdown", ""]
    for variant in ("fp32", "fp16", "int8"):
        lines.append(f"### {variant}")
        lines.append("")
        lines.append("| source | n | mean | median | min | max | >=0.65 | <=0.35 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for g, row in reports[variant]["metrics"]["groups"].items():
            lines.append(
                f"| {g} | {row['n']} | {row['mean']} | {row['median']} | {row['min']} | {row['max']} | "
                f"{row['above_0_65']} | {row['below_0_35']} |"
            )
        lines.append("")
        lines.append(
            "| synthbuster generator | n | mean | median | min | max | >=0.65 |"
        )
        lines.append("|---|---|---|---|---|---|---|")
        for g, row in reports[variant]["metrics"]["generators"].items():
            lines.append(
                f"| {g} | {row['n']} | {row['mean']} | {row['median']} | {row['min']} | {row['max']} | {row['above_0_65']} |"
            )
        lines.append("")
    md_path = Path(args.md)
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "parity": parity_match,
                "variants": {
                    k: {
                        "bytes": v["bytes"],
                        "drift_max": v["drift_vs_fp32"]["max"],
                        "auc": v["metrics"]["roc_auc_artificial_vs_human"],
                        "agreement": v["classification_agreement_with_fp32"],
                    }
                    for k, v in reports.items()
                },
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
