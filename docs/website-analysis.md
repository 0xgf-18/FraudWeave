# Website Analysis Architecture (W21)

## Pipeline

1. **URL checks** run in `risk_core` (syntax, userinfo, IDN/punycode, IP literals, shorteners, reputation) without fetching content.
2. **Static website worker** (`backend/app/worker/website_intel.py`) parses the bounded HTML snapshot fetched by the isolated link worker (`backend/app/worker/link_analyzer.py`). It extracts titles/meta, forms and input kinds, hidden vs visible credential fields, form actions, brand claims/domain verification, external resources, downloads, payment destinations, obfuscated/redirecting script indicators, canonical mismatches, and redirect-chain context.
3. **Deep analysis** (`backend/app/services/deep_analysis.py`) turns website intelligence into additive, capped findings. Context gates separate weak observations (lure words, external scripts) from strong evidence (credential/OTP collection on an unverified domain, sensitive action mismatch, brand impersonation, payment destination risk, redirect risk). Weak findings cannot alone reach a positive band without an anchor. All updates are monotonic.

## Optional isolated browser worker

Dynamic rendering is optional and opt-in through `backend/app/services/browser_dynamic.py`; no public API route was added. The backend never executes page JavaScript and the existing static link worker never launches a browser.

- **Process isolation:** a separate `python -m app.worker.browser_worker` child launches disposable headless Edge/Chrome (override executable with `SCAMSTOP_BROWSER_EXE`).
- **No direct external network:** the browser receives only a loopback replay of the already-fetched HTML. A loopback allowlist proxy denies non-replay hosts and all `CONNECT`; host resolution is disabled except `127.0.0.1`. CSP allows inline script/style only (`default-src 'none'; connect-src 'none'; form-action 'none'`).
- **Bounds:** HTML input 512 KB, rendered output cap 768 KB, timeout 10–12 s, process tree kill (`taskkill /T /F` on Windows), temp profile removed in `finally`, no user cookies/storage, form submissions blocked.
- **Evidence merge:** `merge_site_intel` combines static snapshot findings with rendered-DOM findings additively (never drops meta-refresh/redirect evidence). Dynamic findings remain `PROVISIONAL`/advisory.
- **Privacy:** no credentials, cookies, browser profile reuse, or form submissions; the worker never opens the target URL directly.

## Scoring and taxonomy

`threat_taxonomy.py` emits multi-label `ThreatClassification` records from the same bounded evidence, independent of any source category label. `source_label_preserved` records that original provenance is not overwritten. Precedence for the coarse `risk_band` is unchanged: `HIGH` (deterministic evidence) > `SUSPICIOUS` (contextual) > `LOW` > `UNKNOWN`. Hidden form fields named `code` or `csrf*` are metadata, not credentials; only visually hidden password/sensitive fields contribute to hidden-field risk. Trusted payment processors (Stripe, PayPal, etc.) are excluded from external-action risk.

## Fail-closed behavior

Malformed HTML, missing fields, timeout, or analyzer failure produces `UNKNOWN`/`INCONCLUSIVE` or a `LOW` decision with an explicit limit; it never fabricates evidence or crashes the worker. No automatic blocking, account action, or enforcement is performed.
