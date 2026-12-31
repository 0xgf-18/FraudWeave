"""Automated, reproducible evaluation runner for the locked corpus.

Default split is locked_eval; locked manifest hashes are verified before scoring.
Never fetches URLs: URL track uses Risk Core only; website fixtures use mocked
DNS+HTTP transport inside the existing isolated analyzer module.
"""
from __future__ import annotations
import argparse, json, math, sys, time, tracemalloc
from collections import defaultdict
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CORPUS_ROOT, LOCK_FILE, REPORTS_DIR, canonical_text, sha256_bytes  # noqa: E402
from build_manifest import canonical_item, item_hash  # noqa: E402

BACKEND = CORPUS_ROOT.parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
MANIFEST = CORPUS_ROOT / "manifest.json"
TRAIN_FORBIDDEN_SPLIT = "locked_eval"


def binary_metrics(y_true: list[bool], y_pred: list[bool]) -> dict[str, Any]:
    tp = sum(t and p for t, p in zip(y_true, y_pred))
    fn = sum(t and not p for t, p in zip(y_true, y_pred))
    fp = sum(not t and p for t, p in zip(y_true, y_pred))
    tn = sum(not t and not p for t, p in zip(y_true, y_pred))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return {"n": len(y_true), "tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4), "fpr": round(fpr, 4)}


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(len(ordered) * pct) - 1))
    return round(ordered[idx], 3)


def auroc(scores: list[float], labels: list[bool]) -> float | None:
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return None
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return round(wins / (len(pos) * len(neg)), 4)


def bbox_iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0
def load_verified_manifest(split: str, manifest_path: Path = MANIFEST, lock_path: Path = LOCK_FILE) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    recomputed = sha256_bytes("\n".join(canonical_item(i) for i in manifest["items"]).encode("utf-8"))
    if recomputed != manifest.get("dataset_sha256"):
        raise RuntimeError("manifest dataset_sha256 mismatch; rebuild manifest")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    current_locked = {i["item_id"]: item_hash(i) for i in manifest["items"] if i["split"] == "locked_eval"}
    if current_locked != lock.get("items"):
        raise RuntimeError("locked_eval hashes differ from lock; refusing to evaluate")
    items = manifest["items"] if split == "all" else [i for i in manifest["items"] if i["split"] == split]
    return manifest, items


def timed_run(fn, items: list[dict[str, Any]]) -> tuple[list[Any], dict[str, Any], list[str]]:
    results: list[Any] = []
    latencies: list[float] = []
    errors: list[str] = []
    tracemalloc.start()
    cpu0 = time.process_time()
    wall0 = time.perf_counter()
    for item in items:
        t0 = time.perf_counter()
        try:
            results.append(fn(item))
        except Exception as exc:  # per-item failure is recorded, never hidden
            errors.append(f"{item.get('item_id')}: {type(exc).__name__}: {exc}")
            results.append(None)
        latencies.append((time.perf_counter() - t0) * 1000.0)
    wall = (time.perf_counter() - wall0) * 1000.0
    cpu = time.process_time() - cpu0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    perf = {"items": len(items), "wall_ms": round(wall, 3), "cpu_ms": round(cpu * 1000.0, 3),
            "p50_ms": percentile(latencies, 0.50), "p95_ms": percentile(latencies, 0.95),
            "max_ms": round(max(latencies), 3) if latencies else 0.0,
            "peak_python_alloc_bytes": peak}
    return results, perf, errors
def _breakdown(rows: list[dict[str, Any]], key: str, labels: list[bool], preds: list[bool]) -> dict[str, Any]:
    grouped: dict[str, tuple[list[bool], list[bool]]] = defaultdict(lambda: ([], []))
    for row, y, p in zip(rows, labels, preds):
        value = str(row.get(key) or "unknown")
        grouped[value][0].append(y)
        grouped[value][1].append(p)
    return {k: binary_metrics(v[0], v[1]) for k, v in sorted(grouped.items())}


def eval_messages(items: list[dict[str, Any]]) -> dict[str, Any]:
    from app.domain.checks import CheckKind, CheckRequest
    from app.domain.decisions import RiskBand
    from app.services.risk_core import evaluate_risk_core

    def predict(item: dict[str, Any]) -> bool:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text=item["text"]))
        return rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}

    preds_raw, perf, errors = timed_run(predict, items)
    preds = [bool(p) for p in preds_raw]
    labels = [i.get("label") == "scam" for i in items]
    report = {"track": "messages", "detector": f"backend risk_core {getattr(evaluate_risk_core, '__module__', '')}",
              "metrics": binary_metrics(labels, preds), "performance": perf, "errors": errors,
              "by_language": _breakdown(items, "language", labels, preds),
              "by_category": _breakdown(items, "category", labels, preds),
              "missed_scams": [i["item_id"] for i, y, p in zip(items, labels, preds) if y and not p],
              "false_positives": [i["item_id"] for i, y, p in zip(items, labels, preds) if not y and p]}
    return report
