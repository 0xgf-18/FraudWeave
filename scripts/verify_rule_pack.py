"""Offline verifier for FraudWeave declarative detection rule packs.

Checks, in order: forbidden control keys -> manifest shape -> Ed25519 signature ->
pack SHA-256 -> pack shape -> version order (rollback guard). Any failure raises
RulePackError and the caller keeps the currently active rules.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

FORBIDDEN_KEYS = frozenset(
    {
        "exec",
        "script",
        "eval",
        "model_url",
        "update_url",
        "permissions",
        "allowlist_override",
        "disable_ssrf_guard",
        "disable_signature_check",
    }
)
ALLOWED_URL_FLAGS = frozenset(
    {"url_uses_http", "url_userinfo", "ip_literal_url", "punycode_domain", "shortener_chain"}
)
MANIFEST_KEYS = frozenset(
    {"pack_version", "ruleset_version", "pack_sha256", "min_app_version", "issued_at", "signature"}
)
PACK_KEYS = frozenset({"pack_version", "ruleset_version", "message_rules", "url_rules"})
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_SLUG = re.compile(r"^[a-z0-9_]+$")
_RULESET = re.compile(r"^[a-z0-9.-]+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RulePackError(ValueError):
    """Raised when a rule pack must be rejected (fail closed)."""


def _reject_forbidden_keys(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                raise RulePackError(f"forbidden key {key!r} at {path}")
            _reject_forbidden_keys(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_forbidden_keys(child, f"{path}[{index}]")


def _check_keys(obj: Any, expected: frozenset[str], label: str) -> None:
    if not isinstance(obj, dict):
        raise RulePackError(f"{label} must be an object")
    keys = frozenset(obj.keys())
    if keys != expected:
        raise RulePackError(f"{label} keys must be exactly {sorted(expected)}, got {sorted(keys)}")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_manifest(manifest: Any) -> None:
    _check_keys(manifest, MANIFEST_KEYS, "manifest")
    if not _is_int(manifest["pack_version"]) or manifest["pack_version"] < 1:
        raise RulePackError("manifest.pack_version must be a positive integer")
    if not isinstance(manifest["ruleset_version"], str) or not _RULESET.match(manifest["ruleset_version"]):
        raise RulePackError("manifest.ruleset_version is invalid")
    if not isinstance(manifest["pack_sha256"], str) or not _HEX64.match(manifest["pack_sha256"]):
        raise RulePackError("manifest.pack_sha256 must be 64 lowercase hex characters")
    if not isinstance(manifest["min_app_version"], str) or not _SEMVER.match(manifest["min_app_version"]):
        raise RulePackError("manifest.min_app_version must be x.y.z")
    if not isinstance(manifest["issued_at"], str) or not _DATE.match(manifest["issued_at"]):
        raise RulePackError("manifest.issued_at must be YYYY-MM-DD")
    if not isinstance(manifest["signature"], str) or not manifest["signature"]:
        raise RulePackError("manifest.signature is required")


def _validate_pack(pack: Any) -> None:
    _check_keys(pack, PACK_KEYS, "pack")
    if not _is_int(pack["pack_version"]) or pack["pack_version"] < 1:
        raise RulePackError("pack.pack_version must be a positive integer")
    if not isinstance(pack["ruleset_version"], str) or not _RULESET.match(pack["ruleset_version"]):
        raise RulePackError("pack.ruleset_version is invalid")
    rules = pack["message_rules"]
    if not isinstance(rules, list) or not rules:
        raise RulePackError("pack.message_rules must be a non-empty list")
    for rule in rules:
        _check_keys(rule, frozenset({"code", "weight", "terms"}), "message rule")
        if not isinstance(rule["code"], str) or not _SLUG.match(rule["code"]):
            raise RulePackError("message rule code is invalid")
        if not _is_int(rule["weight"]) or not 1 <= rule["weight"] <= 60:
            raise RulePackError("message rule weight must be 1..60")
        terms = rule["terms"]
        if not isinstance(terms, list) or not terms:
            raise RulePackError("message rule terms must be a non-empty list")
        if not all(isinstance(t, str) and 1 <= len(t) <= 80 for t in terms):
            raise RulePackError("message rule terms must be 1..80 char strings")
    url_rules = pack["url_rules"]
    if not isinstance(url_rules, list):
        raise RulePackError("pack.url_rules must be a list")
    for rule in url_rules:
        _check_keys(rule, frozenset({"flag", "weight"}), "url rule")
        if rule["flag"] not in ALLOWED_URL_FLAGS:
            raise RulePackError(f"unknown url rule flag {rule['flag']!r}")
        if not _is_int(rule["weight"]) or not 1 <= rule["weight"] <= 60:
            raise RulePackError("url rule weight must be 1..60")


def _semver_tuple(version: str) -> tuple[int, int, int]:
    match = _SEMVER.match(version)
    if not match:
        raise RulePackError(f"invalid semver {version!r}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def canonical_payload(manifest: dict[str, Any]) -> bytes:
    """Signature payload: manifest without `signature`, compact JSON, sorted keys."""
    body = {key: value for key, value in manifest.items() if key != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_manifest(manifest: dict[str, Any], private_key: Any) -> dict[str, Any]:
    """Attach an Ed25519 signature to a manifest (used by the offline pack publisher)."""
    signed = {key: value for key, value in manifest.items() if key != "signature"}
    signature = private_key.sign(canonical_payload(signed))
    signed["signature"] = base64.b64encode(signature).decode("ascii")
    return signed


def verify(
    manifest: Any,
    pack_bytes: bytes,
    public_key: Ed25519PublicKey,
    *,
    active_version: int | None = None,
    app_version: str | None = None,
) -> dict[str, Any]:
    """Verify a pack + manifest pair. Returns the parsed pack or raises RulePackError."""
    _reject_forbidden_keys(manifest, "manifest")
    _validate_manifest(manifest)
    try:
        public_key.verify(
            base64.b64decode(manifest["signature"], validate=True),
            canonical_payload(manifest),
        )
    except (InvalidSignature, ValueError) as exc:
        raise RulePackError("manifest signature is invalid") from exc
    if hashlib.sha256(pack_bytes).hexdigest() != manifest["pack_sha256"]:
        raise RulePackError("pack SHA-256 does not match manifest")
    try:
        pack = json.loads(pack_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RulePackError("pack is not valid UTF-8 JSON") from exc
    _reject_forbidden_keys(pack, "pack")
    _validate_pack(pack)
    if pack["pack_version"] != manifest["pack_version"]:
        raise RulePackError("manifest and pack versions differ")
    if pack["ruleset_version"] != manifest["ruleset_version"]:
        raise RulePackError("manifest and pack ruleset versions differ")
    if app_version is not None and _semver_tuple(app_version) < _semver_tuple(manifest["min_app_version"]):
        raise RulePackError("app version is older than manifest min_app_version")
    if active_version is not None:
        if manifest["pack_version"] < active_version:
            raise RulePackError("rollback rejected: pack version is older than active version")
    return pack
