# Website performance report

Source: `scripts/audit_website.py` → `docs/w26/audit.json` (run 2026-12-31 against the simplified W28 site).

| Metric | Value |
|---|---:|
| HTML pages | 23 (22 indexable + 404) |
| HTML total | 252,681 bytes (median 11,055; max 17,989) |
| CSS | 1 bundled file, 23,918 bytes |
| Images total (`website/assets`) | 756,932 bytes across 13 assets |
| Screenshots total | 429,834 bytes (WebP, 540×1203) |
| Social card | 40,357 bytes (PNG 1200×630) |
| External fonts / frameworks / resource requests | 0 / 0 / 0 |
| Inline JavaScript | small vanilla nav toggle (no dependencies) |

- No external CDNs or font downloads; first render needs only the HTML, one stylesheet and (home) one eager screenshot.
- Images below the fold are lazy-loaded; no image is oversized for its display slot (2× max slot width).
- Duplicate-content pairs: 0; broken internal links: 0; unresolved placeholders: 0.
- Static generation is reproducible with `python scripts/build_website.py` (stdlib only).

## APK size comparison

| Artifact | Bytes | Delta |
|---|---:|---:|
| v0.2.1 public release | 1,569,192 | — |
| v0.2.0 unsigned baseline | 1,492,972 | — |
| **v0.2.2 current** | **1,582,532** | **+13,340 vs v0.2.1 (+0.85%)**, +89,560 vs 0.2.0 baseline (+6.0%) |

The increase over v0.2.1 is from the About/Developer UI, GitHub mark and layout fix; no new runtime dependency was added.
