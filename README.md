# FraudWeave

**Connect the Signals. Stop the Scam.**

FraudWeave is a digital fraud intelligence and prevention platform that detects suspicious messages, phishing links, fraudulent websites, manipulated payment evidence and connected scam campaigns.

Backend: FastAPI + PostgreSQL + Redis. Backend, reviewer dashboard, and Android client shipped through W15–16. Accuracy gates pass; device-gated PAC metrics and PostgreSQL staging load run remain open (`docs/w15-16-acceptance.md`).

## Public release

- **Download (Android 8.0+, signed APK):** https://github.com/0xgf-18/FraudWeave/releases/latest
- **Website (English / اردو):** https://0xgf-18.github.io/FraudWeave/
- **Privacy policy:** https://0xgf-18.github.io/FraudWeave/privacy.html
- **Obtainium:** add `https://github.com/0xgf-18/FraudWeave` as a source.
- The release APK is offline-first: message, link, and screenshot-caption checks, local history, complaint export, English/Urdu UI, and an optional GitHub update check. No backend is deployed, so server-dependent features (Evidence Vault, deep link sandbox, image forensics, reviewer dashboard, Security Center) are **not available** to app users; the app ships with no API endpoint configured.
- Release engineering: `docs/release-process.md` · Distribution and F-Droid status: `docs/distribution.md` · Rule-pack infrastructure: `docs/detection-rule-packs.md`.

## Promise

FraudWeave helps identify suspicious activity, connects the evidence, and gives the user a moment to stop before money leaves. It does not guarantee safety.

## Brand and compatibility

- Public product name: **FraudWeave** (tagline: *Connect the Signals. Stop the Scam.*).
- The Android package/application ID remains `com.scamstop.app`; release signing identity is unchanged, so FraudWeave APKs install as upgrades over existing builds.
- Backend `SCAMSTOP_*` environment variables, API routes, JWT/HMAC identifiers, database identity and historical evaluation records are intentionally preserved for compatibility and provenance.
- Rename audit: `docs/brand/fraudweave-rename-audit.md` · Brand availability: `docs/brand/fraudweave-brand-availability.md` · Privacy policy: `docs/privacy-policy.md` · Release notes: `release/android/README.md`.
- Brand remains proposed pending formal trademark clearance; no public release is published by this migration.

## Current status: W15–16 shipped (external set, red team, load rig, release packaging)

- External frozen test set + calibration harness: `eval/run_w15_eval.py`
  → `docs/w15-external-eval.json` (53 rows, recall 1.00, FPR 4.55%, 0
  contradictions; W5/W3–4 regression gates still pass).
- Red team: `docs/red-team-w15.md` + `tests/test_w15_redteam.py` (0 open
  critical/high; MFA TOTP + four-eyes revoke approval closed).
- Load rig: `infra/load/load_rig.py` (executed, `docs/w15-load-report.json`:
  cache-hit p95 221.85 ms pass; evidence 100k/50c p95 1592 ms **fail on SQLite**)
  and k6 script `infra/k6/check_load.js` for PostgreSQL staging.
- Android: env-driven release signing (verified v2-signed with temp keystore),
  cold/warm/jank Macrobenchmark module, release APK 1.42 MB
  (`release/android/`, checksum), 49 unit tests, 0 lint errors.
- Demo bootstrap: `scripts/setup-demo.ps1` (SQLite demo + fresh local secrets +
  dashboard URL). Device runbook: `docs/w15-device-runbook.md`.
- Gate verdict: accuracy PASS, automated security PASS with exceptions, PAC
  **PARTIAL/FAIL pending device + staging runs** — details in
  `docs/w15-16-acceptance.md`.

## W13–14 (complete)

Security Center shipped: append-only `security_events` and correlated
`detections` (8 deterministic rules: auth failure burst, refresh-token reuse,
rate-limit burst, evidence upload burst, evidence rejection spree, high-risk
check burst, SSRF-blocked job, audit-chain integrity failure), reviewer-only
`/api/v1/security/*` API authenticated by `X-Reviewer-Key`
(`SCAMSTOP_REVIEWER_KEYS`), hash-chained audit entries for detection and
revocation actions, self-hosted reviewer dashboard at `/dashboard/` with CSP,
and an executable backup/restore drill (`backend/scripts/restore_drill.py`,
report in `docs/restore-drill-report.json`, runbook in
`docs/runbook-backup-restore.md`). Gates: 123 backend tests / 90% coverage,
authz matrix over all 23 API operations, bandit + pip-audit clean
(`cryptography` bumped to 50.x), restore drill 5/5 checks. Details:
`docs/w13-14-acceptance.md`.

## W11–12 (complete)

Screenshot/evidence/complaint flows shipped: backend `CheckKind.SCREENSHOT`
(evidence ownership check, inconclusive without caption, multilingual scoring
of caption text), OpenAPI snapshot regenerated; Android Room v2 migration,
Retrofit API v1 client with device registration + rotating tokens,
WorkManager evidence and check sync (bounded retries, payload cleared after
sync), system screenshot picker with 5 MB PNG/JPEG validation + SHA-256,
complaint text export via share sheet, and accessibility semantics
(liveRegion result card, headings, page indicator labels, RTL preserved).
Backend 103 tests / 89% coverage, W3–4 + W5 gates pass; Android 49 unit tests,
debug + release + androidTest + benchmark builds and lint pass. Memory/jank
budgets remain device-gated. Details: `docs/w11-12-acceptance.md`.

## W9–10 (complete)

Android foundation shipped: Compose + Material 3 app with onboarding,
message/link local check, decision card, Room history, Hilt DI, offline-first
`LocalRiskEngine` mirroring backend Risk Core rules (English / Roman Urdu /
Urdu), RTL Urdu strings, debug + release builds, androidTest APK, and a
`com.android.test` benchmark module for cold-start Macrobenchmark (device run
pending). Gate results and limits: `docs/w9-10-acceptance.md`. CI builds and
tests Android (`android` job in `.github/workflows/ci.yml`).

## W7–8 (complete)

Deep link analysis + async jobs + provisional flow shipped: link checks enqueue
an owner-scoped `analysis_jobs` row, an isolated `app.worker.link_analyzer`
subprocess performs SSRF-hardened fetching (http/https only, ports 80/443,
public-IP-only DNS check, pinned IP + SNI, validated redirects, 256 KiB cap,
timeout), and job results move the provisional decision to
confirmed/rejected/inconclusive without erasing fast-path warnings. SSRF /
timeout / failure gate: 17 W7-8 tests; full suite 94 passed, 89% coverage.
W3–4 and W5 gates preserved. Reports: `docs/w7-8-acceptance.md` (plus W5/W6).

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
