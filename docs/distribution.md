# Distribution: GitHub Releases, Obtainium, F-Droid

## GitHub Releases (primary, live)

- Repository: https://github.com/0xgf-18/FraudWeave
- Latest release: https://github.com/0xgf-18/FraudWeave/releases/latest
- Assets per release: `FraudWeave-<version>.apk`, `SHA256SUMS.txt`
- Release notes: `release/android/RELEASE_NOTES.md`

## Obtainium (automatic update discovery, no account needed)

1. Install Obtainium from its official GitHub release.
2. Add App → paste `https://github.com/0xgf-18/FraudWeave`.
3. Obtainium reads GitHub Releases and notifies when a newer `FraudWeave-<version>.apk` is published.
4. Installing the update still goes through Android's package installer confirmation; Obtainium never installs silently.

In-app: **History → App updates → Check for updates** performs the same check against the GitHub Releases API and opens the release page.

## F-Droid eligibility (prepared, not submitted)

Status: **not eligible yet — not submitted**.

| Requirement | Status |
|---|---|
| Free/open-source license file in repo | **Missing** — choose and add a `LICENSE` file before submission |
| No Google Play Services / proprietary SDKs | Pass (Compose, Hilt, Room, WorkManager, Retrofit, OkHttp only) |
| No tracking, ads, or telemetry | Pass |
| Buildable from source with free tooling | Pass (Gradle + Android SDK, CI runs unit tests) |
| Reproducible / signed by F-Droid | F-Droid re-signs its own builds; the GitHub APK uses the project release key, so switching installs requires an uninstall/reinstall (data would be lost unless backed up) |
| Non-free assets / binaries in repo | Large model binaries and third-party image datasets are git-ignored, not published |
| Backend dependency | None for the shipped offline features |

Submission materials when a license is chosen: repo URL, app description (see `docs/brand/fraudweave-github-metadata.md`), icon, screenshots (`docs/brand/screenshots/`), privacy policy (`website/privacy.html`), and the `v*` release tags.

## Google Play

Not published. No claim of Play Store availability.
