# W22 Website Evaluation Report

- **Primary locked set:** 190 items = 160 fresh PhreshPhish rows (rows 440..599, unused by W19/W20/W21) + 30 fresh curated controlled-replay fixtures (18 malicious / 12 benign; 11 hard negatives; 4 JS-rendered, 1 unavailable-unknown).
- **Locked digest:** `e586ea658c65d26754d6c9c564cdb7ddf758060ac312b4c6c20bd9080f1be46a`, frozen before any W22 locked scoring (`corpus/w22/locked_eval.sha256.json`).
- **Dynamic subset:** all 30 curated locked fixtures + 40 archived-real PhreshPhish captures selected by hash before scoring (70 items); 68 rendered, 1 browser error, 1 simulated unavailable.
- **Transport:** mocked HTTP for static evaluation; isolated headless Edge/Chromium loopback replay/proxy with CSP `form-action 'none'` and allowlist egress proxy.
- **Reports:** `corpus/w22/reports/` (full per-item evidence in JSON); miss analysis in `corpus/w22/diagnostics/` and `docs/reports/w22-w21-miss-analysis.md`.
- **No locked-set tuning:** all detector changes were developed and tested on dev fixtures only; locked metrics below are the first scoring pass.

## W21 55 missed malicious examples (W22-A)

All 55 real false negatives were read from archived HTML/feature dumps and annotated in `corpus/w22/diagnostics/w21_miss_annotations.json` and `docs/reports/w22-w21-miss-analysis.md`.

| Primary category | N |
|---|---:|
| Cloaked redirect / anti-bot shell | 13 |
| Legacy blog / unrelated hosted content | 11 |
| Ambiguous business / marketing page | 8 |
| Fake storefront clone | 7 |
| Brand-independent credential harvesting | 4 |
| Brand impersonation landing | 6 |
| Investment / crypto / gambling lure | 4 |
| Server error / unavailable shell | 2 |

Visibility: 15 static credential/document forms, 20 static visible pages with no detection anchor, 18 dynamic-required or blocked shells, 2 error shells. Label ambiguity: low 10, medium 24, high 21. Only 4 were brand-independent credential forms with active collection; broad storefront/spam/error labels were explicitly kept separate from confirmed phishing.

## W22-B/C: generalized detection changes

- **Brand-independent credential collection:** multilingual login context terms, contextual host-suspicion signals (opaque/free-host/punycode/IP), title-organization vs host mismatch with identity-provider allowlist, password-field requirement, and existing brand/official-domain protections retained. Ordinary branded-domain login forms and official-domain logins remain below threshold (dev hard negatives 0 FP).
- **Form actions:** non-HTTP action schemes (`mailto:`, `data:`, `javascript:` etc.) with credential/OTP fields now trigger risky-action/form-mismatch evidence; relative actions resolve through external `<base href>` so base-href form hijacking is visible.
- **Redirects and obfuscation:** double-encoded URL delimiters, nested encoded destination parameters, encoded/obfuscated redirect hops, HTTPS-to-HTTP downgrade hops, hex/unicode-escaped JavaScript redirects, obfuscated `location`/`window.open` expressions, meta-refresh script schemes, and double-encoded nested links now produce bounded dynamic/static evidence. Single-encoded ordinary tracking links stay non-urgent.
- **Multi-label taxonomy:** `inline_js_obfuscated_redirect`, `double_encoded_nested_link`, and `meta_refresh_script_scheme` classify as `malicious_redirect` rather than being mislabeled as compromised-site injection.

## W22-D: dynamic browser hardening

- Egress allowlist proxy blocks external hosts and POST forms; CSP `form-action 'none'`, `connect-src 'none'`, `frame-src 'none'`; DNS resolves only loopback replay.
- Profile disposal now reports `profile_disposed` from actual filesystem removal, not an unconditional flag.
- Tests cover auto-submitting credential forms, `fetch()` POST, external image attempts, direct proxy POST/external Host rejection, and profile cleanup.

## Frozen lock preservation (W18-W21)

`git diff fe2612c..HEAD -- corpus/w18 corpus/w181 corpus/w181_final corpus/w20 corpus/w21 corpus/v19 corpus/locked_eval.sha256.json` is empty. Lock-file SHA-256 prefixes (unchanged):

| Lock | file sha256 (16) | digest (16) |
|---|---|---|
| corpus (W16/root) | `5cc59cf6e13f4f2b` | `68b9918390202a87` |
| v19 | `3aba62e9eefad957` | `ead377134d40b530` |
| w181 | `ab576ed4b46a34b6` | `ae125bf62829b57c` |
| w181_final | `ae62a02c89f2d3f8` | `220a0bed7ab0d4d8` |
| w20 | `585936bac7c38ea3` | `d31cc0ea0353396e` |
| w21 | `cce4e6b276fe7ed8` | `e3df57833edabf46` |
| **w22 (new)** | `2bb5e3c8e6a3b08f` | `e586ea658c65d267` |

