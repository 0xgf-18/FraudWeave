from __future__ import annotations

import json
from pathlib import Path

from eval.run_w15_eval import EXTERNAL, TARGETS, run

REPORT = Path(__file__).resolve().parents[2] / "docs" / "w15-external-eval.json"


def test_external_dataset_is_frozen_unique_and_balanced() -> None:
    items = [
        json.loads(line)
        for line in EXTERNAL.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(items) >= TARGETS["external_n_min"]
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    labels = {item["label"] for item in items}
    assert labels == {"scam", "benign"}
    assert {item["lang"] for item in items} == {"en", "roman_ur", "ur"}
    assert {item["kind"] for item in items} == {"message", "link"}
    assert all(item["text"].strip() for item in items)
    scam = sum(item["label"] == "scam" for item in items)
    benign = sum(item["label"] == "benign" for item in items)
    assert min(scam, benign) / len(items) >= 0.35


def test_external_eval_gate_passes_and_matches_committed_report() -> None:
    report = run()
    assert report["gate_pass"] is True, report["checks"]
    external = report["external"]
    assert external["metrics"]["recall"] >= TARGETS["external_recall_min"]
    assert external["metrics"]["false_positive_rate"] <= TARGETS["external_fpr_max"]
    assert external["consistency_violations"] == []
    assert report["calibration"]["n_scored"] >= 200
    committed = json.loads(REPORT.read_text(encoding="utf-8"))
    assert committed["dataset_sha256"] == report["dataset_sha256"]
    assert committed["gate_pass"] is True
    assert committed["checks"] == report["checks"]
    assert committed["external"]["metrics"] == external["metrics"]
