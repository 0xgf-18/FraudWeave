# FraudWeave — Current Architecture

**Connect the Signals. Stop the Scam.**

FraudWeave is a privacy-first Android scam checker with an optional self-hosted analysis backend. This file is the accurate map of what exists today; the early build plan is preserved at [`docs/archive/w0-w22/PLAN-early.md`](docs/archive/w0-w22/PLAN-early.md).

## 1. Public Android application (`android/`)

- Kotlin, Jetpack Compose Material 3, Hilt, Room, Coroutines/StateFlow, WorkManager, Retrofit/OkHttp.
- Package `com.scamstop.app`; version 0.2.5 (versionCode 7); Android 8.0+ (API 26), target API 35.
- Available on-device: message check (English, Roman Urdu, Urdu rule scoring), structural link check, screenshot-caption check, explainable verdicts, local history, complaint export, English/Urdu RTL UI, optional GitHub release update check.
- No backend endpoint is configured in release builds (`BACKEND_CONFIGURED=false`). No OCR, image forensics, live reputation lookup or account system.
- Build: `cd android && ./gradlew :app:testDebugUnitTest :app:assembleRelease`.

## 2. Self-hosted backend (`backend/`)

- FastAPI (Python 3.12), async SQLAlchemy, PostgreSQL, Redis, Alembic, Docker Compose.
- Implemented research/self-hosted capabilities: Risk Core and rule packs, Evidence Vault, isolated analyzers, website intelligence, Evidence Correlation Graph, reviewer dashboard, Security Center, image/payment forensics.
- These require your own deployment and are not part of the public APK.
- API contract: `docs/openapi.json`; architecture: `docs/adr/0001-architecture.md`, `docs/api-phase3-ecg.md`, `docs/phase3-ecg-architecture.md`.
- Run: `docker compose up --build` or `cd backend && pytest -q`.

## 3. Website (`website/`)

- Static bilingual (English + Urdu) site published with GitHub Pages at https://0xgf-18.github.io/FraudWeave/.
- Generated from `scripts/site_content_en.py`, `scripts/site_content_ur.py` and `scripts/build_website.py`; assets in `website/assets/`.
- Rebuild: `python scripts/build_website.py`; audit: `python scripts/audit_website.py`.

## 4. Evaluation and research infrastructure (`corpus/`, `docs/`, `scripts/`)

- Frozen evaluation corpora and provenance: `corpus/` (see `corpus/SOURCES.md`), `docs/accuracy-evaluation.md`, `docs/reports/`.
- CI and release verification scripts live in `scripts/` and `.github/workflows/`.
- Historical milestone reports are archived under `docs/archive/w0-w22/`; current documentation index is [`docs/README.md`](docs/README.md).

## 5. Distribution and infrastructure (`release/`, `infra/`, `.github/`)

- `release/android/` holds release notes, checksums and signing-cert fingerprint; APKs are attached to GitHub Releases.
- `infra/` holds local infrastructure and load-test assets; `.github/workflows/` runs CI, release and GitHub Pages deployment.

## Optional integrations

- GitHub Releases update discovery inside the Android app (optional, user-triggered).
- Obtainium can track the GitHub repository as an update source.
- Email/TOTP, SMS providers, banks/wallets and external intel feeds are not integrated.

## Non-negotiable rules

- Security > accuracy > performance > UX. Never trade safety for latency.
- A falsely confident "safe" is never allowed; `High` / `Suspicious` / `Low` / `Inconclusive`, with reasons and a next step.
- Raw user content is untrusted data; uploads are parsed only in isolated workers on self-hosted deployments.
- No analytics, accounts or telemetry in the Android app.
- Release signing identity and package id stay stable across upgrades.
- No open-source license has been published yet; source is public, all rights reserved unless a license is added.
- Do not redistribute research-only datasets; respect `corpus/SOURCES.md`.
