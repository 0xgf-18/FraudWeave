# W13–14 Acceptance Report — Security Center, Reviewer Dashboard, Detections, Restore Drill

Status: **PASS on build, contract, test, scan, authz-matrix, and restore-drill
gates.** Live PostgreSQL restore and the gitleaks local binary were not
available in this environment; both are named under Limitations.
Implementation commit: `deea59f`.

## Results

| Check | Result | Verdict |
|---|---|---|
| Backend `ruff format --check` / `ruff check` | clean | PASS |
| Backend `mypy app tests scripts` | 0 issues, 69 source files | PASS |
| Backend `bandit -q -r app scripts` | clean | PASS |
| Backend `pip-audit --progress-spinner off` | 0 known vulnerabilities (was 7 in cryptography 46.0.7; bumped to `>=50,<51`, installed 50.0.2) | PASS |
| Backend `pytest --cov=app` | **123 tests**, 0 failed, **90% coverage** | PASS |
| OpenAPI snapshot | regenerated: 22 `/api/v1` paths, 23 operations | PASS |
| W3–4 / W5 accuracy gates | still pass (full suite) | PASS |
| Authz matrix | 23 operations classified: 2 public, 12 device, 9 reviewer; anonymous never reaches a handler; reviewer key rejected on every device route (403 `forbidden_role`); device token rejected on every reviewer route (403), wrong reviewer key 401 `invalid_reviewer_key` | PASS |
| Detection rules | 8 rules, each triggered by a test | PASS |
| Restore drill | `ok: true`, 5/5 checks, tamper rejected, audit chain verified both sides | PASS |
| Dashboard JS syntax | `node --check app.js` clean | PASS |
| Secret scan | gitleaks action remains in CI; local binary absent | CI-gated |

## Shipped — Security Center (backend)

- New tables (Alembic `0005_security_center`): `security_events` (append-only,
  severity/source/event type, optional device, **HMAC-pseudonymised** subject
  hash, JSON payload capped at 4096 bytes) and `detections` (unique
  `(rule_id, subject_key)`, severity, status, summary, occurrence count,
  first/last seen, reviewer attribution).
- `app/services/security_center.py`: event recording with deterministic rule
  evaluation, upsert/reopen semantics (`resolved`/`false_positive` reopen on a
  new hit), hash-chained audit entries `detection.created` / `detection.updated`,
  best-effort emitter for auth paths, and integrity check.
- Hooked emitters: refresh-token reuse (critical), auth failures (invalid
  refresh, invalid access token, bad reviewer key), rate-limit hits, evidence
  uploads, evidence analysis/rejection, high-risk checks, SSRF-blocked jobs
  (`ssrf_blocked`, `host_allowlist_denied`, `port_not_allowed`,
  `unsupported_scheme`), and audit-chain verification failures.
- Reviewer auth (`app/security/reviewer_auth.py`): `X-Reviewer-Key` map
  (`SCAMSTOP_REVIEWER_KEYS`), constant-time compare across all entries, min
  24-char secrets; required outside dev/test.
- Reviewer-only API under `/api/v1/security`: `GET /me`, `POST /events`,
  `GET /events`, `GET /detections`, `GET /detections/{id}`,
  `PATCH /detections/{id}/status`, `GET /integrity`, `GET /devices`,
  `POST /devices/{id}/revoke` (revokes sessions, audits
  `device.sessions_revoked`, records `session.revoked`).
- Security headers on `/dashboard`: CSP `default-src 'self'`, `frame-ancestors
  'none'`, `Cache-Control: no-store`; global `nosniff`, `no-referrer`,
  `X-Frame-Options: DENY`.
- `cryptography` bump clears 7 pip-audit advisories; `pip-audit` added to dev
  dependencies and CI.

## Eight detections

| Rule | Trigger | Window | Severity | Subject |
|---|---|---|---|---|
| `auth_failure_burst` | ≥5 `auth.failure` | 300 s | high | subject hash |
| `refresh_token_reuse` | 1 `auth.refresh_reuse` | immediate | critical | global |
| `rate_limit_burst` | ≥3 `rate_limit.hit` | 300 s | medium | subject hash |
| `evidence_upload_burst` | ≥10 `evidence.uploaded` | 300 s | medium | device |
| `evidence_rejection_spree` | ≥3 `evidence.rejected` | 900 s | high | device |
| `high_risk_check_burst` | ≥10 `check.high_risk` | 600 s | medium | device |
| `ssrf_attempt_blocked` | 1 `worker.ssrf_blocked` | immediate | high | device |
| `audit_integrity_failure` | 1 `audit.integrity_failure` | immediate | critical | global |

## Shipped — reviewer dashboard

- Self-hosted static SPA at `/dashboard/` (no CDN, no inline script/style, no
  npm build chain): reviewer key unlock stored in `sessionStorage` only,
  tabs for Detections, Events, Devices, Integrity.
- Detections: status filter, acknowledge/resolve/false-positive actions,
  occurrence counts, subject and timestamps. Events: type filter and payload
  view. Devices: list + session revoke with confirmation. Integrity: on-demand
  run showing all four checks.
- Accessibility: labelled inputs and toolbar controls, ARIA tablist with
  arrow-key navigation, `aria-live` status line and integrity output, skip
  link, visible `:focus-visible` outlines. All DOM built with `textContent`
  (no `innerHTML`), CSP blocks external resources.

## Restore drill

- `backend/scripts/restore_drill.py`: logical dump of every table with tagged
  datetime/UUID/bytes encoding, canonical JSON backup, SHA-256 manifest,
  tamper-rejection check, restore into a fresh SQLite database, canonical
  content round-trip, and audit-chain verification on source and restored DB.
- Committed sample report `docs/restore-drill-report.json`: seeded source with
  1 device, 1 device session, 1 decision, 2 evidence items, 2 audit events and
  3 security events; `ok: true`; checks
  `backup_checksum`, `tamper_detected`, `content_round_trip`, `audit_chain`
  (`checked=2`), `source_audit_chain` all pass; restore took 155.1 ms.
- PostgreSQL runbook: `docs/runbook-backup-restore.md` (`pg_dump`/`pg_restore`,
  evidence archive, verification steps, failure table).

## Limitations

- **PostgreSQL restore not executed locally**: no Docker/Postgres server in
  this environment; the drill ran on SQLite. Runbook steps are written for
  PostgreSQL but remain to be rehearsed on a scratch database in staging.
- **gitleaks local scan not run**: binary not installed; CI keeps the
  gitleaks action. Local scans covered bandit, pip-audit, and ruff `S` rules.
- **Reviewer auth is static API keys, not MFA**: privileged actions use a
  single reviewer key per identity with audit attribution; MFA / four-eyes
  approval is not implemented. Keys should be rotated and injected from a
  secret manager in staging/production.
- **Dashboard has no browser E2E**: API, static-asset, CSP, and JS syntax are
  tested; no headless browser run.
- **Detection engine is deterministic and request-path synchronous**: burst
  counts use one indexed query per matching rule inside the caller's
  transaction; at high event volume move evaluation to a background worker.
- **No retention/archival policy** for `security_events`/`detections` yet.
- **Reviewer UI write actions are not CSRF-token protected**; they rely on the
  custom header key (not ambient cookies), so cross-site form posts cannot
  authenticate.
