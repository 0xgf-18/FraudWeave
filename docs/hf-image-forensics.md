# FraudWeave Image Forensics — Hugging Face Space

## Status

| Stage | State |
|---|---|
| Standalone FastAPI service in `hf_space/` | Implemented |
| Reuses Phase 4 detection modules (`fraudweave/` copies) | Implemented |
| Real ONNX model inference (Tamarillo guard-small) | Tested locally |
| Local API tests (`hf_space/test_app.py`) | 5 passed |
| Android Retrofit client + outcome states | Implemented and unit-tested |
| Android screenshot image-forensics UI | Wired in debug builds; button hidden when no URL is configured |
| Hugging Face Docker Space deployment | **Blocked: HF account `opencode2323` is not PRO** |
| Public remote URL verification | **Blocked until Docker Space is hosted** |

The Hugging Face API returns HTTP 402 when creating a Docker (or Gradio) Space on
this account:

```
Static Spaces are free for everyone, but hosting Gradio and Docker Spaces on
free cpu-basic requires a PRO subscription.
```

No placeholder server or fabricated remote result was deployed.

## Service

Folder: `hf_space/`

- `GET /health` — service status, model loading state, modules, runtime.
- `GET /version` — service/API/ruleset versions and assessment categories.
- `GET /models` — model identities, versions, capabilities, loading status, limits.
- `POST /analyze` — multipart field `image`; JPEG/PNG/WebP; structured JSON.
- Errors use `{"error": {"code", "message"}, "request_id"}` with 400/413/415/429/504.

Response contract `fraudweave-image-analysis-1` (API `v1`) includes request ID,
assessment (`likely_authentic`, `potentially_manipulated`,
`potentially_ai_generated`, `inconclusive`, `analysis_failed`), separate AI
score, manipulation indicators, metadata findings, OCR findings, payment status,
module results, findings, summary, model information, timing, limitations and
warnings. `composite_fraud_score` is always `null`; AI probability is never
treated as fraud probability.

Models and limits:

- AI detector: `Tamarillo/ai-image-forensics-guard-small` (Apache-2.0, SigLIP2
  base-224 ONNX fp32, 343,429,276 bytes, SHA-256
  `0042783507f5cb48365b19304ef09b09a218c32661d398b0ad5d71af120720ba`).
- OCR: RapidOCR PP-OCR ONNX `1.2.3` (English/Latin). EasyOCR Urdu weights are not
  bundled in the Space image; the OCR module reports that engine unavailable.
- Forensics: existing ELA, noise residual, copy-move, resampling/compression logic.
- Payment: always `not_verified` unless an authorized provider adapter is added.
- Default upload limit 10 MB, 12,000 px side, 40M pixels, 120 s analysis timeout,
  30 requests/min per client IP, single uvicorn worker, temp upload deleted after
  every request, no image bytes/OCR text logged.

## Run locally

```powershell
cd D:\404\hf_space
..\backend\.venv\Scripts\python.exe -m pytest test_app.py -q -p no:warnings
..\backend\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 7860
```

## Deploy (remaining blocked step)

With a PRO-capable token (never commit it):

```powershell
$env:HF_TOKEN = '<token>'
D:\404\backend\.venv\Scripts\python.exe scripts\deploy_hf_space.py
```

This creates the Docker Space, uploads `hf_space/` source, and uploads the
single verified ONNX weight as LFS. Expected URL:
`https://huggingface.co/spaces/<owner>/fraudweave-image-forensics` and API base
`https://<owner>-fraudweave-image-forensics.hf.space/`.

After it is running, verify:

```python
requests.get(base + "health").json()
requests.get(base + "models").json()
requests.post(base + "analyze", files={"image": ("receipt.png", png_bytes, "image/png")}).json()
```

## Android integration

Added without changing existing local-check behavior:

- `data/remote/ImageForensicsApi.kt` — Retrofit `GET health`, `GET models`,
  `@Multipart POST analyze`.
- `data/remote/ImageForensicsDtos.kt` — response/error data classes.
- `data/remote/ImageForensicsRepository.kt` — multipart upload, 15 s connect,
  120 s read, 130 s call timeout, error/outcome mapping.
- `data/remote/ImageForensicsOutcome.kt` — distinct states: `Success`,
  `Inconclusive`, `UnsupportedInput`, `ModelUnavailable`, `ServerUnavailable`,
  `Timeout`, `Failed`.
- `ui/ImageForensicsViewModel.kt` — `Idle` / `Loading` / `Done(outcome)` state flow.
- `data/evidence/ImageForensicsLoader.kt` — bounded 10 MB URI read, PNG/JPEG/WebP
  signature validation, original bytes preserved, safe filename.
- `ui/ImageForensicsCard.kt` — renders assessment, AI signal, manipulation,
  receipt fields, payment status, findings and limits; failures stay distinct.
- `ui/CheckScreen.kt` — Screenshot tab shows “Analyze image on server” once an
  image is selected; result card appears below the local result. The button is
  rendered when a build URL or a saved in-app server URL is configured.
- `ui/AboutScreen.kt` + `data/remote/ImageForensicsServerConfig.kt` — optional
  in-app **Image forensics server** HTTPS base URL stored in Room preferences.
  Release builds reject plain HTTP; debug builds allow local HTTP for testing.
- `di/AppModule.kt` — named `imageForensics` Retrofit with Gson and BASIC-only
  debug logging (never bodies).
- `data/remote/ImageForensicsRepositoryTest.kt`,
  `data/evidence/ImageForensicsLoaderTest.kt`,
  `ui/ImageForensicsViewModelTest.kt` — outcome, loader and state tests.

The server URL can be set at runtime in **About → Image forensics server** (saved
in Room preferences; HTTPS required in release, plain HTTP allowed only in debug).
It can also be baked in as a Gradle property:

```powershell
.\gradlew.bat :app:assembleRelease -Pfraudweave.forensicsBaseUrl=https://<owner>-fraudweave-image-forensics.hf.space/
```

Debug defaults to `http://10.0.2.2:7860/` (local Space/uvicorn from the Android
emulator). For a physical device use the About field with an HTTPS tunnel or
build with the host address:

```powershell
.\gradlew.bat :app:assembleDebug -Pfraudweave.forensicsBaseUrl=http://<host-ip>:7860/
```

When neither a build URL nor a saved URL exists the button is hidden and the
repository returns `ServerUnavailable` without making a request.

## Model/dependency notes and limitations

- No small calibrated alternative is silently swapped in; if weights are absent
  or fail SHA-256, the AI module reports unavailable and the assessment is
  derived from remaining evidence (`inconclusive` unless other independent
  signals apply).
- The AI classifier is trained on full images; 3x3 tiles are triage-only and can
  false-positive on clean crops.
- Classical forensics misses clean/localized edits; missing metadata/C2PA is
  not evidence of manipulation.
- OCR confidence is extraction confidence only; receipt text/appearance never
  proves payment or fraud.
- No public Docker Space runtime exists yet because the token account is not PRO;
  the Android release includes the in-app HTTPS server URL setting so a user can
  connect a self-hosted instance, but no public endpoint is bundled by default.
