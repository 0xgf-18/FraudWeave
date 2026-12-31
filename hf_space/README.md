---
title: FraudWeave Image Forensics
emoji: 🔎
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# FraudWeave Image Forensics

Explainable image-analysis backend for the FraudWeave Android app. It inspects
AI-generation signals, manipulation indicators, metadata/provenance, OCR fields
and payment-verification status. It never outputs a fraud verdict or a
composite fraud score.

## Endpoints

- `GET /health` — service status, model loading state, modules, CPU runtime.
- `GET /version` — service/API/ruleset versions and assessment categories.
- `GET /models` — models, versions, capabilities, loading status, limitations.
- `POST /analyze` — multipart field `image` (JPEG/PNG/WebP, max 10 MB default).
- `GET /docs` — OpenAPI UI.

### Response categories

`likely_authentic`, `potentially_manipulated`, `potentially_ai_generated`,
`inconclusive`, `analysis_failed`. Each finding names its source module; the
assessment is a deterministic rule-based presentation of independent module
results, not a summed confidence.

## Models

- **AI-image detector:** `Tamarillo/ai-image-forensics-guard-small` (Apache-2.0,
  SigLIP2-base-224 ONNX fp32, 343 MB). SHA-256 is verified before loading.
- **OCR:** RapidOCR PP-OCR ONNX (CPU). English/Latin text. Urdu EasyOCR is not
  bundled unless its weights are mounted at `/app/models/ocr/easyocr`.
- **Forensics:** FraudWeave classical signals (ELA, noise residual, copy-move,
  resampling, compression).
- **Payment verification:** `not_verified` until an authorized provider adapter
  is configured; receipt appearance is never proof of payment.

## Configuration

Environment variables: `FRAUDWEAVE_MODELS_DIR`, `FRAUDWEAVE_MAX_UPLOAD_BYTES`,
`FRAUDWEAVE_MAX_DIMENSION`, `FRAUDWEAVE_MAX_PIXELS`,
`FRAUDWEAVE_ANALYSIS_TIMEOUT`, `FRAUDWEAVE_RATE_LIMIT_PER_MINUTE`,
`FRAUDWEAVE_OCR_LANGUAGES`.

Uploads are processed in a private temporary file and deleted immediately; no
image bytes or OCR text are logged or retained. The service is CPU-only and
runs one uvicorn worker so the ONNX session loads once.
