"""W22 website evaluation: dev or frozen locked set; mocked static transport, optional real browser subset."""
from __future__ import annotations
import argparse, hashlib, json, sys, time
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from app.domain.checks import CheckKind, CheckRequest
from app.domain.decisions import RiskBand
from app.services.risk_core import evaluate_risk_core
from app.services.deep_analysis import apply_job_result
from app.worker.link_analyzer import Response, analyze_url
from evaluate_corpus import binary_metrics
W22 = ROOT / "corpus" / "w22"
PARQUET = ROOT / "corpus" / "raw" / "v19" / "phreshphish" / "test-000.parquet"
HTML_CACHE: dict[str, bytes] = {}
def load_rows(split: str) -> tuple[list[dict], str | None]:
    if split == "locked":
        rows = [json.loads(x) for x in (W22 / "locked" / "websites.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        lock = json.loads((W22 / "locked_eval.sha256.json").read_text(encoding="utf-8"))
        canon = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
        digest = hashlib.sha256("\n".join(canon).encode("utf-8")).hexdigest()
        assert digest == lock["locked_digest"], "W22 locked digest mismatch"
        assert {r["item_id"]: hashlib.sha256(c.encode()).hexdigest() for r, c in zip(rows, canon)} == lock["items"]
        return rows, digest
    dev_file = W22 / "dev" / "websites.jsonl"
    if dev_file.is_file():
        rows = [json.loads(x) for x in dev_file.read_text(encoding="utf-8").splitlines() if x.strip()]
        return rows, None
    norm = [json.loads(x) for x in (ROOT / "corpus" / "v19" / "normalized" / "phreshphish_websites.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    for i, r in enumerate(norm):
        r.setdefault("item_id", "w22devreal_" + str(i).zfill(3)); r["split"] = "dev"; r["track"] = "websites"
        r.setdefault("expected_categories", []); r.setdefault("hard_negative", False); r.setdefault("dynamic_subset", False); r.setdefault("simulate", "")
    cur = [json.loads(x) for x in (W22 / "dev" / "curated.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return norm + cur, None


def load_html(row: dict) -> bytes:
    hp = row.get("html_path")
    if hp and (ROOT / hp).is_file():
        return (ROOT / hp).read_bytes()
    key = str(row.get("row_sha256") or row.get("source_sha256") or "")
    if not HTML_CACHE:
        import pyarrow.parquet as pq
        for batch in pq.ParquetFile(PARQUET).iter_batches(batch_size=64, columns=["sha256", "html"]):
            for r in batch.to_pylist():
                h = str(r.get("sha256") or "")
                if h: HTML_CACHE[h] = str(r.get("html") or "").encode("utf-8")
    if key in HTML_CACHE:
        return HTML_CACHE[key]
    raise FileNotFoundError(row["item_id"])
def base_decision(url: str):
    base = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=url))
    return base.model_copy(update={"pending_jobs": []}) if base.pending_jobs else base


def score_row(row: dict, body: bytes, site_override: dict | None = None):
    from urllib.parse import urlsplit
    if row.get("simulate") == "unavailable":
        base = base_decision(row["url"])
        return apply_job_result(base, {"valid": True, "ok": False, "error": "simulated_unavailable"}), {}
    if site_override is not None:
        base = base_decision(row["url"])
        result = {"valid": True, "ok": True, "error": None, "final_url": row["url"], "status_code": 200,
                  "redirect_count": 0, "redirect_chain": [], "used_http": row["url"].startswith("http://"),
                  "ip_literal": False, "punycode": False, "has_password_form": site_override.get("credential_fields", 0) > 0,
                  "website_intel": site_override}
        rec = apply_job_result(base, result)
        return rec, result
    expected_host = (urlsplit(row["url"]).hostname or "").rstrip(".").lower()
    def resolver(host: str, port: int) -> str: return "93.184.216.34"
    def transport(t, ip: str, timeout: float, max_bytes: int) -> Response:
        if t.host != expected_host: raise AssertionError("mock transport host mismatch")
        return Response(200, {"content-type": "text/html; charset=utf-8"}, body[:max_bytes])
    result = analyze_url(row["url"], resolver=resolver, transport=transport, timeout=1.0)
    rec = apply_job_result(base_decision(row["url"]), result)
    return rec, result
def category_metrics(rows: list[dict], preds_by_id: dict[str, list[str]]) -> dict:
    cats = sorted({c for r in rows for c in r.get("expected_categories", [])})
    out = {}
    for cat in cats:
        tp = fp = fn = tn = 0
        for r in rows:
            exp = cat in r.get("expected_categories", []); pred = cat in preds_by_id.get(r["item_id"], [])
            if exp and pred: tp += 1
            elif pred and not exp: fp += 1
            elif exp and not pred: fn += 1
            else: tn += 1
        p = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * rc / (p + rc) if p + rc else 0.0
        fpr = fp / (fp + tn) if fp + tn else 0.0
        out[cat] = {"labeled": tp + fn, "evaluated": len(rows), "n": tp + fn, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                    "precision": round(p, 4), "recall": round(rc, 4), "f1": round(f1, 4), "fpr": round(fpr, 4),
                    "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "rows_expected": "positive|negative", "cols_predicted": "positive|negative"}}
    return out


FAMILY_CATS = {
    "phishing": {"financial_phishing", "credential_harvesting", "otp_harvesting", "brand_impersonation"},
    "financial_fraud": {"payment_investment_scam"},
    "malware": {"malware_distribution"},
    "spam_or_promotional": {"spam_seo", "unwanted_promotional"},
    "redirect_or_compromise": {"malicious_redirect", "compromised_website"},
    "benign": {"benign"},
    "unknown": {"unknown"},
}

def family_metrics(rows: list[dict], preds_by_id: dict[str, list[str]]) -> dict:
    out = {}
    for fam, cats in FAMILY_CATS.items():
        tp = fp = fn = tn = 0
        for r in rows:
            exp = bool(set(r.get("expected_categories", [])) & cats)
            pred = bool(set(preds_by_id.get(r["item_id"], [])) & cats)
            if exp and pred: tp += 1
            elif pred and not exp: fp += 1
            elif exp and not pred: fn += 1
            else: tn += 1
        p = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * rc / (p + rc) if p + rc else 0.0
        out[fam] = {"labeled_positive": tp + fn, "evaluated": len(rows), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                    "precision": round(p, 4), "recall": round(rc, 4), "f1": round(f1, 4),
                    "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0}
    return out

def calibration(items: list[dict]) -> dict:
    bins = defaultdict(lambda: [0.0, 0, 0])
    total = 0
    for it in items:
        conf = float(it["confidence"]); y = 1.0 if it["label"] == "malicious" else 0.0
        idx = min(4, int(conf * 5))
        b = bins[idx]; b[0] += conf; b[1] += 1; b[2] += y
        total += abs(conf - y)
    out = {}; ece = 0.0; n_all = len(items) or 1
    for i in sorted(bins):
        s, n, pos = bins[i]
        out[f"{i/5:.1f}-{(i+1)/5:.1f}"] = {"n": n, "avg_confidence": round(s / n, 4), "positive_rate": round(pos / n, 4)}
        ece += (n / n_all) * abs(s / n - pos / n)
    return {"bins": out, "ece": round(ece, 4), "mean_abs_error": round(total / n_all, 4)}


def derived_confidence(rec) -> float:
    if rec.confidence is not None: return round(float(rec.confidence), 3)
    mx = max((f.confidence for f in rec.findings), default=0.0)
    if rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}: return round(mx, 3)
    return round(max(0.05, min(0.45, 1.0 - mx)) if mx else 0.08, 3)
def evaluate(rows: list[dict], split: str, mode: str, lock: str | None) -> dict:
    labels: list[bool] = []; preds: list[bool] = []; items = []; errors = []; lat = []; dyn_meta = []
    for row in rows:
        t0 = time.perf_counter()
        try:
            body = load_html(row); site_override = None; dyn = None
            if mode == "dynamic" and row.get("simulate") != "unavailable":
                from app.services.browser_dynamic import analyze_dynamic, merge_site_intel
                from app.worker.website_intel import analyze_website
                dyn = analyze_dynamic(row["url"], body.decode("utf-8", errors="replace"), timeout_s=10.0)
                dyn_meta.append({"item_id": row["item_id"], "status": dyn.get("status"), **{k: dyn["dynamic"].get(k) for k in
                    ("elapsed_ms", "egress_allowed", "egress_blocked", "rendered_bytes", "timed_out", "limit_hit", "error")}})
                if dyn.get("status") == "rendered":
                    static_site = analyze_website(row["url"], row["url"], body.decode("utf-8", errors="replace"))
                    site_override = merge_site_intel(static_site, dyn.get("website_intel"))
                else:
                    site_override = None
            rec, result = score_row(row, body, site_override)
            pred = rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
            pred_cats = [c.category.value for c in rec.threat_classifications]
            labels.append(row["label"] == "malicious"); preds.append(pred)
            lat.append((time.perf_counter() - t0) * 1000)
            site = (result.get("website_intel") if isinstance(result, dict) else None) or {}
            items.append({"item_id": row["item_id"], "source_id": row.get("source_id"), "label": row["label"],
                          "source_label": row.get("source_label"), "hard_negative": bool(row.get("hard_negative")),
                          "expected_categories": row.get("expected_categories", []),
                          "dynamic_subset": bool(row.get("dynamic_subset")), "predicted": pred,
                          "risk_band": rec.risk_band.value, "confidence": derived_confidence(rec),
                          "predicted_categories": pred_cats, "url": row["url"],
                          "reason_codes": [r.code.value for r in rec.reasons],
                          "findings": [{"code": f.code.value, "confidence": f.confidence, "evidence_ref": f.evidence_ref,
                                        "explanation": f.explanation, "layer": f.layer, "provenance": f.provenance} for f in rec.findings],
                          "classifications": [c.model_dump(mode="json") for c in rec.threat_classifications],
                          "website_signals": site.get("signals", []), "dynamic_ran": bool(dyn and dyn.get("status") == "rendered")})
        except Exception as exc:
            errors.append(f"{row['item_id']}: {type(exc).__name__}: {exc}")
            labels.append(row["label"] == "malicious"); preds.append(False); lat.append((time.perf_counter() - t0) * 1000)
            items.append({"item_id": row["item_id"], "source_id": row.get("source_id"), "label": row["label"],
                          "source_label": row.get("source_label"), "hard_negative": bool(row.get("hard_negative")),
                          "expected_categories": row.get("expected_categories", []), "dynamic_subset": bool(row.get("dynamic_subset")),
                          "predicted": False, "risk_band": "error", "confidence": 0.08, "predicted_categories": ["unknown"],
                          "url": row["url"], "reason_codes": ["evaluator_error"], "findings": [], "classifications": [],
                          "website_signals": [], "dynamic_ran": False})
    metrics_all = binary_metrics(labels, preds)
    real_idx = [i for i, it in enumerate(items) if it.get("source_id") == "phreshphish"]
    cur_idx = [i for i, it in enumerate(items) if it.get("source_id") == "w22_curated_fixtures"]
    real_metrics = binary_metrics([labels[i] for i in real_idx], [preds[i] for i in real_idx]) if real_idx else None
    curated_metrics = binary_metrics([labels[i] for i in cur_idx], [preds[i] for i in cur_idx]) if cur_idx else None
    hard = [it for it in items if it["hard_negative"]]
    hard_fp = [it["item_id"] for it in hard if it["predicted"]]
    curated_items = [it for it in items if it.get("source_id") == "w22_curated_fixtures" and it.get("expected_categories")]
    pred_map = {it["item_id"]: it["predicted_categories"] for it in items}
    cat_m = category_metrics(curated_items, pred_map)
    fam_m = family_metrics(curated_items, pred_map)
    dist = Counter(c for it in items for c in it["predicted_categories"])
    lat_sorted = sorted(lat)
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95))] if lat_sorted else 0.0
    out = {"split": split, "mode": mode, "locked_digest": lock, "item_count": len(rows),
           "detector": "isolated static website worker + taxonomy" if mode == "static" else "isolated browser_worker (Edge headless replay/proxy) + static render parse + taxonomy",
           "metrics": metrics_all, "real_metrics": real_metrics, "curated_binary_metrics": curated_metrics,
           "per_category": cat_m, "family_metrics": fam_m, "hard_negatives": {"n": len(hard), "predicted_positive": len(hard_fp), "fpr": round(len(hard_fp) / len(hard), 4) if hard else 0.0, "false_positives": hard_fp},
           "classification_distribution": dict(dist.most_common()), "calibration": calibration(items),
           "errors": errors, "items": items,
           "latency_ms": {"p50": round(lat_sorted[len(lat_sorted)//2], 3) if lat_sorted else 0.0, "p95": round(p95, 3), "max": round(max(lat_sorted), 3) if lat_sorted else 0.0, "total": round(sum(lat), 3)},
           "dynamic_resources": dyn_meta,
           "note": "No locked-set tuning. Mock HTTP transport for static analysis; dynamic only in explicit dynamic mode."}
    return out
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "locked"], default="dev")
    ap.add_argument("--mode", choices=["static", "dynamic"], default="static")
    ap.add_argument("--only-curated", action="store_true")
    ap.add_argument("--dynamic-subset", action="store_true")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    rows, lock = load_rows(args.split)
    if args.only_curated:
        rows = [r for r in rows if r.get("source_id") == "w22_curated_fixtures"]
    if args.dynamic_subset:
        rows = [r for r in rows if r.get("source_id") == "w22_curated_fixtures" or r.get("dynamic_subset")]
    out = evaluate(rows, args.split, args.mode, lock)
    out["only_curated"] = args.only_curated
    out["dynamic_subset_only"] = args.dynamic_subset
    rep = W22 / "reports"; rep.mkdir(parents=True, exist_ok=True)
    tag = args.tag or f"{args.split}_{args.mode}" + ("_curated" if args.only_curated else "")
    (rep / f"{tag}.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    keys = ("split", "mode", "locked_digest", "item_count", "only_curated", "dynamic_subset_only", "metrics", "real_metrics", "curated_binary_metrics",
            "per_category", "family_metrics", "hard_negatives", "classification_distribution", "calibration", "latency_ms", "errors")
    summary = {k: out[k] for k in keys}
    if out["dynamic_resources"]:
        rs = out["dynamic_resources"]; summary["dynamic_resources"] = {"n": len(rs), "statuses": dict(Counter(str(r.get("status")) for r in rs)),
            "total_rendered_bytes": sum(int(r.get("rendered_bytes") or 0) for r in rs),
            "total_egress_blocked": sum(int(r.get("egress_blocked") or 0) for r in rs)}
    (rep / f"{tag}_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2)[:12000]); return 0


if __name__ == "__main__":
    raise SystemExit(main())
