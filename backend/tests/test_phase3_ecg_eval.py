from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "corpus" / "phase3_ecg"
SCRIPT = ROOT / "corpus" / "scripts" / "eval_phase3_ecg.py"


def test_locked_ecg_corpus_is_frozen_and_meets_gates(tmp_path: Path) -> None:
    manifest = json.loads((CORPUS / "locked_eval.sha256.json").read_text(encoding="utf-8"))
    assert manifest["frozen_before_scoring"] is True and manifest["locked_count"] == 10
    assert (
        hashlib.sha256((CORPUS / "locked.jsonl").read_bytes()).hexdigest()
        == manifest["locked_file_sha256"]
    )
    assert manifest["unrelated_to"] == ["corpus/w18", "corpus/w20", "corpus/w21", "corpus/w22"]
    env = os.environ.copy()
    env["ECG_REPORT_DIR"] = str(tmp_path)
    proc = subprocess.run(  # noqa: S603 - fixed local script path, no shell
        [sys.executable, str(SCRIPT), "--set", "locked"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    report = json.loads((tmp_path / "locked_static.json").read_text(encoding="utf-8"))
    s = report["summary"]
    assert report["lock_manifest"]["locked_file_sha256"] == manifest["locked_file_sha256"]
    assert s["assessment_accuracy"] >= 0.9
    assert (
        s["relationship_precision"] >= 0.9
        and s["relationship_recall"] >= 0.9
        and s["relationship_f1"] >= 0.9
    )
    assert s["false_relationship_rate"] <= 0.05
    assert s["mean_ari"] >= 0.9 and s["dedup_accuracy"] >= 0.9
    assert s["confidence_assessment_alignment"] >= 0.9 and s["activity_accuracy"] >= 0.9
    assert s["confidence_levels_are_ordinal"] is True
    assert s["latency_p95_ms"] < 5000
