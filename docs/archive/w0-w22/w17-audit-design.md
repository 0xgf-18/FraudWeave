# W17 — Implementation Audit & Proposed Technical Design

Date: 2026-12-31. Status: audit + design only; no broad rewrite started.
Baseline: 133 backend tests, 53 Android unit tests, 2 connected tests green;
W0 contract and W7-8 link worker preserved. Scope follows PLAN.md and
`scamstop-build` (security > accuracy > performance > UX, no unproven claims).

## 1. Implementation audit (verified in source)

| Area | Actually implemented now | Not implemented / limits |
|---|---|---|
| API / W0 | Versioned `/api/v1`, readiness, OpenAPI snapshot, decision states `final`/`provisional`/`inconclusive` | No correlation or multi-engine result schema yet |
| Message rules (`risk_fastpath.py`, `risk_core.py`, `LocalRiskEngine.kt`) | Deterministic patterns: OTP/credential requests, bank/official impersonation, urgency, prize/investment, job/loan, parcel/bill; NFKC + zero-width/leetspeak normalization; English, Roman Urdu and some Urdu terms; blocklist lookup + hash reuse | No semantic intent model, entity extraction, intent chains, conversation analysis, full multilingual coverage; keyword rules produce false positives on legitimate bank alerts |
| Insecure URL shape (`risk_fastpath.py`, `url_normalizer.py`) | Shortener hosts, punycode, userinfo, IP literal, HTTP; strips obfuscation text; original URL retained in request | No domain age/DNS/ASN/TLS/CT/reputation adapters; no homograph/brand similarity; no nested/visible-link mismatch; no threat-intel provider |
| Deep link worker (`app/worker/link_analyzer.py`) | Isolated process, stdin/stdout JSON, no DB/auth imports; http/https only ports 80/443; userinfo rejected; IDNA; all resolved IPs must be public; IP pinned for connect; every redirect hop revalidated, max 5, 256 KB cap, 5 s timeout; returns redirect hosts/count, title, has_form, has_password_form, HTTP/IP/punycode flags | Page inspection is only title + password/form regex; no form action or payment field analysis, no DOM/brand mismatch, no download detection; redirect hosts not scored individually; no JS/browser stage; no third-party reputation; link worker job only (`link_sandbox`) |
| Evidence vault / worker (`evidence_vault.py`, `worker/evidence_analyzer.py`) | Quarantined upload, SHA-256, magic-byte media check, Ed25519 signed export, isolated read-only analyzer, PNG/JPEG dimensions, text/PDF structure | Backend has no OCR, EXIF, C2PA, ELA or tamper analysis; hash proves file identity only; server "verified" means record/channel verified, not authentic payment |
| Android screenshot (committed `39179d5`) | PNG/JPEG accepted; HEIC/WebP/GIF/BMP transcoded to JPEG (2048 px cap); hash, size/type checks, caption text scored by rules | No backend image analysis; no payment-record verification |
| Android screenshot prototype (uncommitted working tree) | On-device ML Kit Latin OCR, field regex extraction, structural/EXIF/ELA heuristics, local scam rules, UI card; verified on phone with synthetic screenshots | **Violates the no-binary-growth constraint**: debug APK grew 18.3 MB → 63.1 MB with bundled ML Kit. OCR is Latin-only, field regexes brittle, ELA heuristic not evidence; not committed and should not ship as-is |
| Missing systems | — | Evidence Correlation Graph, calibrated confidence, C2PA, pixel AI-likelihood detection, amount-region manipulation, payment/bank verification, adversarial evaluation across new systems |
| SSRF boundary | Correct existing controls: shape validation, DNS all-public check, connect-IP pinning, per-hop revalidation, byte/time/redirect caps | Must remain non-overridable; any new website/browser worker must reuse or extend this policy, never bypass it |

Key correction: the on-device OCR prototype must be reverted from the mobile
package (or kept only as tiny deterministic code) and image intelligence moved
behind the existing API into isolated backend workers, as required below.

## 2. Target architecture (keeps app small, deepens backend)

Preserve existing `/api/v1/check`, evidence upload, evidence vault, decision
record lifecycle, `link_sandbox` job protocol, W0 tests and SSRF policy. Extend
the queued `AnalysisJob` pattern with new job types and result schemas; do not
create a second pipeline.

```
Android app (collect, hash, upload original, show findings)
  -> existing versioned API (validate, evidence record, job creation)
    -> isolated analysis workers (no DB/auth; network only egress-allowlisted)
       message_engine | url_engine | website_engine | image_engine
    -> evidence correlation + calibrated assessment layer
       (graph, independent-finding dedup, uncertainty)
  -> structured AnalysisReport returned to existing app/UI
```

Workers emit JSON findings; each finding carries `code`, `layer`, `severity`,
`confidence`, `evidence_ref`, `provenance` (original vs derived), `rule/model
version`. A missing detector result is never converted into "safe".

Cascade (skip expensive stages unless warranted):
1. Fast deterministic normalization + rules + cached reputation.
2. Contextual: semantic intent, language, entity extraction, URL canonical
   shape, brand resemblance.
