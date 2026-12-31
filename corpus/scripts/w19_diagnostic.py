"""W19 evaluation diagnostic: adapter/label/pipeline audit + aggregate missed categories.
Does not modify rules or use locked samples as detection intelligence.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
import evaluate_corpus as ec  # noqa: E402
from app.domain.checks import CheckKind, CheckRequest  # noqa: E402
from app.domain.decisions import RiskBand  # noqa: E402
from app.services.risk_core import evaluate_risk_core  # noqa: E402
V19 = ROOT / "corpus" / "v19"
BUCKETS = {
    "otp_or_credential": r"\b(otp|pin|password|code|cvv|card)\b",
    "bank_or_wallet": r"\b(bank|account|wallet|easypaisa|jazzcash|transfer|debit|credit)\b",
    "loan_or_credit": r"\b(loan|credit|finance|installment|debt)\b",
    "prize_or_claim": r"\b(prize|winner|win|won|claim|bonus|reward|award)\b",
    "promo_or_telecom": r"\b(offer|sale|discount|free|ringtone|chat|dating|subscribe|package|mobile|minute|sms|txt)\b",
    "adult": r"\b(sex|xxx|adult|dating|girl|boy|hot)\b",
}
def buckets(text: str) -> list[str]:
    low = text.lower()
    found = [name for name, pat in BUCKETS.items() if re.search(pat, low)]
    return found or ["other_promotional_or_greeting"]


def main() -> int:
    manifest, items = ec.load_verified_manifest("locked_eval", V19 / "manifest.json", V19 / "locked_eval.sha256.json")
    msgs = [i for i in items if i["track"] == "messages"]
    urls = [i for i in items if i["track"] == "urls"]
    msg_preds = []
    bands_m = Counter(); reasons_m = Counter(); bucket_m = Counter()
    for i in msgs:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.MESSAGE, text=i["text"]))
        pred = rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
        msg_preds.append(pred); bands_m[rec.risk_band.value] += 1
        if i["label"] == "scam":
            reasons_m.update(r.code.value for r in rec.reasons)
            bucket_m.update(buckets(i["text"]))
    url_preds = []
    bands_u = Counter(); reasons_u = Counter(); http_u = 0; hkeywords_u = 0
    for i in urls:
        rec = evaluate_risk_core(CheckRequest(kind=CheckKind.LINK, url=i["url"]))
        pred = rec.risk_band in {RiskBand.SUSPICIOUS, RiskBand.HIGH}
        url_preds.append(pred); bands_u[rec.risk_band.value] += 1
        if i["label"] == "malicious":
            reasons_u.update(r.code.value for r in rec.reasons)
            http_u += int(i["url"].startswith("http://"))
            low = i["url"].lower()
            hkeywords_u += int(any(k in low for k in ("login", "verify", "secure", "account", "wallet", "pay", "update")))
    eval_m = ec.eval_messages(msgs); eval_u = ec.eval_urls(urls)
    independent_m = ec.binary_metrics([i["label"] == "scam" for i in msgs], msg_preds)
    independent_u = ec.binary_metrics([i["label"] == "malicious" for i in urls], url_preds)
    all_uci = [json.loads(x) for x in (V19 / "normalized" / "uci_messages.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    spam = [r for r in all_uci if r["label"] == "scam"]
    all_buckets = Counter()
    for r in spam:
        all_buckets.update(buckets(r["original_text"]))
    out = {
        "locked_digest": json.loads((V19 / "locked_eval.sha256.json").read_text(encoding="utf-8"))["locked_digest"],
        "adapter_audit": {
            "message_adapter": "evaluate_corpus.eval_messages -> CheckKind.MESSAGE -> evaluate_risk_core; positive iff risk_band in {suspicious,high}",
            "url_adapter": "evaluate_corpus.eval_urls -> CheckKind.LINK -> evaluate_risk_core; positive iff risk_band in {suspicious,high}",
            "label_map_messages": "W19 GT builds label=scam from UCI imported label=scam (category=spam); label=benign from UCI ham (4827); note: 747 UCI 'spam' messages are mostly promotional SMS, not phishing.",
            "label_map_urls": "OpenPhish label=malicious (category=openphish_threat); Tranco label=benign (category=tranco_legit).",
            "independent_scoring_matches_adapter": independent_m == eval_m["metrics"] and independent_u == eval_u["metrics"],
            "adapter_message_metrics": eval_m["metrics"], "independent_message_metrics": independent_m,
            "adapter_url_metrics": eval_u["metrics"], "independent_url_metrics": independent_u,
        },
        "missed_malicious_messages": {"n": len(msgs) and sum(i["label"] == "scam" for i in msgs), "risk_bands": dict(bands_m),
                                      "lexical_categories_overlapping": dict(bucket_m.most_common()), "reason_counts": dict(reasons_m)},
        "missed_malicious_urls": {"n": sum(i["label"] == "malicious" for i in urls), "risk_bands": dict(bands_u),
                                  "http_only": http_u, "path_has_common_phish_keyword": hkeywords_u, "reason_counts": dict(reasons_u)},
        "all_uci_spam_747_lexical_categories": dict(all_buckets.most_common()),
        "pipeline_findings": [
            "All 90 W19 locked malicious messages returned low band: UCI 'spam' is mostly advertising/spam, mapped wholesale to scam; existing scam rules target urgency/OTP/financial-fraud/impersonation, not generic promotions.",
            "All 30 OpenPhish locked URLs returned low band: 26 are http-only (score 10, below suspicious threshold), URLs are generic phish hosts without configured brand tokens/page content; no active reputation adapter in offline Risk Core.",
            "W19 locked split was not used to tune rules; fixes in Phase 2 target website intelligence, not retroactive label tuning.",
        ],
    }
    (V19 / "diagnostic_after_review.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
