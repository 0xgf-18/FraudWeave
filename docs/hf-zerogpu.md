# FraudWeave — Hugging Face ZeroGPU deployment (prototype)

Status of every claim below is marked. Nothing here is asserted beyond what was
actually executed.

| Stage | State |
|---|---|
| Gradio ZeroGPU Space source (`hf_space/zerogpu/`) | **Implemented** |
| Torch SigLIP2 runner on the same weights | **Implemented** |
| Torch ↔ ONNX score parity, 120 samples | **Verified locally** — worst delta `1e-05`, 0 mismatches |
| Parity gate enforced at Space boot | **Implemented** — Torch serves only if evidence passes |
| REST→Gradio SSE adapter contract | **Verified locally** — 10 protocol tests |
| Local prototype tests | **Verified locally** — 5 passed, 2 skipped (remote-only) |
| Hosting on Hugging Face | **Blocked — account age** (see below) |
| Public inference URL | **Does not exist** |
| Android release wired to it | **Not done** — production untouched |

## Blocking facts (measured, 2026-12-31 → 2027-01-01)

Two separate gates. Both returned HTTP 402 from `POST /api/repos/create`.

**1. Account age — ZeroGPU hosting**

```
sdk=gradio, hardware=zero-a10g
402 "Your account must be at least 30 days old to host ZeroGPU Spaces for free.
     Subscribe to PRO to host Spaces with ZeroGPU, or request a community grant."
```

`GET /api/users/opencode2323/overview` → `createdAt: 2026-12-31T17:26:12.000Z`.
`whoami-v2` → `isPro: false`, `canPay: false`. Clears on **2027-01-30**.

**2. Gradio SDK — free cpu-basic**

```
sdk=gradio (no hardware override)
402 "Static Spaces are free for everyone, but hosting Gradio and Docker Spaces
     on free cpu-basic requires a PRO subscription."
```

Static Space creation on the same account returned **200**, so the token and
account are healthy — this is policy, not credentials.

**3. ONNX Runtime cannot use a ZeroGPU GPU**

ZeroGPU is Gradio-SDK-only and patches PyTorch (CUDA emulation outside
`@spaces.GPU`, real CUDA inside). Its supported stack is PyTorch 2.8.0–2.13.0.
ONNX Runtime needs a compiled CUDA provider with a real driver handshake; the
emulation phase cannot carry it. The 343 MB `onnx/model.onnx` therefore cannot
run on that GPU regardless of configuration.

## The runner swap, and why it is allowed

The upstream model repo publishes the full checkpoint — `model.safetensors`,
`config.json`, `preprocessor_config.json` — so the *same classifier* runs under
`transformers`/PyTorch. This is a runner change, not a model substitution.

That only counts as safe with evidence, so the gate is data:

- `scripts/verify_torch_onnx_parity.py` scores the same images through both runners.
- `scripts/assert_parity_gate.py` requires: torch loaded, ≥100 samples, 0
  classification mismatches, worst delta ≤ 0.001, and ≥10 samples in each of the
  `ai_generated_likely` and `human_or_non_ai_likely` bands.
- `hf_space/zerogpu/app.py` re-checks that evidence at boot and refuses `torch`
  unless it passes, falling back to `onnx-cpu` with the reason exposed in
  `/health` under `models.ai_image_detector.parity_gate`.

Measured on the project corpus:

```
{"gate": "parity", "passed": true, "samples": 120,
 "worst_delta": 1e-05, "problems": []}
```

Distribution: 78 `ai_generated_likely`, 40 `human_or_non_ai_likely`,
2 `inconclusive`, 0 classification mismatches. Mean latency on this CPU:
ONNX 744 ms, Torch 410 ms.

## Quota reality

ZeroGPU free tier: **5 minutes GPU/day**, 2 hosted Spaces, medium queue priority.
`@spaces.GPU(duration=20)` → roughly 10–15 analyses per day before the queue
stops you. That is a demo budget, not a service level. The CPU Space path
(`cpu-basic`, 16 GB RAM, 2 vCPU) has no GPU quota at all and is the only route
that survives the limitation, at ~1.5–8 s per image.

## Files

```
hf_space/zerogpu/
  app.py                 Gradio Space: real pipeline, torch runner + ONNX fallback
  detector.py            SigLIP2 torch runner; honest "unavailable", no invented score
  adapter.py             REST (/health,/version,/models,/analyze) -> Gradio SSE
  requirements.txt       pinned to ZeroGPU-supported torch/gradio ranges
  README.md              Space card
  test_zerogpu.py        prototype tests (remote tests skip with the reason)
  test_adapter_protocol.py 10 tests against a fake Gradio hub, no network
scripts/
  verify_torch_onnx_parity.py   produces docs/hf-zerogpu-parity.json
  assert_parity_gate.py         strict pass/fail on that report
  deploy_hf_zerogpu.py          uploads the Space when hosting is allowed
docs/
  hf-zerogpu-parity.json        the evidence the gate reads (regenerated locally)
```

`hf_space/zerogpu/weights/` and `parity_report.json` are gitignored: weights are
pulled from the Hub, and a committed parity report could go stale and silently
authorise a drifted runner.

## Reproduce locally

```powershell
# 1. parity evidence
D:\404\backend\.venv\Scripts\python.exe scripts\verify_torch_onnx_parity.py `
    --images corpus --limit 120 --out docs\hf-zerogpu-parity.json
# 2. gate
D:\404\backend\.venv\Scripts\python.exe scripts\assert_parity_gate.py
# 3. adapter contract
D:\404\backend\.venv\Scripts\python.exe -m pytest hf_space\zerogpu\test_adapter_protocol.py -q
# 4. prototype suite (remote tests skip: no Space)
D:\404\backend\.venv\Scripts\python.exe -m pytest hf_space\zerogpu\test_zerogpu.py -q
```

## Deploy, once hosting is permitted

After 2027-01-30 or a granted community grant:

```powershell
$env:HF_TOKEN = '<token>'   # never commit
D:\404\backend\.venv\Scripts\python.exe scripts\deploy_hf_zerogpu.py
```

Then verify the public URL before touching Android:

```python
requests.get(base + "/gradio_api/info").json()
requests.post(base + "/gradio_api/call/analyze",
              data={"data": '["", true]'},
              files={"image": ("receipt.png", png, "image/png")},
              timeout=240).json()
```

Only when that round-trip returns a real assessment does the Android base URL get
flipped, and only then is release `IMAGE_FORENSICS_BASE_URL` populated.

## Honest limitations

- No public inference exists today. The `test_zerogpu.py` remote tests are
  skipped, not passed.
- Torch parity was measured on CPU fp32. fp16 on GPU is the deployment path and
  has **not** been measured; the gate covers the runner's maths, not the dtype.
  Expect a small fp16 drift; re-run parity on the running Space before trusting
  scores from it.
- The adapter has been exercised against a fake Gradio hub, not the live one.
  Gradio minor versions have changed the call API before; re-verify the SSE shape
  on first deploy.
- OCR on the Space is RapidOCR (English/Latin). Urdu EasyOCR weights are not
  bundled.
- `composite_fraud_score` is always `null`; AI-generation probability is never
  treated as fraud probability.
