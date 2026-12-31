# Corpus source catalogue and license notes

Authoritative machine-readable catalogue: `corpus/sources.json`. Raw third-party datasets are **never committed**; `corpus/raw/` and `corpus/imported/` are ignored. Provenance (`source_id`, license, URL/file hash, transformation history, original hash) is stored per item.

| Source | Track | License / restriction | Import mode |
|---|---|---|---|
| UCI SMS Spam Collection v.1 | messages | CC BY 4.0 (attribution) | allow-listed zip download or manual drop |
| Roman Urdu Phishing SMS (Zenodo 21810885, CC BY 4.0, 1,000 rows) | messages | CC BY 4.0 attribution (Siddiq, Ghufran) | allow-listed xlsx or env URL |
| PhishTank | URLs/websites | PhishTank terms; API key; no raw redistribution | manual licensed export (not collected in W18) |
| OpenPhish public feed (200 imported for W18) | URLs | OpenPhish terms; no raw redistribution | allow-listed feed download; raw/imported gitignored |
| URLhaus (abuse.ch) | URLs | abuse.ch terms / Auth-Key | manual authenticated export (public text_recent returned HTTP 410) |
| Tranco top 1M (pinned WNVV9, 1,500 imported) | URLs (legit hard negatives) | Tranco research terms; cite list ID/date | allow-listed CSV download; raw/imported gitignored |
| GenImage | images | verify upstream dataset license | manual archive + `index.csv` |
| Synthbuster | images | verify Zenodo record license | manual archive + `index.csv` |
| RAISE-1k | images | RAISE research license | manual archive + `index.csv` |
| IMD2020 | images | verify upstream license | manual archive + `index.csv` |
| Columbia splicing | images | academic research use | manual archive + `index.csv` |
| Official C2PA example assets | images/provenance | per-asset C2PA/example terms; preserve manifest | manual archive + `index.csv` (`c2pa_present`) |
| Synthetic payment receipts | payment screenshots/images | project-generated synthetic (CC0); fictional orgs/txn IDs only | offline generator |

## Provenance and safety rules
- Import scripts treat files as untrusted text/data; no HTML rendering, no submitted-URL fetching, no script execution.
- Network downloads require `--allow-network --accept-licenses` and only use allow-listed official data endpoints; threat-feed URLs are never opened in the development environment.
- Website fixtures use injected DNS/HTTP mocks; the live worker transport is never called by the runner.
- External image packs must include `index.csv`; paths escaping the raw directory are rejected.
- Synthetic AI-like receipts are **programmatic stand-ins** for image-detection pipeline validation, not diffusion outputs; use GenImage/Synthbuster imports for real AI-image claims.
