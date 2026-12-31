# W19 — Continuous Web Intelligence Ingestion

## Objective / scope
- Shared normalize/extract/provenance/QA/eval pipeline: `corpus/scripts/ingest_w19.py`, `corpus/scripts/w19_report.py`, `corpus/scripts/eval_w19_extras.py`.
- Raw source data stays gitignored under `corpus/raw/v19/`; normalized extracted records are in `corpus/v19/normalized/`; per-source provenance manifests in `corpus/v19/provenance/`; quality report in `corpus/v19/data_quality_report.json`; independent evaluation lock in `corpus/v19/locked_eval.sha256.json` (digest `ead377134d40b530ba58936a928ab1bd74c1bb52fc7daa3cc5e59ba75b4ed71a`).

## Actually imported (not theorized sample counts)
| Source | Records | Notes |
|---|---:|---|
| PhreshPhish v1.0.1 (`test-000.parquet` sample) | 120 websites | 54 phish / 66 benign; raw sample gitignored; CC BY 4.0 with research terms; commercial-use rights must be verified before commercial deployment |
| UCI SMS Spam Collection | 5,574 messages | real imported labels; re-normalized text/entities |
| OpenPhish community feed | 200 URLs | actual imported feed rows; raw not redistributed; retrieval/source timestamp preserved where available |
| Tranco WNVV9 | 1,500 URLs | benign control list; raw not redistributed |
| Common Crawl CC-MAIN-2026-51 | 2 WARC HTML records | example.com / iana.org via allowlisted index + HTTP range; unlabeled, excluded from supervised accuracy; gzip/WARC parsing handled |
| NCCIA public guidance | 0 | official safety page returned HTTP 403 on retrieval date; adapter supports manual export; never counted as scam samples |
| PhishTank | 0 | verified CSV export/API terms require manual/keyed export; importer supports CSV |
| URLhaus | 0 | public text feed HTTP 410; Auth-Key/export required; importer supports JSON export and keeps malware labels separate from phishing |
- Catalog updated in `corpus/sources.json`; licenses, commercial-use restrictions and retrieval limitations recorded per source.

## Quality / dedupe
- PhreshPhish HTML: 0 exact-duplicate HTML groups; 1 near-duplicate visible-text group; 4 shared host groups; 59 form archetypes.
- Extraction coverage: title 114/120, any form 55/120, password input 7/120, external form action 4/120, external scripts 81/120, brand references 45/120.
- Raw HTML/SHA-256 preserved; parsed with stdlib HTMLParser only; JavaScript never executed; no malicious URL is visited.
- Normalized extraction includes canonical URL, title/meta, visible text, links (internal/external), forms/actions/input types, external script/resource domains, brand references, language, timestamps, provenance and license.

## Independent evaluation (no tuning on lock)
- W19 manifest: 6,800 items; locked split 1,002 items (774 messages, 228 URLs).
- Existing message engine on W19 locked messages: TP 0 / FN 90 / FP 0 / TN 684 (precision 0, recall 0, FPR 0). UCI labels are spam/ham, not conversational-smishing labels; this confirms no tuned false claims.
- Existing URL engine on W19 locked URLs: TP 0 / FN 30 / FP 0 / TN 198 (precision 0, recall 0, FPR 0). OpenPhish misses are visible; URL rules were not tuned against this new lock.
- Low-prevalence reporting: with observed FPR 0 and zero recall on these locks, precision is undefined/no detections; no improved-accuracy claim is made merely from larger ingestion.
- PhreshPhish locked-lock analysis was not used; descriptive 120-row extraction shows URL rules hit 2 phish and 0 benign, brand-rule hits 0; HTML form classifier does not exist, so no form accuracy claim.
- Redirect fixtures through existing `assess_redirect_chain`: cross-domain 302 chain scores 15 (`redirect_cross_domain`); simple same-host 2-hop chain scores 15 (`deceptive_url_structure`) — flagged limitation, not hidden.
- Combined evidence correlation: W17/W18 tests cover multilingual OTP/pressure/authority chains; W19 UCI locked has no combined webpage+message labels, so no combined accuracy claim.
- Privacy: only public/non-user data fetched; no personal data collected; no payloads, credentials, account data, or private targeting.
- Next phase blocked until this W19 report is accepted. Reproduce with `ingest_w19.py`, `w19_report.py`, `build_manifest.py --truth-dir corpus/v19/ground_truth --freeze`, `evaluate_corpus.py`, `eval_w19_extras.py`.
