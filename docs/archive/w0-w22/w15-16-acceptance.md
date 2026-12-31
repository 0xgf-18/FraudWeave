# W15–16 Acceptance Report — External Set, Red Team, Load Rig, Release, Pilot Readiness

Status: **Accuracy PASS. Automated security PASS (MFA + four-eyes closed;
staging scanners/device runs remain open). PAC v1.0 PARTIAL / NOT PASSED —
device gates and PostgreSQL staging load run remain open.** No device/adb/emulator, Docker/PostgreSQL, k6, gitleaks binary
or OWASP ZAP were available locally; those gates are runnable via
`docs/w15-device-runbook.md` and must be recorded here before claiming full PAC.

## Results

| Gate | Result | Verdict |
|---|---|---|
| External test set (`eval/run_w15_eval.py --gate`) | 53 rows (31 scam / 22 benign; en/roman_ur/ur; message+link); recall 1.00 (95% CI 0.89–1.00), FPR 0.0455 (CI 0.008–0.218), precision 0.9688, 0 abstained, 0 contradictions; regression W3–4 and W5 gates true | PASS |
| Calibration / reliability | 209 scored across 4 corpora; external: `high` 12/13 scam (92.3%), `suspicious` 19/19 (100%), `low` 0/21 (0%); ECE/Brier null (rule output has no probability, declared) | PASS (declared-categorical) |
| Red team (`test_w15_redteam.py` + W5–W13 suites) | 0 open critical/high; 1 low rule FP, 2 medium deployment/device gaps; RT-02 MFA + four-eyes closed (TOTP + two-reviewer revoke approval); full table `docs/red-team-w15.md` | PASS with exceptions |
| Backend gates | ruff format/check, mypy (72 files), bandit clean; **133 tests, 0 failed, 90% coverage**; pip-audit 0 known vulns | PASS |
| Backend load rig (`docs/w15-load-report.json`) | 4 uvicorn workers + SQLite WAL, 100k evidence rows; `check_cache_hit` c10: p50 30.3 / **p95 221.85 ms** (<250 PASS); `evidence_query_n100k` c50: p50 379.66 / **p95 1592.49 ms** (<200 FAIL) | **FAIL** (SQLite stand-in; Postgres/Redis run pending) |
| Android build/lint/tests | `:app:testDebugUnitTest` 49/49 pass (8 suites); `:app:lintRelease` 0 errors / 18 warnings; `:app:assembleRelease` 1.42 MB unsigned; `:benchmark:assembleBenchmark` 34.97 MB with cold+warm+jank tests; androidTest APK 0.92 MB | PASS (build gate) |
| Android signing path | Temporary keystore + env vars → signed APK 1.44 MB, apksigner: v2 scheme **true** | PASS |
| Android cold start / jank / memory / ANR / crash-free | Real phone `NEW 26` Android 14: debug APK installed via USB + `adb reverse`, onboarding → Check flow produced High-risk result (`Provisional`) synced to backend (1 device, 1 decision); connectedDebugAndroidTest 2/2 pass; cold launch `am start -W` TotalTime 2035 ms first run, then **1719 / 1686 ms** (<1800 target, debug build). Macrobenchmark jank/memory/ANR 24h not run | PARTIAL |
| Staging `docker compose` + `/readyz` | Not run: no Docker/PostgreSQL/Redis locally | **NOT MEASURED** |
| Scans | bandit, pip-audit, ruff `S` clean; gitleaks/MobSF/ZAP not run locally | PARTIAL |
| Demo setup | `scripts/setup-demo.ps1 -NoStart` generated env secrets, created 8-table SQLite demo DB, printed dashboard/reviewer info | PASS |

Implementation commit: `b6fd65a`; MFA + four-eyes follow-up: `bc8511c`.

## External test set + calibration

- `backend/eval/scamstop_external_w15.jsonl`: hand-authored independent set
  (not copied from v1/W5), frozen before first run, SHA-256 in
  `docs/w15-external-eval.json`.
- Thresholds fixed before first run: recall ≥ 0.90, FPR ≤ 0.10, n ≥ 50,
  zero contradictions, plus W3–4 and W5 regression gates.
- One false positive (`ext038`, benign “send the address pin location”):
  matched OTP/credential `send … pin` rules → `high`. Recorded as RT-01; the
  external set was **not** edited after seeing the result.
- Calibration: rules are categorical with `confidence: null`; the harness
  reports observed scam rate per emitted band per corpus instead of a
  misleading ECE/Brier. External bands separate cleanly (`low` 0% vs
  `suspicious` 100%, `high` 92.3%).

## Red team

