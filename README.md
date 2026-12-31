# FraudWeave

![FraudWeave logo](website/assets/logo.svg)

**Connect the Signals. Stop the Scam.**

## 1. Branding

The FraudWeave logo and website live in `website/`.

## 2. Name & Tagline

**FraudWeave** — *Connect the Signals. Stop the Scam.*

## 3. Intro

FraudWeave is a free, privacy-first Android scam checker. Paste a suspicious message or link, or type the text shown in a screenshot, and FraudWeave explains the warning signs behind its verdict so you can pause before you pay, share a code, or hand over a password. It is a free Android scam detector and scam prevention application built for online fraud awareness, and it never guarantees that something is safe.

## 4. Download & Links

| Item | Link |
|---|---|
| Download APK (v0.2.2) | [FraudWeave-0.2.2.apk](https://github.com/0xgf-18/FraudWeave/releases/latest/download/FraudWeave-0.2.2.apk) |
| Website | [0xgf-18.github.io/FraudWeave](https://0xgf-18.github.io/FraudWeave/) |
| Source repository | [github.com/0xgf-18/FraudWeave](https://github.com/0xgf-18/FraudWeave) |
| Issues & support | [github.com/0xgf-18/FraudWeave/issues](https://github.com/0xgf-18/FraudWeave/issues) |
| Releases | [github.com/0xgf-18/FraudWeave/releases](https://github.com/0xgf-18/FraudWeave/releases) |

**Latest release:** v0.2.2 (versionCode 4), released 2026-12-31.

| Release fact | Value |
|---|---|
| Package | `com.scamstop.app` |
| Size | 1.51 MiB (1,582,532 bytes) |
| APK SHA-256 | `fe0f74b1e8c1d67c8cdf81e0f4e3ea90047b4fc46818c5971dcf5b3bf50de923` |
| Signing certificate SHA-256 | `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19` |

## 5. Screenshots

| Screen | Preview |
|---|---|
| Message check | ![Message check screen](website/assets/screenshots/message-check.webp) |
| Link check | ![Link check screen](website/assets/screenshots/link-check.webp) |
| Screenshot check | ![Screenshot caption check screen](website/assets/screenshots/screenshot-check.webp) |
| Check history | ![Local history screen](website/assets/screenshots/history.webp) |
| About the developer | ![About the developer screen](website/assets/screenshots/about-developer.webp) |
| Urdu interface | ![Urdu interface screen](website/assets/screenshots/urdu-interface.webp) |
| Install walkthrough | ![First launch walkthrough screen](website/assets/screenshots/install-walkthrough.webp) |

## 6. Main Features

- Three local checks: message, link, and screenshot caption.
- Clear verdicts with the exact reasons behind them.
- Private on-device check history.
- Plain-text complaint evidence export through Android's share sheet.
- English and Urdu interface, including right-to-left layout.
- No account, no ads, no analytics, and no backend endpoint in the release APK.
- Optional update check against GitHub Releases.

## 7. Message Scanner

Paste an SMS, WhatsApp message, or email into the message checker. The local rule engine scores warning signs in English, Roman Urdu, and Urdu, then lists the reasons it matched. This makes FraudWeave useful as an SMS scam checker that works without a network connection.

## 8. Phishing Link Checker

Paste a URL into the link checker. It flags signals such as unencrypted `http`, hidden userinfo in the address, raw IP-address hosts, punycode lookalike domains, and shortened links. It is a local phishing link checker: it inspects the URL's structure rather than fetching a live reputation score.

## 9. Screenshot Caption Checking

Choose a PNG or JPEG image up to 5 MB, then type the visible text from the screenshot. FraudWeave scores that caption locally. If no caption is entered, the result is Inconclusive instead of a false "safe".

## 10. Risk Explanations & Verdicts

| Verdict | Score |
|---|---|
| High | 60 points or more |
| Suspicious | 30 to 59 points |
| Low | Below 30 points |
| Inconclusive | Short or empty input abstains |

Each result shows the matched warning signs and a suggested next step. A provisional status is used by the self-hosted backend when a result still awaits deeper analysis. No verdict proves that something is safe or guarantees safety.

## 11. Local Check History

Recent checks stay in the app's private database on your phone. You can review or clear them in the app. History is not synced to a server.

## 12. Complaint Evidence Export

Export builds a plain-text summary of the check you are viewing and opens Android's system share sheet. Nothing is sent until you choose a destination and confirm.

## 13. English & Urdu

The interface supports English and Urdu, with right-to-left layout for Urdu. Message checks score text in English, Roman Urdu, and Urdu.

## 14. Privacy & Offline Operation

- Checks run on the device; message and link input is not uploaded.
- Screenshot files and their SHA-256 stay in the app's private storage.
- No accounts, no analytics, no advertising SDKs, no telemetry.
- The release APK has no backend endpoint configured and contacts no FraudWeave server for detection.
- The only network request is the optional update check to `api.github.com` when you tap it in About → App updates. GitHub may see your IP address as part of that request.

## 15. Installation

1. Download `FraudWeave-0.2.2.apk` from the release link in section 4.
2. Open the file. When Android asks, allow installation from that source.
3. Install and open FraudWeave, choose your language, and run a check.
4. Optional checksum check on Windows:

```powershell
certutil -hashfile FraudWeave-0.2.2.apk SHA256
```

Compare the output with the APK SHA-256 in section 4. Updates install over the existing app, and local data is kept.

## 16. Supported Android Versions

Android 8.0 and newer (API 26+), with target API 35. Package: `com.scamstop.app`.

## 17. Current Limitations

- The APK performs no OCR; you type the text shown in a screenshot.
- No image forensics, image tampering analysis, or AI-generated image detection in the app.
- No live phishing reputation lookup and no website scanning.
- No deployed backend. OCR, image forensics, payment verification, website intelligence, Evidence Vault, correlation graph, and reviewer dashboard exist only as self-hosted backend research code and are not available in the APK.
- Rule-based checks can miss new scam wording; the rule sets and evaluation sets are small.
- A Low or Inconclusive result is not proof of safety.

## 18. About the Developer

> FraudWeave is developed by Fahad, known online as 0xGF18. It is an independently developed project focused on making digital fraud detection and prevention more accessible.

- GitHub profile: [github.com/0xgf-18](https://github.com/0xgf-18)
- Repository: [github.com/0xgf-18/FraudWeave](https://github.com/0xgf-18/FraudWeave)
- Website: [0xgf-18.github.io/FraudWeave](https://0xgf-18.github.io/FraudWeave/)

## 19. Technology Stack

**Android app:** Kotlin, Jetpack Compose, Material 3, Hilt, Room, Retrofit, OkHttp, Coroutines, WorkManager, AndroidX.

**Self-hosted backend:** FastAPI, Python 3.12, async SQLAlchemy, PostgreSQL, Redis, Docker Compose.

## 20. Self-Hosted Backend Documentation

The backend and its research features are **not included in the APK** and no public backend is deployed. Self-hosters can read:

- [Documentation index](docs/README.md)
- [OpenAPI contract](docs/openapi.json)
- [Threat model](docs/threat-model.md)
- [Privacy policy](docs/privacy-policy.md)

## 21. Contributing & Support

- Report bugs and suggest improvements through [GitHub Issues](https://github.com/0xgf-18/FraudWeave/issues).
- Report security concerns through GitHub Issues with minimal public detail, or ask for a private advisory channel in an issue without posting exploit details.
- No email support channel is provided.
- Raising Online fraud awareness starts with sharing clear, honest scam warning signs.

## 22. License Status

The source code is public on GitHub, but no open-source license has been published yet. All rights are reserved until a license is selected and added, and redistribution rights are not granted at this time.
