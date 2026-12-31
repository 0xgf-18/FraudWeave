# FraudWeave v0.2.4 — In-App Update Download & Install

**Connect the Signals. Stop the Scam.**

FraudWeave is an offline-first Android scam shield. v0.2.4 removes the browser from updates: the app downloads the new APK itself, checks it, and hands it straight to Android's installer.

## What's new in 0.2.4

- **In-app update download & install** — tap **Check for updates** → **Download & install**. The APK downloads inside the app with a live progress bar, its published SHA-256 digest is verified, then Android's package installer opens with its normal confirmation. No browser, no manual file hunting.
- **In-place upgrade** — same package (`com.scamstop.app`) and same signing certificate as 0.2.1–0.2.3, so Android updates the app over itself. **No uninstall needed**; local history stays.
- **Offline/error handling** — the update flow reports network failure, checksum mismatch (nothing installed) or missing APK clearly, and keeps the release page as a fallback link.
- The new `REQUEST_INSTALL_PACKAGES` permission is used only to open Android's installer for the downloaded update. Android may ask you to allow installs from FraudWeave the first time.

Everything from 0.2.3 is included: About → Developer card with Fahad's GitHub avatar, About tab with developer links, local message/link/screenshot-caption checks, explainable verdicts, local history, complaint export, English/Urdu UI.

## Not included (requires a backend server)

No public backend is deployed and the release APK has **no API endpoint configured**. The self-hosted backend source includes Evidence Vault, website intelligence, image forensics/OCR/payment verification, reviewer dashboard and Security Center.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app`.
- Version: 0.2.4 (versionCode 6).
- From 0.2.3 or earlier: open **About → App updates → Check for updates → Download & install**, then confirm in Android's installer. No uninstall.
- Fresh install: install the APK and allow installation from that source when Android asks.
- Obtainium: add `https://github.com/0xgf-18/FraudWeave` as a source.

## Integrity

- APK: `FraudWeave-0.2.4.apk`
- Built from the v0.2.4 tag of this repository; same release signing key.
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`
- Exact size and APK SHA-256 are published as the release assets (`SHA256SUMS.txt`), on the website Download section and in the README.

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
