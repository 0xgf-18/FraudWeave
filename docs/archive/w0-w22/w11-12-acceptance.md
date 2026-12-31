# W11–12 Acceptance Report — Screenshot / Evidence / Complaint, WorkManager Sync, Accessibility

Status: **PASS on build, contract, test, and lint gates.** The W11–12
performance gate (memory + jank budgets) is **device-gated and unmeasured**:
no emulator or device was attached, so PSS (idle < 120 MB, decision < 220 MB),
janky frames < 1%, crash-free ≥ 99.5% and ANR < 0.1% remain open for the
W15–16 device run.
Implementation commit: `27da3cf`.

## Results

| Check | Result | Verdict |
|---|---|---|
| Backend `ruff format --check` / `ruff check` | clean | PASS |
| Backend `mypy app tests` | 0 issues | PASS |
| Backend `bandit -q -r app` | clean | PASS |
| Backend `pytest --cov=app` | 103 tests, 0 failed, 89% coverage | PASS |
| W3–4 accuracy gate | `gate_pass: true` | PASS |
| W5 generalization gate | `w3_4_regression_gate: true`, gate pass | PASS |
| OpenAPI snapshot | regenerated, contract test passes | PASS |
| Android `:app:testDebugUnitTest` | 49 tests, 0 failed (8 suites) | PASS |
| Android `:app:assembleDebug` | app-debug.apk 17.49 MB (unminified) | PASS |
| Android `:app:assembleRelease` | app-release-unsigned.apk **1.42 MB** | PASS |
| Base APK vs PAC ≤ 15 MB | 1.42 MB | PASS |
| Android `:app:assembleDebugAndroidTest` | 0.92 MB | PASS |
| `:benchmark:assembleBenchmark` | 34.97 MB | PASS |
| Android lint debug / release | 0 errors; 18 debug warnings (15 dependency updates, 2 pre-existing unused strings, 1 pre-existing `AppBundleLocaleChanges`) | PASS |

Toolchain: JDK 21, Android SDK 35, Gradle 8.9, Kotlin 2.0.21 + KSP,
AGP 8.7.3; added WorkManager 2.10.0, `androidx.hilt:hilt-work` 1.2.0 and
`hilt-compiler` 1.2.0.

## Shipped — backend

- `CheckKind.SCREENSHOT` with optional `evidence_id`; screenshot requests
  require `evidence_id` and reject `url`. Existing message/link shapes
  unchanged (`domain/checks.py`, `api/checks.py`).
- Risk Core scores screenshot caption text with the same multilingual rules
  (`risk_fastpath._payload`, `risk_core`): no caption → `inconclusive` /
  `insufficient_evidence`; caption text → provisional band. Cache key
  includes `evidence_id`; `evidence_refs` records `evidence:<id>`.
- `POST /api/v1/checks` verifies screenshot evidence ownership; foreign or
  missing evidence returns the same `404 not_found` (no existence leak).
- 9 new backend tests (`tests/test_w11_screenshot_contract.py`).

## Shipped — Android

- **Room v2** (`MIGRATION_1_2`, no destructive fallback): `evidence_uploads`
  table, history sync columns (`evidenceId`, `remoteDecisionId`, `syncStatus`,
  transient `syncPayload`).
- **Remote layer**: Retrofit API v1 client (register, refresh, checks,
  evidence upload/analyze/export), device registration + rotating refresh
  tokens with one 401 retry, BASIC logging debug only, cleartext allowed only
  for debug loopback (release `network_security_config` blocks cleartext).
- **WorkManager sync**: `EvidenceSyncWorker` (QUEUED → UPLOADED →
  VERIFIED/REJECTED, bounded attempts parked FAILED on terminal/max errors)
  and `CheckSyncWorker` (message/link full payload; screenshot waits for
  remote evidence id, then submits `kind=screenshot`; permanent validation
  errors mark FAILED, transient errors stay LOCAL). `syncPayload` is cleared
  after sync or failure. Hilt `WorkerFactory`, network constraint,
  exponential backoff, 15-minute periodic sync, one-time sync on new rows.
- **Screenshot flow**: system picker (`GetContent`), 5 MB cap, PNG/JPEG magic
  sniff + mismatch rejection, safe filename, SHA-256, app-private evidence
  store, optional caption, evidence status line in UI, unknown/inconclusive
  result card.
- **Complaint export**: pure `ComplaintExporter` renders case ID, UTC
  timestamps, risk band, score, reason explanations, next step, evidence
  status and limits; `ComplaintSharer` writes to app-private `exports/` and
  opens the share sheet via `FileProvider`.
- **Accessibility**: result card is a polite live region with a heading;
  check/history/onboarding titles are headings; onboarding page dots expose
  "N of M"; buttons keep text labels and ≥48 dp targets; no fixed `sp` text.
- 35 new Android unit tests (35 new total, 49 overall): screenshot rules,
  bytes validation, complaint rendering, evidence sync state machine, check
  sync payload/screenshot gating/permanent-vs-transient errors, auth
  registration/refresh/fallback.

## Limitations

- **Memory/jank budgets unmeasured**: device-gated; no emulator/device.
- **Connected UI tests not run**: `LocalizationUiTest` and new semantics
  compile into the androidTest APK but no TalkBack/device pass was executed.
- **Screenshot OCR is server-side only**: the device shows the rule verdict
  from the caption plus evidence upload/analyze status; the server's
  `analysis` JSON is stored on the evidence row but not yet rendered as a
  result card. No on-device OCR.
- **Remote decision not merged into UI**: synced checks keep the local
  verdict on screen and store `remoteDecisionId` for later reconciliation.
- **Tokens at rest**: access/refresh tokens live in app-private Room state
  without Keystore wrapping (deferred).
- **Release base URL is a build-time value**: pass
  `-Pscamstop.apiBaseUrl=https://host/api/v1/`; default points at the debug
  emulator loopback and cleartext is blocked in release.
- **Evidence files accumulate**: no local retention/cleanup policy yet.
- **No device evidence performance numbers**: local check latency figure
  remains the W9–10 JVM measurement.
