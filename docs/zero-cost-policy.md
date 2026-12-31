# Zero-Cost Build Policy

FraudWeave stays at zero recurring cost through every phase.

1. Develop and test locally on Windows (venv, pytest, FastAPI TestClient).
2. Source control on GitHub free private repo; GitHub Actions free minutes.
3. Hosting: local Docker Compose first; a free-tier demo only when a phase needs it.
4. Open-source models and rule-based detection only; no paid AI APIs.
5. Auth: email magic link / authenticator TOTP; no paid SMS gateways.
6. Seed fraud intelligence from public advisories, synthetic lures, and consenting samples.
7. No paid third-party APIs for links, screenshots, or scoring.
8. Deploy only services needed for the current phase (Postgres + Redis + API locally).

## Approved tools

- Python 3.12+ (dev machine has 3.14), FastAPI, SQLAlchemy, Alembic, Redis, pytest,
  ruff, mypy, bandit, Semgrep/Gitleaks in CI, Docker (when installed), Android SDK
  (when Android phase starts).
- Optional free tiers: GitHub Actions, Supabase/Neon free Postgres or Render/Fly
  free web service only for demo; never required to run the repo.

## Cost guardrails

- No credit card entered for any service.
- Every new dependency must be open-source and free at this project's scale.
- If a feature needs a paid API, replace it with a local rule/model or defer it.