Six automated adversarial tests added: prompt-injection treated as data,
SQL metacharacters/zero-width/RTL/NUL payloads, forged `alg=none`/tampered JWT,
cross-tenant IDOR 404, oversized/mixed-shape/5 MiB+ uploads fail closed, and
reviewer-key brute force raising `auth_failure_burst`. Existing W6–W13 suites
cover SSRF, refresh reuse, rate limits, authz matrix, audit tamper, restore
tamper. Added reviewer MFA (RFC 6238 TOTP via `X-Reviewer-TOTP`, required in
staging/production through `SCAMSTOP_REVIEWER_TOTP_SECRETS`) and four-eyes
approval for device revocation (`X-Approver-Key`/`X-Approver-TOTP`, distinct
reviewer, both audited); dashboard updated with TOTP input and approver
prompts. Remaining open: RT-03 staging/scanner runs, RT-04 device run.

## Load rig

- k6 script shipped at `infra/k6/check_load.js` (scenarios c10 / c50, thresholds
  p95 250 ms / 200 ms).
- Python rig `infra/load/load_rig.py` spawns real uvicorn (4 workers), seeds
  100,000 evidence rows after device registration, warms `/checks`, then
  measures over real HTTP. Report `docs/w15-load-report.json`.
- **Finding:** check cache-hit passes at 221.85 ms; evidence query at
  concurrency 50 misses badly (1592 ms p95) on SQLite. This is a genuine load
  risk until measured on PostgreSQL/Redis staging; do not ship the evidence
  query target claim without that run.

## Real-device smoke (2026-12-31, USB debugging)

- Device: `NEW 26`, Android 14. Debug APK built with
  `-Pscamstop.apiBaseUrl=http://127.0.0.1:8000/api/v1/`, installed over USB,
  `adb reverse tcp:8000 tcp:8000` to local uvicorn SQLite backend.
- **Crash found and fixed:** first launch died with
  `No ActivityResultRegistryOwner was provided via LocalActivityResultRegistryOwner`
  at `CheckScreen` because `ProvideAppLocale` replaced `LocalContext` with a
  configuration context. `Localization.kt` now re-provides
  `LocalActivityResultRegistryOwner` (commit `89ead5c`).
- After fix: fresh install → 3-page onboarding → Check screen; scam message
  (`URGENT your bank account blocked share OTP now`) returned High-risk signs
  (asks one-time code, impersonation, urgency; status Provisional); backend
  recorded 1 device and 1 decision. No crash in crash buffer.
- **Gallery format fix (`39179d5`):** selecting a gallery GIF/HEIC/WebP
  showed red "Only PNG and JPEG screenshots are supported." ScreenshotImporter
  now locally transcodes any decodable non-PNG/JPEG image to JPEG (max 2048 px,
  bounded decode + 5 MB cap). Re-tested with a GIF in the real Google Photos
  picker: `Selected: 1000008376.jpg`, backend status "verified by the server",
  `evidence_items` row `image/jpeg`.
- `:app:connectedDebugAndroidTest`: 2 tests passed on the phone.
- Cold start (`adb shell am start -W`, debug build): 2035 ms immediately
  after install, then 1719 ms and 1686 ms after warm dex — under the 1.8 s
  target after first run; release + Macrobenchmark still preferred for PAC.

## Android release + packaging

- Release signing is env-driven in `android/app/build.gradle.kts`
  (`SCAMSTOP_RELEASE_STORE_FILE`, `_STORE_PASSWORD`, `_KEY_ALIAS`,
  `_KEY_PASSWORD`); no keystore in repo. Without env vars the build reproduces
  the unsigned APK.
- Built artifact copied to `release/android/scamstop-0.2.0-release-unsigned.apk`
  (SHA-256 `87a677fe84596e3af3586b41a19654d5d03c74d9c91e56d4421c7022eb9e57c8`,
  1.42 MB) with `release/android/SHA256SUMS.txt`. APKs stay gitignored.
- New `W15Benchmarks.kt`: `warmStartup` and `scrollFrameTiming` in addition to
  existing `coldStartup`; `scripts/cold_start_gate.ps1` default aligned to
  PAC 1.8 s. Baseline profiles remain device-gated.
- `scripts/setup-demo.ps1`: zero-cost local demo bootstrap (venv, fresh
  gitignored `.env` secrets, SQLite schema, optional uvicorn start + dashboard
  URL and reviewer key).

## Gate verdict

- **Accuracy: PASS** (external + existing corpora).
- **Security: PASS automated (MFA + four-eyes closed); staging scanners/DAST
  and external staging/device runs pending.**
- **PAC v1.0: FAIL / PENDING** — backend evidence-query p95 fails local rig;
  device cold start, jank, memory, crash-free, ANR, baseline profiles, staging
  Docker boot, and connected UI tests are unmeasured. Final "full PAC gate"
  cannot be marked passed until `docs/w15-device-runbook.md` outputs are filled
  in.
