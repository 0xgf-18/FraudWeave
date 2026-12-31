# Phase 3 ECG API (v0.1.0, additive)

All routes are under `/api/v1`. Device routes require Bearer device access token and are scoped to `tenant:<HMAC(device_id)>`; `global` contains only reviewer-verified indicators. Reviewer routes live under `/api/v1/security/ecg/*` and require `X-Reviewer-Key` (+ TOTP when configured).

## Device routes (`/api/v1/ecg`)
- `POST /submissions` — quarantine a community scam report (`report_kind`, `indicators[{kind,value,context?}]`, `message_fingerprint?`, `narrative?`). Only normalized indicator hashes/masked labels and narrative hash/length are stored; no raw narrative or device ID in graph. Returns `unverified` submission.
- `GET /submissions/{submission_id}` — own submission status only (foreign/unknown = 404).
- `POST /campaigns/recompute` — recompute active campaigns for caller's tenant scope; returns campaign summaries.
- `GET /campaigns?assessment=&limit=` — active campaigns from caller's tenant scope plus global verified campaigns.
- `GET /campaigns/{campaign_id}` — structured `CampaignReport` (assessment enum, activity, ordinal confidence, independent vs correlated evidence, contributing findings/fusion lineage, known/unknown relationships, uncertainty, explanation, attribution `not_assigned`, ordinal verification map).
- `GET /graph?scope=tenant|global&node_id=&depth=1..4&since_days=&limit=1..500` — bounded typed node/edge query (default tenant; global is the shared verified plane). Other tenants are unreachable; no raw messages exist in graph.
- `POST /evidence/{evidence_id}/withdraw` — own-scope withdrawal; marks evidence and derived edges withdrawn, recomputes campaigns, writes audit event. Original decisions/evidence records remain intact.

## Reviewer routes (`/api/v1/security/ecg`)
- `GET /submissions?status=unverified|verified|rejected|revoked&limit=` — quarantined review queue without tenant identifiers.
- `POST /submissions/{id}/verify` body `{confirm, notes?}` — `confirm=true` promotes normalized indicators into `global` with verification `verified` and recomputes global campaigns; `false` rejects with no graph entry. Reviewed submissions cannot be re-verified (409).
- `POST /campaigns/recompute` — bounded global correlation/fusion recompute.
- `POST /evidence/{id}/status` body `{status, reason?}` — withdraw/expire/correct/revoke/restore global evidence; recomputes.
- `POST /expire?days=1..3650` — expire old global evidence; recomputes.

## Contracts
- Typed nodes: message, url, domain, redirect_destination, website, website_form, brand_identity, phone_indicator, payment_beneficiary, screenshot_finding, transaction_evidence, scam_report, potential_campaign, message_template.
- Typed edges: message_contains_url, url_targets_domain, url_redirects_to, website_presents_form, form_submits_to, website_claims_brand, message_requests_phone, message_requests_payment, message_matches_template, screenshot_supports_report, transaction_references_beneficiary, report_describes_indicator, indicator_verified_malicious, campaign_has_indicator.
- Every edge exposes evidence_ref, provenance, observed_at, first/last_seen, valid_to, independence_group, ordinal confidence (`low|medium|high`), rule_version, verified status.
- Assessment enum: `confirmed_malicious_infrastructure`, `strongly_suspicious_campaign`, `possible_relationship`, `insufficient_evidence`. Activity: `active|dormant|ended|unknown`. No person/organization attribution is assigned; association is explicitly not proof of criminal identity or ownership.
- Identity/ownership gaps remain `unknown_relationships` plus `uncertainty`; `attribution_status` is always `not_assigned`.
