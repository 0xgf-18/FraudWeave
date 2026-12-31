# Installation walkthrough — FraudWeave v0.2.2

Verified on an Android 15 emulator (API 35) using the signed `FraudWeave-0.2.2.apk` (1,582,532 bytes, SHA-256 `fe0f74b1e8c1d67c8cdf81e0f4e3ea90047b4fc46818c5971dcf5b3bf50de923`).

1. Download from GitHub Releases: `https://github.com/0xgf-18/FraudWeave/releases/latest/download/FraudWeave-0.2.2.apk`.
2. Optional check (Windows): `certutil -hashfile FraudWeave-0.2.2.apk SHA256` — compare with the hash above.
3. Open the APK on the phone and allow installation from that source when Android asks. The package is `com.scamstop.app`; upgrades keep the same signing identity, so local history survives.
4. First launch shows the onboarding welcome ("Welcome to FraudWeave", English/اردو choice, privacy note, Next). Screenshot: `website/assets/screenshots/install-walkthrough.webp`.
5. Choose a check — Message, Link or Screenshot (pick a PNG/JPEG up to 5 MB and type the text shown in it). Enter the content and tap **Check now**.
6. Result card shows verdict (High / Suspicious / Low / Inconclusive), score/reasons and a next step. Captures: `message-check.webp`, `link-check.webp`, `screenshot-check.webp`.
7. **History** lists recent checks saved on this device only; each entry can be exported as a plain-text complaint summary through Android's share sheet (`history.webp`).
8. **About** shows version 0.2.2, mission, App updates (Check for updates opens GitHub Releases; Android confirms installs), source/licensing status and the About the Developer card for Fahad (0xGF18) (`about-fraudweave.webp`, `about-developer.webp`, `about-updates.webp`).
9. Switch language from the header (English ↔ اردو); the whole UI flips to RTL Urdu (`urdu-interface.webp`).

No account, no backend endpoint, no analytics. Update check is the only optional network call (api.github.com).
