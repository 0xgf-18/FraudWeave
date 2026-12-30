# W9–10 Acceptance Report — Android Foundation (Compose + M3, Offline-First)

Status: **PASS** on the W9–10 Android foundation gate (build + unit tests +
lint + local latency). Cold start is **unverified**: no device/emulator was
connected during this milestone; the Macrobenchmark module builds but has not
been run. Implementation commit: see `git log` for the W9–10 commit.

## Results

| Check | Result | Verdict |
|---|---|---|
| `:app:assembleDebug` | app-debug.apk 17.1 MB (debug, unminified) | PASS |
| `:app:assembleRelease` | app-release-unsigned.apk **1.15 MB** (R8 + resource shrink) | PASS |
| Base APK vs PAC ≤ 15 MB | release base APK 1.15 MB | PASS |
| `:app:assembleDebugAndroidTest` | app-debug-androidTest.apk 0.92 MB | PASS |
| `:benchmark:assembleBenchmark` | benchmark-benchmark.apk 34.97 MB | PASS |
| `:app:testDebugUnitTest` | 14 tests, 0 failures/errors/skipped | PASS |
| Local check latency (300 runs) | p50 0.120 ms, **p95 0.243 ms**, max 0.455 ms | PASS (PAC < 150 ms) |
| `:app:lintRelease` | 0 issues (any severity) | PASS |

Toolchain: JDK 21 (Temurin), Android SDK platform 35 / build-tools 35.0.0,
Gradle 8.9, AGP 8.x, Kotlin 2.0.21 + KSP. Wrapper (`gradlew`) committed so CI
reproduces the build without a local SDK path.

## Shipped

- **App shell** (`:app`): Kotlin + Jetpack Compose + Material 3; MainActivity
  + Hilt DI (`AppModule`), theme with dynamic-color-aware M3 palette.
- **Onboarding**: first-run flow gated on `AppPreferencesRepository`;
  language choice English / Urdu (RTL) before first check.
- **Check flow**: message/link input → `LocalRiskEngine` offline decision →
  decision card (band, reason codes, advisory), optional backend sync via
  `CheckRepository` (Retrofit) with offline-first fallback.
- **History**: Room (`AppDatabase`, entities + DAOs) persists decisions
  locally; history screen lists past checks, survives process death.
- **LocalRiskEngine**: deterministic rules mirroring backend Risk Core v1 —
  English, Roman Urdu and Urdu patterns, reason codes, band mapping, no
  network, no shell, pure function on input text/URL. Unit-tested (8 tests).
- **RTL / Urdu**: `values-ur/strings.xml`; layouts use start/end attributes so
  RTL flips automatically; `LocalizationUiTest` (androidTest) covers locale
  switch, not run here (no device).
- **Benchmark module** (`:benchmark`, `com.android.test` without the
  `androidx.benchmark` Gradle plugin, which requires `com.android.library`):
  `ColdStartBenchmark` measures `timeToInitialDisplayMs`;
  `scripts/cold_start_gate.ps1` parses the JSON report against the ≤ 2000 ms
  PAC gate. Not executed — see limitations.

## Gate evidence

- Unit tests: `LocalRiskEngineTest` (8), `CheckViewModelTest` (5),
  `LocalCheckLatencyTest` (1) — 14 passed, 0 failed.
- Latency recorded in test output:
  `LOCAL_CHECK_LATENCY runs=300 p50Ms=0.120 p95Ms=0.243 maxMs=0.455`
  (JVM unit-test conditions, not a device; device measurement pending).
- Lint release: 0 issues; HTML report at
  `app/build/reports/lint-results-release.html`.
- APK sizes measured on disk, release unsigned (no signing key committed).

## CI

`.github/workflows/ci.yml` gained an `android` job: setup-java 21 + Gradle
setup, then `:app:testDebugUnitTest`, `:app:lintRelease`,
`:app:assembleDebug :app:assembleDebugAndroidTest`, `:app:assembleRelease`,
`:benchmark:assembleBenchmark` — all offline-capable via the committed
wrapper.

## Limitations

- **Cold start unverified**: no emulator/device attached (hypervisor not
  available in this environment, Windows feature query required elevation).
  Run `scripts/cold_start_gate.ps1` on any device once
  `:benchmark:connectedBenchmarkAndroidTest` produces its JSON report; the
  ≤ 2000 ms PAC gate is currently claimed only as designed, not measured.
- **Memory/jank/APK-on-device metrics** (PSS < 120/220 MB, janky frames < 1%,
  crash-free ≥ 99.5%, ANR < 0.1%) are device-runtime metrics — unmeasured.
- Debug APK is 17.1 MB because debug builds are unminified with debug
  symbols; the PAC base-APK target is assessed against the release build.
- Release APK is unsigned; a release signing key must be provisioned before
  store publication (keystore stays out of the repo per zero-cost policy).
- Baseline profiles not yet generated (requires a device run; deferred with
  the cold-start measurement).
- Backend `LocalRiskEngine` rule parity is verified by unit tests only; no
  cross-checked parity harness against the Python rules yet (planned with
  the mobile contract coverage).
