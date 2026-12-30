# ScamStop

Fraud intelligence and prevention platform. Backend: FastAPI + PostgreSQL + Redis.
Android client (Kotlin + Jetpack Compose + Material 3) starts in W9.

## Promise

ScamStop helps identify suspicious activity, explains the evidence, and gives
the user a moment to stop before money leaves. It does not guarantee safety.

## Current status: W1–2 complete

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