## Precision / recall / F1 / FPR

| Scope | n | Precision | Recall | F1 | FPR |
|---|---:|---:|---:|---:|---:|
| Dev static overall | 146 | 1.0000 | 0.5797 | 0.7339 | 0.0000 |
| Dev static hard negatives | 10 | — | — | — | 0/10 |
| Dev dynamic curated | 26 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| **Locked static overall** | 190 | 0.8400 | 0.4615 | 0.5957 | 0.0808 |
| Locked static fresh real PhreshPhish | 160 | 0.7714 | 0.3699 | 0.5000 | 0.0920 |
| Locked static curated | 30 | 1.0000 | 0.8333 | 0.9091 | 0.0000 |
| **Locked dynamic subset** | 70 | 0.9333 | 0.7778 | 0.8485 | 0.0588 |
| Locked dynamic fresh real subset | 40 | 0.8333 | 0.5556 | 0.6667 | 0.0909 |
| Locked dynamic curated | 30 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| Locked hard negatives (static / dynamic) | 11 | — | — | — | 0/11 |

Static curated misses are exactly the 3 JS-rendered malicious fixtures (`w22lock_dynamic_brandless`, `w22lock_dynamic_fin`, `w22lock_dynamic_payment`); dynamic replay recovers all 3. Dynamic improves fresh-real recall from 0.3699 to 0.5556 on the deterministic 40-row subset. Real-web precision/FPR are weaker on this fresh slice than W21's locked slice (9.2% FPR overall for static, 8 of 87 real benign pages); the 3 static-curated benign-class FP entries are wrong-class dynamic-miss negatives, not hard-negative false positives. This is reported as-is without locked-set tuning.

## Per-category multi-label metrics

| Category | Locked labeled | Static TP/FP/FN | Static P/R/F1 | Static FPR | Dynamic TP/FP/FN | Dynamic F1 |
|---|---:|---|---|---:|---|---:|
| financial_phishing | 3 | 2/0/1 | 1.0000/0.6667/0.8000 | 0.0000 | 3/0/0 | 1.0000 |
| credential_harvesting | 7 | 5/0/2 | 1.0000/0.7143/0.8333 | 0.0000 | 7/0/0 | 1.0000 |
| otp_harvesting | 2 | 2/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 2/0/0 | 1.0000 |
| brand_impersonation | 4 | 3/0/1 | 1.0000/0.7500/0.8571 | 0.0000 | 4/0/0 | 1.0000 |
| payment_investment_scam | 2 | 1/0/1 | 1.0000/0.5000/0.6667 | 0.0000 | 2/0/0 | 1.0000 |
| malware_distribution | 1 | 1/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 1/0/0 | 1.0000 |
| malicious_redirect | 3 | 3/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 3/0/0 | 1.0000 |
| compromised_website | 1 | 1/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 1/0/0 | 1.0000 |
| spam_seo | 1 | 1/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 1/0/0 | 1.0000 |
| unwanted_promotional | 1 | 1/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 1/0/0 | 1.0000 |
| benign | 10 | 10/3/0 | 0.7692/1.0000/0.8696 | 0.1500 | 10/0/0 | 1.0000 |
| unknown | 1 | 1/0/0 | 1.0000/1.0000/1.0000 | 0.0000 | 1/0/0 | 1.0000 |

Family-level locked curated metrics (phishing, financial fraud, malware, spam/promo, redirect/compromise, benign, unknown) are in `locked_static_summary.json` / `locked_dynamic_summary.json`; every family is 1.0000 P/R/F1 under dynamic, and static misses are confined to the dynamic-rendered fixtures. Confusion matrices (TP/FP/FN/TN) are recorded per category in both summary JSON files.

## Safety, latency, and acceptance notes

- **Dynamic isolation:** 68/70 rendered, 1 browser error, 1 simulated unavailable; **1,936 external egress attempts blocked**, 0 unblocked external requests; 1 browser timeout was terminated, 0 output-limit hits; all `profile_disposed=true`.
- **Latency:** static p50/p95 = 16.2/70.1 ms locked (dev 13.3/77.5 ms); dynamic p50/p95 = 2,094/2,881 ms on the locked subset.
- **Calibration ECE:** dev static 0.1840; locked static 0.1975; locked dynamic 0.2066. Confidence remains conservative on unresolved real pages.
- **Interpretation:** broad spam, storefront clones, crypto/gambling lures, error shells, and legacy blogs from W21 misses were **not** treated as confirmed financial fraud; the taxonomy keeps them in separate classes/unknown rather than inflating phishing labels. Real-web FPR is a known limitation on the fresh W22 slice and is not hidden by favorable synthetic metrics.
- **Regression:** backend full `pytest -o addopts="" -q` passes (**183 passed, 1 warning**, 41.92s); Android `:app:testDebugUnitTest` passes (`BUILD SUCCESSFUL`, up-to-date); W18-W21 locked files untouched; no APK or Android source modified.
