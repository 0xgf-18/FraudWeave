# FraudWeave repository cleanup report (W27)

Generated from `scripts/audit_repo.py` (`docs/reports/repository-audit.md`, `.json`) after cleanup.

## README and root docs

- `README.md` completely rewritten around the product: 22 sections, logo, tagline, download table, 7 real screenshots, features, scanner sections, verdicts, history, export, English/Urdu, privacy/offline, install, Android support, limitations, About the Developer (Fahad / 0xGF18), stack, self-hosted backend docs, support, license status. Zero milestone/sprint/test-count/env references.
- `PLAN.md` replaced with an accurate current architecture map (app, backend, website, evaluation, distribution, optional integrations); the old plan moved to `docs/archive/w0-w22/PLAN-early.md`.
- `docs/README.md` added as the documentation index.

## Files moved (22 archive docs + plan + docs updates)

- `docs/w0-acceptance.md` … `docs/w15-16-acceptance.md`, `w15-device-runbook.md`, `w17-audit-design.md`, `w23-phase3-ecg.md`, `red-team-w15.md` → `docs/archive/w0-w22/`
- `docs/reports/w17-phase0-phase1-acceptance.md`, `w18_1-precision-remediation.md`, `w19-web-intelligence-ingestion.md`, `w20-phase2-website-intelligence.md`, `w21-website-evaluation.md`, `w22-w21-miss-analysis.md`, `w22-website-evaluation.md` → `docs/archive/w0-w22/reports/`
- `PLAN.md` → `docs/archive/w0-w22/PLAN-early.md` (new `PLAN.md` written)
- `.opencode/skills/scamstop-build/SKILL.md` → `.opencode/skills/fraudweave-build/SKILL.md` (rewritten: FraudWeave identity, repository-relative paths, accurate architecture/build rules)

Kept in place because code/CI/tests reference them: `docs/w15-external-eval.json`, `docs/w15-load-report.json`, `docs/w5-acceptance-report.json`, accuracy report JSONs, locked corpus digests and `docs/reports/w18-evaluation-corpus.md`.

## Removed / replaced

- No tracked source, dataset or docs were deleted. Historical docs were archived, not removed.
- No `LICENSE` file exists; README and website state that source is public, no open-source license has been published, all rights reserved, and third-party dataset terms still apply. F-Droid eligibility stays pending.
- Ignored local clutter at root (`greeting.json`, `.ruff_cache/`, `models/`) is not tracked and was left untouched; `scripts/brief_*.md` working briefs were removed before commit.

## Reference audit

- Tracked files classified: 688; uncategorized 0; 7 categories (see repository-audit.md).
- Markdown relative links checked 44, broken 0; stale moved-doc references 0; absolute Windows paths outside archive 0; README milestone strings 0; unexpected root files 0.

## GitHub metadata (applied via API)

- Description: "FraudWeave is a free, privacy-first Android scam checker for suspicious SMS messages and phishing links, with English and Urdu support."
- Homepage: `https://0xgf-18.github.io/FraudWeave/`; 14 accurate topics set.

## Commits

- `1118d18` README rewrite; `7a3a92f` repo cleanup/archive/PLAN/skill; `8b79837` Android 0.2.2; `d75cee1` website W28; `4f745dd`, `c5beae4` CI fixes; final docs commit for audits/reports.
