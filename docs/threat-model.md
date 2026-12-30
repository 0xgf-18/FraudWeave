# Threat Model and Trust Boundaries (W0)

## Assets

1. Evidence originals and PII (screenshots, messages, wallet identifiers).
2. Integrity of decisions and reason codes.
3. Pseudonymous indicator graph and HMAC keys.
4. Model artifacts, rulesets, and policy versions.
5. Service credentials and audit log.

## Adversaries

- Opportunistic attacker submitting malicious uploads/links.
- Scammer trying to probe or poison the platform.
- Insider or compromised admin account abusing evidence access.
- Automated bots probing auth and API endpoints.

## Threat table (controls planned/active)

| Threat | Boundary | Control | W0 status |
|---|---|---|---|
| SQL injection | API -> DB | SQLAlchemy parameters only; no raw SQL with input | active pattern |
| Broken object authorization | API | Object-level checks on every ID; authz matrix tests | W1+ |
| SSRF via links | API/worker | Fetch only in isolated worker via allowlist proxy; block private/metadata IPs; validate redirects | design |
| Malicious image/parser exploit | upload -> worker | Quarantine, isolated single-job worker, no creds, size/pixel caps | design |
| Upload bombs / zip/XXE | API/worker | Type whitelist, byte caps, safe parsers, timeout | W5+ |
| Credential stuffing | auth | Passkeys/TOTP for privileged, rate limits, device attestation | W1+ |
| MITM | client -> API | TLS, certificate validation/pinning | W9+ |
| XSS | dashboard | Output encoding, CSP | dashboard phase |
| DDoS | edge | Provider scrubbing, rate limits | deploy |
| Model tampering | registry -> Risk Core | Signed model digest verified at load | W3+ |
| Prompt injection | submissions | All content is data; no tool-using LLM in decision path | rule active |
| Model poisoning | training | Frozen hashed datasets, reviewed labels, prod/training separation | W3+ |
| Insider evidence abuse | admin | Least privilege, MFA, four-eyes, append-only audit | W13+ |
| Identifier reversal/linkage | graph | Domain-separated HMAC per kind+purpose, versioned keyring, restricted keys | active |

## Security invariants

- Uploaded content is never parsed in the API process.
- Risk Core cannot execute shell, write SQL, or call admin endpoints.
- Raw PII never lives in the pseudonymous indicator store.
- No secrets in git; CI runs `gitleaks`.
- Security > accuracy > performance > UX when gates conflict.
- Claims: no "unhackable", no protection percentage.
