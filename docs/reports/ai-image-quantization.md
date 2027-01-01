# AI-image detector quantization comparison

Model: `Tamarillo/ai-image-forensics-guard-small` (SigLIP2 base-224, Apache-2.0).
Score = softmax(logits)[0], class 0 = artificial. Thresholds: AI-likely >= 0.65, human-likely <= 0.35.
Corpus: 120 parity-matched images (phase4b COCO/Synthbuster + payment receipts/AI).

| variant | size | worst drift vs FP32 | mean drift | agreement | ROC AUC | precision@0.65 | recall@0.65 | FPR@0.65 | mean ms (1 thread) |
|---|---|---|---|---|---|---|---|---|---|
| fp32 | 343.4 MB | 0.0 | 0.0 | 1.0 | 0.5237 | 0.3143 | 0.4783 | 0.7273 | 1364.8 |
| fp16 | 171.9 MB | 0.009169 | 0.000346 | 1.0 | 0.5237 | 0.3143 | 0.4783 | 0.7273 | 1490.4 |
| int8 | 89.2 MB | 0.969737 | 0.105062 | 0.8455 | 0.3870 | 0.25 | 0.3478 | 0.7273 | 957.2 |

## Reading

- FP16: 171.9 MB, worst score drift 0.009169, classification agreement 1.0, AUC delta 0.0000. This is the safe size reduction; re-check on the target runtime before shipping.
- INT8 dynamic: 89.2 MB, worst score drift 0.969737, classification agreement 0.8455, AUC delta 0.1367. Do not use as a drop-in replacement without calibration/QAT and a fresh parity gate.
- CPU latency here is single-thread ORT; FP16 does not speed up this CPU path (1490.4 ms vs 1364.8 ms).
- FP32 AUC is depressed by domain shift: all 48 human payment receipts score >= 0.65, while COCO humans score <= 0.35; read the per-source table, not the mixed AUC alone.

## Per-source breakdown

### fp32

| source | n | mean | median | min | max | >=0.65 | <=0.35 |
|---|---|---|---|---|---|---|---|
| coco | 18 | 0.0029 | 0.0017 | 0.0005 | 0.0193 | 0 | 18 |
| synthbuster | 42 | 0.4793 | 0.3087 | 0.0017 | 0.9998 | 18 | 22 |
| payment_ai | 4 | 0.9222 | 0.9224 | 0.916 | 0.9281 | 4 | 0 |
| payment_receipt | 48 | 0.969 | 0.9728 | 0.9089 | 0.9848 | 48 | 0 |

| synthbuster generator | n | mean | median | min | max | >=0.65 |
|---|---|---|---|---|---|---|
| dalle2 | 5 | 0.1413 | 0.0083 | 0.0017 | 0.684 | 1 |
| dalle3 | 5 | 0.9997 | 0.9997 | 0.9996 | 0.9998 | 5 |
| firefly | 5 | 0.0608 | 0.0061 | 0.0023 | 0.2318 | 0 |
| glide | 5 | 0.0607 | 0.0086 | 0.0032 | 0.2745 | 0 |
| midjourney-v5 | 5 | 0.7985 | 0.9837 | 0.0431 | 0.9979 | 4 |
| stable-diffusion-1-3 | 5 | 0.7966 | 0.9934 | 0.0045 | 0.9969 | 4 |
| stable-diffusion-1-4 | 5 | 0.5203 | 0.3223 | 0.0051 | 0.9976 | 2 |
| stable-diffusion-2 | 5 | 0.2498 | 0.0741 | 0.0098 | 0.6004 | 0 |
| stable-diffusion-xl | 2 | 0.9972 | 0.9972 | 0.996 | 0.9985 | 2 |

### fp16

| source | n | mean | median | min | max | >=0.65 | <=0.35 |
|---|---|---|---|---|---|---|---|
| coco | 18 | 0.0029 | 0.0017 | 0.0005 | 0.0194 | 0 | 18 |
| synthbuster | 42 | 0.4787 | 0.3036 | 0.0017 | 0.9998 | 18 | 22 |
| payment_ai | 4 | 0.9225 | 0.923 | 0.9162 | 0.9278 | 4 | 0 |
| payment_receipt | 48 | 0.9691 | 0.9729 | 0.9093 | 0.9849 | 48 | 0 |

| synthbuster generator | n | mean | median | min | max | >=0.65 |
|---|---|---|---|---|---|---|
| dalle2 | 5 | 0.1409 | 0.0083 | 0.0017 | 0.6822 | 1 |
| dalle3 | 5 | 0.9997 | 0.9997 | 0.9996 | 0.9998 | 5 |
| firefly | 5 | 0.0612 | 0.0061 | 0.0023 | 0.2339 | 0 |
| glide | 5 | 0.0603 | 0.0086 | 0.0032 | 0.2728 | 0 |
| midjourney-v5 | 5 | 0.7982 | 0.9834 | 0.0423 | 0.9979 | 4 |
| stable-diffusion-1-3 | 5 | 0.7966 | 0.9933 | 0.0045 | 0.9969 | 4 |
| stable-diffusion-1-4 | 5 | 0.5182 | 0.3213 | 0.0051 | 0.9976 | 2 |
| stable-diffusion-2 | 5 | 0.2468 | 0.0732 | 0.0098 | 0.5951 | 0 |
| stable-diffusion-xl | 2 | 0.9972 | 0.9972 | 0.996 | 0.9985 | 2 |

### int8

| source | n | mean | median | min | max | >=0.65 | <=0.35 |
|---|---|---|---|---|---|---|---|
| coco | 18 | 0.0042 | 0.0033 | 0.0012 | 0.0139 | 0 | 18 |
| synthbuster | 42 | 0.3229 | 0.0304 | 0.0025 | 0.9998 | 12 | 28 |
| payment_ai | 4 | 0.9754 | 0.979 | 0.9587 | 0.985 | 4 | 0 |
| payment_receipt | 48 | 0.9902 | 0.9919 | 0.971 | 0.9979 | 48 | 0 |

| synthbuster generator | n | mean | median | min | max | >=0.65 |
|---|---|---|---|---|---|---|
| dalle2 | 5 | 0.1194 | 0.0058 | 0.003 | 0.5759 | 0 |
| dalle3 | 5 | 0.9997 | 0.9997 | 0.9996 | 0.9998 | 5 |
| firefly | 5 | 0.0132 | 0.0057 | 0.0029 | 0.0457 | 0 |
| glide | 5 | 0.0063 | 0.0043 | 0.0025 | 0.0132 | 0 |
| midjourney-v5 | 5 | 0.1357 | 0.0422 | 0.0084 | 0.516 | 0 |
| stable-diffusion-1-3 | 5 | 0.7854 | 0.9702 | 0.0059 | 0.997 | 4 |
| stable-diffusion-1-4 | 5 | 0.4195 | 0.0954 | 0.0081 | 0.9978 | 2 |
| stable-diffusion-2 | 5 | 0.0267 | 0.0159 | 0.0034 | 0.0783 | 0 |
| stable-diffusion-xl | 2 | 0.5162 | 0.5162 | 0.0337 | 0.9987 | 1 |

