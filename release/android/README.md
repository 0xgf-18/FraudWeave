# FraudWeave Android Release Notes

**Connect the Signals. Stop the Scam.**

## Naming

- Public app name: **FraudWeave**.
- Android package / application ID: `com.scamstop.app` (unchanged for upgrade compatibility).
- Signing identity: unchanged. Keep using the existing release keystore; do not regenerate it for the rename.

## Compatibility

Existing ScamStop installations have the same application ID and signing certificate. A FraudWeave APK signed with the same release key must install as an in-place upgrade; versionCode must be greater than or equal to the installed build. Room database version and backend API routes are unchanged.

## Release build

Set the existing `SCAMSTOP_RELEASE_*` environment variables and build:

```powershell
cd android
.\gradlew.bat :app:assembleRelease --console=plain
```

The release APK is written under `android/app/build/outputs/apk/release/`.

## Historical artifacts

`scamstop-0.2.0-release-unsigned.apk`, `baseline/scamstop-0.2.0-baseline-signed.apk` and `signing-cert.sha256` are retained as historical release records. They were not overwritten or republished by the rename migration. `SHA256SUMS.txt` tracks the current public release (v0.2.3).

## Publication status

v0.2.3 is the current public release: https://github.com/0xgf-18/FraudWeave/releases/latest
(see `RELEASE_NOTES.md` in this folder). Website: https://0xgf-18.github.io/FraudWeave/.
Release process, signing secrets, Obtainium and F-Droid status: `docs/release-process.md` and `docs/distribution.md`.
