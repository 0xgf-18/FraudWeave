# W5 Acceptance Report — Generalization & Adversarial Robustness

Status: **PASS** on all W5 checks. Ruleset `rules-core-0.3.0`.
Implementation commit: `f71a8cd`.
Machine-readable results: `docs/w5-acceptance-report.json`.

## Criteria and results

Thresholds live in `eval/run_w5_eval.py`; both gates run in CI.

| Check | Result | Threshold | Verdict |
|---|---|---|---|
| W3–4 regression (frozen v1, 70) | recall 1.0000, FPR 0.0000 | recall >= 0.97, FPR <= 0.02 | PASS |
| W5 independent (60, 30 scam/30 benign) | recall 0.9000, FPR 0.0667 | recall >= 0.90, FPR <= 0.10 | PASS |
| W5 adversarial (26) | scam recall 1.0000, benign FPR 0.0000 | recall >= 0.95, FPR <= 0.05 | PASS |
| Decision contradictions (W5 corpora) | 0 | 0 | PASS |
| Test suite / coverage | 65 passed, 94% | all pass | PASS |

## Accuracy results

### W3–4 regression (rules-core-0.3.0, unchanged v1 corpus)
35/35 scam flagged, 0/35 benign flagged, 2 abstained (0.0286).
Recall 1.0000, Wilson 95% CI [0.9011, 1.0000]; FPR 0.0000, CI [0.0000, 0.0989];
precision 1.0000. Historical W3–4 report (rules-core-0.2.0) is preserved at
`docs/accuracy-report-w3-4.json`; rerun is `docs/accuracy-report-w3-4-regression.json`.

### W5 independent holdout (frozen, hash-locked)
60 items: 30 scam / 30 benign; en 14/14, roman 8/8, ur 8/8; messages 26/26,
links 4/4. Lookalike-heavy benign set.
Confusion: TP 27, FN 3, FP 2, TN 28, abstained 0.
Recall 0.9000, CI [0.7438, 0.9654]; precision 0.9310 (27/29);
FPR 0.0667, CI [0.0185, 0.2132]; abstention 0.0000.

| Language | TP | FN | FP | TN |
|---|---|---|---|---|
| English | 12 | 2 | 1 | 13 |
| Roman Urdu | 7 | 1 | 0 | 8 |
| Urdu | 8 | 0 | 1 | 7 |

| Kind | TP | FN | FP | TN |
|---|---|---|---|---|
| message | 23 | 3 | 2 | 24 |
| link | 4 | 0 | 0 | 4 |

Holdout misses: `w5s03` (English courier-charges wording, only urgency fired),
`w5s04` (English government-grant fee, no rule fired),
`w5s12` (Roman Urdu `inaam` without Urdu-script prize rule; score below 30).
Holdout false positives: `w5b02` (courier office holds my parcel),
`w5b25` (Urdu safety advice mentioning OTP).
These were recorded and **not tuned against**; the holdout hash stays frozen.

### W5 adversarial suite
20/20 scam variants flagged, 0/6 benign lookalikes flagged.
Recall 1.0000, CI [0.8389, 1.0000]; FPR 0.0000, CI [0.0000, 0.3903];
precision 1.0000; abstention 0.0000.
By category (TP/FN; benign TN): char_sub 4/0; homoglyph 2/0;
spacing_punct 4/0; mixed_lang 2/0; social_engineering 1/0; urgency 2/0;
url_obfuscation 5/0; benign_lookalike 6 TN.

## What shipped

- `text_normalizer.py`: NFKC, format/zero-width stripping, Cyrillic/Greek/Latin
  homoglyph folding, leet mapping, repeated-letter squash, spaced/dotted letter
  joining, safe-context clause stripping (self-disclosure and safety advice).
- `url_normalizer.py`: reverses `hxxp`/`hxxps`, `[.]`, `(.)`, `{.}`, `dot`,
  `[:]`, `[/]` obfuscation for matching only; never fetches URLs.
- `risk_fastpath.py` / `risk_core.py`: rules match across normalization variants
  once (no variant score inflation); overlapping rules for one reason now score
  at max weight instead of summing; context-aware OTP/credential patterns;
  tightened job/prize/parcel/bill patterns; version bumped to
  `rules-core-0.3.0`.
- `rule_diagnostics.py`: 12-rule catalog, overlap map (5 overlapping reason
  codes: otp_requested, credential_request, impersonation_language,
  prize_or_investment_lure, urgency_language), contradiction checks. Zero
  consistency violations across W5 corpora.
- Regression tests: `test_w5_adversarial.py` locks all 26 adversarial cases;
  `test_w5_diagnostics.py` covers overlaps, double-count, variant stability,
  contradiction detector; `test_w5_eval.py` locks corpus hashes and gates.
- Security: `test_w5_security.py` covers HMAC stability/normalization/purpose
  separation/key-length validation; tenant isolation across cached checks;
  malformed and oversized inputs (5001-char text, 2049-char URL, extra fields,
  invalid JSON, control chars); cache keys include ruleset + blocklist version
  so stale low verdicts invalidate on blocklist change; bounded eviction.
- CI: W3–4 accuracy gate (unchanged thresholds) plus W5 gate.

## Limitations

- Both W5 corpora were authored in-repo by the same builder; they are frozen
  and hash-locked, but are not independent field data or an external benchmark.
  N=60/26 gives wide confidence intervals; no broader accuracy claim is made.
- Holdout recall 90% / FPR 6.7% is the honest generalization gap on
  lookalike-heavy messages. Fixing those five cases would require a fresh
  holdout for an uncontaminated post-fix estimate.
- Safe-context stripping is heuristic; a scammer could add safety-advice text
  to evade. Future adversarial rounds should target this.
- Rule output has `confidence=null`; ECE is not measurable until a calibrated
  model exists.
- Blocklist and cache are in-memory per worker; Redis/shared persistence and
  live link/OCR analysis remain deferred. Docker Compose not run locally
  (Docker Desktop unavailable).

## Reproduce

From `backend/`: `pytest --cov=app --cov-report=term-missing`;
`python eval/run_eval.py --gate --out ../docs/accuracy-report-w3-4-regression.json`;
`python eval/run_w5_eval.py --gate --out ../docs/w5-acceptance-report.json`;
`ruff format --check . && ruff check . && mypy app tests eval && bandit -q -r app`.
