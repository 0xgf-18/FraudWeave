"""Fail-closed parity gate between the Torch runner and the ONNX reference.

The ZeroGPU Space may only serve the ``torch`` runner when this gate passes. It is
deliberately strict: exact classification agreement on every sample, and score
deltas within a tight absolute tolerance. A runner that drifts is a different
detector, and shipping it would silently change every verdict the app shows.

Usage:
    python scripts/assert_parity_gate.py [--report docs/hf-zerogpu-parity.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "docs" / "hf-zerogpu-parity.json"
MAX_WORST_DELTA = 0.001
MIN_SAMPLES = 100
REQUIRED_BANDS = {"ai_generated_likely": 10, "human_or_non_ai_likely": 10}


def evaluate(report: dict) -> tuple[bool, list[str]]:
    problems: list[str] = []
    samples = report.get("samples") or []
    if not report.get("torch_state", {}).get("loaded"):
        problems.append("torch runner was not loaded; parity was never measured")
    if len(samples) < MIN_SAMPLES:
        problems.append(f"only {len(samples)} samples, need at least {MIN_SAMPLES}")
    if report.get("mismatches"):
        problems.append(f"{report['mismatches']} classification mismatches")
    worst = report.get("worst_delta")
    if worst is None:
        problems.append("worst_delta missing")
    elif float(worst) > MAX_WORST_DELTA:
        problems.append(f"worst_delta {worst} exceeds {MAX_WORST_DELTA}")

    counts: dict[str, int] = {}
    for row in samples:
        counts[row.get("onnx_classification", "?")] = (
            counts.get(row.get("onnx_classification", "?"), 0) + 1
        )
    for band, needed in REQUIRED_BANDS.items():
        if counts.get(band, 0) < needed:
            problems.append(f"band {band} has {counts.get(band, 0)} samples, need {needed}")

    for row in samples:
        if row.get("delta") is None:
            problems.append(f"{row.get('file')}: a runner produced no score")
            break
    return (not problems), problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args()
    path = Path(args.report)
    if not path.is_file():
        print(json.dumps({"gate": "parity", "passed": False, "reason": "report_missing"}))
        return 2
    report = json.loads(path.read_text(encoding="utf-8"))
    passed, problems = evaluate(report)
    print(
        json.dumps(
            {
                "gate": "parity",
                "passed": passed,
                "samples": len(report.get("samples") or []),
                "worst_delta": report.get("worst_delta"),
                "problems": problems,
            },
            indent=1,
        )
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
