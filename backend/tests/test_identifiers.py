from __future__ import annotations

import base64

import pytest

from app.security.identifiers import HmacIdentifierService, HmacKeyring, IdentifierKind


def key(byte: int) -> str:
    return base64.b64encode(bytes([byte]) * 32).decode()


def service(active: str = "v1", purpose: str = "graph") -> HmacIdentifierService:
    keyring = HmacKeyring(
        keys={"v1": bytes([1]) * 32, "v2": bytes([2]) * 32}, active_version=active
    )
    return HmacIdentifierService(keyring, purpose=purpose)


def test_identifier_is_stable_and_normalized() -> None:
    svc = service()
    a = svc.identifier(IdentifierKind.PHONE, "+92 300-1234567")
    b = svc.identifier(IdentifierKind.PHONE, "+923001234567")
    assert a == b
    assert a.startswith("phone:v1:")
    assert "3001234567" not in a


def test_domains_are_separated_by_kind_purpose_and_version() -> None:
    svc = service()
    assert svc.identifier(IdentifierKind.PHONE, "03001234567") != svc.identifier(
        IdentifierKind.WALLET, "03001234567"
    )
    assert svc.identifier(IdentifierKind.PHONE, "03001234567") != service(
        purpose="blocklist"
    ).identifier(IdentifierKind.PHONE, "03001234567")
    assert svc.identifier(IdentifierKind.PHONE, "03001234567") != service(active="v2").identifier(
        IdentifierKind.PHONE, "03001234567"
    )


def test_domain_normalization() -> None:
    svc = service()
    assert svc.identifier(IdentifierKind.DOMAIN, "WWW.Example.COM.") == svc.identifier(
        IdentifierKind.DOMAIN, "example.com"
    )


def test_keyring_rejects_short_keys_and_missing_active_version() -> None:
    with pytest.raises(ValueError):
        HmacKeyring(keys={"v1": b"short"}, active_version="v1")
    with pytest.raises(ValueError):
        HmacKeyring(keys={"v1": bytes([1]) * 32}, active_version="v2")


def test_from_json_parses_base64_keys() -> None:
    ring = HmacKeyring.from_json(f'{{"v1": "{key(7)}"}}', "v1")
    assert ring.keys["v1"] == bytes([7]) * 32
