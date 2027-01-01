# FraudWeave documentation

Docs for users, self-hosters, researchers and maintainers. Start with the [README](../README.md) if you just want the app.

## Product & policy

- [Privacy policy](privacy-policy.md) — what the Android app stores and processes
- [Threat model](threat-model.md) — assets, adversaries and trust boundaries
- [Distribution](distribution.md) — release channels, signing and F-Droid status
- [Release process](release-process.md) — steps to build and publish an APK
- [Brand guide](brand/fraudweave-brand-guide.md) — name, voice and visual identity

## Backend & self-hosting

- [ADR 0001: architecture](adr/0001-architecture.md)
- [OpenAPI contract](openapi.json)
- [API: Evidence Correlation Graph](api-phase3-ecg.md)
- [Phase 3 ECG architecture](phase3-ecg-architecture.md)
- [Detection rule packs](detection-rule-packs.md)
- [Restore drill runbook](runbook-backup-restore.md)
- [Backup & restore report](restore-drill-report.json)
- [Zero-cost policy](zero-cost-policy.md)

## Evaluation & research

- [Accuracy evaluation methodology](accuracy-evaluation.md)
- [Public release regression report (JSON)](accuracy-report-w3-4-regression.json)
- [External evaluation set (JSON)](w15-external-eval.json)
- [Website analysis notes](website-analysis.md)
- [Vision model card](model-cards/website-threat-taxonomy.md)
- [Phase 4 image evaluation](reports/phase4-image-evaluation.md) (baseline: [MD](reports/phase4-image-evaluation.baseline.md), [JSON](reports/phase4-image-evaluation.baseline.json))
- [AI-image detector quantization](reports/ai-image-quantization.md) ([JSON](reports/ai-image-quantization.json)) — FP32 / FP16 / INT8 drift, latency and metrics
- [Screenshot OCR research prototype](research/screenshot-ocr-prototype/README.md) — research only, not in the public APK
- Corpus provenance: [sources](../corpus/SOURCES.md), [W21 corpus](corpus-w21.md), [W22 corpus](corpus-w22.md)

## Schemas

- [Rule pack schema](schemas/rule-pack.schema.json)
- [Rule pack manifest schema](schemas/rule-pack-manifest.schema.json)

## Historical archive

Early milestone acceptance reports and evaluation notes (W0–W23) are preserved in [archive/w0-w22](archive/w0-w22/README.md). They describe past builds and are not current product claims.

## Licensing note

The repository is publicly visible, but no open-source license has been published yet. Third-party dataset terms (see `corpus/SOURCES.md` and dataset READMEs) continue to apply; research-only datasets are not redistributed.
