# W1–2 Acceptance — Auth + Fast-Path Checks

Status: complete. Zero recurring cost; SQLite in tests, PostgreSQL in runtime.

## Delivered endpoints (mounted at `/api/v1`)

| Endpoint | Auth | Behaviour |
|---|---|---|
| `POST /devices/register` | none, rate-limited | creates device + opaque refresh session, returns 15-min HS256 access JWT and 30-day refresh token |
| `POST /auth/refresh` | refresh token, rate-limited | rotates refresh token, revokes old session; replay of rotated token revokes whole device family |
| `POST /auth/revoke` | bearer | revokes all device sessions immediately (access token stops working) |
| `GET /devices/me` | bearer | returns device_id + session_id |
| `POST /checks` | bearer | fast-path rules, persists DecisionRow, returns DecisionRecord (`provisional`, advisory) |
| `GET /checks/{id}` | bearer + owner | foreign and missing IDs both return 404 (no existence leak) |

## Security implementation

- Access JWT: HS256, issuer/audience/typ checked, 15-min TTL, `jti`, `sid`, `sub`; secret >= 32 bytes, ephemeral in dev/test, required in staging/production.
- Refresh token: 256-bit opaque, only SHA-256 hash stored; reuse detection kills family.
- Every authenticated request checks session revocation in DB (not stateless-only).
- Strict Pydantic request bodies (`extra="forbid"`); validation errors never echo submitted values.
- Auth rate limit returns 429 envelope with `retry_after_seconds` (in-process limiter now; Redis-backed limiter planned with cache layer).
- Raw check content is not stored in DecisionRow; only artifact SHA-256, reason codes, limits, versions and timestamps.

## Fast-path rules (W1–2)

Rule-based only, no external calls, no paid APIs, no LLM in decision path. Reason codes: OTP request, credential request, impersonation language, prize/investment lure, urgency, shortener, http, punycode, IP-literal URL, URL userinfo. Risk bands: `<30 low`, `30–59 suspicious`, `>=60 high`. Always `provisional`; `confidence=None`; `limits` says rule-based / not proof / not a guarantee.

## Verification

- 36 tests passed, 93% coverage (ruff format/check, mypy strict, bandit clean).
- Local HTTP check p95: **24.26 ms** (p50 21.65 ms, p99 25.28 ms, 100 calls, SQLite, TestClient) — inside 250 ms gate for the fast path.
- OpenAPI snapshot regenerated; 8 paths, HTTPBearer security scheme.
- Alembic offline SQL renders migration `0002_device_sessions` (device app_version + sessions with unique token hash and FK cascade).

## Not verified locally

- Live PostgreSQL/Redis via Docker Compose (Docker Desktop not installed on this PC).
- Redis-backed distributed rate limit/cache — deferred to W3–4 as planned.
- Accuracy numbers (recall/FP) — evaluation harness belongs to W3–4; no accuracy claim made.

## Deferred to W3–4

Risk Core scoring + calibrated model, Redis decision/indicator cache, evaluation harness on independent Urdu/Roman-Urdu test set, blocklist deltas, deep job queue.
