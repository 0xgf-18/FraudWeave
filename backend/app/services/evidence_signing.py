"""Ed25519 signing and independent verification for evidence export bundles (W6)."""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.core.config import Settings


def b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64d(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def raw_public_key(key: Ed25519PrivateKey) -> bytes:
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


@dataclass(frozen=True)
class EvidenceSigner:
    private_key: Ed25519PrivateKey
    key_id: str
    public_key_b64: str

    def sign_bundle(self, bundle: dict[str, Any]) -> dict[str, Any]:
        signature = self.private_key.sign(canonical_bytes(bundle))
        return {
            "algorithm": "ed25519",
            "key_id": self.key_id,
            "public_key": self.public_key_b64,
            "bundle": bundle,
            "signature": b64e(signature),
        }


def load_signer(settings: Settings) -> EvidenceSigner:
    if settings.evidence_signing_key:
        try:
            seed = base64.b64decode(settings.evidence_signing_key, validate=True)
        except Exception as exc:
            raise RuntimeError("SCAMSTOP_EVIDENCE_SIGNING_KEY must be base64") from exc
        if len(seed) != 32:
            raise RuntimeError("SCAMSTOP_EVIDENCE_SIGNING_KEY must decode to 32 bytes")
        private_key = Ed25519PrivateKey.from_private_bytes(seed)
    elif settings.environment in {"staging", "production"}:
        raise RuntimeError("SCAMSTOP_EVIDENCE_SIGNING_KEY is required outside dev/test")
    else:
        private_key = Ed25519PrivateKey.generate()
    public_raw = raw_public_key(private_key)
    key_id = hashlib.sha256(public_raw).hexdigest()[:16]
    return EvidenceSigner(
        private_key=private_key,
        key_id=key_id,
        public_key_b64=b64e(public_raw),
    )


def public_key_from_b64(value: str) -> Ed25519PublicKey:
    raw = b64d(value)
    if len(raw) != 32:
        raise ValueError("Ed25519 public key must be 32 bytes")
    return Ed25519PublicKey.from_public_bytes(raw)


def verify_bundle(
    envelope: dict[str, Any], *, trusted_public_key: str | None = None
) -> dict[str, Any]:
    from datetime import datetime

    from app.services.audit_chain import compute_entry_hash

    checks = {"signature": False, "file_hash": False, "size": False, "audit_entries": False}
    error: str | None = None
    try:
        pub_b64 = trusted_public_key or str(envelope["public_key"])
        public_key = public_key_from_b64(pub_b64)
        bundle = envelope["bundle"]
        signature = b64d(str(envelope["signature"]))
        public_key.verify(signature, canonical_bytes(bundle))
        checks["signature"] = True
    except (InvalidSignature, KeyError, ValueError, TypeError) as exc:
        return {
            "valid": False,
            "checks": checks,
            "error": f"signature_invalid:{type(exc).__name__}",
        }
    try:
        evidence = bundle["evidence"]
        file_part = bundle["file"]
        raw = b64d(str(file_part["content_b64"]))
        checks["file_hash"] = hashlib.sha256(raw).hexdigest() == evidence["sha256"]
        checks["size"] = int(evidence["size_bytes"]) == len(raw) == int(file_part["size_bytes"])
        entries = bundle.get("audit_entries", [])
        audit_ok = len(entries) >= 1
        for entry in entries:
            expected = compute_entry_hash(
                entry.get("prev_hash"),
                actor_type=entry["actor_type"],
                action=entry["action"],
                resource=entry["resource"],
                payload=entry["payload"],
                occurred_at=datetime.fromisoformat(entry["occurred_at"]),
            )
            if expected != entry["entry_hash"]:
                audit_ok = False
                break
        checks["audit_entries"] = audit_ok
    except (KeyError, ValueError, TypeError) as exc:
        error = f"bundle_invalid:{type(exc).__name__}"
    valid = all(checks.values()) and error is None
    return {"valid": valid, "checks": checks, "error": error}


def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Verify a FraudWeave evidence export bundle")
    parser.add_argument("path", nargs="?", help="export JSON file; stdin if omitted")
    parser.add_argument("--public-key", help="trusted raw Ed25519 public key (base64url)")
    args = parser.parse_args(argv)
    try:
        raw = Path(args.path).read_text(encoding="utf-8") if args.path else sys.stdin.read()
        result = verify_bundle(json.loads(raw), trusted_public_key=args.public_key)
    except (OSError, ValueError) as exc:
        result = {"valid": False, "error": f"input_invalid:{type(exc).__name__}"}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
