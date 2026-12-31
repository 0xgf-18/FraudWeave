"""Evaluate Phase 4 image workers on the locked Phase 4 manifest.

Writes docs/reports/phase4-image-evaluation.json and .md. Verifies locked file
hashes before running and never modifies dataset files. Uses the same worker
functions as production (in-process to avoid reloading OCR/AI weights per image).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.services.payment_verification import PaymentClaim, baseline_payment_result  # noqa: E402
from app.worker.ai_image_detector import analyze_ai_image  # noqa: E402
from app.worker.image_forensics import analyze_forensics  # noqa: E402
from app.worker.image_metadata import analyze_image  # noqa: E402
from app.worker.image_ocr import analyze_ocr  # noqa: E402

MODELS = ROOT / "models"
CORPUS = ROOT / "corpus" / "phase4_image"
REPORT_DIR = ROOT / "docs" / "reports"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mask_bbox(path: Path) -> list[int] | None:
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as img:
            arr = np.asarray(img.convert("L"))
        ys, xs = np.where(arr > 127)
        if len(xs) == 0:
            return None
        return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    except Exception:
        return None


def iou(a: list[int], b: list[int]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    union = max(1, (a[2] - a[0]) * (a[3] - a[1])) + max(1, (b[2] - b[0]) * (b[3] - b[1])) - inter
    return inter / union


def _norm_field(name: str, value: Any) -> str:
    text = str(value or "").strip().lower()
    if name == "amount":
        try:
            return f"{float(text.replace(',', '')):.2f}"
        except ValueError:
            return text
    if name == "status":
        if any(w in text for w in ("successful", "success", "received", "paid")):
            return "successful"
        if "pending" in text:
            return "pending"
        if "failed" in text:
            return "failed"
    return " ".join(text.split())
def main() -> int:
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    lock = json.loads((CORPUS / "locked_eval.sha256.json").read_text(encoding="utf-8"))
    tampered = [p for p, digest in lock.items() if sha256(ROOT / p) != digest]
    if tampered:
        raise SystemExit(f"locked evaluation files failed hash check: {tampered[:3]}")
    started = time.perf_counter()
    per_item: list[dict[str, Any]] = []
    meta_status: dict[str, int] = {}
    c2pa_status: dict[str, int] = {}
    ocr_field_totals: dict[str, list[int]] = {}
    ocr_variant: dict[str, list[int]] = {}
    forensics_rows: list[dict[str, Any]] = []
    ai_rows: list[dict[str, Any]] = []
    payment_status: dict[str, int] = {}
    for item in manifest["items"]:
        path = ROOT / item["path"]
        meta = analyze_image(path, item["media_type"])
        forensics = analyze_forensics(path)
        ai = analyze_ai_image(path, str(MODELS), include_tiles=False)
        meta_status["valid" if meta.get("valid") else str(meta.get("reason"))] = (
            meta_status.get("valid" if meta.get("valid") else str(meta.get("reason")), 0) + 1
        )
        c2 = str((meta.get("c2pa") or {}).get("status"))
        c2pa_status[c2] = c2pa_status.get(c2, 0) + 1
        ocr_summary = None
        if item["category"].startswith("receipt_"):
            ocr = analyze_ocr(path, "en")
            expected = item.get("expected_fields") or {}
            extracted = ocr.get("fields") or {}
            matches = 0
            per_field: dict[str, bool] = {}
            for name in ("organization", "status", "amount", "currency", "sender", "receiver", "transaction_id", "date", "time"):
                exp_val = expected.get(name)
                got = extracted.get(name)
                got_val = got.get("value") if isinstance(got, dict) else None
                if name == "status" and isinstance(got, dict):
                    got_val = got.get("normalized", got_val)
                ok = exp_val is not None and _norm_field(name, exp_val) == _norm_field(name, got_val)
                per_field[name] = ok
                matches += int(ok)
                tot = ocr_field_totals.setdefault(name, [0, 0])
                tot[0] += int(ok); tot[1] += 1
            vkey = str(item.get("variant"))
            vtot = ocr_variant.setdefault(vkey, [0, 0])
            vtot[0] += matches; vtot[1] += len(per_field)
            amount_box = (extracted.get("amount") or {}).get("bbox") if isinstance(extracted.get("amount"), dict) else None
            ocr_summary = {
                "available": bool(ocr.get("available")), "fields_matched": matches,
                "fields_total": len(per_field), "per_field": per_field,
                "amount_bbox": amount_box, "ocr_mean_confidence": ocr.get("ocr_mean_confidence"),
                "region_count": len(ocr.get("regions") or []),
            }
            payment = asyncio.run(baseline_payment_result(PaymentClaim(
                transaction_id=expected.get("transaction_id"), amount=expected.get("amount"),
                currency=expected.get("currency"),
            )))
            payment_status[payment["status"]] = payment_status.get(payment["status"], 0) + 1
        gt_bbox = None
        if item.get("mask_path"):
            gt_bbox = mask_bbox(ROOT / item["mask_path"])
        if gt_bbox is None and item.get("manipulation_bbox"):
            gt_bbox = list(item["manipulation_bbox"])
        predicted_regions = forensics.get("regions") or []
        best_region = max(predicted_regions, key=lambda r: float(r.get("score", 0)), default=None)
        best_iou = iou(best_region["bbox"], gt_bbox) if best_region and gt_bbox else 0.0
        forensics_rows.append({
            "item_id": item["item_id"], "category": item["category"],
            "is_tampered": bool(item.get("is_tampered")), "predicted_positive": bool(forensics.get("manipulation_suspected")),
            "assessment": forensics.get("assessment"), "likelihood": forensics.get("likelihood"),
            "confidence": forensics.get("confidence"), "region_count": len(predicted_regions),
            "corroborated_regions": sum(1 for r in predicted_regions if r.get("corroborated")),
            "gt_bbox": gt_bbox, "best_region_bbox": best_region.get("bbox") if best_region else None,
            "localization_iou": round(best_iou, 4),
            "localization_hit": bool(best_region and gt_bbox and best_iou >= 0.1),
            "signals": [s for r in predicted_regions for s in (r.get("signals") or [])],
            "ordinary_processing_indicators": forensics.get("ordinary_processing_indicators") or [],
        })
        ai_rows.append({
            "item_id": item["item_id"], "category": item["category"],
            "ai_generated_label": bool(item.get("ai_generated")),
            "available": bool(ai.get("available")), "probability": ai.get("ai_generated_probability"),
            "classification": ai.get("classification"), "status": ai.get("status"),
        })
        per_item.append({"item_id": item["item_id"], "category": item["category"],
                         "metadata_valid": bool(meta.get("valid")), "c2pa_status": c2,
                         "forensics_positive": bool(forensics.get("manipulation_suspected")),
                         "ai_probability": ai.get("ai_generated_probability"), "ocr": ocr_summary})
    elapsed = round(time.perf_counter() - started, 2)
    tp = sum(1 for r in forensics_rows if r["is_tampered"] and r["predicted_positive"])
    fn = sum(1 for r in forensics_rows if r["is_tampered"] and not r["predicted_positive"])
    fp = sum(1 for r in forensics_rows if not r["is_tampered"] and r["predicted_positive"])
    tn = sum(1 for r in forensics_rows if not r["is_tampered"] and not r["predicted_positive"])
    tampered_rows = [r for r in forensics_rows if r["is_tampered"]]
    clean_rows = [r for r in forensics_rows if not r["is_tampered"]]
    forensics_metrics: dict[str, Any] = {
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "precision": round(tp / max(1, tp + fp), 4), "recall": round(tp / max(1, tp + fn), 4),
        "specificity": round(tn / max(1, tn + fp), 4),
        "accuracy": round((tp + tn) / max(1, len(forensics_rows)), 4),
        "tampered_localization_hits": sum(1 for r in tampered_rows if r["localization_hit"]),
        "tampered_total": len(tampered_rows),
        "tampered_localization_mean_iou": round(sum(r["localization_iou"] for r in tampered_rows) / max(1, len(tampered_rows)), 4),
        "clean_items_with_processing_indicators": sum(1 for r in clean_rows if r["ordinary_processing_indicators"]),
        "by_category": {},
        "note": "Clean same-render PNG amount replacements may leave no classical forensic trace; a negative is not proof of authenticity.",
    }
    for row in forensics_rows:
        bucket = forensics_metrics["by_category"].setdefault(
            row["category"], {"n": 0, "predicted_positive": 0, "tampered": 0, "localization_hits": 0})
        bucket["n"] += 1
        bucket["predicted_positive"] += int(row["predicted_positive"])
        bucket["tampered"] += int(row["is_tampered"])
        bucket["localization_hits"] += int(row["localization_hit"])
    ocr_metrics = {
        "by_field": {k: {"matched": v[0], "total": v[1], "accuracy": round(v[0] / max(1, v[1]), 4)}
                     for k, v in sorted(ocr_field_totals.items())},
        "by_variant": {k: {"matched": v[0], "total": v[1], "accuracy": round(v[0] / max(1, v[1]), 4)}
                       for k, v in sorted(ocr_variant.items())},
        "coordinate_presence": sum(1 for r in per_item if r["ocr"] and r["ocr"]["amount_bbox"]) /
                               max(1, sum(1 for r in per_item if r["ocr"])),
        "confidence_note": "Reported OCR confidence is text confidence only, not fraud probability.",
    }
    available = [r for r in ai_rows if r["available"] and r["probability"] is not None]
    pos = [r for r in available if r["ai_generated_label"]]
    neg = [r for r in available if not r["ai_generated_label"]]
    def auc_score(positives: list[float], negatives: list[float]) -> float | None:
        if not positives or not negatives:
            return None
        wins = 0.0
        for p in positives:
            for n in negatives:
                wins += 1.0 if p > n else 0.5 if p == n else 0.0
        return round(wins / (len(positives) * len(negatives)), 4)
    pred_pos = [r for r in available if r["classification"] == "ai_generated_likely"]
    ai_metrics = {
        "available": len(available), "unavailable": len(ai_rows) - len(available),
        "thresholds": {"ai_generated_likely": 0.65, "human_or_non_ai_likely": 0.35},
        "positives": len(pos), "negatives": len(neg),
        "tp": sum(1 for r in pred_pos if r["ai_generated_label"]),
        "fp": sum(1 for r in pred_pos if not r["ai_generated_label"]),
        "fn": sum(1 for r in available if r["ai_generated_label"] and r not in pred_pos),
        "tn": sum(1 for r in available if not r["ai_generated_label"] and r not in pred_pos),
        "roc_auc": auc_score([float(r["probability"]) for r in pos], [float(r["probability"]) for r in neg]),
        "by_category": {},
        "note": "AI-generation is not fraud; model trained externally on general images; receipt domain shift is expected.",
    }
    ai_metrics["accuracy"] = round((ai_metrics["tp"] + ai_metrics["tn"]) / max(1, len(available)), 4)
    ai_metrics["precision"] = round(ai_metrics["tp"] / max(1, ai_metrics["tp"] + ai_metrics["fp"]), 4)
    ai_metrics["recall"] = round(ai_metrics["tp"] / max(1, ai_metrics["tp"] + ai_metrics["fn"]), 4)
    for row in ai_rows:
        b = ai_metrics["by_category"].setdefault(row["category"], {"n": 0, "mean_probability": 0.0, "predicted_ai": 0})
        b["n"] += 1
        b["mean_probability"] += float(row["probability"] or 0.0)
        b["predicted_ai"] += int(row["classification"] == "ai_generated_likely")
    for b in ai_metrics["by_category"].values():
        b["mean_probability"] = round(b["mean_probability"] / max(1, b["n"]), 4)
    urdu_fixture = BACKEND / "tests" / "fixtures" / "urdu_receipt_sample.png"
    urdu_smoke = None
    if urdu_fixture.is_file():
        urdu = analyze_ocr(urdu_fixture, "mixed")
        uf = urdu.get("fields") or {}
        urdu_smoke = {
            "fixture": "backend/tests/fixtures/urdu_receipt_sample.png",
            "available": bool(urdu.get("available")), "engines": urdu.get("engines"),
            "status_normalized": (uf.get("status") or {}).get("normalized") if isinstance(uf.get("status"), dict) else None,
            "amount": (uf.get("amount") or {}).get("value") if isinstance(uf.get("amount"), dict) else None,
            "currency": (uf.get("currency") or {}).get("value") if isinstance(uf.get("currency"), dict) else None,
            "ocr_mean_confidence": urdu.get("ocr_mean_confidence"),
            "note": "Qualitative Urdu/mixed smoke sample (not part of locked metrics).",
        }
    report = {
        "schema": "phase4-image-evaluation-1", "dataset": "corpus/phase4_image/manifest.json",
        "locked_items": manifest["item_count"], "category_counts": manifest["category_counts"],
        "ruleset_version": "image-1.0.0", "elapsed_seconds": elapsed,
        "metadata": {"valid_rate": round(meta_status.get("valid", 0) / max(1, manifest["item_count"]), 4),
                     "status_counts": meta_status, "c2pa_status_counts": c2pa_status,
                     "c2pa_note": "Locked set has no signed C2PA manifests; verified/invalid states are exercised by adapter/worker unit seams, not claimed as dataset accuracy."},
        "forensics": forensics_metrics, "ocr": ocr_metrics, "ai_detection": ai_metrics,
        "payment_baseline": {"status_counts": payment_status,
                             "expected_status": "not_verified",
                             "matches_expected": payment_status.get("not_verified", 0) == sum(payment_status.values()) and bool(payment_status)},
        "urdu_mixed_smoke": urdu_smoke, "per_item": per_item,
        "forensics_items": forensics_rows, "ai_items": ai_rows,
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "phase4-image-evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [
        "# Phase 4 image authenticity evaluation (locked set)", "",
        f"- Locked items: **{manifest['item_count']}**; runtime: {elapsed}s; ruleset: `image-1.0.0`.",
        "- Dataset: `corpus/phase4_image/manifest.json` (hashes locked in `locked_eval.sha256.json`).",
        "- Development-inspected files are excluded and listed in `corpus/phase4_image/exclusions.json`.", "",
        "## Metadata / provenance", "",
        f"- Valid decode rate: **{report['metadata']['valid_rate']:.2%}**.",
        f"- C2PA status counts: `{c2pa_status}`. The locked set contains no signed C2PA manifests; verified/invalid paths are tested through the worker/adapter seams and are not claimed as dataset accuracy.",
        "- Missing EXIF/C2PA is reported as an observation, never as fraud.", "",
        "## Classical forensics", "",
        f"- TP={tp}, FN={fn}, FP={fp}, TN={tn}; precision **{forensics_metrics['precision']:.2%}**, recall **{forensics_metrics['recall']:.2%}**, specificity **{forensics_metrics['specificity']:.2%}**, accuracy **{forensics_metrics['accuracy']:.2%}**.",
        f"- Localized tampered-region hits: {forensics_metrics['tampered_localization_hits']}/{len(tampered_rows)}; mean bbox IoU {forensics_metrics['tampered_localization_mean_iou']:.4f}.",
        f"- Clean items with ordinary-processing indicators (compression/resampling): {forensics_metrics['clean_items_with_processing_indicators']}/{len(clean_rows)}; these are informational, not fraud flags.", "",
        "| category | n | predicted positive | tampered | localization hits |", "|---|---:|---:|---:|---:|",
    ]
    for cat, b in sorted(forensics_metrics["by_category"].items()):
        md.append(f"| {cat} | {b['n']} | {b['predicted_positive']} | {b['tampered']} | {b['localization_hits']} |")
    md += ["", "Clean same-render PNG amount replacements can leave no classical trace; low recall is reported honestly rather than hidden. ELA is supporting-only.", "",
           "## OCR utility (English receipts)", "",
           f"- Amount coordinate present in {ocr_metrics['coordinate_presence']:.2%} of receipt analyses.",
           "- OCR confidence is text confidence only and is stored separately from fraud/authenticity confidence.", "",
           "| field | matched | total | accuracy |", "|---|---:|---:|---:|"]
    for name, v in ocr_metrics["by_field"].items():
        md.append(f"| {name} | {v['matched']} | {v['total']} | {v['accuracy']:.2%} |")
    md += ["", "| variant | matched fields | total fields | accuracy |", "|---|---:|---:|---:|"]
    for name, v in ocr_metrics["by_variant"].items():
        md.append(f"| {name} | {v['matched']} | {v['total']} | {v['accuracy']:.2%} |")
    md += ["", "## AI-image detector", "",
           f"- Available on {ai_metrics['available']}/{len(ai_rows)} items; ROC AUC **{ai_metrics['roc_auc']}**; accuracy **{ai_metrics['accuracy']:.2%}**, precision **{ai_metrics['precision']:.2%}**, recall **{ai_metrics['recall']:.2%}** at fixed thresholds 0.65/0.35.",
           "- Model: Tamarillo/ai-image-forensics-guard-small, Apache-2.0, SHA-256-verified ONNX; AI generation is not fraud.", "",
           "| category | n | mean AI probability | predicted AI |", "|---|---:|---:|---:|"]
    for cat, b in sorted(ai_metrics["by_category"].items()):
        md.append(f"| {cat} | {b['n']} | {b['mean_probability']:.4f} | {b['predicted_ai']} |")
    md += ["", "## Payment verification", "",
           f"- Default adapter statuses on receipt images: `{payment_status}`; matches expected `not_verified`: **{report['payment_baseline']['matches_expected']}**.",
           "- Screenshot appearance/OCR is never used as payment proof; verified/mismatch/not_found/unavailable/not_verified states require an authorized provider adapter.", "",
           "## Urdu/mixed OCR smoke", "",
           f"- `{urdu_smoke}`" if urdu_smoke else "- Urdu fixture unavailable.", ""]
    (REPORT_DIR / "phase4-image-evaluation.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({"items": manifest["item_count"], "elapsed_seconds": elapsed,
                      "forensics": {k: forensics_metrics[k] for k in ("tp", "fn", "fp", "tn", "precision", "recall", "accuracy")},
                      "ai_auc": ai_metrics["roc_auc"], "ai_accuracy": ai_metrics["accuracy"],
                      "ocr_fields": {k: v["accuracy"] for k, v in ocr_metrics["by_field"].items()}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())