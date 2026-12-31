# Model Card: Website Risk & Threat Taxonomy (W21)

## Intended use

Advisory triage for suspicious websites/links in FraudWeave. The taxonomy describes **why** a URL/website looks risky, preserves the original source label, and is separate from risk-band scoring and enforcement. It is not an accusation engine and does not automatically block accounts, payments, or domains.

## Inputs and outputs

- Inputs: the bounded, statically fetched HTML snapshot (max 512 KB), URL/redirect-chain metadata, optional rendered DOM from the isolated browser worker, and bounded message text where available.
- Output: `DecisionRecord.findings` (code, confidence, evidence_ref, explanation, layer, provenance), `risk_band`, `reasons`, and additive `threat_classifications` entries: `category`, `confidence`, `rationale`, `evidence_refs`, `source_label_preserved`, `classifier_version`, `rule_ids`, `provenance`, `reason_codes`.
- Categories: `financial_phishing`, `credential_harvesting`, `otp_harvesting`, `brand_impersonation`, `payment_investment_scam`, `malware_distribution`, `malicious_redirect`, `compromised_website`, `spam_seo`, `unwanted_promotional`, `benign`, `unknown`. Multi-label output is allowed (e.g. bank-branded OTP page: financial phishing + OTP harvesting + brand impersonation).

## Decision rules and guardrails

- A login form, payment form, external script, hidden field named `code`/`csrf`, or a single weak feature is **not** sufficient for a malicious classification.
- Context is required: credential/OTP collection on an unverified domain, sensitive form action mismatch, brand claim conflicting with registered domain, payment destination risk, redirect risk, or strong lure + corroborating structure.
- Hidden metadata fields are separated from visually hidden password/sensitive fields.
- Trusted PSP actions (Stripe, PayPal, etc.) do not count as external sensitive form actions.
- Official brand domains include owned infrastructure (e.g. Google doubleclick/2mdn) and exclude common words such as `finance` from fuzzy brand matching.
- Weak findings are capped without an anchor; decisions are monotonic and never clear prior evidence.

## Confidence calibration

Confidence values are rule-derived evidence confidences, not statistically calibrated probabilities. On the frozen W21 locked static set, raw ECE (5 equal-width bins) was **0.1787** (Brier 0.2606). A one-parameter Platt map fitted on W21 dev only (`a=0.8, b=0.3`) did not improve locked ECE (**0.1979**, Brier 0.2515). Confidence should be treated as ordinal evidence strength; a dedicated probability calibration set is future work. Thresholds are not used for enforcement.

## Evaluation summary (frozen W21 locked set, n=183)

- Static overall: precision 0.8750, recall 0.3294, F1 0.4786, FPR 0.0408.
- Fresh real PhreshPhish subset (n=160): precision 0.8182, recall 0.2466, F1 0.3789, FPR 0.0460.
- Curated held-out categories/hard negatives (n=23): binary precision 1.0, recall 0.8333, F1 0.9091; hard-negative FPR 0/10.
- Per-category static F1 ranges 0.6667–1.0 on curated fixtures; JS-rendered financial phishing and payment fixtures are missed statically and recovered to 1.0 precision/recall with the optional dynamic worker (curated n=23, 12/12 malicious, 0 FP).
- Full methodology and reports: `docs/archive/w0-w22/reports/w21-website-evaluation.md`, `corpus/w21/reports/`, `corpus/scripts/eval_w21.py`.

## Limitations

- Real-world recall is low on independent PhreshPhish rows: blogspot/free-host pages, obfuscated redirectors, image-only or JS-only landing pages, and brand shops/spam outside the rule vocabulary remain missed.
- Residual locked false positives include legitimate funeral/blog content, third-party identity-bridge login pages, tourism/newsletter pages, and sports-organization landing pages; these were not tuned after the lock and remain documented failure modes.
- Static analysis cannot execute JS; dynamic rendering is optional, costs ~1.6–2.1 s per page, and is restricted to a disposable headless browser behind a replay proxy.
- Category fixtures are curated synthetic pages; per-category metrics on them are not population estimates.
- No live-network browsing is used in evaluation; static tests use mocked transport.
