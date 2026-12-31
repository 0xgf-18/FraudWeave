# W7–8 Acceptance Report — Deep Analyzers, Async Jobs, Provisional Flow

Status: **PASS** on the W7–8 SSRF / timeout / failure gate.
Implementation commit: `8e7a424`.

## Results

| Check | Result | Verdict |
|---|---|---|
| W7–8 deep-analysis suite (`tests/test_w7_deep.py`, 17 tests) | all passed | PASS |
| Full backend suite | 94 passed | PASS |
| Coverage | 89% | PASS |
| ruff / mypy (62 files) / bandit | clean | PASS |
| W3–4 accuracy gate | recall 1.0000, FPR 0.0000 | PASS |
| W5 accuracy + adversarial gate | unchanged, exit 0 | PASS |

## Shipped

- **Async job queue**: link checks now create an owner-scoped `analysis_jobs`
  row (`queued`, attempt cap, error code, bounded result JSON) and return the
  provisional decision with `pending_jobs: ["analysis:<job_id>"]`.
  Migration `0004_analysis_jobs.py`.
- **Job API**: `GET /api/v1/analyses/{job_id}` (owner only; never returns the
  raw target URL), `POST /api/v1/analyses/{job_id}/run` (owner only; executed
  with the isolated worker; idempotent on succeeded, 409 running/failed,
  foreign tenant 404). CLI poller: `python -m app.services.deep_runner --once`.
- **Isolated link analyzer**: `python -m app.worker.link_analyzer` receives only
  `{url, timeout_seconds, allowed_hosts}` on stdin with the four-variable worker
  env allowlist; no DB/API/auth/Redis imports (subprocess probe returns `[]`).
- **Provisional flow** (`app/services/deep_analysis.py`):
  - deep success + combined suspicious/high → `confirmed` (reasons merged:
    `credential_request`, `shortener_chain`, `url_uses_http`, `ip_literal_url`,
    `punycode_domain`; evidence_refs note status/redirects; limits updated);
  - deep success + combined low → `rejected`, band `low`, advisory text says
    not a guarantee;
  - neutral deep result never clears an existing fast-path warning:
    shortener/high fast-path decisions become `confirmed`;
  - failure/timeout/SSRF block: suspicious/high stays `provisional` with
    original band, `pending_jobs` cleared, `analyzer_unavailable` added;
    low becomes `inconclusive` with `analyzer_unavailable` and no safe claim.
- **Audit**: `analysis.queued` and `analysis.finished` events hash-chained with
  sha256; reason codes/band/status recorded, no target URL or page content.
- **OpenAPI**: regenerated snapshot includes analyses routes.

## SSRF / timeout / failure controls

- URL shape: http/https only; ports 80/443 only; max 2048 chars; control bytes,
  IPv6 zone IDs, and userinfo rejected; IDNA ASCII host normalization.
- Host allowlist: optional suffix allowlist (`SCAMSTOP_DEEP_HOST_ALLOWLIST` /
  `deep_host_allowlist`, passed per job) checked at every hop.
- DNS: resolved once via `getaddrinfo`; **every** address must be public.
  Blocks RFC1918, loopback, link-local (including 169.254.169.254), CGNAT,
  multicast, reserved, unspecified, IPv6 loopback/ULA/link-local, and
  IPv4-mapped IPv6 private addresses (`ssrf_blocked`).
- Pinning: connection goes to the validated IP via `_PinnedHTTPConnection` /
  `_PinnedHTTPSConnection` with Host header and TLS SNI set to the hostname,
  preventing DNS rebinding between check and connect.
- Redirects: manual loop (max 5); every hop revalidates shape, allowlist, DNS,
  and public IP; `file://`/`ftp://` redirects rejected; excess redirects return
  `too_many_redirects`.
- Limits: 5 s fetch timeout, 8 s job timeout (child killed), 256 KiB response
  cap (`response_too_large`), `timeout`, `dns_failed`, `tls_error`,
  `fetch_failed` mapped to safe error codes; no page body stored, final URL
  strips query; title truncated to 160 chars.

## Gate tests (`tests/test_w7_deep.py`, 17)

Link check queues job + IDOR matrix; successful analysis confirms high risk and
merges reasons; neutral result rejects low link with non-guarantee language;
neutral keeps fast-path warning confirmed; analyzer failure downgrades low link
to inconclusive; analyzer failure keeps high-link provisional warning; slow
analyzer times out without hanging; real worker subprocess blocks localhost
link (`ssrf_blocked`); IP guard table (private/metadata/mapped blocked, global
allowed); URL shape errors; private initial target never calls transport;
redirect to private blocked before second fetch; redirect scheme/loop/timeout/
size/allowlist; allowed fetch extracts bounded signals; DNS resolver guard;
pinned connection targets validated IP; worker subprocess env + import
isolation.

## Limitations

- Analyzer is stdlib HTTP only: no JavaScript execution, headless rendering,
  screenshots, OCR, or screenshot forensics (screenshot analyzer deferred);
  signals are title/form/scheme/redirect/allowlist based, not reputation or
  domain-age (no paid or external APIs per zero-cost policy).
- `deep_runner` polls without row locking; run a single orchestrator per DB or
  add `SKIP LOCKED`/Redis queue before horizontal scale. Job target URLs are
  stored plaintext in `analysis_jobs`; retention/encryption workflow deferred.
- Egress isolation is DNS/IP pinning + optional host suffix allowlist; a
  separate forward proxy/container network namespace is still infra work.
- Deep-result decisions use fixed deterministic weights, not calibrated
  probabilities; `confidence` remains none.