3. Deep isolated workers: URL redirect/page fetch, image OCR/forensics,
   optional JS browser sandbox in a separate process later.
4. Evidence Correlation Graph and assessment.
5. Final report per layer with unresolved uncertainties.

### 2.1 Message engine
Retain deterministic fast path. Add server-side multilingual semantic
classifier (open-source quantized model) as an intent aid, not an evidence
creator and never in hard security decisions. Add intent chains
(authority → urgency/threat → sensitive request → immediate action), entity
extraction (banks, numbers, accounts/IDs, URLs), obfuscation detectors, and
conversation grouping. Output preserves original and normalized text. No
tool-using LLM in the decision path; webpages/messages are untrusted data.

### 2.2 URL + domain intelligence
Keep both original and canonical URL. Canonicalization: bounded layered
percent-decoding for inspection, IDNA/UTS46, mixed-script/homoglyph skeleton,
brand similarity, nested URLs, visible-vs-destination mismatch. Repository
adapters for Safe Browsing v5 (non-commercial) / Web Risk (commercial) plus
local cache; provider-neutral interface. Optional zero-cost signals: RDAP
registration age, DNS history, ASN/hosting, TLS cert + CT lookup (cache only,
no unbounded live calls). Every signal is contextual, not a verdict.

### 2.3 Deep link + website worker
Extend existing SSRF-safe `link_analyzer` (same non-overridable guards):
record each hop with status, host/IP class, scheme, redirect reason, loop and
chain caps; revalidate shape/resolve/IP/allowlist on every hop, never
auto-follow off-policy. Parse bounded HTML with a real parser: title, brand
claims, forms/actions/methods, password/PIN/OTP/payment fields, hidden fields,
submission destination domain, download links and JS-heavy indicators. Report
mismatch between claimed organization/logo text and actual host/submission
host. JavaScript-heavy pages go to an isolated browser sandbox process later;
never execute untrusted JS inside the main worker. All page text is data, never
instructions or tool authority.

### 2.4 Evidence Correlation Graph (ECG)
Typed nodes: artifact (message, URL, image evidence), normalized entities
(domain, host, brand, phone, sender, transaction ID, amount, timestamp),
intent-chain findings, page/form facts, redirect hops, image findings, payment
verification status. Edges carry provenance, layer, independence group and
timestamp. Correlation groups signals describing the same fact so assessment
does not double-count; e.g. message bank-impersonation + shortener + redirect
host + unrelated credential-submit host produce independent-group evidence,
whereas repetitive urgency words count once. Result explains contributing
independent findings and unresolved gaps.

## 3. Image Authenticity & Payment Evidence Engine (isolated worker)

Evidence first: the vault stores original bytes as received (plus hash and
MIME sniff) and keeps any normalized JPEG as a derived artifact with provenance.
No in-place conversion of the original; OCR/forensics read original bytes.

Five independent layers, each with findings/confidence/evidence/provenance:
1. **Metadata forensics**: bounded EXIF/PNG/JPEG chunk parser, editing software
   tags, timestamp/software inconsistencies, appended/trailing data, malformed
   structure; C2PA manifest read + signature check via open-source verifier
   where present. No manifest = "no verifiable provenance", not "fake".
2. **AI-likelihood**: only with a real server-side open-source detector model
   evaluated on a held-out benchmark (re-encoded/screenshot false positives
   measured). C2PA cryptographically signed provenance is a separate signal.
   Absence of AI signal never proves authenticity; positive AI signal does not
   prove fraud. Do not ship claimed AI detection without model + tests.
3. **OCR & visual field extraction**: server-side OCR with bounding boxes;
   extract amount(s), currency, status, sender/recipient, bank/wallet, txn/UPI
   ID, date/time; keep OCR text + boxes + per-field confidence; no "verified"
   claim from OCR alone.
4. **Manipulation / amount-region analysis**: locate OCR amount bbox; analyze
   pixel/edge/noise/font spacing/background consistency in that region versus
   same-font reference regions (bounded, deterministic features); ELA/block
   recompression scores; image-wide structure checks. Report region + metric +
   calibrated confidence + "heuristic, not proof". Never conclude authentic
   from no detected edit.
5. **Payment verification**: adapter interface only, e.g.
   `PaymentVerificationAdapter.verify(transaction_id, amount, timestamp,
   provider_hint)` returning `verified | mismatch | not_found | unavailable`.
   Without provider integration return `not_verified/unavailable` honestly.
   Authoritative transaction record outranks screenshot forensics; a
   successful-looking receipt never proves money moved.

Report is per-layer, not one opaque score: AI likelihood, provenance, image
manipulation, OCR amount/fields, transaction verification, overall assessment
with manual-review recommendation. Cross-check fields for contradictions
(e.g. success + failed words, amount text vs OCR amount box, date impossible)
as separate findings. Preserve all raw layer outputs in evidence/provenance.

## 4. Assessment, calibration, and evaluation

