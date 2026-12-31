from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "verify_rule_pack.py"
_spec = importlib.util.spec_from_file_location("verify_rule_pack", _SCRIPT)
assert _spec and _spec.loader
vr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vr)


def _pack() -> dict[str, Any]:
    return {
        "pack_version": 2,
        "ruleset_version": "rules-core-0.3.0",
        "message_rules": [{"code": "otp_requested", "weight": 30, "terms": ["otp", "code"]}],
        "url_rules": [{"flag": "url_uses_http", "weight": 10}],
    }


def _manifest(pack_bytes: bytes, **overrides: Any) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "pack_version": 2,
        "ruleset_version": "rules-core-0.3.0",
        "pack_sha256": hashlib.sha256(pack_bytes).hexdigest(),
        "min_app_version": "0.2.1",
        "issued_at": "2026-12-31",
    }
    manifest.update(overrides)
    return manifest


def _setup() -> tuple[Ed25519PrivateKey, bytes, dict[str, Any]]:
    private = Ed25519PrivateKey.generate()
    pack_bytes = json.dumps(_pack()).encode("utf-8")
    manifest = vr.sign_manifest(_manifest(pack_bytes), private)
    return private, pack_bytes, manifest


def test_valid_pack_verifies() -> None:
    private, pack_bytes, manifest = _setup()
    result = vr.verify(
        manifest, pack_bytes, private.public_key(), active_version=1, app_version="0.2.1"
    )
    assert result["pack_version"] == 2


def test_tampered_pack_fails_hash() -> None:
    private, pack_bytes, manifest = _setup()
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes + b" ", private.public_key())


def test_tampered_manifest_fails_signature() -> None:
    private, pack_bytes, manifest = _setup()
    manifest["min_app_version"] = "0.0.1"
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes, private.public_key())


def test_forbidden_control_key_rejected() -> None:
    private = Ed25519PrivateKey.generate()
    pack = _pack()
    pack["disable_signature_check"] = True
    pack_bytes = json.dumps(pack).encode("utf-8")
    manifest = vr.sign_manifest(_manifest(pack_bytes), private)
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes, private.public_key())


def test_rollback_and_old_app_rejected() -> None:
    private, pack_bytes, manifest = _setup()
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes, private.public_key(), active_version=3)
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes, private.public_key(), app_version="0.2.0")


def test_unknown_url_flag_rejected() -> None:
    private = Ed25519PrivateKey.generate()
    pack = _pack()
    pack["url_rules"] = [{"flag": "allow_all", "weight": 1}]
    pack_bytes = json.dumps(pack).encode("utf-8")
    manifest = vr.sign_manifest(_manifest(pack_bytes), private)
    with pytest.raises(vr.RulePackError):
        vr.verify(manifest, pack_bytes, private.public_key())
