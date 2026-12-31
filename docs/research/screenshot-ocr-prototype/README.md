# Archived research only — NOT part of the production Android build

Uncommitted W17 Phase 0 prototype preserved outside `android/` before revert.

## Files
- `prototype-tracked.patch`: diff against production for build.gradle.kts, AppModule, AppRoot, CheckScreen, CheckViewModel, ScreenshotImporter, strings (en/ur).
- `OcrEngine.kt`, `AndroidScreenshotAnalyzer.kt`, `ScreenshotFields.kt`, `ScreenshotAnalysis.kt`, `ScamIntelEngine.kt`, `ImageForensicsEngine.kt`, `ScreenshotForensics.kt`, `ScreenshotAnalysisCard.kt`, `ScreenshotAnalysisTest.kt`: prototype source/tests.

## Findings from on-device trial (synthetic screenshots)
- ML Kit Latin OCR correctly extracted "Payment Successful / Rs. 50,000 / ABC Bank / UPI Ref 435712345678 / Date 31/12/2026".
- Automatic OCR text -> existing check API produced backend low provisional for payment text and high for "URGENT your bank account blocked share OTP now".
- OCR card showed field extraction + local scam rules + ELA structural/EXIF heuristics; useful UX reference for backend Phase 4 layer display.
- Rejected for production: bundled ML Kit grew debug APK from 18.3 MB to 63.1 MB (debug 63,114,449 bytes), violating no-binary-growth; Latin-only OCR, brittle regexes, heuristic ELA not evidence. Prototype release build compiled but is not shipped.
- Bank regex matched sentence fragments ("URGENT your bank") due case-insensitive arbitrary prefix; fix noted for future backend engine.
- Keep original bytes server-side; this prototype also led to Phase 0 artifact provenance schema.
