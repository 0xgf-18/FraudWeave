# FraudWeave v0.2.1 — First Public Release

**Connect the Signals. Stop the Scam.**

FraudWeave is an offline-first Android scam shield. This is the first public release, distributed as a signed APK through GitHub Releases.

## What's in this release

- **Message check** — paste an SMS, chat message, or email; the on-device rule engine scores warning signs in English, Roman Urdu, and Urdu.
- **Link check** — flags unencrypted http, hidden userinfo, raw IP addresses, punycode lookalike domains, and shortened links.
- **Screenshot check** — choose a PNG/JPEG (max 5 MB) and add the text shown in it; the caption is scored locally. No text returns Inconclusive, never a false "safe".
- **Verdicts with reasons** — High / Suspicious / Low / Inconclusive, the exact reasons, and a next step.
- **Local history** — recent checks stay in the app's private database on the device; clear any time.
- **Complaint export** — export a check as a plain-text complaint summary via Android's share sheet.
- **English and Urdu UI** — full right-to-left Urdu layout.
- **Update check** — History → App updates → Check for updates asks GitHub Releases for a newer version and opens the release page. Installation is confirmed by Android's package installer; nothing installs silently.

## Not included (requires a backend server)

No public backend is deployed. The released app ships with **no API endpoint configured** and does not advertise server-dependent features. The open-source backend repository includes (for self-hosters): Evidence Vault upload and signature verification, deep link sandbox and website intelligence, image forensics/OCR/payment verification, reviewer dashboard, and Security Center.

## Install and update

- Android 8.0+ (API 26), target API 35.
- Package: `com.scamstop.app` (unchanged for upgrade compatibility).
- Version: 0.2.1 (versionCode 3).
- Install the APK and allow installation from that source when Android asks.
- Updates install over the existing app; the signing identity is unchanged, so local data survives upgrades.
- Obtainium: add `https://github.com/0xgf-18/FraudWeave` as a source.

## Integrity

- APK: `FraudWeave-0.2.1.apk`
- Size: 1.50 MiB (1,569,192 bytes)
- SHA-256: `e2bd8c7ae52b0c7dc8e7d6044d57cd81dda14c7860fcb625087eb76131e007e0`
- Signing certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`

## Known limitations

- Rule-based local checks; a verdict is not proof and cannot guarantee safety.
- The Android app does not perform OCR on screenshots; you provide the text shown in the image.
- Only message, link, and screenshot-caption checks run offline. Everything in the backend list above is unavailable without a self-hosted server.
- Evaluation sets are small; see the website and `docs/` for exact numbers and confidence intervals.
- Not published on Google Play or F-Droid.

## Links

- Website: https://0xgf-18.github.io/FraudWeave/
- Privacy policy: https://0xgf-18.github.io/FraudWeave/privacy.html
- Source: https://github.com/0xgf-18/FraudWeave
- Issues: https://github.com/0xgf-18/FraudWeave/issues