def eval_urls(items: list[dict[str, Any]]) -> dict[str, Any]:
    from app.domain.checks import CheckKind, CheckRequest
    from app.domain.decisions import RiskBand
    from app.services.risk_core import evaluate_risk_core

    def predict(item: dict[str, Any]) -> bool:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=item["url"]))
        return rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}

    preds_raw, perf, errors = timed_run(predict, items)
    preds = [bool(p) for p in preds_raw]
    labels = [i.get("label") == "malicious" for i in items]
    temporal = _breakdown(items, "first_seen", labels, preds)
    report = {"track": "urls", "detector": "risk_core_url_rules", "metrics": binary_metrics(labels, preds),
              "performance": perf, "errors": errors,
              "by_category": _breakdown(items, "category", labels, preds), "temporal_by_first_seen": temporal,
              "missed_malicious": [i["item_id"] for i, y, p in zip(items, labels, preds) if y and not p],
              "false_positives": [i["item_id"] for i, y, p in zip(items, labels, preds) if not y and p]}
    return report
def eval_websites_mock(items: list[dict[str, Any]]) -> dict[str, Any]:
    from app.worker.link_analyzer import Response, analyze_url, validate_shape

    def check(item: dict[str, Any]) -> dict[str, Any]:
        body = (CORPUS_ROOT.parent / item["html_path"]).read_bytes()
        target = validate_shape(item["url"])

        def resolver(host: str, port: int) -> str:
            return "93.184.216.34"

        def transport(t: Any, ip: str, timeout: float, max_bytes: int) -> Response:
            if t.host != target.host:
                raise AssertionError("mocked transport received unexpected host")
            return Response(200, {"content-type": "text/html; charset=utf-8"}, body)

        return analyze_url(item["url"], resolver=resolver, transport=transport, timeout=1.0)

    results, perf, errors = timed_run(check, items)
    title_matches = sum(1 for item, r in zip(items, results) if r and r.get("title") == item["expected_title"])
    password_matches = sum(1 for item, r in zip(items, results) if r and bool(r.get("has_password_form")) == bool(item["expected_password_form"]))
    return {"track": "websites", "detector_available": False,
            "status": "corpus_ready_detector_pending_phase2_no_accuracy_claimed",
            "metrics": None, "mock_network": "resolver+transport injected; zero live HTTP",
            "mock_analyzer_sanity": {"title_matches": title_matches, "password_form_matches": password_matches,
                                      "items": len(items), "signals_counts": {
                                          "password_form": sum(1 for r in results if r and r.get("has_password_form"))}},
            "performance": perf, "errors": errors}
def load_predictions(path: Path | None) -> dict[str, dict[str, Any]]:
    preds: dict[str, dict[str, Any]] = {}
    if path is None or not path.exists():
        return preds
    files = sorted(path.glob("*.jsonl")) if path.is_dir() else [path]
    for file in files:
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                preds[str(row["item_id"])] = row
    return preds


def _mask_bbox(path: str) -> list[float] | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            g = im.convert("L")
            box = g.getbbox()
            return list(box) if box else None
    except Exception:
        return None


