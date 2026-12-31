# W19 diagnostic + W20 Phase 2 — Website Intelligence

## W19 diagnostic (before Phase 2 implementation)
- Audited `corpus/scripts/evaluate_corpus.py` adapters: `eval_messages` and `eval_urls` call `evaluate_risk_core`; positive iff `risk_band in {suspicious, high}`. Independent rescoring matched adapter metrics exactly.
- Label mapping: W19 UCI `spam` (747 total) was mapped wholesale to `scam`; this is mostly promotional SMS, not phishing/financial fraud. W19 lock digest preserved: `ead377134d40b530ba58936a928ab1bd74c1bb52fc7daa3cc5e59ba75b4ed71a`.
- All 90 locked malicious messages returned low/unknown band: UCI spam is dominated by promotions (promo/telecom 45, prize/claim 21, adult 11 overlapping locked misses); existing message rules target fraud/OTP/impersonation, not generic ads. Locked overlap buckets: promo 45, prize 21, adult 11, bank/wallet 4, OTP 3, loan 1, other 27.
- All 30 locked malicious URLs returned low: 26 are `http` only (score 10, below suspicious threshold 30); only 7 paths contain a common phishing keyword; generic OpenPhish hosts carry no configured brand token; offline Risk Core had no active reputation adapter. No rule tuning used the locked set.
- Full diagnostic: `corpus/scripts/w19_diagnostic.py` -> `corpus/v19/diagnostic_after_review.json`.
- Preserved W18 (`68b9918…`), W18.1 final (`220a0be…`), W19 (`ead3771…`) locks unchanged. Retired W18.1 challenge fixtures frozen as diagnostic regression: `corpus/diagnostic_regression/retired_w181_cases.json` (v1 66 items / extra v2 22 items; known legacy FP `w181b_messages_b9ded8907e76` documented, not tuned).

## W20 Phase 2 implementation
- New pure-stdlib isolated worker module: `backend/app/worker/website_intel.py` (version `website-intel-1.0.0`). Existing async subprocess architecture, W7–8 SSRF controls, bounded fetch/redirect/IP pinning and modular `app/services/reputation.py` adapters preserved.
- HTML is parsed as untrusted data with bounded tag/form/input/text/script limits. No JavaScript executes and no extra network fetch occurs.
- Signals: visible text/title/meta, DOM/form inventory, credential + seed/private-key and OTP harvesting, external submission actions, brand claims vs registered domain (including accented/typo host-path variants and official-domain registry), external untrusted scripts/iframes/resources, redirect-chain flags, meta-refresh, external JS redirects, obfuscated inline JS, hidden credential fields, lure language.
- Findings are additive `DecisionRecord.findings` items with code, layer, severity, confidence, evidence_ref, explanation, provenance and rule_version. New additive reason codes: `website_credential_harvesting`, `website_otp_harvesting`, `website_form_action_mismatch`, `website_brand_identity_mismatch`, `website_suspicious_external_resource`, `website_structure_behavior_anomaly`, `website_redirect_risk`.
- Existing W7 mock result contract remains compatible; old `has_password_form` fallback retained only when no `website_intel` payload exists.
- No Android files touched; APK size unchanged (workspace APK remains 1.42 MB).

## Fresh independent locked evaluation
- Set frozen before scoring: `corpus/w20/ground_truth/websites.jsonl`, 160 actual PhreshPhish v1.0.1 rows 120–279 (unused by W19/dev), 67 malicious / 93 benign; raw HTML gitignored under `corpus/raw/w20/websites`; derived locked digest `d31cc0ea0353396e7fc72c7180e0b40dd3cd44ae928275cf6cea594cda018230` in `corpus/w20/locked_eval.sha256.json`.
- Dev (first 120 PhreshPhish rows): precision 0.870 (20/23), recall 0.370 (20/54), FPR 0.045 (3/66).
- Frozen W20 lock (`corpus/scripts/eval_w20_websites.py` -> `corpus/w20/reports/locked_eval.json`), actual isolated analyzer + `apply_job_result`, mocked HTTP transport only:
  - Malicious websites (n=67): predicted positive 20, missed 47.
  - Legitimate websites (n=93): false positives 8 / 93 (FPR 0.0860).
  - Overall: TP 20, FN 47, FP 8, TN 85; precision 0.7143, recall 0.2985, F1 0.4211, FPR 0.0860; errors 0.
- Independent unit tests (`backend/tests/test_w20_website_phase2.py`): credential harvesting without brand signal, OTP harvesting, brand identity vs registered-domain mismatch without credential form, official-domain login non-flag, form action/external resource/behavior, redirect intelligence, worker stdlib isolation, preserved locks and retired W18.1 diagnostic regression. All pass.

## Remaining limitations
- Recall is low (0.2985): PhreshPhish includes broad malicious web content (spam SEO/casino/adult/compromised pages) with no credential form or recognizable brand, and JS-rendered pages are not executed by design.
- External-resource findings are noisy (114 occurrences across 160 items) but weighted low (10) and require corroborating signals; benign sites still produce 8 false positives.
- One cached raw HTML was unavailable on disk during scoring (restored path was removed by the environment); evaluator read it from the cached PhreshPhish parquet fallback with no error. Raw HTML remains uncommitted.
- Full backend suite after OpenAPI snapshot regeneration: all targeted acceptance suites pass; one pre-existing unrelated W5 adversarial safe-context test (`test_safe_context_strips_advice_but_not_a_request`) remains red because `message_intel` suppresses OTP_REQUESTED when the original text also contains a never-share clause; untouched by Phase 2.
- Still below production acceptance; Phase 3 not started.
