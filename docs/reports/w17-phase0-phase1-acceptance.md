# W17 Phase 0 + Phase 1 Acceptance Report

Date: 2026-12-31. Scope: Phase 0 baseline/schema and Phase 1 message/URL intelligence only. Phase 2 not started.

## Phase 0 — production baseline restored
- Reverted all uncommitted ML Kit Android prototype files/edits from `android/`.
- Preserved prototype source, tests, patch and trial notes in `docs/research/screenshot-ocr-prototype/` (outside Gradle source sets).
- APK comparison (debug):
  - clean production baseline: 18,317,275 bytes (~18.3 MB)
  - ML Kit prototype: 63,114,449 bytes (~63.1 MB)
  - restored with Phase 0 provenance code: 18,342,516 bytes (~18.3 MB, +25 KB vs clean baseline, no new dependency)
- Original-byte preservation: importer keeps original bytes for transcoded inputs at `<id>.original.bin`; normalized JPEG stays `<id>.bin`; PNG/JPEG originals remain single artifact. Room DB v3 migration `MIGRATION_2_3` adds provenance columns without destructive fallback.
- Artifact schema (backward compatible, additive): `artifact_role`, `original_sha256`, `original_media_type`, `original_size_bytes`, `normalization` in upload headers, `EvidenceItem`, `EvidenceRead`, evidence export bundle, Android `EvidenceEntity`/sync headers. Existing callers without headers default to `original` with hash/media/size mirroring the file.
- Migration `0006_evidence_artifact_schema` added. Schema verified through SQLAlchemy `create_all` and API tests; fresh SQLite `alembic upgrade head` still hits the pre-existing JSONB compile limitation in earlier migrations (not introduced here).
- Verified: backend evidence tests pass; Android unit tests + debug assemble pass; sync forwards derived provenance (new test). ML Kit dependency removed.

## Phase 1 — message + URL intelligence
Message (`app/services/message_intel.py`, `text_normalizer.py`, `risk_core.py`):
- Requested-action recognition across English, Roman Urdu and Urdu action verbs + OTP/code/credential objects, including spaced-letter obfuscation.
- Intent-chain finding (`intent_chain_social_engineering`): pressure + sensitive request (+ authority/action), with stage evidence and rule confidence.
- Benign-notice suppression: legitimate alerts/warnings (`do not share OTP`, transaction debits, official-number notices, Urdu warning) suppress impersonation/OTP/credential rule noise when no chain exists.
- Each generated finding carries `layer`, `confidence`, `evidence_ref`, `explanation`, `provenance`, `rule_version` in additive `DecisionRecord.findings` (default empty; existing API fields retained).

URL (`app/services/url_intel.py`, `reputation.py`, `worker/link_analyzer.py`, `deep_analysis.py`):
- Canonicalization for inspection preserves original; bounded two-round percent decoding; encoded delimiter/deep/nonstandard-port/nested/visible-vs-href checks.
- Mixed-script/punycode homograph detection; brand impersonation against official-domain map; evidence-bearing findings.
- Redirect chain: worker records each hop (`url`, `host`, `status`, `scheme`, flags), deep analysis assesses cross-registrable-domain hops, excessive length and loop-like revisits.
- Domain-reputation adapter interface (`DomainReputationAdapter`), deterministic `DictReputationAdapter`, TTL `CachedReputationAdapter`; optional injection into Risk Core; no network I/O and no unsafe bypass.
- Deep worker SSRF controls unchanged: shape validation, ports, DNS all-public check, pinned connect IP, per-hop revalidation, caps.
- Added new `ReasonCode`s and regenerated `docs/openapi.json`; Android existing DTOs ignore additive `findings` field.

## Evaluation (curated Phase 1 fixture; `backend/eval/phase1_eval.py`)
| Set | Total | TP | FN | FP | TN | Precision | Recall | FPR |
|---|---|---|---|---|---|---|---|---|
| Messages | 10 (5 scam, 5 benign hard negatives) | 5 | 0 | 0 | 5 | 1.00 | 1.00 | 0.00 |
| URLs | 10 (5 malicious, 5 official/benign) | 5 | 0 | 0 | 5 | 1.00 | 1.00 | 0.00 |

Small deterministic fixture, not a population benchmark; no claim of general-world accuracy.

## Regression / gates
- Backend full pytest: pass (140 tests; previously 133 + 7 new Phase 0/1 tests), including W0 contract, W7-8 deep link/SSRF tests, W15 eval/redteam tests, W6 evidence.
- Android: unit tests + `assembleDebug` pass; debug APK 18,342,516 bytes.
- OpenAPI snapshot regenerated and contract test passes.
- W0/W7-8/W15 acceptance gates remain green. Phase 2 not started.
- Residual limits: no server semantic ML model yet (no placeholder); reputation adapters are offline/injected (no external provider keys/network); deep-job findings propagated for chain assessment; Android UI does not yet render `findings`.