def _localization(items: list[dict[str, Any]], preds: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    ious: list[float] = []
    for item in items:
        if not item.get("ground_truth", {}).get("is_manipulated") and not item.get("manipulation_bbox"):
            continue
        pred = preds.get(item["item_id"], {})
        gt_box = item.get("manipulation_bbox")
        if not gt_box and item.get("mask_path"):
            gt_box = _mask_bbox(str(CORPUS_ROOT.parent / item["mask_path"]))
        pred_box = pred.get("predicted_bbox")
        if not pred_box and pred.get("predicted_mask_path"):
            pred_box = _mask_bbox(str(CORPUS_ROOT.parent / pred["predicted_mask_path"]))
        if gt_box and pred_box:
            ious.append(bbox_iou([float(x) for x in gt_box[:4]], [float(x) for x in pred_box[:4]]))
    if not ious:
        return None
    return {"evaluated": len(ious), "localization_accuracy_iou50": round(sum(1 for v in ious if v >= 0.5) / len(ious), 4),
            "mean_iou": round(sum(ious) / len(ious), 4)}


def eval_images(items: list[dict[str, Any]], preds: dict[str, dict[str, Any]]) -> dict[str, Any]:
    scored = [(str(preds[i["item_id"]]["ai_score"]), bool(i["ground_truth"]["ai_generated"])) for i in items
              if i["item_id"] in preds and preds[i["item_id"]].get("ai_score") is not None]
    scores = [s for s, _ in scored]
    labels = [y for _, y in scored]
    ai_auc = auroc([float(s) for s in scores], labels) if scored else None
    local = _localization(items, preds)
    return {"track": "images", "detector_available": bool(scored or local),
            "status": "evaluated_from_predictions" if (scored or local) else "corpus_ready_detector_pending_phase4_no_accuracy_claimed",
            "image_level_ai_detection": {"auroc": ai_auc, "scored_items": len(scored),
                                         "positive": sum(labels), "negative": len(labels) - sum(labels)} if scored else None,
            "localized_manipulation_detection": local,
            "note": "AI detection and localized manipulation are separate metrics."}
def _norm_field(value: Any) -> str:
    return canonical_text(str(value or "")).replace(",", "")


def _field_accuracy(items: list[dict[str, Any]], preds: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    receipt_exact = [0, 0]
    for item in items:
        pred = preds.get(item["item_id"])
        if pred is None:
            continue
        expected = item.get("ground_truth", {}).get("expected_fields") or {}
        predicted = pred.get("predicted_fields")
        if not expected or not isinstance(predicted, dict):
            continue
        all_ok = True
        for field, value in expected.items():
            ok = _norm_field(value) == _norm_field(predicted.get(field))
            totals[field][0] += int(ok)
            totals[field][1] += 1
            all_ok = all_ok and ok
        receipt_exact[0] += int(all_ok)
        receipt_exact[1] += 1
    if not receipt_exact[1]:
        return None
    return {"receipts": receipt_exact[1], "exact_receipt_match": round(receipt_exact[0] / receipt_exact[1], 4),
            "field_accuracy": {f: round(c / n, 4) for f, (c, n) in sorted(totals.items()) if n}}


def eval_payments(items: list[dict[str, Any]], preds: dict[str, dict[str, Any]]) -> dict[str, Any]:
    field_metrics = _field_accuracy(items, preds)
    local = _localization(items, preds)
    auth_labels: list[bool] = []
    auth_preds: list[bool] = []
    for item in items:
        pred = preds.get(item["item_id"])
        if pred is None or pred.get("predicted_authenticity") is None:
            continue
        gt = item["ground_truth"]["payment_authenticity"]
        pa = str(pred["predicted_authenticity"])
        auth_labels.append(gt != "authentic_original")
        auth_preds.append(pa != "authentic_original")
    auth = binary_metrics(auth_labels, auth_preds) if auth_labels else None
    return {"track": "payment_screenshots",
            "detector_available": bool(field_metrics or local or auth),
            "status": "evaluated_from_predictions" if (field_metrics or local or auth) else "corpus_ready_detector_pending_phase4_no_accuracy_claimed",
            "field_extraction": field_metrics, "localized_manipulation_detection": local,
            "authenticity_verification_non_original": auth,
            "note": "Expected verification status is not_verified for synthetic proofs; authenticity is corpus ground truth, not a real payment-network query."}
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["locked_eval", "validation", "train", "all"], default="locked_eval")
    ap.add_argument("--predictions", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=REPORTS_DIR)
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    ap.add_argument("--lock", type=Path, default=LOCK_FILE)
    ap.add_argument("--gate", action="store_true", help="fail on evaluation errors or missed W0 recall/FPR targets")
    args = ap.parse_args(argv)
    manifest, items = load_verified_manifest(args.split, args.manifest, args.lock)
    preds = load_predictions(args.predictions)
    by_track: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        by_track[item["track"]].append(item)
    reports = {
        "messages": eval_messages(by_track["messages"]),
        "urls": eval_urls(by_track["urls"]),
        "websites": eval_websites_mock(by_track["websites"]),
        "images": eval_images(by_track["images"], preds),
        "payment_screenshots": eval_payments(by_track["payment_screenshots"], preds),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"split": args.split, "dataset_sha256": manifest["dataset_sha256"],
            "locked_digest": json.loads(args.lock.read_text(encoding="utf-8"))["locked_digest"],
            "item_count": len(items), "predictions_supplied": bool(preds)}
    for name, rep in reports.items():
        (args.out_dir / f"{name}.json").write_text(json.dumps({**meta, **rep}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    msg_m = reports["messages"]["metrics"]
    url_m = reports["urls"]["metrics"]
    gate = {"message_recall_ge_0.97": msg_m["recall"] >= 0.97, "message_fpr_le_0.02": msg_m["fpr"] <= 0.02,
            "url_recall_ge_0.97": url_m["recall"] >= 0.97, "url_fpr_le_0.02": url_m["fpr"] <= 0.02}
    errors = {t: r.get("errors", []) for t, r in reports.items() if r.get("errors")}
    integrated = {**meta, "reports": {t: {"status": r.get("status", "evaluated"), "metrics": r.get("metrics")} for t, r in reports.items()},
                  "availability": {t: bool(r.get("detector_available", t in {"messages", "urls"})) for t, r in reports.items()},
                  "regression_gate_targets": gate, "errors": errors, "all_targets_met": all(gate.values()) and not errors}
    (args.out_dir / "integrated.json").write_text(json.dumps(integrated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"split": args.split, "item_count": len(items), "messages": msg_m, "urls": url_m,
                      "all_targets_met": integrated["all_targets_met"], "errors": sum(len(v) for v in errors.values())}, indent=2))
    if args.gate and (errors or sum(len(v) for v in errors.values())):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
