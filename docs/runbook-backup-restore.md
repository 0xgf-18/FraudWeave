# Backup and Restore Runbook (W13)

## Scope

Two restore paths:

1. **Executable drill (`backend/scripts/restore_drill.py`)** — logical
   dump/restore for any SQLAlchemy async database, used in CI and on SQLite
   snapshots. Verifies backup checksum, tamper rejection, byte-for-byte table
   round-trip, and both source and restored audit hash chains.
2. **PostgreSQL production procedure** — `pg_dump`/`pg_restore` into a fresh
   database, evidence directory sync, and post-restore verification.

Evidence file bytes live in `SCAMSTOP_EVIDENCE_DIR` (default `data/evidence`);
database backups do not contain them. Back up the evidence directory with the
database so `evidence_items.sha256` can be re-verified after restore.

## Drill command

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.restore_drill `
  --source-url "sqlite+aiosqlite:///C:/path/to/source.db" `
  --workdir "C:/path/to/drill-work" `
  --report-out "..\docs\restore-drill-report.json"
```

Output report fields: `ok`, five checks (`backup_checksum`, `tamper_detected`,
`content_round_trip`, `audit_chain`, `source_audit_chain`), counts per table,
`restore_ms`, `backup_sha256`. Exit code 0 only when every check passes.
Committed sample report: `docs/restore-drill-report.json`.

## PostgreSQL backup

```bash
pg_dump --format=custom --no-owner --no-privileges \
  --file="scamstop-$(date -u +%Y%m%dT%H%M%SZ).dump" "$SCAMSTOP_DATABASE_URL"
sha256sum scamstop-*.dump > scamstop-*.dump.sha256
tar -czf evidence-$(date -u +%Y%m%dT%H%M%SZ).tar.gz "$SCAMSTOP_EVIDENCE_DIR"
sha256sum evidence-*.tar.gz >> checksums.sha256
```

Store the dump, evidence archive, and checksum manifest together. Never
restore from a file whose checksum is missing or mismatched.

## PostgreSQL restore (into a new database)

```bash
sha256sum -c checksums.sha256
createdb scamstop_restore
pg_restore --no-owner --no-privileges --exit-on-error \
  --dbname=scamstop_restore scamstop-YYYYMMDDTHHMMSSZ.dump
# Point SCAMSTOP_DATABASE_URL at scamstop_restore, then:
alembic upgrade head
```

Restore the evidence archive into a separate directory and set
`SCAMSTOP_EVIDENCE_DIR` to it; do not overwrite the live evidence directory.

## Post-restore verification

1. `GET /readyz` returns 200 (`postgres` and `redis` reachable).
2. `GET /api/v1/audit/verify` with a device token returns `{"ok": true}`.
3. Reviewer `GET /api/v1/security/integrity` returns `ok: true` with all four
   checks (`audit_chain`, `detection_rules`, `evidence_signer`, `blocklist`).
4. Row counts from the logical dump (`scripts/restore_drill.py`) match the
   restored database.
5. For a sample of `evidence_items`, confirm the file exists under
   `$SCAMSTOP_EVIDENCE_DIR/quarantine/<storage_name>` and its SHA-256 matches
   `evidence_items.sha256`.
6. Device auth: register a throwaway device, confirm a refresh cycle works, and
   confirm a revoked device is refused.
7. Only after verification: repoint `SCAMSTOP_DATABASE_URL` to the restored
   database and restart the API; keep the old database read-only until the next
   backup succeeds.

## Drill cadence and targets

- Run the automated SQLite drill in CI on every push (W13 gate job).
- Run the PostgreSQL procedure into a scratch database at least monthly and
  before each release; record elapsed restore time in the report.
- Targets for the scratch restore: RPO = last verified backup, RTO < 30 min on
  the local dev stack. These are process targets, not measured production SLOs.

## Failure modes

| Symptom | Cause | Action |
|---|---|---|
| `backup_checksum_mismatch` | Backup file modified or truncated | Discard, restore the previous verified backup |
| `content_round_trip` false | Schema drift between source and restore | Apply `alembic upgrade head` to source, re-dump |
| `audit_chain` false | Audit rows altered or partially restored | Stop, treat as integrity incident; open a critical detection |
| Evidence SHA mismatch | Evidence archive stale or altered | Restore evidence from the matching backup; mark affected items rejected |
