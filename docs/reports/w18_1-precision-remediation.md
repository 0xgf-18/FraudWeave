# W18.1 — Detection Precision Remediation

## Scope
- Preserved original W18 locked data/digest `68b9918390202a870b5650494863e8563071f28d371df05612573c6142d0f07e`; seed manifest/lock untouched.
- No rule was edited against individual samples from any locked split. Development error analysis used external train (`n=3964`) / validation (`n=853`) and authored development hard negatives only.
- Added a fresh final independent locked split (`corpus/w181_final/locked_eval.sha256.json`, digest `220a0bed7ab0d4d83b06636475e85bccb00455a27392a2d813717d3b9d5bc1b`; manifest `b1ed452a...`), frozen before acceptance scoring. Earlier draft challenge locks are retained as development feedback; they exposed remaining parcel-office and negation false positives, fixed with general context rules before this fresh lock.

## Changes
- `message_intel.py` `0.3.0`: ASCII word boundaries for action/OTP/credential tokens (stops `pin` in `pink`/`limping`, `mpin` in `limping`, `do` inside words), benign/safety context checked on original normalized text, expanded English/Roman Urdu/Urdu OTP-warning and transactional safety patterns.
- `risk_core.py`: suppressed message-intel findings/codes are actually removed (previously re-added after suppression); contextual job/loan/profit/bonus lures require earning/guarantee/fee context; parcel/bill lure no longer triggers on benign “courier office” wording; credential Latin boundaries fixed.
- `text_normalizer.py`: negation-aware safe-context stripping for English/Roman Urdu/Urdu (“share na karein”, “not even staff”, “do not share”) and negated fee phrases, without matching Urdu “ورنہ” as “نہ”.

## Results (reproducible)
- Development: external train FPR `0/3295 = 0.0`; external validation FPR `0/722 = 0.0`; W18.1 train/validation authored hard-negative FPR `0.0`.
- Preserved seed W18 lock re-evaluated once after remediation: messages n=13, precision 1.0, recall 1.0, FP=0, TN=7, FPR 0.0. Original digest unchanged.
- Fresh final W18.1 locked split (99 items; 45 locked):
| Track | n | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| Messages (16 legit hard negatives + 8 malicious controls) | 24 | 1.0000 | 0.8750 | 0.9333 | 0.0000 |
| URLs (8 malicious variants + 8 benign hard negatives) | 16 | 1.0000 | 0.3750 | 0.5455 | 0.0000 |
| Websites | 2 | form/title fixture only; no accuracy claim | — | — | — |
| Real images | 3 locked (of 21 real) | no detector implemented; no accuracy claim | — | — | — |

### Hard-negative and URL coverage
- 28 fresh locked legitimate/control messages covering genuine banking notifications, payment confirmations, account-security alerts, legitimate OTPs, parcel/delivery, service/billing, and Urdu/Roman Urdu; plus 44 development messages across the same categories.
- 48 controlled URL fixtures (16 per split): brand impersonation, punycode, Cyrillic homograph, userinfo, open redirect, free hosting, deceptive subdomain, decimal/hex IP, nonstandard port vs official domains, query-param `https`/verify text, explicit 443, same-host redirect, news/blog hard negatives. Real feeds add 200 OpenPhish + 1,500 Tranco URLs in the external manifest (238 locked; not tuned).
- Real image samples (raw gitignored, provenance in `corpus/w181_final/ground_truth/images.jsonl`): **9 Synthbuster** images from 9 generators (DALL·E 2/3, Firefly, GLIDE, Midjourney v5, Stable Diffusion 1.3/1.4/2/XL), license CC BY-NC-SA 4.0 research/non-commercial only; **12 IMD2020 real-life** edited/real pairs with masks via HF `ThaneJoss/IMD2020`, research-only with commercial use prohibited. Programmatic payment stand-ins remain explicitly labelled synthetic, not AI-generated or forensic evidence.

### Provenance coverage audit
| Source | Status | Actual imported |
|---|---|---|
| UCI SMS Spam | imported real CC BY 4.0 | 5,574 messages |
| Zenodo 21810885 | imported real CC BY 4.0 | 1,000 Roman Urdu messages |
| OpenPhish | imported real feed; raw gitignored/no redistribution | 200 URLs |
| Tranco WNVV9 | imported real list; raw gitignored | 1,500 URLs |
| Synthbuster | real fetched subset; research/non-commercial only | 9 AI images |
| IMD2020 real-life via HF mirror | real fetched subset; research-only, upstream terms not redistributable | 12 images + masks |
| PhishTank / URLhaus | catalogue only; API key/authenticated export required, not imported | 0 |
| Local W18/W18.1 fixtures | authored synthetic fixtures (CC0) | labelled separately |

## Acceptance
- W0, W7, W15, W17, W18 regression tests pass; W18.1 tests added in `backend/tests/test_w181_precision.py`.
- Message FPR gate met on independent final locked split (`0.0 <= 0.02`), dev splits, and preserved seed lock.
- Android APK: untouched by W18.1. The only APK present in this workspace (`release/android/scamstop-0.2.0-release-unsigned.apk`) measures 1.42 MB, not ~18.3 MB; this baseline-size mismatch is flagged rather than claimed.
- URLs tested: 48 controlled + 238 locked external URLs, expanded well beyond 9 examples. Real image ingestion is evidenced; no AI/image-forensics detector claims are made.
- Reproduce: run `seed_w181.py`, `seed_final.py`, `build_manifest.py --truth-dir ... --freeze`, `evaluate_corpus.py --manifest ... --lock ...`; raw images require `fetch_real_images.py --allow-network --accept-licenses`. Phase 2 remains blocked until this report is accepted.
