# W18 Evaluation Corpus Report

Date: 2026-12-31. Corpus schema `scamstop-corpus-v1`. Manifest digest
`2570830a2e7432e182e8d9367e6df6d9f9c76dad39e879bbf1d881cdc9a63c80`.
Locked split digest `68b9918390202a870b5650494863e8563071f28d371df05612573c6142d0f07e`.

## Built corpus
- 152 normalized items / 56 locked evaluation items; train/validation/locked splits isolated by group; zero leakage violations; zero duplicates on committed seed corpus.
- Tracks: messages 24, URLs 16, mocked websites 8, images 52, payment screenshots 52.
- Languages in messages: English, Urdu, Roman Urdu, mixed.
- Payment generator: 8 fictional receipt templates plus 4 programmatic AI-like stand-ins; 52 artifacts including original, JPEG q35, resize 50%, crop, reencode, and edited-amount variants; masks + expected OCR fields + original hashes + transformation history stored.
- External source catalogue and license notes: `corpus/sources.json`, `corpus/SOURCES.md`; import scripts preserve raw non-redistribution and provenance. External third-party datasets are not bundled; importers accept licensed local drops / allow-listed data downloads only.
- Security: runner performs no live URL fetch; website fixtures use mocked DNS/HTTP transport; importers never open malicious URLs.
- Lock check: runner recomputes manifest digest and verifies locked item hashes before scoring; mismatch aborts.

## Locked-split results (no tuning on this split)
| Track | n | Precision | Recall | F1 | FPR | Status |
|---|---|---|---|---|---|---|
| Messages | 13 | 0.8571 | 1.0000 | 0.9231 | 0.1429 | evaluated (Risk Core); 1 FP, 0 FN |
| URLs | 9 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | evaluated (Risk Core) |
| Websites | 6 | — | — | — | — | corpus ready; detector pending Phase 2; mock analyzer sanity passed (title/form match) |
| Images | 14 | — | — | — | — | corpus ready; image/AI detector pending Phase 4; no accuracy claimed |
| Payment screenshots | 14 | — | — | — | — | corpus ready; OCR/manipulation/authenticity detector pending Phase 4; no accuracy claimed |

Grouped message/URL metrics (language, category, temporal `first_seen` month) and latency/resource metrics are in `corpus/reports/*.json`. Message risk-core locked p50 3.143 ms / p95 4.700 ms; peak traced Python allocation 12,325 bytes. Integrated regression gate target (`recall>=0.97`, `FPR<=0.02`) is **not met** on messages due 1 locked false positive; per protocol the locked corpus was not used to tune or change rules. Image/payment localization, OCR field accuracy and AI AUROC are implemented and unit-tested via the predictions adapter, but no production Phase 4 detector exists yet so no production score is reported.

## External licensed dataset run (W18 real-data extension)
Imported and scored once on the external locked split (no tuning afterward):
- UCI SMS Spam Collection (CC BY 4.0): 5,574 rows.
- Zenodo 21810885 Roman Urdu Phishing SMS (CC BY 4.0, Ghufran Siddiq): 1,000 rows (405 phishing / 595 legitimate; template-aware grouping from normalized text).
- OpenPhish public feed: 200 current URLs (raw/imported gitignored).
- Tranco pinned list WNVV9: 1,500 legitimate domains (raw/imported gitignored).
- PhishTank/URLhaus need API-key/authenticated export; public URLhaus text endpoint returned HTTP 410. External image datasets remain manual licensed imports (detectors pending Phase 4).
- Expanded manifest: 7,530 items after exact/near dedupe; external locked split 1,157 items. Digest `b459664a4e01acda68ed3f6cf32a2ee1c28e21c612613877868c18c429cc6194`; external lock `0b76dbbfc0c74b02acbff57c08470fed090db07da338d3ee3ac7cd12bf67be9a`. Seed manifest/lock unchanged.

| Track (external locked) | n | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| Messages | 885 | 0.5918 | 0.1959 | 0.2944 | 0.0271 |
| URLs | 238 | 1.0000 | 0.1176 | 0.2105 | 0.0000 |
| Images / payments / websites | 14 / 14 / 6 | — | — | — | detectors pending Phase 2/4 |

Language breakdown messages: English n=757 recall 0.0444 FPR 0.0030; Roman Urdu n=124 recall 0.4107 FPR 0.2500; Urdu n=3 recall 1.0000 FPR 0; mixed n=1 recall 0 FPR 1.0. URL categories: OpenPhish threat n=30 recall 0.0000; Tranco legit n=199 FPR 0; local controlled deception/brand/homograph URLs remain detected. Temporal: dated controlled URL fixtures 2025-10/11/12 each n=3 recall 1; downloaded feeds lack timestamps → bucket `unknown` (229 URLs), so real threat-feed temporal evaluation awaits dated exports. Detailed reports: `corpus/reports_external/*.json` (no raw feed URLs committed). These results are low-recall honest baselines; improvements must be trained/tuned on train/validation only, never the locked sets.
## Automated checks
- `backend/tests/test_w18_corpus.py`: lock/manifest integrity, leakage guard, exact/near dedupe, offline importers, website mock safety, metric functions, image/payment prediction scoring.
- Reports: `corpus/reports/messages.json`, `urls.json`, `websites.json`, `images.json`, `payment_screenshots.json`, `integrated.json`.
