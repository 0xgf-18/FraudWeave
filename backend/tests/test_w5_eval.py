from __future__ import annotations

from eval.run_w5_eval import run

INDEPENDENT_SHA256 = "676a89b566e9f1738a5f5951819cc91d6e8e64933c20e2e451ca2b39ba8d39fd"
ADVERSARIAL_SHA256 = "549ebbe0e31b29ba77b7de331c35b59c98da1d4d5041f0038c670447147beb36"


def test_w5_frozen_corpus_hashes_and_counts() -> None:
    report = run()
    ind, adv = report["independent"], report["adversarial"]
    assert ind["dataset_sha256"] == INDEPENDENT_SHA256
    assert adv["dataset_sha256"] == ADVERSARIAL_SHA256
    assert ind["n"] == 60 and ind["class_balance"] == {"scam": 30, "benign": 30}
    assert adv["n"] == 26


def test_w5_gate_and_required_checklist() -> None:
    report = run()
    assert report["gate_pass"] is True
    assert all(report["checks"].values())
    ind = report["independent"]
    metrics = ind["metrics"]
    assert metrics["recall"] >= 0.90 and metrics["false_positive_rate"] <= 0.10
    assert len(metrics["recall_wilson_95ci"]) == 2
    assert len(metrics["fpr_wilson_95ci"]) == 2
    assert metrics["calibration_error_ece"] is None
    assert ind["confusion"]["abstained"] == 0
    assert metrics["abstention_rate"] == 0.0
    assert ind["consistency_violations"] == []
    assert {"en", "roman", "ur"} <= set(ind["confusion_by_language"])
    assert {"message", "link"} <= set(ind["confusion_by_kind"])
    for matrix in ind["confusion_by_language"].values():
        assert {"tp", "fn", "fp", "tn"} == set(matrix)


def test_adversarial_and_w3_4_regression_gates() -> None:
    report = run()
    adv = report["adversarial"]
    assert adv["metrics"]["recall"] >= 0.95
    assert adv["metrics"]["false_positive_rate"] <= 0.05
    assert {
        "homoglyph",
        "url_obfuscation",
        "spacing_punct",
        "char_sub",
        "mixed_lang",
        "benign_lookalike",
        "urgency",
        "social_engineering",
    } <= set(adv["confusion_by_category"])
    w34 = report["w3_4_regression"]
    assert w34["gate_pass"] is True
    assert w34["metrics"]["recall"] >= 0.97
    assert w34["metrics"]["false_positive_rate"] <= 0.02
    assert report["rule_overlaps"]
