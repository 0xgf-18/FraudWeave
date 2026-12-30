# W6 Acceptance Report — Evidence Vault (Tamper + IDOR)

Status: **PASS** on the W5–6 Evidence Vault gate.
Implementation commit: `PENDING`.
Scope: quarantined upload, isolated worker, hash-chained audit log, Ed25519-signed
export bundle + independent verifier.

## Test results

| Check | Result | Verdict |
|---|---|---|
| W6 tamper + IDOR suite (`tests/test_w6_evidence.py`, 12 tests) | all passed | PASS |
| Full backend suite | 77 passed | PASS |
| Coverage | 92% | PASS |
| ruff / mypy (56 files) / bandit | clean | PASS |
| W3–4 accuracy gate | unchanged (recall 1.0000, FPR 0.0000) | PASS |
| W5 accuracy + adversarial gate | unchanged, passes | PASS |

W6 tests cover: upload quarantine + audit PII separation; IDOR matrix
(owner ok, other tenant 404 on read/analyze/export, anonymous 401, malformed id
404); 16-byte limit boundary (413 over, 201 exact, 422 empty, 415 media, no
partial files left); isolated analysis + signed export; bundle tamper (content,
signature, wrong trusted key); quarantine file tamper and media mismatch
rejected; audit payload tamper (`entry_hash_mismatch`); audit `prev_hash`
tamper (`prev_hash_mismatch`); worker env allowlist + import isolation; verifier
CLI exit codes; signer configuration; all worker format parsers.

## Security properties shipped

- **Upload**: `POST /api/v1/evidence` owner-scoped; media allowlist
  `image/png`, `image/jpeg`, `application/pdf`, `text/plain`;
  default 5 MiB streaming limit with partial-file cleanup on 413/422;
  filename reduced to safe basename (120 chars max); storage name is UUID-based,
  never user-controlled; raw bytes stay in `evidence_dir/quarantine`, DB stores
  metadata only; audit payload carries sha256/size/media type, never filename or
  content; indicator store untouched.
- **Isolated worker**: `python -m app.worker.evidence_analyzer <path> <media_type>`
  runs as a separate process with a four-variable env allowlist (PATH,
  PYTHONPATH, PYTHONNOUSERSITE, PYTHONDONTWRITEBYTECODE); no DB, auth, Redis, or
  network imports; read-only single file; validates PNG/JPEG/PDF/text magic and
  bounded headers; 10 s default timeout with kill; backend compares worker
  sha256/size to stored metadata; mismatch or invalid structure marks `rejected`;
  only `verified` evidence can be exported.
- **Audit chain**: append-only SHA-256 chain (`prev_hash` + canonical event
  fields); PostgreSQL advisory xact lock serializes appends across workers.
  `GET /api/v1/audit/verify` recomputes every link and reports broken id/reason.
- **Export + verifier**: `GET /api/v1/evidence/{id}/export` (owner, verified,
  on-disk SHA-256 rechecked) returns an Ed25519-signed envelope containing
  evidence metadata, base64 file, SHA-256/size, and the evidence audit entries.
  `python -m app.services.evidence_signing <export.json> [--public-key ...]`
  verifies signature, file hash/size, and audit entry hashes; exits 0/1.
  `SCAMSTOP_EVIDENCE_SIGNING_KEY` (base64 32-byte seed) is required outside
  dev/test; dev/test uses an ephemeral key.
- **Migration**: `backend/migrations/versions/0003_evidence_vault.py`.

## Limitations

- Vault bytes live on local filesystem with host-disk durability; no object
  store, backup/restore drill, envelope encryption at rest, or retention/delete
  workflow yet.
- Worker isolation is process + env allowlist + no network/DB imports, not a
  container/seccomp/egress-proxy sandbox; container hardening belongs to the
  W7–8 worker/infra phase. Parsing is magic/header-based, no AV/YARA/deep OCR.
- Transient dev/test signing key rotates per process; exports do not verify
  across restarts unless a fixed key is configured.
- Export bundles embed the full evidence file (bounded by the 5 MiB upload cap),
  so bundle size is roughly 4/3 of the file.
- Docker Compose and PostgreSQL advisory-lock behavior were not exercised
  locally (Docker Desktop unavailable; tests run SQLite).
