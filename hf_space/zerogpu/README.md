---
title: FraudWeave Image Forensics
emoji: 🔍
colorFrom: indigo
colorTo: gray
sdk: gradio
sdk_version: "5.0.0"
app_file: app.py
pinned: false
license: apache-2.0
short_description: Explainable AI-image and manipulation forensics
models:
  - Tamarillo/ai-image-forensics-guard-small
---

# FraudWeave Image Forensics (ZeroGPU)

Explainable image-evidence analysis for scam investigation: AI-generation score,
manipulation indicators, metadata/provenance, OCR fields and payment status.

**No score here is a fraud verdict.** `composite_fraud_score` is always `null`;
every signal is reported separately with its own source and limitations.

## Endpoints

The Gradio UI is the human door. Machines use the REST adapter in this folder
(`adapter.py`), which translates to the Gradio queue API and preserves the
Android contract:

| Route | Purpose |
|---|---|
| `GET /health` | service state, detector runner, limits |
| `GET /version` | service/API/schema versions |
| `GET /models` | detector identity, license, capabilities, limitations |
| `POST /analyze` | multipart `image` → `fraudweave-image-analysis-1` |

## Detector

`Tamarillo/ai-image-forensics-guard-small` (Apache-2.0), SigLIP2 base-224.
Two runners, same weights, chosen at boot and reported per response:

- `torch` — `transformers` + PyTorch. The only runner available on ZeroGPU.
- `onnx-cpu` — ONNX Runtime CPU, used when torch weights are absent.

If both are unavailable the module reports `unavailable` and the assessment falls
back to the remaining evidence. No score is fabricated.

## Limits

10 MB upload, 12,000 px side, 40 M pixels, JPEG/PNG/WebP only, temp file deleted
after each request, no image bytes or OCR text logged, `composite_fraud_score`
always null. ZeroGPU quota for free accounts is 5 minutes of GPU per day, so the
Space queues rather than failing when the quota is spent.
