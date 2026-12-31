# W21 Website Evaluation Report

- **Primary locked set:** 183 items = 160 fresh PhreshPhish rows + 23 curated held-out fixtures (12 malicious / 11 benign; 10 hard negatives; 3 JS-rendered pages).
- **Locked digest:** `e3df57833edabf464d58275cd6a55de524d1a2809591a5cc610ebd3d84c89e93` (verified by `eval_w21.py` and test).
- **Transport:** mocked HTTP for static; real headless Edge replay/proxy for the explicit dynamic curated subset.
- **Reports:** `corpus/w21/reports/` (full item evidence in JSON).

## Precision / recall / F1 / FPR

| Scope | n | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|
| Dev static overall | 142 | 1.0000 | 0.5455 | 0.7059 | 0.0000 |
| Dev static real PhreshPhish | 120 | 1.0000 | 0.4815 | 0.6500 | 0.0000 |
| Dev static curated | 22 | 1.0000 | 0.8333 | 0.9091 | 0.0000 |
| **Locked static overall** | 183 | 0.8750 | 0.3294 | 0.4786 | 0.0408 |
| Locked static fresh real PhreshPhish | 160 | 0.8182 | 0.2466 | 0.3789 | 0.0460 |
| Locked static curated | 23 | 1.0000 | 0.8333 | 0.9091 | 0.0000 |
| **Locked dynamic curated** | 23 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| Locked hard negatives (static / dynamic) | 10 | — | — | — | 0/10 |
Dynamic curated includes one simulated-unavailable `unknown` fixture: 22 pages were actually rendered; the unavailable fixture stayed `UNKNOWN`/negative by design. Dynamic was evaluated only on curated fixtures, not the 160 real rows.

## Per-category precision / recall / F1 (locked curated, static)

| Category | n | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| financial_phishing | 3 | 2 | 0 | 1 | 1.0000 | 0.6667 | 0.8000 |
| credential_harvesting | 3 | 2 | 0 | 1 | 1.0000 | 0.6667 | 0.8000 |
| otp_harvesting | 2 | 2 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| brand_impersonation | 4 | 3 | 0 | 1 | 1.0000 | 0.7500 | 0.8571 |
| payment_investment_scam | 2 | 1 | 0 | 1 | 1.0000 | 0.5000 | 0.6667 |
| malware_distribution | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| malicious_redirect | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| compromised_website | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| spam_seo | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| unwanted_promotional | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| benign | 9 | 9 | 2 | 0 | 0.8182 | 1.0000 | 0.9000 |
| unknown | 1 | 1 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |

Static misses are the two JS-rendered malicious fixtures; with hybrid dynamic rendering all 12 malicious curated fixtures are detected, all 12 categories reach precision/recall/F1 1.0, and hard-negative FPs stay 0/10. Benign precision is depressed by dynamic-miss rows being labeled wrong-class, not by hard-negative false positives.
## Static versus dynamic (locked curated, n=23)

| Mode | Precision | Recall | F1 | Hard-negative FPR | Latency p50 / p95 / max | Notes |
|---|---:|---:|---:|---:|---|---|
| Static | 1.0000 | 0.8333 | 0.9091 | 0/10 | 11.7 / 58.7 / 2473.7 ms (all 183 rows) | 2 JS-rendered malicious missed |
| Dynamic hybrid | 1.0000 | 1.0000 | 1.0000 | 0/10 | 1570.2 / 2025.5 / 2072.6 ms | 22/22 rendered; 0 errors; 1 intentionally unavailable stays unknown |

Dynamic resource profile: 643,115 rendered bytes total across rendered pages (~29 KB/page), 170 blocked egress attempts (proxy/CSP), 0 timeouts, disposable profile cleaned per page. Browser renderer is capped at 768 KB output, one renderer process, 10 s worker timeout; no external resource or form submission succeeded.

## Confidence calibration (locked static, n=183)

| Calibration | ECE (5 bins) | Brier |
|---|---:|---:|
| Raw evidence-derived confidence | 0.1787 | 0.2606 |
| Dev-only Platt map (`a=0.8`, `b=0.3`) | 0.1979 | 0.2515 |

Raw low-confidence bins contain many missed malicious rows (e.g. 0.0–0.2: 45.2% actually malicious, mostly false negatives), so confidence is **not** well calibrated; the monotone Platt map fitted on dev did not improve locked ECE. Treat confidence as ordinal evidence strength, not a probability.
## W20 false-positive remediation (diagnostic, not tuned)

Generic fixes to brand-claim thresholds, hidden-field handling, weak inline-JS redirect scoring, self-refresh parsing, and unwanted-resource separate handling reduced all eight W20 false positives to `LOW` on diagnostic re-score: DevExpress blog, Workfront, How-To Geek, TVGids, WorkSafeBC, Aegon, TSC.ca, Accu. Details in `docs/corpus-w21.md`; evidence in `corpus/w21/reports/w20_fp_remediation.json`. W20 lock was not modified or used to tune W21 thresholds.

## Regression and residual limitations

- Backend suite: **171 passed** (includes 11 new W21 tests for hidden vs visible fields, trusted PSP checkout, benign article/analytics, self-refresh/promo, strong spam lure, multi-label financial phishing, broken redirect metadata, dynamic worker, merge helper, and locked digest/integrity).
- W5 safe-context conversion fix preserved W18.1 diagnostics; full `test_w5_*.py` and taxonomy checks pass.
- Locked residual errors (post-freeze, not tuned): 4 benign false positives on real rows (Arbor Memorial blog, Save Mart third-party identity bridge, East Arnhem Land tourism page, USA Swimming landing) and 55 missed malicious real rows dominated by blogspot/free-host spam, obfuscated redirectors, challenge pages, and unfollowed dynamic landings.
- Dynamic evaluation was run on curated fixtures only; no claim is made about dynamic recall on the 160 real locked rows. The merchant/QSP/legal decision workflow, live network browsing, OCR, and screenshot/QR-to-URL extraction remain out of scope.
# END4
