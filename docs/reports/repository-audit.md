# FraudWeave Repository Audit

Generated: 2026-12-31T13:49:28Z by `scripts/audit_repo.py`.

Scope: every tracked file from `git ls-files` at run time. Checks for stale moved-doc references and absolute Windows paths exclude `docs/archive/`; markdown relative links include tracked archive docs.

## Summary

| Metric | Value |
|---|---|
| Tracked files classified | 688 |
| Total tracked bytes | 32,613,435 |
| Categories | 7 |
| Uncategorized files | 0 |
| Errors | 0 |
| Warnings | 1 |
| Info | 3 |
| Markdown relative links checked | 44 |
| Broken markdown links | 0 |
| Stale moved-doc references | 0 |
| README milestone/claim issues | none |
| Absolute Windows path hits (outside archive) | 0 |
| Unexpected tracked root files | 0 |
| Unexpected non-ignored root entries | 0 |
| Ignored local items at root | 3 |
| LICENSE file present | no |

## Category totals

| Category | Files | Bytes | % of files |
|---|---:|---:|---:|
| Essential application source | 164 | 1,399,774 | 23.8% |
| Development infrastructure | 32 | 240,322 | 4.7% |
| Testing and evaluation | 437 | 27,744,324 | 63.5% |
| User documentation | 28 | 2,753,053 | 4.1% |
| Historical documentation | 23 | 141,437 | 3.3% |
| Agent-specific configuration | 1 | 2,696 | 0.1% |
| Generated or unnecessary material | 3 | 331,829 | 0.4% |

## Checks

### Markdown relative links

- Markdown files scanned: 55; total links found: 53; relative links checked: 44; external/anchor links skipped: 9.
- Broken relative links: 0.

### Stale references to moved docs

- Archive document names indexed: 23; active markdown files scanned: 32.
- Stale mentions without an `archive/w0-w22` path: 0.

### README hygiene

- `README.md` exists: yes (8,037 bytes).
- Milestone strings W0-W28 found: 0.
- 'tests passed' style claims found: 0.

### Absolute Windows paths outside docs/archive

- Text files scanned: 585; hits: 0.

### Root directory

- Tracked root files: `.env.example`, `.gitignore`, `PLAN.md`, `README.md`, `docker-compose.yml`.
- Unexpected tracked root files: none.
- Unexpected non-ignored working-tree root entries: none.
- Ignored local items at root (not tracked, gitignored):
  - `.ruff_cache/` (ignored local item)
  - `greeting.json` (ignored local item, 3,934,861 bytes)
  - `models/` (ignored local item)

### License state

- LICENSE-like files in root: none.
- README says no open-source license published: yes; mentions all rights reserved: yes.
- Statement: No LICENSE file; README documents public source with no open-source license published, all rights reserved.

## Issues

### Error (0)

- none

### Warning (1)

- [root_files] Ignored local file at repository root: greeting.json (3.9 MB; listed in .gitignore under private notes)

### Info (3)

- [root_files] Ignored local item at repository root: .ruff_cache/ (ignored local item)
- [root_files] Ignored local item at repository root: models/ (ignored local item)
- [license] No LICENSE file present; README documents no open-source license published and all rights reserved.

## Tracked file inventory

