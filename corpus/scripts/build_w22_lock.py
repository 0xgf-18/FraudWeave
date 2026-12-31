"""Freeze W22 independent locked evaluation set BEFORE scoring.
Fresh PhreshPhish rows 440..599 + fresh W22 curated fixtures.
"""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl
W22 = ROOT / "corpus" / "w22"; OUT = W22 / "locked"
SKIP = 440; TAKE = 160; DYNAMIC_REAL = 40

def main() -> int:
    curated = [json.loads(x) for x in (OUT / "curated.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    import pyarrow.parquet as pq
    src = ROOT / "corpus" / "raw" / "v19" / "phreshphish" / "test-000.parquet"
    real = []; seen = used = 0
    for batch in pq.ParquetFile(src).iter_batches(batch_size=40, columns=["sha256", "url", "label", "target", "date", "lang"]):
        for r in batch.to_pylist():
            if used >= TAKE: break
            if seen < SKIP:
                seen += 1; continue
            seen += 1
            lab = str(r.get("label") or "").lower()
            if lab not in ("phish", "benign"): continue
            h = str(r.get("sha256") or "")
            iid = "w22real_" + hashlib.sha256((h + str(r.get("url") or "")).encode()).hexdigest()[:14]
            real.append({"item_id": iid, "track": "websites", "split": "locked_eval", "source_id": "phreshphish",
                         "source_label": lab, "label": "malicious" if lab == "phish" else "benign",
                         "source_category": "phishing_unclassified" if lab == "phish" else "benign_web",
                         "target_brand": str(r.get("target") or ""), "source_timestamp": str(r.get("date") or ""),
                         "language": str(r.get("lang") or ""), "url": str(r.get("url") or ""), "row_sha256": h,
                         "expected_categories": [], "hard_negative": False, "dynamic_subset": False, "simulate": "",
                         "html_source": "corpus/raw/v19/phreshphish/test-000.parquet",
                         "license": "CC BY 4.0; anti-phishing research terms; commercial-use rights must be verified before commercial deployment",
                         "provenance": f"phreshphish/phreshphish v1.0.1 test-000 row+{seen-1} :: sha256={h}"})
            used += 1
        if used >= TAKE: break
    dyn_ids = {r["item_id"] for r in sorted(real, key=lambda x: hashlib.sha256(("w22-dynamic-" + x["item_id"]).encode()).hexdigest())[:DYNAMIC_REAL]}
    for r in real:
        if r["item_id"] in dyn_ids: r["dynamic_subset"] = True
    rows = curated + real
    write_jsonl(OUT / "websites.jsonl", rows)
    canon = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    digest = hashlib.sha256("\n".join(canon).encode("utf-8")).hexdigest()
    lock = {"locked_digest": digest, "item_count": len(rows), "curated_count": len(curated), "real_count": len(real),
            "dynamic_real_count": len(dyn_ids), "real_source": "PhreshPhish v1.0.1 test-000 rows 440..599 (unused by W19/W20/W21)",
            "items": {r["item_id"]: hashlib.sha256(c.encode()).hexdigest() for r, c in zip(rows, canon)},
            "frozen_before_scoring": True}
    (W22 / "locked_eval.sha256.json").write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"items": len(rows), "curated": len(curated), "real": len(real), "dynamic_real": len(dyn_ids), "locked_digest": digest}, sort_keys=True))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())