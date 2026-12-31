# W3–4 Acceptance — Risk Core v1 + Accuracy Harness

Status: gate passed on frozen set `eval/scamstop_eval_v1.jsonl` (70 items:
35 scam / 35 benign; English, Roman Urdu, Urdu; 65 messages + 5 links).
Zero cost: no paid APIs, no external calls, no LLM in decision path.

## Delivered

- **Risk Core v1** (`app/services/risk_core.py`): deterministic multilingual
  rules (English / Roman Urdu / Urdu), reason codes, rule + blocklist scoring,
  provisional verdicts (`low <30`, `suspicious 30–59`, `high >=60`), abstain
  (`inconclusive`) for short messages with no signal.
- **HMAC indicators** (`app/services/blocklist.py`): seed indicators hashed with
  domain-separated HMAC (`purpose=intel_blocklist`), only hashes retained;
  raw indicator values never returned in decisions or delta feed.
- **Blocklist deltas**: `GET /api/v1/intel/blocklist/delta?since=...` (auth
  required). Handles current version (empty), previous version (added/removed),
  unknown/older (full snapshot).
- **Decision cache** (`app/services/decision_cache.py`): bounded TTL cache by
  content hash; cache hit gets fresh `decision_id` and timestamps; each check
  still persisted with device ownership.
- **Accuracy harness** (`eval/run_eval.py`): Wilson 95% intervals, class
  balance by language/channel, confusion matrix, abstention rate, misses/FP,
  deterministic `--gate` exit code; wired into CI.

## Accuracy result (Risk Core v1, rules-core-0.2.0)

| Metric | Value | 95% Wilson CI | Target |
|---|---|---|---|
| Recall (scam flagged) | 1.0000 (35/35) | [0.9011, 1.0000] | >= 0.97 |
| False-positive rate | 0.0000 (0/35) | [0.0000, 0.0989] | <= 0.02 |
| Precision | 1.0000 | — | — |
| Abstention | 0.0286 (2/70) | — | reported |
| ECE | N/A | — | not calibrated yet |

Report: `docs/accuracy-report-w3-4.json`. Dataset hash is recorded in report
(`dataset_sha256`). Full CI widths are reported honestly: small N gives wide
intervals; this passes the W3–4 numeric gate but is not a production accuracy
claim. Next evaluation expands with consenting volunteer samples and public
advisory examples; ECE waits for a calibrated probability model.

## Verification

- 47 tests passed, 92% coverage; ruff format/check, mypy strict (41 files),
  bandit clean.
- Accuracy gate: `python eval/run_eval.py --gate` exit 0.
- Local cache-hit HTTP check latency: p50 22.69 ms, **p95 26.83 ms**,
  p99 28.89 ms (100 calls, SQLite/TestClient) — inside 250 ms gate.
- OpenAPI snapshot regenerated: 9 paths including intel delta feed.

## Caveats / deferred

- Seed intel uses RFC 2606 `.example` domains and fabricated numbers.
- In-memory blocklist/cache is per-worker; Redis/shared store for multi-worker
  production belongs with deployment hardening (still zero-cost local dev).
- Link fetching, screenshot forensics, OCR, URL reputation APIs are not in
  Risk Core v1.
- Deep-analysis job queue and human review remain later phases.
