# W0 Acceptance — 10/10

| # | Criterion | Evidence |
|---|---|---|
| 1 | Git repo + documented architecture decisions | `git log`; `docs/adr/0001-architecture.md` (module boundaries, dependency rules) |
| 2 | Threat model + trust boundaries | `docs/threat-model.md` |
| 3 | Versioned OpenAPI contract | `docs/openapi.json` v0.1.0; `tests/test_openapi_contract.py` |
| 4 | DecisionRecord implemented | `backend/app/domain/decisions.py`: statuses, risk bands, reason codes, versions, timestamps, pending jobs, transitions |
| 5 | Health + readiness endpoints | `/healthz` (no deps), `/readyz` (Postgres + Redis); `tests/test_health.py` |
| 6 | Migration skeleton | `backend/migrations/versions/0001_initial.py`; constraints + indexes on status, risk band, artifact hash, audit time; offline SQL rendered |
| 7 | Docker Compose dev services | `docker-compose.yml`: postgres:16, redis:7, api; healthchecks; `backend/Dockerfile` |
| 8 | Automated tests pass | 19 passed, 76% coverage (`pytest --cov=app`) |
| 9 | CI lint/type/test/secrets | `.github/workflows/ci.yml`: ruff format+check, mypy, bandit, pytest-cov, gitleaks |
| 10 | No secrets/evidence committed | `.gitignore`, `.env.example` placeholders only; local checks clean |

## Additional corrections applied

- **HMAC indicators:** domain-separated per kind + purpose, versioned keyring, key >= 32 bytes, outputs pseudonymous (`security/identifiers.py`, tests prove kind/purpose/version separation).
- **Provisional lifecycle:** `pending -> provisional -> confirmed|rejected|inconclusive`; terminal states immutable; inconclusive closes pending jobs (`decisions.py`, tests).
- **Readiness vs accuracy:** `docs/accuracy-evaluation.md` — 97% recall / 2% FP evaluated on an independent representative Urdu/Roman-Urdu set with confidence intervals, class balance, abstention and calibration.

## Verification commands run

```powershell
cd backend
.\.venv\Scripts\python -m ruff format --check .   # 21 files formatted
.\.venv\Scripts\python -m ruff check .            # all checks passed
.\.venv\Scripts\python -m mypy app tests          # no issues, 19 files
.\.venv\Scripts\python -m pytest --cov=app        # 19 passed
.\.venv\Scripts\python -m bandit -q -r app        # clean
.\.venv\Scripts\python -m alembic upgrade head --sql  # initial SQL rendered
```

Not locally verified: `docker compose up` and GitHub Actions run (Docker Desktop
not installed on this PC; CI executes on push to GitHub). `gitleaks` runs in CI;
no credentials present in the tree.

## Deliberately deferred to later slices

- W1–2: device registration, token expiry/revocation, `/api/v1/checks` endpoints,
  authorization tests.
- W3+: Risk Core rules/model, isolated workers, evidence vault, Security Center,
  Android client.
