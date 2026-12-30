# ScamStop

Fraud intelligence and prevention platform. Backend: FastAPI + PostgreSQL + Redis.
Android client (Kotlin + Jetpack Compose + Material 3) starts in W9.

## Promise

ScamStop helps identify suspicious activity, explains the evidence, and gives
the user a moment to stop before money leaves. It does not guarantee safety.

## Current status: W6 complete

Evidence Vault shipped: owner-scoped quarantined upload (allowlisted media,
streaming 5 MiB cap), isolated single-job worker process (minimal env, no DB
imports, magic/structural validation, timeout), SHA-256 hash-chained audit log
with tamper verification, and Ed25519-signed export bundles with an independent
verifier CLI. Tamper + IDOR gate: 11 W6 tests; full suite 77 passed, 92%
coverage. W3–4 and W5 accuracy gates preserved. Reports: `docs/w5-acceptance.md`,
`docs/w6-acceptance.md`. W5 summary: independent holdout recall 0.9000 / FPR
0.0667; adversarial suite 100% scam recall / 0 benign FPs; W3–4 1.0000 / 0.0000.

## W3–4 (complete)

Risk Core v1 shipped: multilingual rules (English/Roman Urdu/Urdu), HMAC
blocklist seed with delta feed, short-message abstain, content-addressed
decision cache, accuracy harness. Frozen 70-item eval: **recall 1.0000
(35/35, 95% CI 0.9011–1.0000), FPR 0.0000 (0/35, CI 0–0.0989)**, 47 tests,
92% coverage, local cache-hit p95 26.83 ms. Report:
`docs/accuracy-report-w3-4.json`; details `docs/w3-4-acceptance.md`.

## W1–2 (complete)

Auth + fast-path checks shipped: device register, 15-min access JWT, rotating
refresh tokens (reuse revokes family), session revocation, rate limiting,
`POST /api/v1/checks` rule-based provisional decisions, owner-only check reads,
migration 0002 device sessions. 36 tests, 93% coverage, local HTTP check p95
24 ms. Details: `docs/w1-2-acceptance.md`.

## W0 baseline

- [x] Git repo + architecture ADR
- [x] Threat model and trust boundaries
- [x] Versioned OpenAPI snapshot (`docs/openapi.json`, v0.1.0)
- [x] `DecisionRecord` schema + lifecycle transitions
- [x] `/healthz` and `/readyz`
- [x] Alembic baseline migration (devices, decisions, audit_events)
- [x] Docker Compose dev stack (Postgres 16, Redis 7, API)
- [x] Tests: 19 unit/integration/contract tests (76% coverage)
- [x] CI: ruff format/lint, mypy, bandit, pytest-cov, gitleaks
- [x] No secrets or evidence committed

See `PLAN.md`, `docs/w0-acceptance.md`, and `docs/zero-cost-policy.md`.

## Local dev (Windows)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest --cov=app
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Health: http://127.0.0.1:8000/healthz · Readiness: http://127.0.0.1:8000/readyz

`/readyz` returns 503 locally until PostgreSQL and Redis are up
(`docker compose up -d` on a machine with Docker Desktop).

## Zero-cost rule

No paid APIs, models, SMS gateways, or hosting. See `docs/zero-cost-policy.md`.
