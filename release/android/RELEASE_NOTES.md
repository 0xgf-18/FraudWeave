# FraudWeave v0.2.3 — Developer Avatar & Maintenance Update

**Connect the Signals. Stop the Scam.**

FraudWeave is an offline-first Android scam shield. This release adds Fahad's GitHub profile avatar to the About screen and updates the version metadata.

## What's new in 0.2.3

- **About → Developer card** now shows Fahad's (0xGF18) GitHub profile avatar instead of the "0x" placeholder tile, with localized accessibility text in English and Urdu.
- **Version update** — 0.2.3 (versionCode 5), same package `com.scamstop.app` and signing identity, so it installs over 0.2.1 and 0.2.2 with local history kept.
- **No APK weight to speak of** — +4,709 bytes (+0.30%) over v0.2.2, mostly the optimized 240×240 WebP avatar.

Everything from 0.2.2 is included: About tab with developer links, GitHub mark, App updates moved to About, screenshot-check layout fix, message/link/screenshot-caption checks, explainable verdicts, local history, complaint export, English/Urdu UI and optional update check.

## Not included (requires a backend server)

No public backend is deployed and the release APK has **no API endpoint configured**. The self-hosted backend source includes Evidence Vault, website intelligence, image forensics/OCR/payment verification, reviewer dashboard and Security Center.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app`.
- Version: 0.2.3 (versionCode 5).
- Install the APK and allow installation from that source when Android asks.
- Updates install over the existing app; local data survives.
- Obtainium: add `https://github.com/0xgf-18/FraudWeave` as a source.

## Integrity

- APK: `FraudWeave-0.2.3.apk`
- Size: 1.51 MiB (1,587,241 bytes); +4,709 bytes (+0.30%) vs v0.2.2 (1,582,532 bytes)
- SHA-256: `9ed5ba2cbc162f5e1a2d8d5da54f5e4337920a8c57df3dc264d37d2e0a4b5c23`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`

## Known limitations

- Rule-based local checks; a verdict is not proof and cannot guarantee safety.
- The Android app does not perform OCR on screenshots; you provide the text shown in the image.
- Only message, link and screenshot-caption checks run offline. Backend features above are unavailable without a self-hosted server.
- Evaluation sets are small; see https://0xgf-18.github.io/FraudWeave/research/ and `docs/` for exact numbers and limitations.
- Not published on Google Play or F-Droid. Source is public; no open-source license has been published yet, so redistribution rights are not granted.

## Links

- Website: https://0xgf-18.github.io/FraudWeave/
- Privacy policy: https://0xgf-18.github.io/FraudWeave/privacy.html
- Source: https://github.com/0xgf-18/FraudWeave
- Issues: https://github.com/0xgf-18/FraudWeave/issues
