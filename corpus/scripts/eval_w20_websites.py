"""Score frozen W20 Phase-2 website lock using actual analyzer + async-result application.
Mocked resolver/transport; zero live network; lock is verified before scoring.
"""
from __future__ import annotations
import hashlib, json, sys, time
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from app.domain.checks import CheckKind, CheckRequest  # noqa: E402
from app.domain.decisions import RiskBand  # noqa: E402
from app.services.risk_core import evaluate_risk_core  # noqa: E402
from app.services.deep_analysis import apply_job_result  # noqa: E402
from app.worker.link_analyzer import Response, analyze_url  # noqa: E402
from urllib.parse import urlsplit  # noqa: E402
from evaluate_corpus import binary_metrics  # noqa: E402
W20 = ROOT / "corpus" / "w20"
def load_verified():
    rows = [json.loads(x) for x in (W20 / "ground_truth" / "websites.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    lock = json.loads((W20 / "locked_eval.sha256.json").read_text(encoding="utf-8"))
    canon = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    digest = hashlib.sha256("\n".join(canon).encode("utf-8")).hexdigest()
    if digest != lock.get("locked_digest"):
        raise RuntimeError("W20 locked digest mismatch")
    if {r["item_id"]: hashlib.sha256(c.encode()).hexdigest() for r, c in zip(rows, canon)} != lock.get("items"):
        raise RuntimeError("W20 locked item hashes mismatch")
    return rows, lock


def score_item(item: dict) -> dict:
    html_path = ROOT / item["html_path"]
    if html_path.exists():
        body = html_path.read_bytes()
    else:
        import pyarrow.parquet as pq
        body = b""
        for batch in pq.ParquetFile(ROOT / "corpus" / "raw" / "v19" / "phreshphish" / "test-000.parquet").iter_batches(batch_size=64, columns=["sha256", "html"]):
            for r in batch.to_pylist():
                if str(r.get("sha256") or "") == item["row_sha256"]:
                    body = str(r.get("html") or "").encode("utf-8"); break
            if body:
                break
        if not body:
            raise FileNotFoundError(item["html_path"])
    expected_host = (urlsplit(item["url"]).hostname or "").rstrip(".").lower()
    def resolver(host: str, port: int) -> str:
        return "93.184.216.34"
    def transport(t, ip: str, timeout: float, max_bytes: int) -> Response:
        if t.host != expected_host:
            raise AssertionError("mock transport host mismatch")
        return Response(200, {"content-type": "text/html; charset=utf-8"}, body[:max_bytes])
    result = analyze_url(item["url"], resolver=resolver, transport=transport, timeout=1.0)
    base = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=item["url"]))
    if base.pending_jobs:
        base = base.model_copy(update={"pending_jobs": []})
    rec = apply_job_result(base, result)
    return {"record": rec, "result": result}


def main() -> int:
    rows, lock = load_verified()
    labels: list[bool] = []; preds: list[bool] = []; items_out = []; errors = []; lat = []
    for item in rows:
        t0 = time.perf_counter()
        try:
            scored = score_item(item)
        except Exception as exc:
            errors.append(f"{item['item_id']}: {type(exc).__name__}: {exc}")
            labels.append(item["label"] == "malicious"); preds.append(False); lat.append((time.perf_counter() - t0) * 1000); continue
        rec = scored["record"]; result = scored["result"]
        pred = rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
        labels.append(item["label"] == "malicious"); preds.append(pred)
        lat.append((time.perf_counter() - t0) * 1000)
        site = result.get("website_intel") or {}
        items_out.append({"item_id": item["item_id"], "label": item["label"], "predicted": pred,
                          "risk_band": rec.risk_band.value, "url": item["url"],
                          "reason_codes": [r.code.value for r in rec.reasons],
                          "findings": [{"code": f.code.value, "layer": f.layer, "confidence": f.confidence,
                                        "evidence_ref": f.evidence_ref, "explanation": f.explanation,
                                        "provenance": f.provenance} for f in rec.findings],
                          "website_signals": site.get("signals", [])})
    metrics = binary_metrics(labels, preds)
    by_label = {}
    for lab in ("malicious", "benign"):
        idx = [i for i, r in enumerate(rows) if r["label"] == lab]
        by_label[lab] = {"n": len(idx), "predicted_positive": sum(preds[i] for i in idx),
                         "missed": sum(not preds[i] for i in idx) if lab == "malicious" else None,
                         "false_positives": sum(preds[i] for i in idx) if lab == "benign" else None}
    signal_counts = Counter(c for x in items_out for c in x["reason_codes"])
    site_signal_counts = Counter(c for x in items_out for c in x["website_signals"])
    lat_sorted = sorted(lat)
    out = {"split": "locked_eval", "locked_digest": lock["locked_digest"], "manifest_sha256": None,
           "item_count": len(rows), "detector": "isolated link/website worker + apply_job_result (mock HTTP transport)",
           "metrics": metrics, "separate_class_report": by_label,
           "reason_counts": dict(signal_counts.most_common()), "website_signal_counts": dict(site_signal_counts.most_common()),
           "errors": errors, "items": items_out,
           "latency_ms": {"p50": round(lat_sorted[len(lat_sorted)//2], 3), "max": round(max(lat_sorted), 3)},
           "note": "W20 locked set frozen before running this evaluator; no live network."}
    rep = W20 / "reports"; rep.mkdir(parents=True, exist_ok=True)
    (rep / "locked_eval.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    summary = {k: out[k] for k in ("split", "locked_digest", "item_count", "metrics", "separate_class_report", "reason_counts", "errors")}
    (rep / "locked_eval_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
