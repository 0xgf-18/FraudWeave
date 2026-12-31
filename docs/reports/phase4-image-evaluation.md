# Phase 4 image authenticity evaluation (locked set)

- Locked items: **30**; runtime: 68.38s; ruleset: `image-1.0.0`.
- Dataset: `corpus/phase4_image/manifest.json` (hashes locked in `locked_eval.sha256.json`).
- Development-inspected files are excluded and listed in `corpus/phase4_image/exclusions.json`.

## Metadata / provenance

- Valid decode rate: **70.00%**.
- C2PA status counts: `{'missing': 30}`. The locked set contains no signed C2PA manifests; verified/invalid paths are tested through the worker/adapter seams and are not claimed as dataset accuracy.
- Missing EXIF/C2PA is reported as an observation, never as fraud.

## Classical forensics

- TP=0, FN=7, FP=0, TN=23; precision **0.00%**, recall **0.00%**, specificity **100.00%**, accuracy **76.67%**.
- Localized tampered-region hits: 0/7; mean bbox IoU 0.0000.
- Clean items with ordinary-processing indicators (compression/resampling): 11/23; these are informational, not fraud flags.

| category | n | predicted positive | tampered | localization hits |
|---|---:|---:|---:|---:|
| photo_ai_generated | 8 | 0 | 0 | 0 |
| photo_authentic | 3 | 0 | 0 | 0 |
| photo_spliced | 5 | 0 | 5 | 0 |
| receipt_ai_generated | 2 | 0 | 0 | 0 |
| receipt_amount_modified | 2 | 0 | 2 | 0 |
| receipt_benign_variant | 8 | 0 | 0 | 0 |
| receipt_original | 2 | 0 | 0 | 0 |

Clean same-render PNG amount replacements can leave no classical trace; low recall is reported honestly rather than hidden. ELA is supporting-only.

## OCR utility (English receipts)

- Amount coordinate present in 50.00% of receipt analyses.
- OCR confidence is text confidence only and is stored separately from fraud/authenticity confidence.

| field | matched | total | accuracy |
|---|---:|---:|---:|
| amount | 7 | 14 | 50.00% |
| currency | 7 | 14 | 50.00% |
| date | 14 | 14 | 100.00% |
| organization | 10 | 14 | 71.43% |
| receiver | 11 | 14 | 78.57% |
| sender | 13 | 14 | 92.86% |
| status | 14 | 14 | 100.00% |
| time | 10 | 14 | 71.43% |
| transaction_id | 14 | 14 | 100.00% |

| variant | matched fields | total fields | accuracy |
|---|---:|---:|---:|
| ai_generated_synthetic | 14 | 18 | 77.78% |
| cropped | 17 | 18 | 94.44% |
| jpeg_q35 | 13 | 18 | 72.22% |
| manipulated_amount | 18 | 18 | 100.00% |
| original | 18 | 18 | 100.00% |
| reencoded_png | 13 | 18 | 72.22% |
| resized_50 | 7 | 18 | 38.89% |

## AI-image detector

- Available on 30/30 items; ROC AUC **0.24**; accuracy **33.33%**, precision **14.29%**, recall **20.00%** at fixed thresholds 0.65/0.35.
- Model: Tamarillo/ai-image-forensics-guard-small, Apache-2.0, SHA-256-verified ONNX; AI generation is not fraud.

| category | n | mean AI probability | predicted AI |
|---|---:|---:|---:|
| photo_ai_generated | 8 | 0.0589 | 0 |
| photo_authentic | 3 | 0.0028 | 0 |
| photo_spliced | 5 | 0.0065 | 0 |
| receipt_ai_generated | 2 | 0.9224 | 2 |
| receipt_amount_modified | 2 | 0.9778 | 2 |
| receipt_benign_variant | 8 | 0.9708 | 8 |
| receipt_original | 2 | 0.9757 | 2 |

## Payment verification

- Default adapter statuses on receipt images: `{'not_verified': 14}`; matches expected `not_verified`: **True**.
- Screenshot appearance/OCR is never used as payment proof; verified/mismatch/not_found/unavailable/not_verified states require an authorized provider adapter.

## Urdu/mixed OCR smoke

- `{'fixture': 'backend/tests/fixtures/urdu_receipt_sample.png', 'available': True, 'engines': [{'engine': 'rapidocr-ppocr-onnx', 'status': 'rapidocr', 'regions': 2}, {'engine': 'easyocr-arabic-urdu', 'status': 'easyocr', 'regions': 3}], 'status_normalized': 'successful', 'amount': '2500.00', 'currency': 'PKR', 'ocr_mean_confidence': 0.6975, 'note': 'Qualitative Urdu/mixed smoke sample (not part of locked metrics).'}`