Assessment labels: Confirmed malicious (reliable threat evidence exists),
High risk (multiple strong independent findings), Suspicious (meaningful
indicators), Inconclusive (insufficient evidence), No threat found (not safe).
Do not display arbitrary model percentages; confidence values only from
calibrated, tested pipelines, otherwise show labels/rule scores explicitly
as non-probability. Deduplicate correlated evidence before scoring.

Evaluation harness (adversarial + benign hard negatives), split by time and
campaign/domain to prevent leakage:
- message: OTP, impersonation, investment, Urdu/Roman-Urdu/mixed, unicode and
  spacing/misspelling evasion; benign bank alerts + genuine confirmations;
- URL/domain: shorteners, nested encodings, homographs/punycode, redirect
  chains, typosquatting, unseen domains;
- website: fake login/payment forms, mismatched submission hosts, brand
  impersonation, download lures, legitimate forms;
- image: untouched screenshots, resaved/compressed screenshots, edited amount
  regions, composited/replaced text, AI-generated images, benign edited photos;
  false-positive and false-negative rates per detector and per transform;
- payment verification: verified/mismatch/not_found/unavailable contract tests.
Metrics: precision, recall, FPR, detection by language/category, unseen-domain
performance, inconclusive percentage, stage latency, post-evasion delta.
Existing W15 eval gate and W0/W7-8 tests remain green; every new rule/model
version needs regression gate before enabling.

## 5. Phased plan (separate changes; no broad rewrite)

- **Phase 0 (cleanup, gate)**: revert uncommitted ML Kit prototype from Android
  (keep committed transcoding/import + evidence hash); verify installed APK
  size back to baseline; add API schema proposal for `AnalysisReport`/findings;
  preserve original upload bytes in evidence vault + derived artifact naming.
- **Phase 1 (strengthen existing)**: message intent-chain/entity/obfuscation
  rules + normalized multilingual packs, benign hard-negative suite; URL
  canonicalization + hop records + provider adapter interface; SSRF regression
  tests on every redirect/allowlist/resolver case. Gate: existing tests + new
  message/URL eval metrics.
- **Phase 2 (website intelligence)**: isolated HTML worker using extended
  link sandbox; form/submission-host/brand/download findings; optional browser
  sandbox separate process later. Gate: SSRF + DOM/phishing tests, latency.
- **Phase 3 (correlation)**: Evidence Correlation Graph + independent-group
  dedup + explainable assessment schema; combine message/URL/website findings.
  Gate: correlated-vs-double-count tests, report compatibility with app.
- **Phase 4 (image engine)**: isolated image worker with preserved originals;
  OCR + amount bbox + field extraction; metadata/EXIF/C2PA read; manipulation
  features; payment verification adapter contract (`not_verified` default).
  AI-likelihood only after a tested open-source model + calibration.
  Gate: image adversarial + benign hard negatives, false-positive report,
  end-to-end Android displays per-layer findings (no binary size increase).
- **Phase 5 (adaptive)**: campaign graph, temporal/relationship intelligence,
  feedback loop, ongoing regression.

## 6. Non-negotiables and immediate next action

- Keep SSRF protections non-overridable: validate every resolved IPv4/IPv6,
  redirect hop, port, allowlist and actual pinned connection; network-level
  egress restrictions; workers have no DB/auth/network outside allowlist.
- Untrusted pages/messages are data only; no instruction, tool or policy
  authority; no tool-using LLM in the decision path.
- No detector claim without model/logic/measurable tests; AI-generated ≠
  fraudulent, edited ≠ fraudulent, no edit signal ≠ genuine, receipt ≠ payment.
- Do not add duplicate analysis pipelines; reuse existing jobs/evidence vault.
- **Immediate recommendation for approval**: revert the uncommitted on-device
  OCR prototype (release build compiles, debug APK 63.1 MB vs 18.3 MB baseline)
  before starting Phase 1; then implement Phase 1 message/URL strengthening and
  the image result schema server-side. No broad rewrite until Phase 1 gates pass.

## 7. Implementation status — Phase 0 + Phase 1 complete (2026-12-31)

- Phase 0: ML Kit prototype reverted from Android and archived in
  `docs/research/screenshot-ocr-prototype/`; debug APK back to 18.3 MB; original
  bytes preserved beside normalized artifacts; additive artifact provenance
  schema (API headers/response/export, DB migration 0006, Room v3, sync).
- Phase 1: deterministic message intent intelligence (action recognition,
  multilingual English/Roman Urdu/Urdu, intent chains, benign-notice
  suppression) and URL intelligence (bounded canonicalization/decode,
  mixed-script/punycode, brand-vs-official-domain, visible-vs-href, deceptive
  structure, redirect chain recording/assessment, reputation adapter interface
  + cache). Findings are additive (`DecisionRecord.findings`) with layer,
  confidence, evidence_ref, provenance and rule_version.
- Acceptance results and fixture metrics: `docs/reports/w17-phase0-phase1-acceptance.md`.
  Phase 2 (website intelligence) has not started; it requires explicit go after
  Phase 1 acceptance.
