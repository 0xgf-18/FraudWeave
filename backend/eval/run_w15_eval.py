"""W15-16 external test set + calibration/band-reliability harness.

Usage: python eval/run_w15_eval.py [--gate] [--out PATH]
Rules are frozen; thresholds were fixed before the first run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.domain.checks import CheckRequest  # noqa: E402
from app.security.identifiers import HmacIdentifierService, HmacKeyring  # noqa: E402
from app.services.blocklist import BlocklistStore  # noqa: E402
from app.services.risk_core import RULESET_VERSION, evaluate_risk_core  # noqa: E402
from eval.run_eval import DATASET as V1_DATASET  # noqa: E402
from eval.run_eval import run as run_w3_4  # noqa: E402
from eval.run_w5_eval import (  # noqa: E402
    ADVERSARIAL,
    INDEPENDENT,
    eval_corpus,  # noqa: E402
)
from eval.run_w5_eval import run as run_w5  # noqa: E402

EXTERNAL = ROOT / "eval" / "scamstop_external_w15.jsonl"
SEED = ROOT / "data" / "seed_intel.json"
TARGETS = {
    "external_n_min": 50,
    "external_recall_min": 0.90,
    "external_fpr_max": 0.10,
    "contradiction_violations_max": 0,
}
_CORPORA = {
    "external": EXTERNAL,
    "w5_independent": INDEPENDENT,
    "w5_adversarial": ADVERSARIAL,
    "v1_frozen": V1_DATASET,
}


def _read(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def band_reliability(blocklist: BlocklistStore, ids: HmacIdentifierService) -> dict[str, Any]:
    """Observed scam rate per emitted risk band across all frozen corpora."""
    tally: dict[str, dict[str, int]] = {}
    total_items = 0
    for corpus_name, path in _CORPORA.items():
        for item in _read(path):
            is_message = item["kind"] == "message"
            request = CheckRequest(
                kind=item["kind"],
                text=item["text"] if is_message else None,
                url=None if is_message else item["text"],
            )
            record = evaluate_risk_core(request, blocklist=blocklist, identifiers=ids)
            band = record.risk_band.value
            bucket = tally.setdefault(f"{corpus_name}:{band}", {"scam": 0, "benign": 0, "n": 0})
            bucket["n"] += 1
            bucket[item["label"]] += 1
            total_items += 1
    per_corpus: dict[str, Any] = {}
    for key, counts in sorted(tally.items()):
        corpus_name, band = key.split(":", 1)
        per_corpus.setdefault(corpus_name, {})[band] = {
            **counts,
            "observed_scam_rate": round(counts["scam"] / counts["n"], 4) if counts["n"] else None,
        }
    return {
        "n_scored": total_items,
        "by_corpus_and_band": per_corpus,
        "probability_calibration": {
            "ece": None,
            "brier": None,
            "note": (
                "Risk Core emits deterministic categorical bands, not a probability; "
                "ECE/Brier are not applicable. Table above reports observed scam rate "
                "per emitted band per corpus (reliability by band)."
            ),
        },
    }


def run() -> dict[str, Any]:
    keyring = HmacKeyring(keys={"eval": bytes(range(32))}, active_version="eval")
    ids = HmacIdentifierService(keyring, purpose="intel_blocklist")
    store = BlocklistStore.from_seed(SEED, ids)
    external = eval_corpus(EXTERNAL, store, ids)
    w5 = run_w5()
    w34 = run_w3_4()
    ext_m = external["metrics"]
    checks = {
        "external_n": external["n"] >= TARGETS["external_n_min"],
        "external_recall": ext_m["recall"] >= TARGETS["external_recall_min"],
        "external_fpr": ext_m["false_positive_rate"] <= TARGETS["external_fpr_max"],
        "external_no_contradictions": (
            len(external["consistency_violations"]) <= TARGETS["contradiction_violations_max"]
        ),
        "w5_generalization_gate": bool(w5["gate_pass"]),
        "w3_4_recall_fpr_gate": bool(w34["gate_pass"]),
    }
    return {
        "ruleset_version": RULESET_VERSION,
        "dataset": EXTERNAL.name,
        "dataset_sha256": hashlib.sha256(EXTERNAL.read_bytes()).hexdigest(),
        "targets": TARGETS,
        "checks": checks,
        "gate_pass": all(checks.values()),
        "external": external,
        "calibration": band_reliability(store, ids),
        "regression": {
            "w3_4_gate_pass": bool(w34["gate_pass"]),
            "w5_gate_pass": bool(w5["gate_pass"]),
            "w5_checks": w5["checks"],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = run()
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    if args.gate:
        print(json.dumps({"gate_pass": report["gate_pass"], "checks": report["checks"]}, indent=2))
    else:
        print(text)
    return 0 if (report["gate_pass"] or not args.gate) else 1


if __name__ == "__main__":
    raise SystemExit(main())
