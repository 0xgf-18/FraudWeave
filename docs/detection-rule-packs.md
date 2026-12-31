# Detection Rule Packs (Infrastructure)

Status: **specification and offline verifier prepared**; the v0.2.1 Android app does not download rule packs yet. Optional AI models are never bundled in the base APK and never required for the app to launch or run local checks.

## Design constraints

- Rule packs are **non-executable declarative JSON** — keywords, weights, reason codes, and URL flags. No code, scripts, templates, or expressions are evaluated.
- Every pack ships with a **manifest** carrying: pack version (integer, monotonic), pack SHA-256, minimum app version, issue date, and an **Ed25519 signature** over the canonical manifest payload.
- The verifier checks signature → hash → schema → version order **before** any rule is applied.
- **Rollback:** a pack with a lower version than the currently active pack is rejected; the active pack stays in place. Re-applying the same version is allowed only with an identical hash.
- **Backward compatible:** unknown fields are ignored, and a missing/newer field fails closed (the pack is rejected, current rules stay).
- **Protected controls:** manifests and packs must never contain keys that alter security controls (`allowlist_override`, `disable_ssrf_guard`, `disable_signature_check`, `exec`, `script`, `eval`, `model_url`, `update_url`, `permissions`). Presence of any such key rejects the pack.
- Optional AI models are distributed separately from rule packs and are never fetched at launch; local checks run on the built-in ruleset.

## Files

- Schema: `docs/schemas/rule-pack.schema.json`, `docs/schemas/rule-pack-manifest.schema.json`
- Verifier: `scripts/verify_rule_pack.py` (`verify(manifest, pack, active_version=None, public_key=...)`)
- Tests: `backend/tests/test_rule_pack_verifier.py`

## Manifest signing payload

The signature covers the UTF-8 bytes of the compact JSON of the manifest without the `signature` field, keys sorted, no whitespace:

```json
{"issued_at":"2026-12-31","min_app_version":"0.2.1","pack_sha256":"<hex>","pack_version":2,"ruleset_version":"rules-core-0.3.0"}
```

The private signing key stays offline; only the Ed25519 public key is shipped to clients.