| Path | Category | Bytes |
|---|---|---:|
| `.env.example` | Development infrastructure | 1,293 |
| `.github/workflows/ci.yml` | Development infrastructure | 2,883 |
| `.github/workflows/pages.yml` | Development infrastructure | 627 |
| `.github/workflows/release.yml` | Development infrastructure | 3,358 |
| `.gitignore` | Development infrastructure | 693 |
| `.opencode/skills/fraudweave-build/SKILL.md` | Agent-specific configuration | 2,696 |
| `PLAN.md` | User documentation | 3,735 |
| `README.md` | User documentation | 8,037 |
| `android/app/build.gradle.kts` | Development infrastructure | 5,089 |
| `android/app/proguard-rules.pro` | Development infrastructure | 162 |
| `android/app/src/androidTest/java/com/scamstop/app/LocalizationUiTest.kt` | Testing and evaluation | 1,574 |
| `android/app/src/debug/res/xml/network_security_config.xml` | Development infrastructure | 485 |
| `android/app/src/main/AndroidManifest.xml` | Essential application source | 2,024 |
| `android/app/src/main/java/com/scamstop/app/MainActivity.kt` | Essential application source | 722 |
| `android/app/src/main/java/com/scamstop/app/ScamStopApp.kt` | Essential application source | 510 |
| `android/app/src/main/java/com/scamstop/app/core/ComplaintExporter.kt` | Essential application source | 3,913 |
| `android/app/src/main/java/com/scamstop/app/core/LocalRiskEngine.kt` | Essential application source | 7,109 |
| `android/app/src/main/java/com/scamstop/app/data/AppPreferencesRepository.kt` | Essential application source | 1,697 |
| `android/app/src/main/java/com/scamstop/app/data/CheckRepository.kt` | Essential application source | 3,408 |
| `android/app/src/main/java/com/scamstop/app/data/evidence/ScreenshotImporter.kt` | Essential application source | 10,479 |
| `android/app/src/main/java/com/scamstop/app/data/export/ComplaintSharer.kt` | Essential application source | 2,295 |
| `android/app/src/main/java/com/scamstop/app/data/local/AppDatabase.kt` | Essential application source | 3,322 |
| `android/app/src/main/java/com/scamstop/app/data/local/Daos.kt` | Essential application source | 2,029 |
| `android/app/src/main/java/com/scamstop/app/data/local/Entities.kt` | Essential application source | 1,826 |
| `android/app/src/main/java/com/scamstop/app/data/remote/ApiDtos.kt` | Essential application source | 3,279 |
| `android/app/src/main/java/com/scamstop/app/data/remote/AuthRepository.kt` | Essential application source | 4,370 |
| `android/app/src/main/java/com/scamstop/app/data/remote/RetrofitRemoteGateway.kt` | Essential application source | 3,671 |
| `android/app/src/main/java/com/scamstop/app/data/remote/ScamStopApi.kt` | Essential application source | 1,700 |
| `android/app/src/main/java/com/scamstop/app/data/sync/CheckSyncProcessor.kt` | Essential application source | 2,626 |
| `android/app/src/main/java/com/scamstop/app/data/sync/EvidenceSyncProcessor.kt` | Essential application source | 4,677 |
| `android/app/src/main/java/com/scamstop/app/data/sync/SyncScheduler.kt` | Essential application source | 2,977 |
| `android/app/src/main/java/com/scamstop/app/data/update/UpdateChecker.kt` | Essential application source | 2,776 |
| `android/app/src/main/java/com/scamstop/app/di/AppModule.kt` | Essential application source | 5,932 |
| `android/app/src/main/java/com/scamstop/app/ui/AboutScreen.kt` | Essential application source | 14,449 |
| `android/app/src/main/java/com/scamstop/app/ui/AppRoot.kt` | Essential application source | 7,506 |
| `android/app/src/main/java/com/scamstop/app/ui/BrandBottomBar.kt` | Essential application source | 6,070 |
| `android/app/src/main/java/com/scamstop/app/ui/BrandHeader.kt` | Essential application source | 4,620 |
| `android/app/src/main/java/com/scamstop/app/ui/BrandSurfaces.kt` | Essential application source | 5,134 |
| `android/app/src/main/java/com/scamstop/app/ui/CheckScreen.kt` | Essential application source | 21,821 |
| `android/app/src/main/java/com/scamstop/app/ui/CheckViewModel.kt` | Essential application source | 5,906 |
| `android/app/src/main/java/com/scamstop/app/ui/HistoryScreen.kt` | Essential application source | 9,974 |
| `android/app/src/main/java/com/scamstop/app/ui/Localization.kt` | Essential application source | 4,426 |
| `android/app/src/main/java/com/scamstop/app/ui/MainViewModel.kt` | Essential application source | 3,301 |
| `android/app/src/main/java/com/scamstop/app/ui/OnboardingScreen.kt` | Essential application source | 14,094 |
| `android/app/src/main/java/com/scamstop/app/ui/ResultCard.kt` | Essential application source | 8,117 |
| `android/app/src/main/java/com/scamstop/app/ui/theme/Theme.kt` | Essential application source | 5,379 |
| `android/app/src/main/java/com/scamstop/app/worker/EvidenceSyncWorker.kt` | Essential application source | 1,301 |
| `android/app/src/main/res/drawable/ic_github.xml` | Essential application source | 1,127 |
| `android/app/src/main/res/drawable/ic_launcher.xml` | Essential application source | 1,111 |
| `android/app/src/main/res/drawable/ic_launcher_foreground.xml` | Essential application source | 1,032 |
| `android/app/src/main/res/drawable/ic_launcher_monochrome.xml` | Essential application source | 858 |
| `android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml` | Essential application source | 239 |
| `android/app/src/main/res/mipmap-anydpi-v33/ic_launcher.xml` | Essential application source | 310 |
| `android/app/src/main/res/mipmap-anydpi/ic_launcher.xml` | Essential application source | 1,111 |
| `android/app/src/main/res/values-ur/strings.xml` | Essential application source | 13,931 |
| `android/app/src/main/res/values-v31/themes.xml` | Essential application source | 751 |
| `android/app/src/main/res/values/colors.xml` | Essential application source | 175 |
| `android/app/src/main/res/values/strings.xml` | Essential application source | 10,858 |
| `android/app/src/main/res/values/themes.xml` | Essential application source | 635 |
| `android/app/src/main/res/xml/data_extraction_rules.xml` | Essential application source | 450 |
| `android/app/src/main/res/xml/file_paths.xml` | Essential application source | 106 |
| `android/app/src/main/res/xml/network_security_config.xml` | Essential application source | 205 |
| `android/app/src/test/java/com/scamstop/app/core/ComplaintExporterTest.kt` | Testing and evaluation | 2,393 |
| `android/app/src/test/java/com/scamstop/app/core/LocalCheckLatencyTest.kt` | Testing and evaluation | 1,511 |
| `android/app/src/test/java/com/scamstop/app/core/LocalRiskEngineTest.kt` | Testing and evaluation | 4,032 |
| `android/app/src/test/java/com/scamstop/app/data/evidence/ScreenshotBytesTest.kt` | Testing and evaluation | 2,443 |
| `android/app/src/test/java/com/scamstop/app/data/remote/RemoteAuthRepositoryTest.kt` | Testing and evaluation | 6,062 |
| `android/app/src/test/java/com/scamstop/app/data/sync/CheckSyncProcessorTest.kt` | Testing and evaluation | 7,669 |
| `android/app/src/test/java/com/scamstop/app/data/sync/EvidenceSyncProcessorTest.kt` | Testing and evaluation | 8,862 |
| `android/app/src/test/java/com/scamstop/app/data/update/UpdateCheckerTest.kt` | Testing and evaluation | 775 |
| `android/app/src/test/java/com/scamstop/app/ui/CheckViewModelTest.kt` | Testing and evaluation | 8,691 |
| `android/benchmark/build.gradle.kts` | Testing and evaluation | 1,132 |
| `android/benchmark/src/main/AndroidManifest.xml` | Testing and evaluation | 111 |
| `android/benchmark/src/main/java/com/scamstop/benchmark/ColdStartBenchmark.kt` | Testing and evaluation | 1,159 |
| `android/benchmark/src/main/java/com/scamstop/benchmark/W15Benchmarks.kt` | Testing and evaluation | 1,735 |
| `android/build.gradle.kts` | Development infrastructure | 467 |
| `android/gradle.properties` | Development infrastructure | 172 |
| `android/gradle/wrapper/gradle-wrapper.jar` | Development infrastructure | 43,504 |
| `android/gradle/wrapper/gradle-wrapper.properties` | Development infrastructure | 250 |
| `android/gradlew` | Development infrastructure | 8,762 |
| `android/gradlew.bat` | Development infrastructure | 2,966 |
| `android/scripts/cold_start_gate.ps1` | Testing and evaluation | 1,631 |
| `android/settings.gradle.kts` | Development infrastructure | 348 |
| `backend/Dockerfile` | Development infrastructure | 605 |
| `backend/alembic.ini` | Development infrastructure | 627 |
| `backend/app/__init__.py` | Essential application source | 69 |
| `backend/app/api/__init__.py` | Essential application source | 0 |
| `backend/app/api/analyses.py` | Essential application source | 3,060 |
| `backend/app/api/auth.py` | Essential application source | 4,046 |
| `backend/app/api/checks.py` | Essential application source | 7,143 |
| `backend/app/api/deps.py` | Essential application source | 4,365 |
| `backend/app/api/ecg.py` | Essential application source | 15,766 |
| `backend/app/api/evidence.py` | Essential application source | 23,863 |
| `backend/app/api/intel.py` | Essential application source | 956 |
| `backend/app/api/router.py` | Essential application source | 573 |
| `backend/app/api/security.py` | Essential application source | 11,637 |
| `backend/app/core/__init__.py` | Essential application source | 0 |
| `backend/app/core/config.py` | Essential application source | 1,813 |
| `backend/app/core/errors.py` | Essential application source | 2,725 |
| `backend/app/core/logging.py` | Essential application source | 1,123 |
| `backend/app/core/readiness.py` | Essential application source | 1,431 |
| `backend/app/dashboard/app.js` | Essential application source | 8,885 |
| `backend/app/dashboard/index.html` | Essential application source | 3,953 |
| `backend/app/dashboard/style.css` | Essential application source | 2,674 |
| `backend/app/db/__init__.py` | Essential application source | 296 |
| `backend/app/db/base.py` | Essential application source | 119 |
| `backend/app/db/models.py` | Essential application source | 22,613 |
| `backend/app/domain/__init__.py` | Essential application source | 0 |
| `backend/app/domain/checks.py` | Essential application source | 1,182 |
| `backend/app/domain/decisions.py` | Essential application source | 8,090 |
| `backend/app/domain/ecg.py` | Essential application source | 6,192 |
| `backend/app/domain/taxonomy.py` | Essential application source | 1,137 |
| `backend/app/main.py` | Essential application source | 8,615 |
| `backend/app/security/__init__.py` | Essential application source | 0 |
| `backend/app/security/identifiers.py` | Essential application source | 3,940 |
| `backend/app/security/rate_limit.py` | Essential application source | 966 |
| `backend/app/security/reviewer_auth.py` | Essential application source | 4,719 |
| `backend/app/security/tokens.py` | Essential application source | 2,802 |
| `backend/app/services/__init__.py` | Essential application source | 0 |
| `backend/app/services/audit_chain.py` | Essential application source | 3,386 |
| `backend/app/services/auth.py` | Essential application source | 5,498 |
| `backend/app/services/blocklist.py` | Essential application source | 3,259 |
| `backend/app/services/browser_dynamic.py` | Essential application source | 4,327 |
| `backend/app/services/decision_cache.py` | Essential application source | 1,403 |
| `backend/app/services/deep_analysis.py` | Essential application source | 10,575 |
| `backend/app/services/deep_jobs.py` | Essential application source | 4,409 |
| `backend/app/services/deep_runner.py` | Essential application source | 1,811 |
| `backend/app/services/ecg_campaigns.py` | Essential application source | 19,145 |
| `backend/app/services/ecg_graph.py` | Essential application source | 9,781 |
| `backend/app/services/ecg_ingest.py` | Essential application source | 16,309 |
| `backend/app/services/evidence_signing.py` | Essential application source | 5,533 |
| `backend/app/services/evidence_vault.py` | Essential application source | 4,575 |
| `backend/app/services/image_analysis.py` | Essential application source | 19,343 |
| `backend/app/services/message_intel.py` | Essential application source | 5,435 |
| `backend/app/services/payment_verification.py` | Essential application source | 5,765 |
| `backend/app/services/reputation.py` | Essential application source | 2,660 |
| `backend/app/services/risk_core.py` | Essential application source | 11,548 |
| `backend/app/services/risk_fastpath.py` | Essential application source | 7,237 |
| `backend/app/services/rule_diagnostics.py` | Essential application source | 2,645 |
| `backend/app/services/security_center.py` | Essential application source | 10,300 |
| `backend/app/services/text_normalizer.py` | Essential application source | 5,522 |
| `backend/app/services/threat_taxonomy.py` | Essential application source | 7,771 |
| `backend/app/services/url_intel.py` | Essential application source | 7,454 |
| `backend/app/services/url_normalizer.py` | Essential application source | 1,104 |
| `backend/app/worker/__init__.py` | Essential application source | 0 |
| `backend/app/worker/ai_image_detector.py` | Essential application source | 7,435 |
| `backend/app/worker/browser_worker.py` | Essential application source | 9,440 |
| `backend/app/worker/evidence_analyzer.py` | Essential application source | 4,331 |
| `backend/app/worker/image_forensics.py` | Essential application source | 17,214 |
| `backend/app/worker/image_metadata.py` | Essential application source | 15,258 |
| `backend/app/worker/image_ocr.py` | Essential application source | 16,461 |
| `backend/app/worker/link_analyzer.py` | Essential application source | 11,268 |
| `backend/app/worker/website_intel.py` | Essential application source | 36,437 |
| `backend/data/seed_intel.json` | Essential application source | 984 |
| `backend/eval/__init__.py` | Testing and evaluation | 0 |
| `backend/eval/phase1_eval.py` | Testing and evaluation | 3,204 |
| `backend/eval/run_eval.py` | Testing and evaluation | 5,115 |
| `backend/eval/run_w15_eval.py` | Testing and evaluation | 5,255 |
| `backend/eval/run_w5_eval.py` | Testing and evaluation | 6,899 |
| `backend/eval/scamstop_adversarial_w5.jsonl` | Testing and evaluation | 4,058 |
| `backend/eval/scamstop_eval_v1.jsonl` | Testing and evaluation | 9,244 |
| `backend/eval/scamstop_eval_w5_independent.jsonl` | Testing and evaluation | 8,856 |
| `backend/eval/scamstop_external_w15.jsonl` | Testing and evaluation | 8,743 |
| `backend/migrations/env.py` | Essential application source | 1,554 |
| `backend/migrations/versions/0001_initial.py` | Essential application source | 3,202 |
| `backend/migrations/versions/0002_device_sessions.py` | Essential application source | 1,666 |
| `backend/migrations/versions/0003_evidence_vault.py` | Essential application source | 1,718 |
| `backend/migrations/versions/0004_analysis_jobs.py` | Essential application source | 2,500 |
| `backend/migrations/versions/0005_security_center.py` | Essential application source | 3,913 |
| `backend/migrations/versions/0006_evidence_artifact_schema.py` | Essential application source | 1,269 |
| `backend/migrations/versions/0007_ecg_graph.py` | Essential application source | 936 |
| `backend/migrations/versions/0008_image_evidence_analysis.py` | Essential application source | 3,232 |
| `backend/pyproject.toml` | Development infrastructure | 1,304 |
| `backend/scripts/__init__.py` | Development infrastructure | 0 |
| `backend/scripts/init_demo_db.py` | Development infrastructure | 1,217 |
| `backend/scripts/restore_drill.py` | Development infrastructure | 8,628 |
| `backend/tests/__init__.py` | Testing and evaluation | 0 |
| `backend/tests/conftest.py` | Testing and evaluation | 1,910 |
| `backend/tests/fixtures/urdu_receipt_sample.png` | Testing and evaluation | 13,165 |
| `backend/tests/test_accuracy_harness.py` | Testing and evaluation | 1,482 |
| `backend/tests/test_auth.py` | Testing and evaluation | 3,806 |
| `backend/tests/test_checks.py` | Testing and evaluation | 5,602 |
| `backend/tests/test_decisions.py` | Testing and evaluation | 3,252 |
| `backend/tests/test_health.py` | Testing and evaluation | 1,483 |
| `backend/tests/test_identifiers.py` | Testing and evaluation | 1,968 |
| `backend/tests/test_openapi_contract.py` | Testing and evaluation | 1,837 |
| `backend/tests/test_phase3_ecg.py` | Testing and evaluation | 9,746 |
| `backend/tests/test_phase3_ecg_eval.py` | Testing and evaluation | 1,808 |
| `backend/tests/test_phase3_ecg_migration.py` | Testing and evaluation | 1,833 |
| `backend/tests/test_phase4_image_evidence.py` | Testing and evaluation | 13,482 |
| `backend/tests/test_risk_core.py` | Testing and evaluation | 5,578 |
| `backend/tests/test_rule_pack_verifier.py` | Testing and evaluation | 3,203 |
| `backend/tests/test_w11_screenshot_contract.py` | Testing and evaluation | 5,451 |
| `backend/tests/test_w13_authz_matrix.py` | Testing and evaluation | 4,995 |
| `backend/tests/test_w13_dashboard.py` | Testing and evaluation | 1,608 |
| `backend/tests/test_w13_restore_drill.py` | Testing and evaluation | 3,842 |
| `backend/tests/test_w13_security_center.py` | Testing and evaluation | 15,616 |
| `backend/tests/test_w15_eval.py` | Testing and evaluation | 1,738 |
| `backend/tests/test_w15_redteam.py` | Testing and evaluation | 8,336 |
| `backend/tests/test_w17_phase1_intel.py` | Testing and evaluation | 5,853 |
| `backend/tests/test_w181_precision.py` | Testing and evaluation | 1,342 |
| `backend/tests/test_w18_corpus.py` | Testing and evaluation | 8,632 |
| `backend/tests/test_w19_ingestion.py` | Testing and evaluation | 1,398 |
| `backend/tests/test_w20_website_phase2.py` | Testing and evaluation | 7,911 |
| `backend/tests/test_w21_website_intel.py` | Testing and evaluation | 8,247 |
| `backend/tests/test_w22_website_generalization.py` | Testing and evaluation | 8,438 |
| `backend/tests/test_w5_adversarial.py` | Testing and evaluation | 2,747 |
| `backend/tests/test_w5_diagnostics.py` | Testing and evaluation | 3,683 |
| `backend/tests/test_w5_eval.py` | Testing and evaluation | 2,096 |
| `backend/tests/test_w5_security.py` | Testing and evaluation | 7,012 |
| `backend/tests/test_w6_evidence.py` | Testing and evaluation | 16,446 |
| `backend/tests/test_w7_deep.py` | Testing and evaluation | 15,916 |
| `corpus/.gitignore` | Testing and evaluation | 114 |
| `corpus/README.md` | Testing and evaluation | 3,883 |
| `corpus/SOURCES.md` | Testing and evaluation | 2,669 |
| `corpus/data/mock_web/web_048a2c94113f679d.html` | Testing and evaluation | 273 |
| `corpus/data/mock_web/web_1dd194f2f11cc696.html` | Testing and evaluation | 255 |
| `corpus/data/mock_web/web_22092efd5da7bb50.html` | Testing and evaluation | 251 |
| `corpus/data/mock_web/web_290ba37f9302a904.html` | Testing and evaluation | 253 |
| `corpus/data/mock_web/web_3792ea222b4bd210.html` | Testing and evaluation | 149 |
| `corpus/data/mock_web/web_97e09934f061a26e.html` | Testing and evaluation | 147 |
| `corpus/data/mock_web/web_9ed84f4e264832bd.html` | Testing and evaluation | 247 |
| `corpus/data/mock_web/web_bb4d66e0aec0aa55.html` | Testing and evaluation | 143 |
| `corpus/data/payments/ai_generated/ai_synthetic_0.png` | Testing and evaluation | 40,426 |
| `corpus/data/payments/ai_generated/ai_synthetic_1.png` | Testing and evaluation | 41,482 |
| `corpus/data/payments/ai_generated/ai_synthetic_2.png` | Testing and evaluation | 42,912 |
| `corpus/data/payments/ai_generated/ai_synthetic_3.png` | Testing and evaluation | 43,308 |
| `corpus/data/payments/masks/pay_template_0_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_1_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_2_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_3_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_4_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_5_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_6_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/masks/pay_template_7_manipulated_amount_mask.png` | Testing and evaluation | 810 |
| `corpus/data/payments/originals/pay_template_0.png` | Testing and evaluation | 41,024 |
| `corpus/data/payments/originals/pay_template_1.png` | Testing and evaluation | 43,066 |
| `corpus/data/payments/originals/pay_template_2.png` | Testing and evaluation | 41,549 |
| `corpus/data/payments/originals/pay_template_3.png` | Testing and evaluation | 43,518 |
| `corpus/data/payments/originals/pay_template_4.png` | Testing and evaluation | 42,911 |
| `corpus/data/payments/originals/pay_template_5.png` | Testing and evaluation | 39,606 |
| `corpus/data/payments/originals/pay_template_6.png` | Testing and evaluation | 40,124 |
| `corpus/data/payments/originals/pay_template_7.png` | Testing and evaluation | 42,353 |
| `corpus/data/payments/variants/pay_template_0_cropped.png` | Testing and evaluation | 41,449 |
| `corpus/data/payments/variants/pay_template_0_jpeg_q35.jpg` | Testing and evaluation | 23,948 |
| `corpus/data/payments/variants/pay_template_0_manipulated_amount.png` | Testing and evaluation | 41,573 |
| `corpus/data/payments/variants/pay_template_0_reencoded_png.png` | Testing and evaluation | 146,614 |
| `corpus/data/payments/variants/pay_template_0_resized_50.png` | Testing and evaluation | 36,578 |
| `corpus/data/payments/variants/pay_template_1_cropped.png` | Testing and evaluation | 43,500 |
| `corpus/data/payments/variants/pay_template_1_jpeg_q35.jpg` | Testing and evaluation | 24,082 |
| `corpus/data/payments/variants/pay_template_1_manipulated_amount.png` | Testing and evaluation | 43,439 |
| `corpus/data/payments/variants/pay_template_1_reencoded_png.png` | Testing and evaluation | 145,292 |
| `corpus/data/payments/variants/pay_template_1_resized_50.png` | Testing and evaluation | 37,418 |
| `corpus/data/payments/variants/pay_template_2_cropped.png` | Testing and evaluation | 41,940 |
| `corpus/data/payments/variants/pay_template_2_jpeg_q35.jpg` | Testing and evaluation | 24,650 |
| `corpus/data/payments/variants/pay_template_2_manipulated_amount.png` | Testing and evaluation | 42,632 |
| `corpus/data/payments/variants/pay_template_2_reencoded_png.png` | Testing and evaluation | 146,738 |
| `corpus/data/payments/variants/pay_template_2_resized_50.png` | Testing and evaluation | 37,098 |
| `corpus/data/payments/variants/pay_template_3_cropped.png` | Testing and evaluation | 43,897 |
| `corpus/data/payments/variants/pay_template_3_jpeg_q35.jpg` | Testing and evaluation | 24,451 |
| `corpus/data/payments/variants/pay_template_3_manipulated_amount.png` | Testing and evaluation | 44,016 |
| `corpus/data/payments/variants/pay_template_3_reencoded_png.png` | Testing and evaluation | 149,066 |
| `corpus/data/payments/variants/pay_template_3_resized_50.png` | Testing and evaluation | 37,909 |
| `corpus/data/payments/variants/pay_template_4_cropped.png` | Testing and evaluation | 43,298 |
| `corpus/data/payments/variants/pay_template_4_jpeg_q35.jpg` | Testing and evaluation | 24,444 |
| `corpus/data/payments/variants/pay_template_4_manipulated_amount.png` | Testing and evaluation | 43,264 |
| `corpus/data/payments/variants/pay_template_4_reencoded_png.png` | Testing and evaluation | 148,799 |
| `corpus/data/payments/variants/pay_template_4_resized_50.png` | Testing and evaluation | 37,359 |
| `corpus/data/payments/variants/pay_template_5_cropped.png` | Testing and evaluation | 39,986 |
| `corpus/data/payments/variants/pay_template_5_jpeg_q35.jpg` | Testing and evaluation | 23,951 |
| `corpus/data/payments/variants/pay_template_5_manipulated_amount.png` | Testing and evaluation | 40,276 |
| `corpus/data/payments/variants/pay_template_5_reencoded_png.png` | Testing and evaluation | 142,396 |
| `corpus/data/payments/variants/pay_template_5_resized_50.png` | Testing and evaluation | 36,223 |
| `corpus/data/payments/variants/pay_template_6_cropped.png` | Testing and evaluation | 40,447 |
| `corpus/data/payments/variants/pay_template_6_jpeg_q35.jpg` | Testing and evaluation | 23,661 |
| `corpus/data/payments/variants/pay_template_6_manipulated_amount.png` | Testing and evaluation | 40,727 |
| `corpus/data/payments/variants/pay_template_6_reencoded_png.png` | Testing and evaluation | 142,030 |
| `corpus/data/payments/variants/pay_template_6_resized_50.png` | Testing and evaluation | 35,882 |
| `corpus/data/payments/variants/pay_template_7_cropped.png` | Testing and evaluation | 42,763 |
| `corpus/data/payments/variants/pay_template_7_jpeg_q35.jpg` | Testing and evaluation | 25,050 |
| `corpus/data/payments/variants/pay_template_7_manipulated_amount.png` | Testing and evaluation | 42,690 |
| `corpus/data/payments/variants/pay_template_7_reencoded_png.png` | Testing and evaluation | 154,950 |
| `corpus/data/payments/variants/pay_template_7_resized_50.png` | Testing and evaluation | 39,137 |
| `corpus/diagnostic_regression/retired_w181_cases.json` | Testing and evaluation | 1,484 |
| `corpus/ground_truth/images.jsonl` | Testing and evaluation | 34,161 |
| `corpus/ground_truth/messages.jsonl` | Testing and evaluation | 11,375 |
| `corpus/ground_truth/payments.jsonl` | Testing and evaluation | 53,092 |
| `corpus/ground_truth/urls.jsonl` | Testing and evaluation | 5,728 |
| `corpus/ground_truth/websites.jsonl` | Testing and evaluation | 4,554 |
| `corpus/locked_eval.sha256.json` | Testing and evaluation | 5,782 |
| `corpus/manifest.json` | Testing and evaluation | 143,485 |
| `corpus/phase3_ecg/dev.jsonl` | Testing and evaluation | 5,167 |
| `corpus/phase3_ecg/locked.jsonl` | Testing and evaluation | 8,810 |
| `corpus/phase3_ecg/locked_eval.sha256.json` | Testing and evaluation | 498 |
| `corpus/phase3_ecg/reports/benchmark.json` | Testing and evaluation | 915 |
| `corpus/phase3_ecg/reports/dev_static.json` | Testing and evaluation | 5,402 |
| `corpus/phase3_ecg/reports/dev_static_summary.json` | Testing and evaluation | 528 |
| `corpus/phase3_ecg/reports/locked_static.json` | Testing and evaluation | 9,844 |
| `corpus/phase3_ecg/reports/locked_static_summary.json` | Testing and evaluation | 529 |
| `corpus/phase4_image/exclusions.json` | Testing and evaluation | 743 |
| `corpus/phase4_image/locked_eval.sha256.json` | Testing and evaluation | 4,975 |
| `corpus/phase4_image/manifest.json` | Testing and evaluation | 36,259 |
| `corpus/reports/corpus_build.jsonl` | Testing and evaluation | 953 |
| `corpus/reports/images.json` | Testing and evaluation | 549 |
| `corpus/reports/integrated.json` | Testing and evaluation | 1,580 |
| `corpus/reports/messages.json` | Testing and evaluation | 3,349 |
| `corpus/reports/payment_screenshots.json` | Testing and evaluation | 681 |
| `corpus/reports/urls.json` | Testing and evaluation | 2,550 |
| `corpus/reports/websites.json` | Testing and evaluation | 861 |
| `corpus/reports_external/images.json` | Testing and evaluation | 551 |
| `corpus/reports_external/integrated.json` | Testing and evaluation | 1,605 |
| `corpus/reports_external/messages.json` | Testing and evaluation | 10,117 |
| `corpus/reports_external/payment_screenshots.json` | Testing and evaluation | 683 |
| `corpus/reports_external/urls.json` | Testing and evaluation | 4,029 |
| `corpus/reports_external/websites.json` | Testing and evaluation | 863 |
| `corpus/reports_external_w181/images.json` | Testing and evaluation | 551 |
| `corpus/reports_external_w181/integrated.json` | Testing and evaluation | 1,605 |
| `corpus/reports_external_w181/messages.json` | Testing and evaluation | 10,087 |
| `corpus/reports_external_w181/payment_screenshots.json` | Testing and evaluation | 683 |
| `corpus/reports_external_w181/urls.json` | Testing and evaluation | 4,027 |
| `corpus/reports_external_w181/websites.json` | Testing and evaluation | 861 |
| `corpus/requirements-eval.txt` | Testing and evaluation | 32 |
| `corpus/scripts/analyze_w21_misses.py` | Testing and evaluation | 5,690 |
| `corpus/scripts/annotate_w21_misses.py` | Testing and evaluation | 9,303 |
| `corpus/scripts/bench_phase3_ecg.py` | Testing and evaluation | 7,699 |
| `corpus/scripts/build_ecg_corpus.py` | Testing and evaluation | 9,762 |
| `corpus/scripts/build_manifest.py` | Testing and evaluation | 10,875 |
| `corpus/scripts/build_phase4_image_eval.py` | Testing and evaluation | 7,364 |
| `corpus/scripts/build_w20_website_eval.py` | Testing and evaluation | 3,410 |
| `corpus/scripts/build_w21_curated.py` | Testing and evaluation | 15,753 |
| `corpus/scripts/build_w21_lock.py` | Testing and evaluation | 3,186 |
| `corpus/scripts/build_w22_fixtures.py` | Testing and evaluation | 18,787 |
| `corpus/scripts/build_w22_lock.py` | Testing and evaluation | 3,521 |
| `corpus/scripts/common.py` | Testing and evaluation | 3,343 |
| `corpus/scripts/eval_phase3_ecg.py` | Testing and evaluation | 15,762 |
| `corpus/scripts/eval_w19_extras.py` | Testing and evaluation | 2,938 |
| `corpus/scripts/eval_w20_websites.py` | Testing and evaluation | 6,301 |
| `corpus/scripts/eval_w21.py` | Testing and evaluation | 14,018 |
| `corpus/scripts/eval_w21_calibration.py` | Testing and evaluation | 2,757 |
| `corpus/scripts/eval_w22.py` | Testing and evaluation | 16,265 |
| `corpus/scripts/evaluate_corpus.py` | Testing and evaluation | 17,354 |
| `corpus/scripts/evaluate_phase4_image.py` | Testing and evaluation | 19,244 |
| `corpus/scripts/fetch_real_images.py` | Testing and evaluation | 7,508 |
| `corpus/scripts/generate_payments.py` | Testing and evaluation | 10,285 |
| `corpus/scripts/import_public.py` | Testing and evaluation | 13,128 |
| `corpus/scripts/ingest_w19.py` | Testing and evaluation | 21,662 |
| `corpus/scripts/seed_fixtures.py` | Testing and evaluation | 10,336 |
| `corpus/scripts/w19_diagnostic.py` | Testing and evaluation | 5,906 |
| `corpus/scripts/w19_report.py` | Testing and evaluation | 4,346 |
| `corpus/sources.json` | Testing and evaluation | 4,782 |
| `corpus/v19/corpus_build.jsonl` | Testing and evaluation | 48,457 |
| `corpus/v19/data_quality_report.json` | Testing and evaluation | 640 |
| `corpus/v19/diagnostic_after_review.json` | Testing and evaluation | 3,252 |
| `corpus/v19/eval_extras.json` | Testing and evaluation | 906 |
| `corpus/v19/ground_truth/messages.jsonl` | Testing and evaluation | 2,404,437 |
| `corpus/v19/ground_truth/urls.jsonl` | Testing and evaluation | 551,686 |
| `corpus/v19/locked_eval.sha256.json` | Testing and evaluation | 98,366 |
| `corpus/v19/manifest.json` | Testing and evaluation | 3,356,238 |
| `corpus/v19/normalized/commoncrawl_websites.jsonl` | Testing and evaluation | 8,662 |
| `corpus/v19/normalized/openphish_urls.jsonl` | Testing and evaluation | 93,984 |
| `corpus/v19/normalized/phreshphish_websites.jsonl` | Testing and evaluation | 4,840,701 |
| `corpus/v19/normalized/tranco_urls.jsonl` | Testing and evaluation | 551,443 |
| `corpus/v19/normalized/uci_messages.jsonl` | Testing and evaluation | 3,099,278 |
| `corpus/v19/provenance/commoncrawl_websites.json` | Testing and evaluation | 432 |
| `corpus/v19/provenance/nccia_guidance.json` | Testing and evaluation | 344 |
| `corpus/v19/provenance/openphish_urls.json` | Testing and evaluation | 438 |
| `corpus/v19/provenance/phishtank_urls.json` | Testing and evaluation | 360 |
| `corpus/v19/provenance/phreshphish_websites.json` | Testing and evaluation | 435 |
| `corpus/v19/provenance/tranco_urls.json` | Testing and evaluation | 394 |
| `corpus/v19/provenance/uci_messages.json` | Testing and evaluation | 387 |
| `corpus/v19/provenance/urlhaus_urls.json` | Testing and evaluation | 349 |
| `corpus/v19/reports/images.json` | Testing and evaluation | 551 |
| `corpus/v19/reports/integrated.json` | Testing and evaluation | 1,583 |
| `corpus/v19/reports/messages.json` | Testing and evaluation | 4,102 |
| `corpus/v19/reports/payment_screenshots.json` | Testing and evaluation | 683 |
| `corpus/v19/reports/urls.json` | Testing and evaluation | 2,314 |
| `corpus/v19/reports/websites.json` | Testing and evaluation | 846 |
| `corpus/w181/corpus_build.jsonl` | Testing and evaluation | 1,083 |
| `corpus/w181/data/websites/site_00.html` | Testing and evaluation | 254 |
| `corpus/w181/data/websites/site_01.html` | Testing and evaluation | 263 |
| `corpus/w181/data/websites/site_02.html` | Testing and evaluation | 179 |
| `corpus/w181/data/websites/site_03.html` | Testing and evaluation | 154 |
| `corpus/w181/data/websites/site_04.html` | Testing and evaluation | 233 |
| `corpus/w181/data/websites/site_05.html` | Testing and evaluation | 242 |
| `corpus/w181/ground_truth/images.jsonl` | Testing and evaluation | 18,677 |
| `corpus/w181/ground_truth/messages.jsonl` | Testing and evaluation | 36,117 |
| `corpus/w181/ground_truth/urls.jsonl` | Testing and evaluation | 20,583 |
| `corpus/w181/ground_truth/websites.jsonl` | Testing and evaluation | 3,197 |
| `corpus/w181/locked_eval.sha256.json` | Testing and evaluation | 4,529 |
| `corpus/w181/locked_eval_v2.sha256.json` | Testing and evaluation | 6,817 |
| `corpus/w181/manifest.json` | Testing and evaluation | 94,133 |
| `corpus/w181/manifest_v2.json` | Testing and evaluation | 106,651 |
| `corpus/w181/reports/images.json` | Testing and evaluation | 549 |
| `corpus/w181/reports/integrated.json` | Testing and evaluation | 1,591 |
| `corpus/w181/reports/messages.json` | Testing and evaluation | 4,608 |
| `corpus/w181/reports/payment_screenshots.json` | Testing and evaluation | 681 |
| `corpus/w181/reports/urls.json` | Testing and evaluation | 4,285 |
| `corpus/w181/reports/websites.json` | Testing and evaluation | 860 |
| `corpus/w181/reports_v2/images.json` | Testing and evaluation | 549 |
| `corpus/w181/reports_v2/integrated.json` | Testing and evaluation | 1,592 |
| `corpus/w181/reports_v2/messages.json` | Testing and evaluation | 5,103 |
| `corpus/w181/reports_v2/payment_screenshots.json` | Testing and evaluation | 681 |
| `corpus/w181/reports_v2/urls.json` | Testing and evaluation | 4,281 |
| `corpus/w181/reports_v2/websites.json` | Testing and evaluation | 861 |
| `corpus/w181/scripts/seed_w181.py` | Testing and evaluation | 18,279 |
| `corpus/w181_extra/ground_truth/messages.jsonl` | Testing and evaluation | 11,112 |
| `corpus/w181_extra/scripts/seed_extra.py` | Testing and evaluation | 4,931 |
| `corpus/w181_final/corpus_build.jsonl` | Testing and evaluation | 880 |
| `corpus/w181_final/ground_truth/images.jsonl` | Testing and evaluation | 18,677 |
| `corpus/w181_final/ground_truth/messages.jsonl` | Testing and evaluation | 12,562 |
| `corpus/w181_final/ground_truth/urls.jsonl` | Testing and evaluation | 20,583 |
| `corpus/w181_final/ground_truth/websites.jsonl` | Testing and evaluation | 3,197 |
| `corpus/w181_final/locked_eval.sha256.json` | Testing and evaluation | 4,759 |
| `corpus/w181_final/manifest.json` | Testing and evaluation | 66,797 |
| `corpus/w181_final/reports/images.json` | Testing and evaluation | 549 |
| `corpus/w181_final/reports/integrated.json` | Testing and evaluation | 1,584 |
| `corpus/w181_final/reports/messages.json` | Testing and evaluation | 4,699 |
| `corpus/w181_final/reports/payment_screenshots.json` | Testing and evaluation | 681 |
| `corpus/w181_final/reports/urls.json` | Testing and evaluation | 4,281 |
| `corpus/w181_final/reports/websites.json` | Testing and evaluation | 861 |
| `corpus/w181_final/reports_seed/images.json` | Testing and evaluation | 549 |
| `corpus/w181_final/reports_seed/integrated.json` | Testing and evaluation | 1,569 |
| `corpus/w181_final/reports_seed/messages.json` | Testing and evaluation | 3,312 |
| `corpus/w181_final/reports_seed/payment_screenshots.json` | Testing and evaluation | 681 |
| `corpus/w181_final/reports_seed/urls.json` | Testing and evaluation | 2,548 |
| `corpus/w181_final/reports_seed/websites.json` | Testing and evaluation | 861 |
| `corpus/w181_final/scripts/seed_final.py` | Testing and evaluation | 5,507 |
| `corpus/w20/ground_truth/websites.jsonl` | Testing and evaluation | 5,773,938 |
| `corpus/w20/locked_eval.sha256.json` | Testing and evaluation | 15,926 |
| `corpus/w20/reports/locked_eval.json` | Testing and evaluation | 154,508 |
| `corpus/w20/reports/locked_eval_summary.json` | Testing and evaluation | 973 |
| `corpus/w21/dev/curated.jsonl` | Testing and evaluation | 14,103 |
| `corpus/w21/dev/html/w21dev_benign.html` | Testing and evaluation | 152 |
| `corpus/w21/dev/html/w21dev_brand.html` | Testing and evaluation | 121 |
| `corpus/w21/dev/html/w21dev_compromised.html` | Testing and evaluation | 236 |
| `corpus/w21/dev/html/w21dev_cred_generic.html` | Testing and evaluation | 243 |
| `corpus/w21/dev/html/w21dev_dynamic_fin.html` | Testing and evaluation | 326 |
| `corpus/w21/dev/html/w21dev_dynamic_payment.html` | Testing and evaluation | 335 |
| `corpus/w21/dev/html/w21dev_fin_bank.html` | Testing and evaluation | 221 |
| `corpus/w21/dev/html/w21dev_fin_otp.html` | Testing and evaluation | 210 |
| `corpus/w21/dev/html/w21dev_hn_analytics.html` | Testing and evaluation | 304 |
| `corpus/w21/dev/html/w21dev_hn_article.html` | Testing and evaluation | 172 |
| `corpus/w21/dev/html/w21dev_hn_checkout.html` | Testing and evaluation | 301 |
| `corpus/w21/dev/html/w21dev_hn_hidden_csrf.html` | Testing and evaluation | 280 |
| `corpus/w21/dev/html/w21dev_hn_newsletter.html` | Testing and evaluation | 218 |
| `corpus/w21/dev/html/w21dev_hn_official_login.html` | Testing and evaluation | 213 |
| `corpus/w21/dev/html/w21dev_hn_self_refresh.html` | Testing and evaluation | 142 |
| `corpus/w21/dev/html/w21dev_malware.html` | Testing and evaluation | 309 |
| `corpus/w21/dev/html/w21dev_otp_generic.html` | Testing and evaluation | 162 |
| `corpus/w21/dev/html/w21dev_payment.html` | Testing and evaluation | 314 |
| `corpus/w21/dev/html/w21dev_promo_generic.html` | Testing and evaluation | 170 |
| `corpus/w21/dev/html/w21dev_redirect.html` | Testing and evaluation | 192 |
| `corpus/w21/dev/html/w21dev_spam.html` | Testing and evaluation | 157 |
| `corpus/w21/dev/html/w21dev_unknown.html` | Testing and evaluation | 69 |
| `corpus/w21/locked/curated.jsonl` | Testing and evaluation | 15,101 |
| `corpus/w21/locked/html/w21lock_benign.html` | Testing and evaluation | 144 |
| `corpus/w21/locked/html/w21lock_brand.html` | Testing and evaluation | 127 |
| `corpus/w21/locked/html/w21lock_compromised.html` | Testing and evaluation | 249 |
| `corpus/w21/locked/html/w21lock_cred_generic.html` | Testing and evaluation | 241 |
| `corpus/w21/locked/html/w21lock_dynamic_benign.html` | Testing and evaluation | 234 |
| `corpus/w21/locked/html/w21lock_dynamic_fin.html` | Testing and evaluation | 326 |
| `corpus/w21/locked/html/w21lock_dynamic_payment.html` | Testing and evaluation | 335 |
| `corpus/w21/locked/html/w21lock_fin_bank.html` | Testing and evaluation | 233 |
| `corpus/w21/locked/html/w21lock_fin_otp.html` | Testing and evaluation | 215 |
| `corpus/w21/locked/html/w21lock_hn_ads_js.html` | Testing and evaluation | 303 |
| `corpus/w21/locked/html/w21lock_hn_article.html` | Testing and evaluation | 182 |
| `corpus/w21/locked/html/w21lock_hn_checkout.html` | Testing and evaluation | 300 |
| `corpus/w21/locked/html/w21lock_hn_hidden_fields.html` | Testing and evaluation | 251 |
| `corpus/w21/locked/html/w21lock_hn_newsletter.html` | Testing and evaluation | 220 |
| `corpus/w21/locked/html/w21lock_hn_official_login.html` | Testing and evaluation | 222 |
| `corpus/w21/locked/html/w21lock_hn_refresh.html` | Testing and evaluation | 149 |
| `corpus/w21/locked/html/w21lock_malware.html` | Testing and evaluation | 314 |
| `corpus/w21/locked/html/w21lock_otp_generic.html` | Testing and evaluation | 173 |
| `corpus/w21/locked/html/w21lock_payment.html` | Testing and evaluation | 287 |
| `corpus/w21/locked/html/w21lock_promo.html` | Testing and evaluation | 155 |
| `corpus/w21/locked/html/w21lock_redirect.html` | Testing and evaluation | 178 |
| `corpus/w21/locked/html/w21lock_spam.html` | Testing and evaluation | 147 |
| `corpus/w21/locked/html/w21lock_unknown.html` | Testing and evaluation | 69 |
| `corpus/w21/locked/websites.jsonl` | Testing and evaluation | 150,861 |
| `corpus/w21/locked_eval.sha256.json` | Testing and evaluation | 18,316 |
| `corpus/w21/reports/calibration_report.json` | Testing and evaluation | 1,619 |
| `corpus/w21/reports/dev_dynamic_curated.json` | Testing and evaluation | 45,964 |
| `corpus/w21/reports/dev_dynamic_curated_summary.json` | Testing and evaluation | 3,798 |
| `corpus/w21/reports/dev_static.json` | Testing and evaluation | 238,786 |
| `corpus/w21/reports/dev_static_summary.json` | Testing and evaluation | 3,939 |
| `corpus/w21/reports/locked_dynamic_curated.json` | Testing and evaluation | 48,370 |
| `corpus/w21/reports/locked_dynamic_curated_summary.json` | Testing and evaluation | 3,863 |
| `corpus/w21/reports/locked_static.json` | Testing and evaluation | 296,371 |
| `corpus/w21/reports/locked_static_summary.json` | Testing and evaluation | 4,023 |
| `corpus/w21/reports/w20_fp_remediation.json` | Testing and evaluation | 2,681 |
| `corpus/w22/dev/curated.jsonl` | Testing and evaluation | 16,739 |
| `corpus/w22/dev/html/w22dev_benign.html` | Testing and evaluation | 144 |
| `corpus/w22/dev/html/w22dev_brand.html` | Testing and evaluation | 127 |
| `corpus/w22/dev/html/w22dev_compromised.html` | Testing and evaluation | 240 |
| `corpus/w22/dev/html/w22dev_cred_brandless.html` | Testing and evaluation | 252 |
| `corpus/w22/dev/html/w22dev_cred_external_base.html` | Testing and evaluation | 246 |
| `corpus/w22/dev/html/w22dev_cred_org_mismatch.html` | Testing and evaluation | 225 |
| `corpus/w22/dev/html/w22dev_dynamic_benign.html` | Testing and evaluation | 234 |
| `corpus/w22/dev/html/w22dev_dynamic_brandless.html` | Testing and evaluation | 358 |
| `corpus/w22/dev/html/w22dev_fin_bank.html` | Testing and evaluation | 240 |
| `corpus/w22/dev/html/w22dev_fin_otp.html` | Testing and evaluation | 210 |
| `corpus/w22/dev/html/w22dev_hn_analytics.html` | Testing and evaluation | 303 |
| `corpus/w22/dev/html/w22dev_hn_article.html` | Testing and evaluation | 182 |
| `corpus/w22/dev/html/w22dev_hn_checkout.html` | Testing and evaluation | 300 |
| `corpus/w22/dev/html/w22dev_hn_hidden_fields.html` | Testing and evaluation | 251 |
| `corpus/w22/dev/html/w22dev_hn_official_login.html` | Testing and evaluation | 222 |
| `corpus/w22/dev/html/w22dev_hn_ordinary_login.html` | Testing and evaluation | 227 |
| `corpus/w22/dev/html/w22dev_hn_self_refresh.html` | Testing and evaluation | 149 |
| `corpus/w22/dev/html/w22dev_malware.html` | Testing and evaluation | 311 |
| `corpus/w22/dev/html/w22dev_otp_generic.html` | Testing and evaluation | 173 |
| `corpus/w22/dev/html/w22dev_payment.html` | Testing and evaluation | 342 |
| `corpus/w22/dev/html/w22dev_promo.html` | Testing and evaluation | 175 |
| `corpus/w22/dev/html/w22dev_redirect_double_encoded.html` | Testing and evaluation | 184 |
| `corpus/w22/dev/html/w22dev_redirect_meta.html` | Testing and evaluation | 178 |
| `corpus/w22/dev/html/w22dev_redirect_obf_js.html` | Testing and evaluation | 187 |
| `corpus/w22/dev/html/w22dev_spam.html` | Testing and evaluation | 157 |
| `corpus/w22/dev/html/w22dev_unknown.html` | Testing and evaluation | 69 |
| `corpus/w22/diagnostics/w21_miss_analysis.md` | Testing and evaluation | 26,165 |
| `corpus/w22/diagnostics/w21_miss_annotations.json` | Testing and evaluation | 71,592 |
| `corpus/w22/diagnostics/w21_miss_features.json` | Testing and evaluation | 164,581 |
| `corpus/w22/locked/curated.jsonl` | Testing and evaluation | 19,869 |
| `corpus/w22/locked/html/w22lock_benign.html` | Testing and evaluation | 144 |
| `corpus/w22/locked/html/w22lock_brand.html` | Testing and evaluation | 126 |
| `corpus/w22/locked/html/w22lock_compromised.html` | Testing and evaluation | 249 |
| `corpus/w22/locked/html/w22lock_cred_base_href.html` | Testing and evaluation | 251 |
| `corpus/w22/locked/html/w22lock_cred_brandless.html` | Testing and evaluation | 237 |
| `corpus/w22/locked/html/w22lock_cred_mailto_action.html` | Testing and evaluation | 261 |
| `corpus/w22/locked/html/w22lock_cred_org_mismatch.html` | Testing and evaluation | 230 |
| `corpus/w22/locked/html/w22lock_dynamic_benign.html` | Testing and evaluation | 234 |
| `corpus/w22/locked/html/w22lock_dynamic_brandless.html` | Testing and evaluation | 358 |
| `corpus/w22/locked/html/w22lock_dynamic_fin.html` | Testing and evaluation | 326 |
| `corpus/w22/locked/html/w22lock_dynamic_payment.html` | Testing and evaluation | 335 |
| `corpus/w22/locked/html/w22lock_fin_bank.html` | Testing and evaluation | 233 |
| `corpus/w22/locked/html/w22lock_fin_otp.html` | Testing and evaluation | 215 |
| `corpus/w22/locked/html/w22lock_hn_ads_js.html` | Testing and evaluation | 303 |
| `corpus/w22/locked/html/w22lock_hn_article.html` | Testing and evaluation | 182 |
| `corpus/w22/locked/html/w22lock_hn_checkout.html` | Testing and evaluation | 300 |
| `corpus/w22/locked/html/w22lock_hn_hidden_fields.html` | Testing and evaluation | 251 |
| `corpus/w22/locked/html/w22lock_hn_newsletter.html` | Testing and evaluation | 220 |
| `corpus/w22/locked/html/w22lock_hn_official_login.html` | Testing and evaluation | 222 |
| `corpus/w22/locked/html/w22lock_hn_ordinary_login.html` | Testing and evaluation | 225 |
| `corpus/w22/locked/html/w22lock_hn_refresh.html` | Testing and evaluation | 149 |
| `corpus/w22/locked/html/w22lock_malware.html` | Testing and evaluation | 314 |
| `corpus/w22/locked/html/w22lock_otp_generic.html` | Testing and evaluation | 173 |
| `corpus/w22/locked/html/w22lock_payment.html` | Testing and evaluation | 323 |
| `corpus/w22/locked/html/w22lock_promo.html` | Testing and evaluation | 155 |
| `corpus/w22/locked/html/w22lock_redirect_double_encoded.html` | Testing and evaluation | 184 |
| `corpus/w22/locked/html/w22lock_redirect_meta.html` | Testing and evaluation | 178 |
| `corpus/w22/locked/html/w22lock_redirect_obf_js.html` | Testing and evaluation | 187 |
| `corpus/w22/locked/html/w22lock_spam.html` | Testing and evaluation | 147 |
| `corpus/w22/locked/html/w22lock_unknown.html` | Testing and evaluation | 69 |
| `corpus/w22/locked/websites.jsonl` | Testing and evaluation | 155,839 |
| `corpus/w22/locked_eval.sha256.json` | Testing and evaluation | 19,072 |
| `corpus/w22/reports/dev_dynamic_curated.json` | Testing and evaluation | 57,854 |
| `corpus/w22/reports/dev_dynamic_curated_summary.json` | Testing and evaluation | 8,904 |
| `corpus/w22/reports/dev_static.json` | Testing and evaluation | 257,649 |
| `corpus/w22/reports/dev_static_summary.json` | Testing and evaluation | 9,047 |
| `corpus/w22/reports/locked_dynamic.json` | Testing and evaluation | 156,034 |
| `corpus/w22/reports/locked_dynamic_summary.json` | Testing and evaluation | 9,330 |
| `corpus/w22/reports/locked_static.json` | Testing and evaluation | 346,260 |
| `corpus/w22/reports/locked_static_summary.json` | Testing and evaluation | 9,190 |
| `docker-compose.yml` | Development infrastructure | 1,472 |
| `docs/README.md` | User documentation | 2,358 |
| `docs/accuracy-evaluation.md` | Testing and evaluation | 1,504 |
| `docs/accuracy-report-w3-4-regression.json` | Testing and evaluation | 1,528 |
| `docs/accuracy-report-w3-4.json` | Testing and evaluation | 1,528 |
| `docs/adr/0001-architecture.md` | User documentation | 1,928 |
| `docs/api-phase3-ecg.md` | User documentation | 3,662 |
| `docs/archive/w0-w22/PLAN-early.md` | Historical documentation | 4,891 |
| `docs/archive/w0-w22/README.md` | Historical documentation | 877 |
| `docs/archive/w0-w22/red-team-w15.md` | Historical documentation | 3,767 |
| `docs/archive/w0-w22/reports/w17-phase0-phase1-acceptance.md` | Historical documentation | 4,628 |
| `docs/archive/w0-w22/reports/w18_1-precision-remediation.md` | Historical documentation | 5,380 |
| `docs/archive/w0-w22/reports/w19-web-intelligence-ingestion.md` | Historical documentation | 4,274 |
| `docs/archive/w0-w22/reports/w20-phase2-website-intelligence.md` | Historical documentation | 5,432 |
| `docs/archive/w0-w22/reports/w21-website-evaluation.md` | Historical documentation | 5,547 |
| `docs/archive/w0-w22/reports/w22-w21-miss-analysis.md` | Historical documentation | 26,165 |
| `docs/archive/w0-w22/reports/w22-website-evaluation.md` | Historical documentation | 8,667 |
| `docs/archive/w0-w22/w0-acceptance.md` | Historical documentation | 2,766 |
| `docs/archive/w0-w22/w1-2-acceptance.md` | Historical documentation | 2,968 |
| `docs/archive/w0-w22/w11-12-acceptance.md` | Historical documentation | 5,516 |
| `docs/archive/w0-w22/w13-14-acceptance.md` | Historical documentation | 6,938 |
| `docs/archive/w0-w22/w15-16-acceptance.md` | Historical documentation | 8,177 |
| `docs/archive/w0-w22/w15-device-runbook.md` | Historical documentation | 3,523 |
| `docs/archive/w0-w22/w17-audit-design.md` | Historical documentation | 15,749 |
| `docs/archive/w0-w22/w23-phase3-ecg.md` | Historical documentation | 4,187 |
| `docs/archive/w0-w22/w3-4-acceptance.md` | Historical documentation | 2,923 |
| `docs/archive/w0-w22/w5-acceptance.md` | Historical documentation | 5,385 |
| `docs/archive/w0-w22/w6-acceptance.md` | Historical documentation | 3,914 |
| `docs/archive/w0-w22/w7-8-acceptance.md` | Historical documentation | 5,236 |
| `docs/archive/w0-w22/w9-10-acceptance.md` | Historical documentation | 4,527 |
| `docs/brand/fraudweave-brand-availability.md` | User documentation | 3,321 |
| `docs/brand/fraudweave-brand-guide.md` | User documentation | 1,506 |
| `docs/brand/fraudweave-github-metadata.md` | User documentation | 1,016 |
| `docs/brand/fraudweave-logo.svg` | User documentation | 682 |
| `docs/brand/fraudweave-rename-audit.md` | User documentation | 4,444 |
| `docs/brand/screenshots/02-check-screen.png` | User documentation | 171,483 |
| `docs/brand/screenshots/03-history-after-upgrade.png` | User documentation | 114,576 |
| `docs/corpus-w21.md` | Testing and evaluation | 4,856 |
| `docs/corpus-w22.md` | Testing and evaluation | 2,382 |
| `docs/detection-rule-packs.md` | User documentation | 2,164 |
| `docs/distribution.md` | User documentation | 2,075 |
| `docs/model-cards/website-threat-taxonomy.md` | Testing and evaluation | 4,253 |
| `docs/openapi.json` | User documentation | 125,188 |
| `docs/phase3-ecg-architecture.md` | User documentation | 4,883 |
| `docs/privacy-policy.md` | User documentation | 1,921 |
| `docs/release-process.md` | User documentation | 3,687 |
| `docs/reports/phase4-image-baseline-preservation.json` | Testing and evaluation | 1,147 |
| `docs/reports/phase4-image-evaluation.baseline.json` | Testing and evaluation | 51,380 |
| `docs/reports/phase4-image-evaluation.baseline.md` | Testing and evaluation | 3,810 |
| `docs/reports/phase4-image-evaluation.json` | Testing and evaluation | 51,380 |
| `docs/reports/phase4-image-evaluation.md` | Testing and evaluation | 3,810 |
| `docs/reports/w18-evaluation-corpus.md` | Testing and evaluation | 5,022 |
| `docs/research/screenshot-ocr-prototype/AndroidScreenshotAnalyzer.kt` | Testing and evaluation | 1,694 |
| `docs/research/screenshot-ocr-prototype/ImageForensicsEngine.kt` | Testing and evaluation | 5,060 |
| `docs/research/screenshot-ocr-prototype/OcrEngine.kt` | Testing and evaluation | 3,487 |
| `docs/research/screenshot-ocr-prototype/README.md` | Testing and evaluation | 1,542 |
| `docs/research/screenshot-ocr-prototype/ScamIntelEngine.kt` | Testing and evaluation | 3,730 |
| `docs/research/screenshot-ocr-prototype/ScreenshotAnalysis.kt` | Testing and evaluation | 1,136 |
| `docs/research/screenshot-ocr-prototype/ScreenshotAnalysisCard.kt` | Testing and evaluation | 3,518 |
| `docs/research/screenshot-ocr-prototype/ScreenshotAnalysisTest.kt` | Testing and evaluation | 2,825 |
| `docs/research/screenshot-ocr-prototype/ScreenshotFields.kt` | Testing and evaluation | 1,852 |
| `docs/research/screenshot-ocr-prototype/ScreenshotForensics.kt` | Testing and evaluation | 3,779 |
| `docs/research/screenshot-ocr-prototype/prototype-tracked.patch` | Testing and evaluation | 25,390 |
| `docs/restore-drill-report.json` | Testing and evaluation | 985 |
| `docs/runbook-backup-restore.md` | User documentation | 4,055 |
| `docs/schemas/rule-pack-manifest.schema.json` | User documentation | 797 |
| `docs/schemas/rule-pack.schema.json` | User documentation | 1,426 |
| `docs/threat-model.md` | User documentation | 2,398 |
| `docs/w15-external-eval.json` | Testing and evaluation | 7,592 |
| `docs/w15-load-report.json` | Testing and evaluation | 872 |
| `docs/w28/screenshots/desktop-home.png` | User documentation | 865,064 |
| `docs/w28/screenshots/desktop-urdu-home.png` | User documentation | 886,056 |
| `docs/w28/screenshots/mobile-home.png` | User documentation | 530,670 |
| `docs/w5-acceptance-report.json` | Testing and evaluation | 7,612 |
| `docs/website-analysis.md` | Testing and evaluation | 3,322 |
| `docs/zero-cost-policy.md` | User documentation | 1,293 |
| `infra/k6/check_load.js` | Development infrastructure | 2,255 |
| `infra/load/load_rig.py` | Development infrastructure | 9,079 |
| `release/android/README.md` | User documentation | 1,523 |
| `release/android/RELEASE_NOTES.md` | User documentation | 3,105 |
| `release/android/SHA256SUMS.txt` | Development infrastructure | 88 |
| `release/android/signing-cert.sha256` | Development infrastructure | 164 |
| `scripts/build_website.py` | Development infrastructure | 22,478 |
| `scripts/create_release_keystore.py` | Development infrastructure | 1,769 |
| `scripts/setup-demo.ps1` | Development infrastructure | 2,623 |
| `scripts/site_content_en.py` | Development infrastructure | 49,125 |
| `scripts/site_content_ur.py` | Development infrastructure | 59,998 |
| `scripts/verify_rule_pack.py` | Development infrastructure | 7,831 |
| `website/404.html` | Essential application source | 1,598 |
| `website/about/index.html` | Essential application source | 9,559 |
| `website/android-app/index.html` | Essential application source | 11,055 |
| `website/assets/logo.svg` | Essential application source | 682 |
| `website/assets/og.png` | Essential application source | 40,357 |
| `website/assets/screenshots/about-developer.webp` | Essential application source | 60,532 |
| `website/assets/screenshots/about-fraudweave.webp` | Essential application source | 67,952 |
| `website/assets/screenshots/about-updates.webp` | Essential application source | 52,284 |
| `website/assets/screenshots/check.png` | Generated or unnecessary material | 171,483 |
| `website/assets/screenshots/history.png` | Generated or unnecessary material | 114,576 |
| `website/assets/screenshots/history.webp` | Generated or unnecessary material | 45,770 |
| `website/assets/screenshots/install-walkthrough.webp` | Essential application source | 31,538 |
| `website/assets/screenshots/link-check.webp` | Essential application source | 42,544 |
| `website/assets/screenshots/message-check.webp` | Essential application source | 44,130 |
| `website/assets/screenshots/screenshot-check.webp` | Essential application source | 44,618 |
| `website/assets/screenshots/urdu-interface.webp` | Essential application source | 40,466 |
| `website/assets/style.css` | Essential application source | 23,918 |
| `website/faq/index.html` | Essential application source | 10,107 |
| `website/how-it-works/index.html` | Essential application source | 9,556 |
| `website/index.html` | Essential application source | 14,753 |
| `website/message-checker/index.html` | Essential application source | 9,609 |
| `website/phishing-link-checker/index.html` | Essential application source | 9,539 |
| `website/privacy.html` | Essential application source | 9,435 |
| `website/research/index.html` | Essential application source | 14,249 |
| `website/robots.txt` | Essential application source | 81 |
| `website/screenshot-checker/index.html` | Essential application source | 9,223 |
| `website/security.html` | Essential application source | 9,527 |
| `website/sitemap.xml` | Essential application source | 11,286 |
| `website/ur/about/index.html` | Essential application source | 11,297 |
| `website/ur/android-app/index.html` | Essential application source | 12,872 |
| `website/ur/faq/index.html` | Essential application source | 11,125 |
| `website/ur/how-it-works/index.html` | Essential application source | 11,790 |
| `website/ur/index.html` | Essential application source | 17,989 |
| `website/ur/message-checker/index.html` | Essential application source | 11,225 |
| `website/ur/phishing-link-checker/index.html` | Essential application source | 10,397 |
| `website/ur/privacy.html` | Essential application source | 11,827 |
| `website/ur/research/index.html` | Essential application source | 14,194 |
| `website/ur/screenshot-checker/index.html` | Essential application source | 9,930 |
| `website/ur/security.html` | Essential application source | 11,825 |
