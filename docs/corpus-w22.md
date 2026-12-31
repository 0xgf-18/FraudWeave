# W22 Website Generalization Corpus

## Purpose

W22 evaluates previously unseen scam styles without weakening legitimate-site protections or tuning on locked data. All detection changes were developed against W22 dev fixtures and W21 dev rows only.

## Development set (`corpus/w22/dev/`)

- 26 fresh curated controlled-replay fixtures authored in `build_w22_fixtures.py` (HTML snapshots in `dev/html/`).
- 120 archived PhreshPhish rows loaded by `eval_w22.py` from the existing normalized corpus (same dev-real slice as W21; no new raw ingestion).
- Covers 12 multi-label categories, 10 hard negatives, 2 JS-rendered pages, 1 unavailable-unknown fixture, opaque-host brandless login, external `<base href>`, mailto credential form, obfuscated JS/hex redirect, double-encoded nested link, and redirect-chain obfuscation.

## Locked set (`corpus/w22/locked/`)

- 160 fresh PhreshPhish v1.0.1 test rows: rows **440..599**, unused by W19/W20/W21 (which used rows 0..439).
- 30 fresh curated fixtures (18 malicious / 12 benign, 11 hard negatives, 4 dynamic, 1 unavailable-unknown).
- 40 fresh real rows marked `dynamic_subset=true` using a pre-scoring SHA-256 rank; dynamic evaluation also runs all 30 curated fixtures (70-item dynamic subset).
- Frozen digest: `e586ea658c65d26754d6c9c564cdb7ddf758060ac312b4c6c20bd9080f1be46a` (`locked_eval.sha256.json`).
- No locked fixture or row was edited after first scoring.

## Commands

```powershell
# Regenerate controlled fixtures (does not edit locked rows after freeze)
backend\.venv\Scripts\python.exe corpus\scripts\build_w22_fixtures.py

# Dev checks
backend\.venv\Scripts\python.exe corpus\scripts\eval_w22.py --split dev --mode static
backend\.venv\Scripts\python.exe corpus\scripts\eval_w22.py --split dev --mode dynamic --only-curated

# Frozen locked scoring (once)
backend\.venv\Scripts\python.exe corpus\scripts\eval_w22.py --split locked --mode static
backend\.venv\Scripts\python.exe corpus\scripts\eval_w22.py --split locked --mode dynamic --dynamic-subset
```

## Provenance and licenses

- Curated HTML: synthetic project fixtures, Apache-2.0, per-file SHA-256 recorded in `curated.jsonl`.
- PhreshPhish: CC BY 4.0 anti-phishing research terms; verify commercial-use rights before commercial deployment.
- All evaluation runs are deterministic for static mode (mocked transport) and use isolated replay for dynamic mode.
