# W21 Corpus, Holdout, Privacy & Provenance

## Splits

- **Expanded development set (142):** 120 PhreshPhish website rows already used in W19/W20 development + 22 W21 curated synthetic fixtures (categories, dynamic JS pages, benign), including 9 hard negatives. Reproducible from `corpus/v19/normalized/phreshphish_websites.jsonl` + `corpus/w21/dev/curated.jsonl`; no duplicate 4.8 MB normalized snapshot is committed.
- **Independent locked evaluation (183):** 160 fresh PhreshPhish v1.0.1 `test-000` rows (rows 280–439, never used by W19/W20) + 23 held-out synthetic curated fixtures (12 malicious across 10 categories, 11 benign incl. 10 hard negatives and 3 JS-rendered pages).
- **Curated category metrics** are reported only on held-out synthetic fixtures whose expected categories are defined by construction; they are not population estimates. Real PhreshPhish rows have only source phishing/benign labels; no target-brand or category labels were used for tuning.

## Freeze and integrity

`corpus/scripts/build_w21_lock.py` wrote `corpus/w21/locked/websites.jsonl` and `corpus/w21/locked_eval.sha256.json` before any W21 locked scoring.

- Locked digest: `e3df57833edabf464d58275cd6a55de524d1a2809591a5cc610ebd3d84c89e93`
- Per-item hashes: 183; curated 23; fresh real 160.
- The lock file was never edited after freezing. Final reports include the digest.
- During the first dynamic curated run, a merge helper exception (`dict.fromkeys` on payment-link dicts) and a payment-link destination gap were corrected; the fix was validated on a new dev dynamic payment fixture before re-scoring. No thresholds or brand carve-outs were tuned against locked labels; residual locked FPs/misses are reported in `docs/archive/w0-w22/reports/w21-website-evaluation.md`.

## Source and license provenance

- **PhreshPhish v1.0.1** (`test-000` parquet, HF dataset): source labels retained separately and never overwritten by taxonomy. License: CC BY 4.0 with anti-phishing research terms stated by the source; **verify commercial-use rights before commercial deployment**. Row provenance includes dataset/parquet row offset and SHA-256.
- **W21 curated fixtures:** synthetic project-authored HTML, Apache-2.0; authored in `corpus/scripts/build_w21_curated.py` with per-file SHA-256 and provenance `w21_curated_fixtures::<id>::sha256=<hash>`.
- Raw fresh HTML is read from the git-ignored dataset cache (`corpus/raw/v19/phreshphish/test-000.parquet`) only during evaluation; no fresh raw HTML is added to git.

## W20 false-positive remediation (development evidence)

All eight W20 locked false positives were diagnosed from page evidence and generic rules were fixed; a diagnostic re-score (not used for tuning thresholds) shows all eight now `LOW`:

| Case | Root cause in W20 | Generic correction |
|---|---|---|
| Developer blog (DevExpress) | body brand mention + hidden `RegistryCode` | brand claims limited to title/lead/domain/path + action; hidden metadata names separated |
| Workfront | "Sign in" title + third-party login buttons | body brand claims removed unless actionable title/domain/path evidence |
| How-To Geek | tracking/button inline redirect + untrusted script | inline JS redirect alone weak; external resource suspicious only with credential context |
| TVGids | self-refresh misread + external stylesheet | relative refresh ignored as external; stylesheets separate from suspicious resources |
| WorkSafeBC | hidden workflow/ID fields treated as credentials | only visible/visually-hidden password/sensitive fields count; hidden `code`/`csrf*` are metadata |
| Aegon | body mentions + self-refresh/external stylesheet | same self-refresh and brand-claim corrections |
| TSC.ca | body brand mention | same brand-claim restriction |
| Accu | body brand mention | same brand-claim restriction |

## Message conversion precision (W5)

`text_normalizer.strip_safe_context` now removes mixed advice clauses (`Never share OTP. Now share the OTP with me.`) and Urdu `شیئر نہ کریں` clauses without hiding genuine requests, while preserving W18.1 diagnostics (including the two Urdu safe-advice hard negatives that regression-tested unchanged).

## Privacy

- Evaluation uses already-collected corpus rows and mocked HTTP transport; no live target browsing.
- Static analysis stores only bounded excerpts/features; it does not retain full fetched HTML in decision records.
- Dynamic worker uses a fresh temporary browser profile per page, no user cookies/storage/extensions, blocks form submission, and discards the profile; no credentials are submitted.
- URLs in corpus metadata remain potentially sensitive identifiers; treat corpus files under the same access controls as existing W19/W20 datasets.
- No new PII categories are introduced by the taxonomy; evidence references are structural locators (`website:...`, `msg:...`).
