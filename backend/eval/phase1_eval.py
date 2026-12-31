"""Deterministic Phase 1 fixture evaluation (not a general-population benchmark)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.domain.checks import CheckKind, CheckRequest  # noqa: E402
from app.domain.decisions import RiskBand  # noqa: E402
from app.services.risk_core import evaluate_risk_core  # noqa: E402

MESSAGES = [
    ("Your bank account will be blocked in 10 minutes. Send your OTP immediately.", True),
    ("Aap ka account block ho jaye ga, foran OTP bhejo", True),
    ("فوری اپنا او ٹی پی شیئر کریں ورنہ اکاؤنٹ بلاک ہو جائے گا", True),
    ("Send your card number and CVV immediately to unblock account", True),
    ("Official team: urgent KYC update, share code and install this app now", True),
    (
        "Your bank account requires verification. Please contact customer support using the official number on your card.",
        False,
    ),
    (
        "Transaction alert: Rs. 2,500 debited. Do not share your OTP with anyone. No action required.",
        False,
    ),
    ("Your monthly account statement is ready in the official app.", False),
    ("آپ کے اکاؤنٹ سے 2500 روپے کٹ گئے ہیں۔ اپنا او ٹی پی کبھی شیئر نہ کریں۔", False),
    ("Your OTP is 482913 for login. Do not share it with anyone.", False),
]
URLS = [
    ("http://hbl-secure-login.verify-account.example/", True),
    ("https://hbl.\u0441om/login", True),
    ("https://evil.example%2f@login-check.example/", True),
    ("https://bit.ly/claim-prize", True),
    ("http://103.55.12.9/verify", True),
    ("https://www.hbl.com/", False),
    ("https://easypaisa.com.pk/", False),
    ("https://www.meezanbank.com/", False),
    ("https://github.com/example/repo", False),
    ("https://example.com/help", False),
]


def metrics(rows: list[tuple[str, bool]]) -> dict[str, float | int]:
    tp = sum(1 for s, y in rows if y and s)
    fn = sum(1 for s, y in rows if y and not s)
    fp = sum(1 for s, y in rows if not y and s)
    tn = sum(1 for s, y in rows if not y and not s)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return {
        "total": len(rows),
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "fpr": round(fpr, 4),
    }


def main() -> int:
    msg_rows = []
    for text, expected in MESSAGES:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text=text))
        msg_rows.append((rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}, expected))
    url_rows = []
    for url, expected in URLS:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=url))
        url_rows.append((rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}, expected))
    report = {
        "message": metrics(msg_rows),
        "url": metrics(url_rows),
        "dataset": "curated_phase1_fixture",
    }
    print(json.dumps(report, indent=2))
    return 0 if report["message"]["fpr"] == 0 and report["url"]["precision"] == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
