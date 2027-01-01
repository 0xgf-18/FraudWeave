# FraudWeave v0.2.7 — Automatic On-Device Image Analysis

**Connect the Signals. Stop the Scam.**

v0.2.7 makes screenshot analysis fully automatic. Pick an image and the app immediately analyzes it on-device — no caption, no server URL, no extra button.

## What's new in 0.2.7

- **Automatic analysis on image pick** — selecting a screenshot starts on-device triage immediately and scrolls to the Image forensics card.
- **No typing required** — removed the screenshot caption field from the Screenshot tab and hid the text-check button there. The screenshot is analyzed on its own.
- **Works without a public API** — on-device checks cover PNG/JPEG/WebP container structure, EXIF metadata, editing-software tags, C2PA/JUMBF marker presence, PNG trailing bytes, JPEG ELA, Laplacian noise residual and 8-pixel blockiness.
- **Background processing** — pixel analysis runs off the main thread.
- **Optional server** — a saved HTTPS server URL in About is used instead; if unreachable, the app falls back on-device.
- **No fabricated AI score** — on-device mode states that AI-image detection, OCR and payment verification need a configured server.

## Phone verification

Installed on the connected Android phone and verified end-to-end:

1. Opened Screenshot tab → picked `fw_test.jpg` → Done.
2. Without typing or tapping analyze, the app ran locally and auto-scrolled to **Image forensics**.
3. Findings: `Inconclusive image analysis`, JPEG container `400×300`, ELA mean `3.19` (0 outliers), noise residual mean `51.00` (0 outliers), blockiness `2.10`, plus AI/OCR/payment limitations.
4. No crash in logcat; all 69 Android unit tests pass.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app`.
- Version: 0.2.7 (versionCode 9).
- Same signing certificate; in-place upgrade keeps local data.

## Integrity

- APK: `FraudWeave-0.2.7.apk`
- Size: 1,654,949 bytes
- APK SHA-256: `3457ea3da79f97a1a6789dd899474c5a5f01a7828fa53e8c72991139afee4488`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`
- APK Signature Scheme v2 verified.

## Known limitations

- Classical signals and metadata can miss edits and can flag ordinary processing; missing metadata is not proof of manipulation.
- AI-image detection, OCR/receipt extraction and payment verification require a configured self-hosted HTTPS server.
- No live phishing reputation lookup, website scanning or OCR on-device.
