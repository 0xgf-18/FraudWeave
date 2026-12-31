# FraudWeave Release Process

Free, zero-cost distribution through GitHub Releases and GitHub Pages.

## Channels

| Channel | Location |
|---|---|
| Primary APK distribution | GitHub Releases (`v*` tags) |
| Product website | https://0xgf-18.github.io/FraudWeave/ (GitHub Pages, `website/`) |
| Update discovery | In-app check (`UpdateChecker.kt`) + Obtainium |
| Google Play / F-Droid | Not published |

## Versioning

- Version lives in `android/app/build.gradle.kts`: `versionName` and `versionCode`.
- Release tags are `v<versionName>` (for example `v0.2.1`). The release workflow fails if the tag does not match `versionName`.
- `versionCode` must increase with every published build so Android accepts it as an upgrade.
- The application ID stays `com.scamstop.app` and the signing identity stays the same; existing installs upgrade in place and keep local data.

## Signing identity

- Keystore lives outside the repository (`~/.scamstop-release/scamstop-release.p12`, created by `scripts/create_release_keystore.py`).
- Alias: `scamstop-release` (RSA 4096, PKCS12).
- Certificate SHA-256: `9C:44:9E:2D:B8:64:66:58:CB:D6:8F:81:F1:CF:DC:CC:78:60:70:33:3B:2E:34:5C:AB:12:41:1F:6F:6E:AD:19`.
- Never commit the keystore, passwords, or `keystore.properties`.

## Local signed build (Windows)

```powershell
$kv = @{}; foreach ($line in (Get-Content "$HOME\.scamstop-release\keystore.properties")) {
  $i = $line.IndexOf('='); if ($i -gt 0) { $kv[$line.Substring(0,$i)] = $line.Substring($i+1) }
}
$env:SCAMSTOP_RELEASE_STORE_FILE = $kv['storeFile']
$env:SCAMSTOP_RELEASE_STORE_PASSWORD = $kv['storePassword']
$env:SCAMSTOP_RELEASE_KEY_ALIAS = $kv['keyAlias']
$env:SCAMSTOP_RELEASE_KEY_PASSWORD = $kv['keyPassword']
cd android
.\gradlew.bat :app:assembleRelease --console=plain
```

Output: `android/app/build/outputs/apk/release/app-release.apk`.

Without the `SCAMSTOP_RELEASE_*` variables the release build produces an unsigned APK; never publish that artifact.

## GitHub Actions release workflow

`.github/workflows/release.yml` runs on `v*` tag pushes (and manually via `workflow_dispatch`):

1. `verify` — backend `pytest` and Android unit tests.
2. `build` — decodes the keystore from repository secrets, builds the signed release APK, verifies the v2 signature, renames it to `FraudWeave-<version>.apk`, writes `SHA256SUMS.txt`, and creates a public GitHub Release with `GITHUB_TOKEN` (`contents: write`).

Required repository secrets (set in Settings → Secrets and variables → Actions):

| Secret | Value |
|---|---|
| `RELEASE_KEYSTORE_BASE64` | base64 of `scamstop-release.p12` |
| `RELEASE_STORE_PASSWORD` | keystore password |
| `RELEASE_KEY_ALIAS` | `scamstop-release` |
| `RELEASE_KEY_PASSWORD` | key password |

Release notes come from `release/android/RELEASE_NOTES.md`.

## Update system

- The app's **History → App updates → Check for updates** calls `https://api.github.com/repos/0xgf-18/FraudWeave/releases/latest`, compares `tag_name` to `BuildConfig.VERSION_NAME`, and opens the release page when a newer version exists.
- The app never downloads or installs an APK itself; Android's package installer confirms every install.
- Obtainium: add `https://github.com/0xgf-18/FraudWeave` as a source; it reads GitHub Releases directly.
- Release APKs ship with no backend endpoint (`API_BASE_URL` empty, `BACKEND_CONFIGURED=false`). Self-hosted builds pass `-Pscamstop.apiBaseUrl=https://host/api/v1/`.

## Website

- Source: `website/` (English at `/`, Urdu at `/ur/`).
- `.github/workflows/pages.yml` deploys `website/` to GitHub Pages on pushes to `main` that touch `website/`.
- Pages source must be set to GitHub Actions (`build_type: workflow`).
