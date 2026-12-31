# FraudWeave — Build Plan

**Connect the Signals. Stop the Scam.**

FraudWeave is a digital fraud intelligence and prevention platform that detects suspicious messages, phishing links, fraudulent websites, manipulated payment evidence and connected scam campaigns. Stack: Kotlin + Jetpack Compose + Material 3 + FastAPI.

## Zero-cost rule

Local Windows dev; GitHub free source control/CI; free hosting only for demo phases; open-source models + rules; email/TOTP instead of paid SMS; seeded public/synthetic intelligence; no paid APIs; deploy only needed services. See `docs/zero-cost-policy.md`.

## Product promise

"FraudWeave connects the signals behind suspicious activity, shows the evidence behind its warning, and gives you a moment to stop before money leaves. It cannot guarantee safety."

## Precedence (release gates, in order)

1. Security
2. Accuracy / calibration
3. Performance (PAC v1.0)
4. UX / accessibility

A `provisional` or `inconclusive` verdict is always allowed. A falsely confident "safe" is never allowed.

## v1 scope

- Android: onboarding, text/link/screenshot check, decision card, seller receipt verify, evidence vault, complaint export, RTL Urdu, offline-first.
- FastAPI Risk Core: `/v1/check` fast path, async deep-analysis jobs, schema-validated DecisionRecord, versioned rules/models, reason codes, abstain state.
- Evidence Vault: quarantined upload, SHA-256 chain, Ed25519 signature, export bundle + verifier.
- Isolated workers: link sandbox (SSRF-safe), screenshot forensics (OCR/ELA/template/hash reuse).
- Platform Security Center: event ingestion, detections, session revoke, audit trail, model integrity.
- Reviewer dashboard.

Deferred: bank SDK, call interception, voice deepfake, federated learning, iOS.

## Repo layout

```text
/android     Kotlin, Compose M3, Room, Hilt, Retrofit/OkHttp, LiteRT
/backend     FastAPI, async SQLAlchemy/asyncpg, Alembic, Redis, Arq
/worker      Isolated analyzer containers
/dashboard   Reviewer web UI
/infra       docker-compose, proxy, CI, k6, security configs
/docs        ADRs, threat model, OpenAPI, PAC, test reports
```

## Core tables

users, devices, sessions, artifacts, decisions, indicators, indicator_edges, reports, evidence_bundles, audit_events, model_registry, security_events.

## Sprints (16 weeks)

- W0: git init, ADRs, threat model, OpenAPI contract, schema, CI skeleton.
- W1-2: backend skeleton; device auth; `/v1/check` fast path; DecisionRecord; tests. Gate: p95 <250ms cache hit.
- W3-4: Risk Core v1: rules, reason codes, HMAC indicators, blocklist deltas, abstain. Gate: accuracy harness (recall >=97%, FP <=2%).
- W5-6: Evidence Vault: quarantine upload, isolated worker, hash chain, export + verifier. Gate: tamper + IDOR tests.
- W7-8: deep analyzers + async jobs + provisional flow. Gate: SSRF/timeout/failure tests.
- W9-10: Android foundation: M3, RTL Urdu, UDF, Room, onboarding, check UI. Gate: local check <150ms; cold start pass.
- W11-12: screenshot/evidence/complaint flows; WorkManager sync; accessibility. Gate: memory + jank budgets.
- W13-14: Security Center + dashboard + detections + restore drill. Gate: scans clean; authz matrix; 8 detections.
- W15-16: external test set, red team, Macrobenchmark, k6, calibration, report + demo. Gate: full PAC + accuracy + security pass.

## Definition of done

- Builds: `./gradlew :app:assembleRelease`; `pytest`; Docker compose boots staging.
- Tests pass on low-end + mid-range device and backend load rig.
- Changed files listed; no stubs/TODOs in shipped paths.
- Zero unresolved critical/high security findings.

## CI gates

- Backend: ruff, mypy, pytest, bandit, semgrep, trivy, gitleaks, pip-audit.
- Android: lintRelease, unit tests, connected tests, MobSF, baseline profile, Macrobenchmark.
- DAST: OWASP ZAP staging scan; authz matrix; upload sandbox tests.
- Perf: k6 `/v1/check` (cache-hit p95 <250ms), evidence query p95 <200ms.
- Accuracy job separate and required; red speed run cannot merge.

## Security rules (non-negotiable)

- Uploads parsed only in isolated single-job workers; no DB creds, egress via allowlist proxy.
- Risk Core is read-only: no shell, no admin, no write SQL; models loaded by signed digest.
- Submitted content is data, never instructions; no tool-using LLM in decision path.
- Evidence PII store separated from pseudonymous indicator store; audit log hash-chained.
- Privileged actions require MFA + four-eyes; no "unhackable" or "99.9%" claims.

## Benchmarks (PAC v1.0)

Cold start <1.8s; jank <1%; memory idle <120MB / decision <220MB PSS; base APK <=15MB (models excluded); local check <150ms; cloud cache-hit p95 <250ms; evidence query p95 <200ms at N=100k, concurrency 50; crash-free >=99.5%; ANR <0.1%; no blocking model load; no background wake locks.

Low-end + mid-range reference devices; release builds; cold process; report p50/p95 and dataset/concurrency.


