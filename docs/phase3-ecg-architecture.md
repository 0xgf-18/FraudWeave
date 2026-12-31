# Phase 3 — Evidence Correlation Graph (ECG) Architecture

## 1. Source audit (W0–W22)
- `DecisionRecord` (`app/domain/decisions.py`) is append-only per check and already carries `findings` with `code`, `layer`, `confidence`, `evidence_ref`, `provenance`, `rule_version`.
- `EvidenceItem` + evidence vault stores owner-scoped bytes, hashes, artifact provenance and isolated analysis output (`analysis` JSON).
- Device Bearer auth (`AuthContext.device_id`) is the existing tenant boundary; reviewer key/TOTP is the privileged path; HMAC identifiers already provide pseudonymous subject hashes.
- W7/W8 SSRF guards and isolated `browser_worker`/`link_analyzer`/`evidence_analyzer` remain unchanged; ECG performs no network fetches and never executes content.
- Reuse: SQLAlchemy async models/migrations, Pydantic v2 contracts, `AuditEvent` chain, taxonomy categories, existing `/api/v1` prefix and OpenAPI snapshot.

## 2. Storage decision
PostgreSQL (existing engine) with JSONB-safe SQLAlchemy types; no new graph database. SQLite remains supported for tests via the same models. Bounded BFS/union queries use indexed scope/node/type/identity columns.

## 3. Data model
- `ecg_evidence`: one row per source observation (detector evidence, community submission, reviewer verification). Stores scope, source, detector, rule version, independence group, ordinal confidence, observed/valid timestamps, status (`active|withdrawn|expired|corrected|revoked`), verification (`system_derived|community_unverified|verified|rejected`), redacted payload.
- `ecg_nodes`: typed node (`message`, `url`, `domain`, `redirect_destination`, `website`, `website_form`, `brand_identity`, `phone_indicator`, `payment_beneficiary`, `screenshot_finding`, `transaction_evidence`, `scam_report`, `potential_campaign`, plus derived `message_template`). Raw messages are never stored: message nodes keep only a salted fingerprint and bounded derived features. Phone/payment labels are masked.
- `ecg_edges`: typed relationship, both node FKs, evidence FK, `edge_type`, ordinal confidence, detector/rule version, independence group, first/last observed, validity window, status, safe attributes. Unique per `(scope, src, dst, edge_type, evidence_id, independence_group)` keeps repeated observations idempotent while evidence rows preserve lineage.
- `ecg_submissions`: untrusted community report quarantine; never enters the trusted graph until reviewer verification promotes normalized indicators.
- `ecg_campaigns` + `ecg_campaign_evidence`: recomputable campaign snapshots (assessment enum, activity, ordinal confidence, first/last seen, independent report count, structured explainable report JSON).
- `audit_events` stores immutable ECG audit entries; graph rows are append/status-transition, original detector findings are copied into evidence payload and never rewritten.

## 4. Isolation and anti-poisoning
- Every private row uses `scope_key = "tenant:" + HMAC(device_id)`; `global` is the only shared plane. Private checks/evidence stay tenant-scoped.
- Cross-user/global correlation accepts only reviewer-verified promoted indicators; community submissions start `community_unverified` and rejected/duplicate/flooded reports are quarantined. Shared scope carries no device ID, raw message, or user relation.
- Device endpoints filter by scope; reviewer endpoints require reviewer auth; graph responses omit other tenants' identifiers. No endpoint returns raw messages or exposes tenant adjacency.
- Association never implies criminal identity: report fields separate infrastructure assessment from person/organization attribution and state `attribution_status="not_assigned"`.

## 5. Fusion and campaigns
- Independence group is one source artifact observation; multiple detectors on the same source share one group and are counted once. Repeated observations of the same source dedupe. Fusion retains every original finding with lineage and computes `independent_groups` vs `correlated_signals`.
- Campaigns are connected components over strong relationship types, with weak links (shared phone/template alone) capped at `possible_relationship`. Bounded BFS depth (default 3, max 4), max 500 nodes, temporal window filter.
- Confidence is ordinal (`low|medium|high`) until calibrated. Temporal decay only moves activity (`active` ≤14d, `dormant` ≤60d, `ended` older) and confidence band; no fabricated probability.
- Withdrawal/correction marks evidence inactive, drops associated edges, and recomputes affected scope; campaign snapshots are updated and audited.

## 6. Migration strategy
Alembic revision `0007_ecg_graph` adds six tables and indexes with no changes to existing tables. Upgrade/downgrade tested on a fresh SQLite database; PostgreSQL uses the same operations/JSON variant. API remains additive under `/api/v1/ecg/*`, and OpenAPI snapshot is regenerated after implementation.
