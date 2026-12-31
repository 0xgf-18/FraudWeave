"""Post-hoc Platt calibration fitted on W21 dev outputs only; scored on locked outputs (no locked fitting)."""
from __future__ import annotations
import json, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "corpus" / "w21" / "reports"

def logit(p: float) -> float:
    p = min(0.98, max(0.02, p)); return math.log(p / (1 - p))
def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))
def nll(items, a, b):
    s = 0.0
    for it in items:
        p = sigmoid(a * logit(it["confidence"]) + b); y = 1.0 if it["label"] == "malicious" else 0.0
        p = min(0.999, max(0.001, p)); s -= y * math.log(p) + (1 - y) * math.log(1 - p)
    return s
def ece(items, probs):
    bins = {}; tot = len(items) or 1
    for it, p in zip(items, probs):
        i = min(4, int(p * 5)); b = bins.setdefault(i, [0.0, 0, 0]); b[0] += p; b[1] += 1; b[2] += 1 if it["label"] == "malicious" else 0
    out = {}; e = 0.0
    for i in sorted(bins):
        s, n, pos = bins[i]; out[f"{i/5:.1f}-{(i+1)/5:.1f}"] = {"n": n, "avg_confidence": round(s / n, 4), "positive_rate": round(pos / n, 4)}
        e += (n / tot) * abs(s / n - pos / n)
    return round(e, 4), out
def brier(items, probs):
    return round(sum((p - (1.0 if it["label"] == "malicious" else 0.0)) ** 2 for it, p in zip(items, probs)) / (len(items) or 1), 4)

def main() -> int:
    dev = json.loads((REP / "dev_static.json").read_text(encoding="utf-8"))["items"]
    lock = json.loads((REP / "locked_static.json").read_text(encoding="utf-8"))["items"]
    best = None
    for ai in range(1, 31):
        a = ai / 10.0
        for bi in range(-40, 41):
            b = bi / 10.0; val = nll(dev, a, b)
            if best is None or val < best[0]: best = (val, a, b)
    _, a, b = best
    raw_probs = [it["confidence"] for it in lock]
    cal_probs = [sigmoid(a * logit(it["confidence"]) + b) for it in lock]
    raw_ece, raw_bins = ece(lock, raw_probs); cal_ece, cal_bins = ece(lock, cal_probs)
    out = {"fit_split": "dev_static", "locked_split": "locked_static", "method": "Platt sigmoid(a*logit(confidence)+b), fit by grid-search NLL on dev only",
           "params": {"a": a, "b": b}, "dev_n": len(dev), "locked_n": len(lock),
           "raw": {"ece": raw_ece, "brier": brier(lock, raw_probs), "bins": raw_bins},
           "calibrated": {"ece": cal_ece, "brier": brier(lock, cal_probs), "bins": cal_bins},
           "note": "Locked labels were not used to fit calibration."}
    (REP / "calibration_report.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("params", "raw", "calibrated")}, indent=2))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
