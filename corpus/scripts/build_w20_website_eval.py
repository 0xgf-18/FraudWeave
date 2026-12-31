"""Build fresh W20 Phase-2 locked website evaluation set from unused PhreshPhish rows.
Run once; writes raw HTML under gitignored corpus/raw/w20 and commits derived locked GT.
"""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl  # noqa: E402
RAW = ROOT / "corpus" / "raw" / "w20" / "websites"
OUT = ROOT / "corpus" / "w20"; GT = OUT / "ground_truth"
SKIP_DEV = 120; TAKE = 160; RETRIEVED = "2026-12-31"
def main() -> int:
    import pyarrow.parquet as pq
    from ingest_w19 import extract_web, RAW as V19_RAW
    source = V19_RAW / "phreshphish" / "test-000.parquet"
    if not source.exists():
        raise SystemExit("missing cached PhreshPhish parquet; run ingest_w19 first")
    RAW.mkdir(parents=True, exist_ok=True); GT.mkdir(parents=True, exist_ok=True)
    rows = []; seen = 0; used = 0
    pf = pq.ParquetFile(source)
    for batch in pf.iter_batches(batch_size=40, columns=["sha256", "url", "html", "label", "target", "date", "lang"]):
        for r in batch.to_pylist():
            if used >= TAKE:
                break
            if seen < SKIP_DEV:
                seen += 1; continue
            seen += 1
            lab = str(r.get("label") or "").lower()
            if lab not in ("phish", "benign"):
                continue
            base = {"source_id": "phreshphish", "dataset_version": "v1.0.1", "source_label": lab,
                    "label": "malicious" if lab == "phish" else "benign",
                    "category": "phishing" if lab == "phish" else "benign_web",
                    "target_brand": str(r.get("target") or ""), "source_timestamp": str(r.get("date") or ""),
                    "language": str(r.get("lang") or ""), "row_sha256": str(r.get("sha256") or ""),
                    "url": str(r.get("url") or ""), "html": str(r.get("html") or ""),
                    "license": "CC BY 4.0; anti-phishing research terms; commercial-use rights must be verified before commercial deployment",
                    "provenance": f"phreshphish/phreshphish v1.0.1 test-000 row+{seen-1} :: sha256={r.get('sha256')}"}
            rec = extract_web(base, RAW)
            rec.update({"track": "websites", "split": "locked_eval",
                        "item_id": "w20web_" + hashlib.sha256((rec.get("url", "") + str(rec.get("html_sha256", ""))).encode()).hexdigest()[:14],
                        "group_id": "w20web:" + str(rec.get("host_group", ""))})
            rows.append(rec); used += 1
        if used >= TAKE:
            break
    write_jsonl(GT / "websites.jsonl", rows)
    canon = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    digest = hashlib.sha256("\n".join(canon).encode("utf-8")).hexdigest()
    lock = {"locked_digest": digest, "item_count": len(rows),
            "items": {r["item_id"]: hashlib.sha256(c.encode("utf-8")).hexdigest() for r, c in zip(rows, canon)},
            "source": "PhreshPhish v1.0.1 test-000 rows 120..279 (unused by W19/dev)", "frozen_before_scoring": True}
    (OUT / "locked_eval.sha256.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"items": len(rows), "locked_digest": digest}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
