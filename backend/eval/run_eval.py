"""W3-4 accuracy harness for Risk Core v1 on the frozen evaluation set.

Usage: python eval/run_eval.py [--gate] [--out PATH]
No network, no paid APIs, deterministic.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.domain.checks import CheckRequest  # noqa: E402
from app.domain.decisions import DecisionStatus, RiskBand  # noqa: E402
from app.security.identifiers import HmacIdentifierService, HmacKeyring  # noqa: E402
from app.services.blocklist import BlocklistStore  # noqa: E402
from app.services.risk_core import RULESET_VERSION, evaluate_risk_core  # noqa: E402

DATASET = ROOT / "eval" / "scamstop_eval_v1.jsonl"
SEED = ROOT / "data" / "seed_intel.json"
TARGET_RECALL = 0.97
TARGET_FPR = 0.02


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> list[float]:
    if total == 0:
        return [0.0, 0.0]
    phat = successes / total
    denom = 1 + z * z / total
    centre = (phat + z * z / (2 * total)) / denom
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * total)) / total) / denom
    return [max(0.0, round(centre - margin, 4)), min(1.0, round(centre + margin, 4))]


def run() -> dict[str, Any]:
    keyring = HmacKeyring(keys={"eval": bytes(range(32))}, active_version="eval")
    identifiers = HmacIdentifierService(keyring, purpose="intel_blocklist")
    blocklist = BlocklistStore.from_seed(SEED, identifiers)
    items = [
        json.loads(line)
        for line in DATASET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    tp = fn = fp = tn = abstained = 0
    by_lang: dict[str, dict[str, int]] = {}
    by_kind: dict[str, dict[str, int]] = {}
    misses: list[dict[str, str]] = []
    false_positives: list[dict[str, str]] = []
    for item in items:
        is_message = item["kind"] == "message"
        request = CheckRequest(
            kind=item["kind"],
            text=item["text"] if is_message else None,
            url=None if is_message else item["text"],
        )
        record = evaluate_risk_core(request, blocklist=blocklist, identifiers=identifiers)
        flagged = record.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
        scam = item["label"] == "scam"
        lang = str(item["lang"])
        kind = str(item["kind"])
        for bucket, key in ((by_lang, lang), (by_kind, kind)):
            stats = bucket.setdefault(
                key, {"scam": 0, "benign": 0, "flagged_scam": 0, "flagged_benign": 0}
            )
            stats[item["label"]] += 1
            if flagged:
                stats["flagged_" + item["label"]] += 1
        if record.status is DecisionStatus.INCONCLUSIVE:
            abstained += 1
        if scam and flagged:
            tp += 1
        elif scam:
            fn += 1
            misses.append({"id": item["id"], "lang": lang, "band": record.risk_band.value})
        elif flagged:
            fp += 1
            false_positives.append({"id": item["id"], "lang": lang, "band": record.risk_band.value})
        else:
            tn += 1
    recall = tp / (tp + fn) if tp + fn else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    gate_pass = recall >= TARGET_RECALL and fpr <= TARGET_FPR
    return {
        "ruleset_version": RULESET_VERSION,
        "dataset": DATASET.name,
        "dataset_sha256": __import__("hashlib").sha256(DATASET.read_bytes()).hexdigest(),
        "n": len(items),
        "class_balance": {"scam": tp + fn, "benign": fp + tn},
        "confusion": {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "abstained": abstained},
        "metrics": {
            "recall": round(recall, 4),
            "recall_wilson_95ci": wilson_interval(tp, tp + fn),
            "false_positive_rate": round(fpr, 4),
            "fpr_wilson_95ci": wilson_interval(fp, fp + tn),
            "precision": round(precision, 4),
            "abstention_rate": round(abstained / len(items), 4) if items else 0.0,
            "calibration_error_ece": None,
            "calibration_note": (
                "rule-based output has no probability (confidence=null); "
                "ECE not applicable until calibrated model"
            ),
        },
        "by_language": by_lang,
        "by_kind": by_kind,
        "misses": misses,
        "false_positives": false_positives,
        "targets": {"recall_min": TARGET_RECALL, "fpr_max": TARGET_FPR},
        "gate_pass": gate_pass,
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
    print(text)
    if args.gate and not report["gate_pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
