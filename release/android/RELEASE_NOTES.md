# FraudWeave v0.2.2 — About the Developer & Layout Fix

**Connect the Signals. Stop the Scam.**

FraudWeave is an offline-first Android scam shield. This release focuses on the app's About section and a layout fix for screenshot checks.

## What's new in 0.2.2

- **About tab** — dedicated screen with FraudWeave's mission, release summary, source and licensing status, and privacy note.
- **About the Developer** — Fahad (0xGF18) developer card with GitHub profile, FraudWeave repository, issue tracker and privacy policy links.
- **App updates moved to About** — the update card (current version, check button, release link) now lives in About → App updates instead of History.
- **Screenshot check layout fix** — the caption field no longer overlaps the screenshot picker; the picker, caption field and Check button stack cleanly.
- **GitHub mark** — the GitHub profile button now shows the GitHub logo.

Everything from 0.2.1 is included: message check, link check, screenshot-caption check, explainable verdicts, local history, complaint export, English/Urdu UI, and the optional update check.

## Not included (requires a backend server)

No public backend is deployed. The released app ships with **no API endpoint configured** and does not advertise server-dependent features. The backend source includes (for self-hosters): Evidence Vault upload and signature verification, website intelligence, image forensics/OCR/payment verification, reviewer dashboard, and Security Center.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app` (unchanged for upgrade compatibility).
- Version: 0.2.2 (versionCode 4).
- Install the APK and allow installation from that source when Android asks.
- Updates install over the existing app; the signing identity is unchanged, so local data survives upgrades.
- Obtainium: add `https://github.com/0xgf-18/FraudWeave` as a source.

## Integrity

- APK: `FraudWeave-0.2.2.apk`
- Size: 1.51 MiB (1,582,532 bytes); +13,340 bytes (+0.85%) vs v0.2.1 (1,569,192 bytes)
- SHA-256: `fe0f74b1e8c1d67c8cdf81e0f4e3ea90047b4fc46818c5971dcf5b3bf50de923`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`

## Known limitations

- Rule-based local checks; a verdict is not proof and cannot guarantee safety.
- The Android app does not perform OCR on screenshots; you provide the text shown in the image.
- Only message, link, and screenshot-caption checks run offline. Backend features above are unavailable without a self-hosted server.
- Evaluation sets are small; see https://0xgf-18.github.io/FraudWeave/research/ and `docs/` for exact numbers and limitations.
- Not published on Google Play or F-Droid. Source is public; no open-source license has been published yet, so re-distribution rights are not granted.

## Links

- Website: https://0xgf-18.github.io/FraudWeave/
- Privacy policy: https://0xgf-18.github.io/FraudWeave/privacy.html
- Source: https://github.com/0xgf-18/FraudWeave
- Issues: https://github.com/0xgf-18/FraudWeave/issues
