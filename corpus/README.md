# ScamStop Evaluation Corpus (v1)

Dedicated, reproducible evaluation system for messages, URLs, websites, AI/manipulated images and payment receipts. **Locked split is frozen** in `locked_eval.sha256.json`; do not train, tune, or edit rules against it. Reports never claim accuracy where no detector exists.

## Layout
- `sources.json` — all 13 sources, official URLs, license terms, redistribution rules.
- `scripts/generate_payments.py` — fictional payment receipts (Pillow 11.3.0): originals, JPEG/resize/crop/reencode variants, amount-region edits with masks, programmatic AI-like stand-ins, expected OCR fields and transformation history.
- `scripts/seed_fixtures.py` — controlled authored messages (English/Urdu/Roman Urdu/mixed), reserved-domain URLs with months, mocked website HTML, image ground truth.
- `scripts/import_public.py` — offline/allow-listed importers for UCI SMS, Roman Urdu CSV, PhishTank/OpenPhish/URLhaus/Tranco raw data and image `index.csv` packs. Network is OFF unless both `--allow-network --accept-licenses`; never fetches submitted malicious URLs.
- `scripts/build_manifest.py` — normalized `manifest.json`, exact/near dedupe, group/domain/campaign leakage guard, lock verification.
- `scripts/evaluate_corpus.py` — runner for `locked_eval` by default; separate reports + integrated regression report.
- `ground_truth/` — messages, urls, websites, images, payments JSONL.
- `data/` — generated payment images/masks/mock HTML; `raw/`, `imported/`, `predictions/` are gitignored.
- `reports/` — generated per-track and integrated JSON reports.

## Reproduce
```powershell
cd <repository-root>
backend\.venv\Scripts\python.exe corpus\scripts\generate_payments.py
backend\.venv\Scripts\python.exe corpus\scripts\seed_fixtures.py
backend\.venv\Scripts\python.exe corpus\scripts\build_manifest.py --freeze
backend\.venv\Scripts\python.exe corpus\scripts\evaluate_corpus.py --split locked_eval
```
External data: drop licensed files into `corpus/raw/<source>/`, then run `import_public.py --source <id>` and `build_manifest.py` (existing lock is verified; changed locked hashes abort). Image `index.csv` columns: `path,label,ai_generated,is_manipulated,mask_path,split,group_id,license,c2pa_present`.

## External licensed datasets (W18 real-data run)
Network downloads are explicit and allow-listed (UCI CC BY 4.0, Zenodo 21810885 CC BY 4.0, OpenPhish public feed, pinned Tranco WNVV9). Raw and imported files stay gitignored; never commit them.
```powershell
$py = "backend\.venv\Scripts\python.exe"
& $py corpus\scripts\import_public.py --source uci_sms_spam --allow-network --accept-licenses --limit 6000
& $py corpus\scripts\import_public.py --source zenodo_roman_urdu_phishing --allow-network --accept-licenses --limit 2000
& $py corpus\scripts\import_public.py --source openphish --allow-network --accept-licenses --limit 200
& $py corpus\scripts\import_public.py --source tranco --allow-network --accept-licenses --limit 1500
& $py corpus\scripts\build_manifest.py --include-imported --freeze
& $py corpus\scripts\evaluate_corpus.py --split locked_eval --manifest corpus\imported\manifest_external.json --lock corpus\imported\locked_eval_external.sha256.json --out-dir corpus\reports_external
```
External lock is created once before evaluation and never refrozen; seed lock/manifest remain unchanged. URLhaus requires authenticated export (public endpoint returned HTTP 410); PhishTank requires API key; image datasets are huge/licensed and imported manually.

## Predictions adapter (Phase 4)
`evaluate_corpus.py --predictions <dir>` reads JSONL keyed by `item_id`: `ai_score`, `predicted_bbox`/`predicted_mask_path`, `predicted_fields`, `predicted_authenticity`. AI AUROC, localization IoU@0.5, OCR field accuracy and authenticity are reported separately; absent predictions report `detector_unavailable` with no metric claims.
