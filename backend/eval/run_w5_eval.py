"""W5 generalization + adversarial evaluation harness.

Usage: python eval/run_w5_eval.py [--gate] [--out PATH]
Reads frozen corpora, never mutates rules or datasets.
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
from app.domain.decisions import DecisionStatus, RiskBand  # noqa: E402
from app.security.identifiers import HmacIdentifierService, HmacKeyring  # noqa: E402
from app.services.blocklist import BlocklistStore  # noqa: E402
from app.services.risk_core import RULESET_VERSION, evaluate_risk_core  # noqa: E402
from app.services.rule_diagnostics import (  # noqa: E402
    contradiction_codes,
    overlap_report,
    rule_catalog,
)
from eval.run_eval import wilson_interval  # noqa: E402

INDEPENDENT = ROOT / "eval" / "scamstop_eval_w5_independent.jsonl"
ADVERSARIAL = ROOT / "eval" / "scamstop_adversarial_w5.jsonl"
SEED = ROOT / "data" / "seed_intel.json"
TARGETS = {
    "independent_recall_min": 0.90,
    "independent_fpr_max": 0.10,
    "adversarial_accuracy_min": 0.95,
    "contradiction_violations_max": 0,
}
FLAGGED = {RiskBand.SUSPICIOUS, RiskBand.HIGH}


def _empty_conf() -> dict[str, int]:
    return {"tp": 0, "fn": 0, "fp": 0, "tn": 0}


def eval_corpus(
    path: Path, blocklist: BlocklistStore, ids: HmacIdentifierService
) -> dict[str, Any]:
    lines = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    conf = _empty_conf()
    by_lang: dict[str, dict[str, int]] = {}
    by_kind: dict[str, dict[str, int]] = {}
    by_category: dict[str, dict[str, int]] = {}
    misses: list[dict[str, Any]] = []
    false_positives: list[dict[str, Any]] = []
    violations: list[dict[str, Any]] = []
    abstained = 0
    for item in lines:
        is_message = item["kind"] == "message"
        request = CheckRequest(
            kind=item["kind"],
            text=item["text"] if is_message else None,
            url=None if is_message else item["text"],
        )
        record = evaluate_risk_core(request, blocklist=blocklist, identifiers=ids)
        flagged = record.risk_band in FLAGGED
        scam = item["label"] == "scam"
        if record.status is DecisionStatus.INCONCLUSIVE:
            abstained += 1
        issues = contradiction_codes(record)
        if issues:
            violations.append({"id": item["id"], "issues": issues})
        key = "tp" if scam and flagged else "fn" if scam else "fp" if flagged else "tn"
        conf[key] += 1
        for bucket, name in (
            (by_lang, str(item["lang"])),
            (by_kind, str(item["kind"])),
            (by_category, str(item.get("category", "independent"))),
        ):
            stats = bucket.setdefault(name, _empty_conf())
            stats[key] += 1
        if scam and not flagged:
            misses.append(
                {
                    "id": item["id"],
                    "lang": item["lang"],
                    "band": record.risk_band.value,
                    "codes": [r.code.value for r in record.reasons],
                }
            )
        if not scam and flagged:
            false_positives.append(
                {
                    "id": item["id"],
                    "lang": item["lang"],
                    "band": record.risk_band.value,
                    "codes": [r.code.value for r in record.reasons],
                }
            )
    tp, fn, fp, tn = conf["tp"], conf["fn"], conf["fp"], conf["tn"]
    return {
        "dataset": path.name,
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "n": len(lines),
        "class_balance": {"scam": tp + fn, "benign": fp + tn},
        "confusion": {**conf, "abstained": abstained},
        "metrics": {
            "recall": round(tp / (tp + fn), 4) if tp + fn else 0.0,
            "recall_wilson_95ci": wilson_interval(tp, tp + fn),
            "precision": round(tp / (tp + fp), 4) if tp + fp else 0.0,
            "false_positive_rate": round(fp / (fp + tn), 4) if fp + tn else 0.0,
            "fpr_wilson_95ci": wilson_interval(fp, fp + tn),
            "abstention_rate": round(abstained / len(lines), 4) if lines else 0.0,
            "calibration_error_ece": None,
        },
        "confusion_by_language": by_lang,
        "confusion_by_kind": by_kind,
        "confusion_by_category": by_category,
        "misses": misses,
        "false_positives": false_positives,
        "consistency_violations": violations,
    }


def run() -> dict[str, Any]:
    keyring = HmacKeyring(keys={"eval": bytes(range(32))}, active_version="eval")
    ids = HmacIdentifierService(keyring, purpose="intel_blocklist")
    store = BlocklistStore.from_seed(SEED, ids)
    independent = eval_corpus(INDEPENDENT, store, ids)
    adversarial = eval_corpus(ADVERSARIAL, store, ids)
    from eval.run_eval import run as run_w3_4

    w34 = run_w3_4()
    ind_m, adv_m = independent["metrics"], adversarial["metrics"]
    checks = {
        "independent_recall": ind_m["recall"] >= TARGETS["independent_recall_min"],
        "independent_fpr": ind_m["false_positive_rate"] <= TARGETS["independent_fpr_max"],
        "adversarial_recall": adv_m["recall"] >= TARGETS["adversarial_accuracy_min"],
        "adversarial_benign_fpr": adv_m["false_positive_rate"] <= 0.05,
        "no_contradictions": (
            len(independent["consistency_violations"]) + len(adversarial["consistency_violations"])
            <= TARGETS["contradiction_violations_max"]
        ),
        "w3_4_regression_gate": bool(w34["gate_pass"]),
    }
    return {
        "ruleset_version": RULESET_VERSION,
        "targets": TARGETS,
        "checks": checks,
        "gate_pass": all(checks.values()),
        "independent": independent,
        "adversarial": adversarial,
        "w3_4_regression": {
            "n": w34["n"],
            "confusion": w34["confusion"],
            "metrics": w34["metrics"],
            "gate_pass": w34["gate_pass"],
        },
        "rule_catalog": rule_catalog(),
        "rule_overlaps": overlap_report(),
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
