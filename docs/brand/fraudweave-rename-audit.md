# FraudWeave Rename Audit

Date: 2026-12-30
Scope: repository-wide audit before the ScamStop -> FraudWeave public-brand migration.

## Baseline

- Old public product name: **ScamStop** (also used by internal identifiers and historical records).
- New public product name: **FraudWeave**.
- Tagline: **Connect the Signals. Stop the Scam.**
- Description: **FraudWeave is a digital fraud intelligence and prevention platform that detects suspicious messages, phishing links, fraudulent websites, manipulated payment evidence and connected scam campaigns.**

## Repository scan summary

A tracked-file scan found 125 files containing `ScamStop`/`scamstop` in some form. Most are not public branding: they are package paths, Python modules, environment variables, database names, tests, evaluation datasets, provenance manifests, or historical reports.

### User-facing occurrences to migrate

| Surface | File(s) | Finding | Action |
|---|---|---|---|
| Android display name / launcher label | `android/app/src/main/res/values/strings.xml`, `values-ur/strings.xml` | `app_name` is `ScamStop`; header, onboarding and launcher consume it. | Change to `FraudWeave`. |
| Android onboarding, disclaimer, limit copy | same string files | `ScamStop` in onboarding bodies, disclaimer, limit note, welcome kicker. | Replace public brand; update tagline. |
| Android header / onboarding mark | `BrandHeader.kt`, `OnboardingScreen.kt` | Generic shield icon and old name/tagline. | Use new shield-network logo; show official tagline. |
| Launcher icon / splash | `AndroidManifest.xml`, `drawable/ic_launcher.xml`, `values/themes.xml` | Old shield-with-exclamation vector; no adaptive icon or branded splash icon. | Add adaptive icon, foreground/monochrome assets, branded splash theme. |
| Complaint export report | `core/ComplaintExporter.kt` | Header and limits line say `ScamStop`. | Change report template to `FraudWeave`; update unit assertion. |
| Backend API documentation title | `backend/app/core/config.py`, `docs/openapi.json` | Default title is `ScamStop API`. | Change title to `FraudWeave API`; keep paths/version/contracts unchanged. |
| Reviewer dashboard title/metadata | `backend/app/dashboard/index.html`, `style.css` | `<title>` and `<h1>` say `ScamStop Security Center`. | Rename and add description/brand metadata; align dark palette. |
| Current project docs | `README.md`, `PLAN.md`, `docs/zero-cost-policy.md`, `docs/model-cards/website-threat-taxonomy.md` | Current product overview uses old name. | Update to FraudWeave and add tagline/description. |
| Backend seed metadata | `backend/data/seed_intel.json` | Source label says `ScamStop seed data`. | Change label only; indicators/version unchanged. |
| Release documentation | no release README existed | Old artifact names are historical. | Add release/brand docs without overwriting old artifacts. |

### Occurrences to preserve (compatibility or provenance)

- Android `applicationId`/namespace `com.scamstop.app`, package paths, `ScamStopApp`, `ScamStopApi`, `ScamStopColors`, `ScamStopTheme`, `ScamStopRoot`, `Theme.ScamStop`, `scamstop_bg`.
- Backend `SCAMSTOP_*` env vars, DB/user names, JWT `iss`/`aud` (`scamstop`, `scamstop-api`), HMAC domain `scamstop:identifier:v1`, service field `scamstop-api`, logger names, evidence metadata keys (`ScamStop-Derivative`, `ScamStop-Source-SHA256`), corpus schema `scamstop-corpus-v1`, dataset filenames, user-agent strings.
- Historical reports, benchmark outputs, evaluation manifests, locked digests and provenance under `docs/w*`, `docs/reports/`, `corpus/`, `docs/adr/0001-architecture.md`, `release/android/` old APK/checksums.
- Signing keystore, certificate, signing aliases and release env var names.

### Absent surfaces (audit result)

- No Android notification code or notification copy exists in this repository.
- No About or Settings screen exists; the app has Check and History tabs plus onboarding.
- No public marketing website exists; the only web surface is the reviewer dashboard at `/dashboard/`.
- No F-Droid metadata (`metadata/*.yml`) exists.
- No standalone privacy policy file exists before this migration; a branded draft is added at `docs/privacy-policy.md`.

## Compatibility rule applied

Public-facing strings, labels, metadata and templates are renamed. Internal identifiers, cryptographic inputs, API routes, database identity, package identity, evidence IDs and historical records are not renamed.
