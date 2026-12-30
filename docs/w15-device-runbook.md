# W15–16 Device + Staging Runbook (device-gated gates)

These gates were **not executed** in the build environment (no adb/emulator/
Docker). Run them on a low-end and a mid-range Android device and a staging
Postgres/Redis stack, then paste the outputs into `docs/w15-16-acceptance.md`.

## 1. Android device gates

Prereqs: JDK 21, Android SDK 35, `adb`/`emulator` on PATH, a debug or released
device, backend reachable from the device (release builds block cleartext; use
HTTPS or a debug build with `adb reverse tcp:8000 tcp:8000`).

```powershell
cd android
# Release build (unsigned by default; sign with env vars on the release machine):
#   SCAMSTOP_RELEASE_STORE_FILE, SCAMSTOP_RELEASE_STORE_PASSWORD,
#   SCAMSTOP_RELEASE_KEY_ALIAS, SCAMSTOP_RELEASE_KEY_PASSWORD
.\gradlew.bat :app:assembleRelease

# Optional signed check (apksigner ships with build-tools):
& "$env:ANDROID_HOME\build-tools\35.0.0\apksigner.bat" verify --verbose `
  app\build\outputs\apk\release\app-release-unsigned.apk

# Install + connected instrumentation tests:
adb install -r app\build\outputs\apk\debug\app-debug.apk
.\gradlew.bat :app:connectedDebugAndroidTest

# Cold/warm/jank Macrobenchmark (module ships coldStartup, warmStartup, scrollFrameTiming):
.\gradlew.bat :benchmark:connectedBenchmarkAndroidTest
.\scripts\cold_start_gate.ps1 -MaxMedianMs 1800   # PAC cold start < 1.8 s
```

Record Macrobenchmark JSON from `benchmark\build\outputs\androidTest-results\`
(p50/p95 `timeToInitialDisplayMs` and `frameDurationCpuMs` jank).

Manual PAC measurements on each reference device (release APK):

```powershell
# Idle + post-decision PSS (targets <120 MB idle, <220 MB decision)
adb shell dumpsys meminfo com.scamstop.app | Select-String "TOTAL PSS"
# Janky frames < 1% after navigating check/history for 60 s
adb shell dumpsys gfxinfo com.scamstop.app reset
# Crash-free >= 99.5%, ANR < 0.1% (24h pilot or monkey run)
adb shell monkey -p com.scamstop.app --throttle 200 5000
adb logcat -d -b crash | Select-String "com.scamstop.app"
# No background wake locks
adb shell dumpsys power | Select-String "Wake Locks"
```

Also confirm on-device: RTL Urdu onboarding, TalkBack pass over
`LocalizationUiTest`, offline check, screenshot import → evidence sync,
complaint export share sheet.

## 2. Staging Postgres/Redis + k6 load gate

```bash
# From repo root, with Docker running and real env secrets exported:
docker compose up -d --build
curl -sf http://127.0.0.1:8000/readyz
curl -sf -X POST http://127.0.0.1:8000/api/v1/devices/register \
  -H "Content-Type: application/json" -d '{"platform":"test"}'
# Seed 100k evidence rows, warm one check, export EVIDENCE_ID, then:
k6 run -e BASE_URL=http://127.0.0.1:8000 -e EVIDENCE_ID=<uuid> infra/k6/check_load.js
```

Targets: `check_cache_hit` p95 < 250 ms; `evidence_query_n100k` p95 < 200 ms at
concurrency 50. Local SQLite Python-rig numbers are in
`docs/w15-load-report.json`; Postgres/Redis numbers must replace them here.

## 3. Staging boot + backup/restore

```bash
docker compose up -d --build          # expect api + postgres + redis healthy
curl -sf http://127.0.0.1:8000/readyz
# Follow docs/runbook-backup-restore.md PostgreSQL section into a scratch DB.
```

## 4. DAST / scanners

- OWASP ZAP baseline against `http://127.0.0.1:8000` with a reviewer key and a
  device token; fix all high findings.
- MobSF scan of `release/android/scamstop-0.2.0-release-unsigned.apk` (or the
  signed build).
- `gitleaks detect --source .` locally or rely on the CI gitleaks action.
