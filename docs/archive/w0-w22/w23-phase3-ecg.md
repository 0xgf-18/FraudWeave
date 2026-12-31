# W23 — Phase 3: Evidence Correlation Graph & Campaign Intelligence

## Delivered
- Additive storage: `ecg_nodes`, `ecg_evidence`, `ecg_edges`, `ecg_submissions`, `ecg_campaigns`, `ecg_campaign_evidence` via Alembic `0007_ecg_graph`; prior migrations made SQLite-fresh-database compatible with PostgreSQL JSONB variants retained.
- ECG ingestion integrated with check decisions, evidence verification, and screenshot/evidence analysis; raw message content, narratives, phone digits, and payment identifiers are never stored in graph rows (hashes/masked labels only).
- Bounded correlation engine (`max_nodes=500`, edge scan bound, temporal window, max graph depth 4) with typed edges, independence-group fusion, duplicate suppression, temporal activity windows, and reviewer-verified global plane.
- Explainable campaign reports: four assessment classes, ordinal confidence only (`low|medium|high`), independent vs correlated evidence counts, known/unknown relationships, uncertainty list, verification map, ruleset version, and explicit `attribution_status=not_assigned`.
- Privacy: tenant scopes are HMAC-derived; private graph rows never join global campaigns; community submissions are quarantined until reviewer promotion; rejected/poisoned reports never enter trusted correlation. Withdrawal/rejection/expiry recompute campaigns and preserve original source records/audit chain.
- AuthZ: device routes and reviewer routes separated (`/api/v1/ecg/*` vs `/api/v1/security/ecg/*`); existing authz matrix and OpenAPI snapshot updated.

## Dedicated evaluation corpus
- Location: `corpus/phase3_ecg/`; separate from W18–W22 data.
- `dev.jsonl`: 6 synthetic graph scenarios; `locked.jsonl`: 10 frozen scenarios with `locked_eval.sha256.json` digest manifest.
- Harness: `corpus/scripts/eval_phase3_ecg.py`; benchmark: `corpus/scripts/bench_phase3_ecg.py`.
- Coverage: connected campaigns, reusable templates, different domains on same verified payment, phone-only weak links, shared hosting non-relationships, unverified/poisoned reports, conflicting reports, temporal decay, withdrawal, duplicate evidence replay, unseen campaign.

### Static baseline results (synthetic; not production precision claims)
| Metric | Dev (6) | Locked (10) |
|---|---:|---:|
| Assessment accuracy | 1.000 | 1.000 |
| Relationship precision / recall / F1 | 1.000 / 1.000 / 1.000 | 1.000 / 1.000 / 1.000 |
| False relationship rate | 0.000 | 0.000 |
| Mean ARI | 1.000 | 1.000 |
| Dedup accuracy | 1.000 | 1.000 |
| Confidence band alignment | 1.000 | 1.000 |
| Activity accuracy | 1.000 | 1.000 |
| Scenario latency p95 (SQLite, ms) | 197.9 | 205.1 |
| Peak traced memory | 2.72 MB | 2.87 MB |

Locked report: `corpus/phase3_ecg/reports/locked_static.json` (matches `locked_eval.sha256.json`).

### Benchmark (SQLite file; lower-bound sanity check)
- Fixture: 55 campaigns / 165 observations / 330 nodes / 495 edges within the 500-node cap.
- Fusion read-only p50 355.1 ms, p95 369.7 ms; indexed graph edge+node query p50 132.3 ms, p95 189.6 ms; peak traced 6.66 MB.
- PostgreSQL and target hardware timings remain to be measured on deployment. Correlation is bounded/background-safe; very large scopes truncate deterministically at 500 nodes.

## Tests
- `backend/tests/test_phase3_ecg.py`: tenant isolation/IDOR, explainable reports, dedup counts, community quarantine, reviewer verify/withdraw, rejected poison, own evidence withdrawal preserving decisions/audit, invalid submission/graph inputs.
- `backend/tests/test_phase3_ecg_eval.py`: frozen locked digest + metric gates.
- `backend/tests/test_phase3_ecg_migration.py`: fresh database upgrade → downgrade → upgrade.
- Existing OpenAPI, authz matrix, and full backend regression suite remain green.

## Known limits / next phase
- Correlation is structural and rule-based; no operator/person attribution is inferred.
- No IP/hosting-provider entity is modeled intentionally, so shared hosting/IP alone yields no relationship.
- Screenshot ingestion records hashed findings and links; OCR/image field extraction remains Phase 4 work.
- Ordinal confidence is not a calibrated probability; numeric calibration requires labeled production data.
