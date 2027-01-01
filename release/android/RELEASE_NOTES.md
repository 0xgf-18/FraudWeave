# FraudWeave v0.2.5 — Image Forensics Server Setting

**Connect the Signals. Stop the Scam.**

FraudWeave is an offline-first Android scam shield. v0.2.5 exposes the screenshot image-forensics flow in the release app, with a self-hosted server URL setting.

## What's new in 0.2.5

- **Screenshot image forensics UI** — after selecting a screenshot, the Check tab can send it to a configured image-forensics service and show the returned assessment, AI-generated signal, manipulation indicators, receipt fields, payment verification, findings, and limits.
- **In-app server setting** — **About → Image forensics server** accepts an HTTPS base URL (for example `https://your-service.hf.space/`) and saves it on-device. Release builds reject plain HTTP; debug builds also allow local HTTP for testing.
- **No bundled public endpoint** — the release APK ships with no forensics server URL. The feature appears once you save a valid self-hosted server URL or build with `-Pfraudweave.forensicsBaseUrl=...`.
- **Verified request flow** — bounded 10 MB image read, PNG/JPEG/WebP signature checks, original bytes preserved, explicit unavailable/timeout/model-unavailable/unsupported outcomes.
- All v0.2.4 features remain: in-app update download with SHA-256 verification, local message/link/screenshot-caption checks, local history, complaint export, English/Urdu UI, developer card, and About links.

## Not included

- No public image-forensics server is hosted by the project. Run `hf_space/` yourself and expose it over HTTPS, or use a hosted deployment.
- The feature is triage only, not a fraud verdict, and cannot guarantee that an image is authentic or manipulated.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app`.
- Version: 0.2.5 (versionCode 7).
- Same application ID and release signing certificate as 0.2.4; in-place upgrade keeps local data.

## Integrity

- APK: `FraudWeave-0.2.5.apk`
- Size: 1,639,181 bytes
- APK SHA-256: `07c1560a89952b144841d229c9e63f96dcb1e7176261e977e6c22e3e6c7cef4d`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`
- APK Signature Scheme v2 verified.

## Known limitations

- Rule-based local checks; a verdict is not proof and cannot guarantee safety.
- The Android app still does not perform OCR on-device; you provide screenshot caption text for the local check.
- Image forensics requires a self-hosted HTTPS service; it has no default public URL.
