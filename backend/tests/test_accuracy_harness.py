from __future__ import annotations

from app.services.risk_core import RULESET_VERSION
from eval.run_eval import TARGET_FPR, TARGET_RECALL, run, wilson_interval


def test_accuracy_gate_passes_on_frozen_set() -> None:
    report = run()
    assert report["gate_pass"] is True
    assert report["ruleset_version"] == RULESET_VERSION
    assert report["n"] == 70
    assert report["class_balance"] == {"scam": 35, "benign": 35}
    metrics = report["metrics"]
    assert metrics["recall"] >= TARGET_RECALL
    assert metrics["false_positive_rate"] <= TARGET_FPR
    assert len(metrics["recall_wilson_95ci"]) == 2
    assert len(metrics["fpr_wilson_95ci"]) == 2
    assert metrics["calibration_error_ece"] is None
    assert {"ur", "roman", "en"} <= set(report["by_language"])
    assert {"message", "link"} <= set(report["by_kind"])


def test_accuracy_report_includes_class_balance_per_group() -> None:
    report = run()
    for group in ("by_language", "by_kind"):
        for stats in report[group].values():
            assert {"scam", "benign", "flagged_scam", "flagged_benign"} <= set(stats)
            assert stats["flagged_scam"] <= stats["scam"]
            assert stats["flagged_benign"] <= stats["benign"]


def test_wilson_interval_is_bounded_and_narrows_with_n() -> None:
    small = wilson_interval(35, 35)
    large = wilson_interval(350, 350)
    assert 0.0 <= small[0] < small[1] <= 1.0
    assert large[0] > small[0]
    assert wilson_interval(0, 0) == [0.0, 0.0]
