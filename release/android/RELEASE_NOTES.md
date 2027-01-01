# FraudWeave v0.2.6 — On-Device Image Forensics

**Connect the Signals. Stop the Scam.**

v0.2.6 makes image forensics usable without a public API. Selecting a screenshot now shows **Analyze image**, which runs on-device triage immediately when no server URL is configured.

## What's new in 0.2.6

- **No server required for basic image forensics** — on-device analysis runs container checks, EXIF metadata review, JPEG error-level analysis (ELA), Laplacian noise-residual inconsistency and 8-pixel blockiness.
- **Clear findings** — reports readable metadata tags, editing-software tags, C2PA/JUMBF marker presence (not signature-verified), PNG trailing bytes, pixel-signal summaries, and explicit local limitations.
- **Optional server still supported** — if you save a self-hosted HTTPS URL in About, the app uses that server instead for full analysis (AI-image model, OCR, receipt fields, payment verification). If the configured server is unreachable, the app falls back to on-device triage.
- **No fabricated AI score** — on-device mode explicitly reports that the AI-image model, OCR and payment checks are not bundled locally.
- **Conservative verdict** — local results always stay in the triage/inconclusive category; classical signals are supporting evidence only and never proof of fraud.

## Not included on-device

- AI-image probability, OCR/receipt extraction and payment verification require a configured self-hosted server.
- No public image-forensics server is hosted by the project. Run `hf_space/` yourself and expose it over HTTPS if you want full server analysis.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app`.
- Version: 0.2.6 (versionCode 8).
- Same application ID and release signing certificate as 0.2.4/0.2.5; in-place upgrade keeps local data.

## Integrity

- APK: `FraudWeave-0.2.6.apk`
- Size: 1,655,837 bytes
- APK SHA-256: `687e535308d2fd46b7bd6e1c80d95c6ff4b7be139e4b0449687e770889d27e84`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`
- APK Signature Scheme v2 verified.

## Known limitations

- Classical signals and metadata can miss edits and can flag ordinary processing; absence of metadata is not proof of manipulation.
- The Android app still does not perform OCR on-device; you provide screenshot caption text for the local check.
- AI-image detection, OCR and payment verification require a self-hosted HTTPS server; no default public URL is bundled.
