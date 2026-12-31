"""ECG graph storage primitives: typed nodes, evidence lineage and edges."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ECGEdge,
    ECGEvidence,
    ECGNode,
)
from app.domain.ecg import ECG_RULESET_VERSION, ConfidenceOrdinal


def now_utc() -> datetime:
    return datetime.now(UTC)


def iso(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def h(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def ordinal(value: str | float | None) -> str:
    if isinstance(value, str):
        v = value.lower()
        if v in {"high", "strong", "confirmed"}:
            return ConfidenceOrdinal.HIGH.value
        if v in {"medium", "moderate", "likely"}:
            return ConfidenceOrdinal.MEDIUM.value
        return ConfidenceOrdinal.LOW.value
    if value is None:
        return ConfidenceOrdinal.LOW.value
    if value >= 0.8:
        return ConfidenceOrdinal.HIGH.value
    if value >= 0.6:
        return ConfidenceOrdinal.MEDIUM.value
    return ConfidenceOrdinal.LOW.value


def normalize_domain(value: str) -> str | None:
    raw = value.strip().lower().rstrip(".")
    if "://" in raw:
        raw = urlsplit(raw).hostname or ""
    if not raw or len(raw) > 253 or any(ch in raw for ch in " /\\@"):
        return None
    if "." not in raw and raw != "localhost":
        return None
    return raw


def normalize_url(value: str) -> tuple[str, str, str] | None:
    raw = value.strip()
    if len(raw) > 2048:
        return None
    parts = urlsplit(raw if "://" in raw else "http://" + raw)
    if parts.scheme.lower() not in {"http", "https"}:
        return None
    host = normalize_domain(parts.hostname or "")
    if not host:
        return None
    path = parts.path or "/"
    key = f"{parts.scheme.lower()}://{host}{':' + str(parts.port) if parts.port else ''}{path}"
    display = key[:240] + ("?…" if parts.query else "")
    return key, host, display


def normalize_phone(value: str) -> tuple[str, str] | None:
    digits = re.sub(r"\D", "", value)
    if len(digits) < 7 or len(digits) > 15:
        return None
    return "+" + digits, "+***" + digits[-4:]


def normalize_payment(value: str) -> tuple[str, str] | None:
    norm = re.sub(r"[\s-]", "", value.strip()).lower()
    if len(norm) < 6 or len(norm) > 128 or not re.fullmatch(r"[a-z0-9@._:+]+", norm):
        return None
    return norm, norm[:2] + "***" + norm[-4:]


def normalize_value(kind: str, value: str) -> tuple[str, str] | None:
    k = kind.strip().lower()
    if k in {"url", "link"}:
        n = normalize_url(value)
        return (n[0], n[2]) if n else None
    if k in {"domain", "host"}:
        d = normalize_domain(value)
        return (d, d) if d else None
    if k in {"phone", "phone_number", "phone_indicator"}:
        return normalize_phone(value)
    if k in {"payment", "payment_beneficiary", "wallet", "account", "iban", "beneficiary"}:
        return normalize_payment(value)
    if k in {"brand", "brand_identity"}:
        b = value.strip().lower()[:120]
        return (b, b) if len(b) >= 2 else None
    if k in {"message", "message_template", "template"}:
        b = value.strip().lower()[:200]
        return (b, "template:" + h("tpl", b)[:12]) if b else None
    return None


async def add_evidence(
    db: AsyncSession,
    scope_key: str,
    *,
    source_kind: str,
    source_id: str,
    detector: str,
    rule_version: str,
    evidence_ref: str,
    payload: dict | None = None,
    observed_at: datetime | None = None,
    confidence: str | float | None = None,
    verification: str = "system_derived",
    independence_group: str | None = None,
) -> ECGEvidence:
    observed = aware(observed_at) or now_utc()
    group = independence_group or h(scope_key, source_kind, source_id)[:32]
    key = h(scope_key, source_kind, source_id, detector, evidence_ref)[:80]
    existing = await db.scalar(
        select(ECGEvidence).where(
            ECGEvidence.scope_key == scope_key, ECGEvidence.evidence_key == key
        )
    )
    if existing is not None:
        return existing
    item = ECGEvidence(
        scope_key=scope_key,
        evidence_key=key,
        source_kind=source_kind,
        source_id=source_id,
        detector=detector,
        rule_version=rule_version or ECG_RULESET_VERSION,
        independence_group=group,
        evidence_ref=evidence_ref,
        confidence=ordinal(confidence),
        verification=verification,
        payload=payload or {},
        observed_at=observed,
    )
    db.add(item)
    await db.flush()
    return item


async def upsert_node(
    db: AsyncSession,
    scope_key: str,
    node_type: str,
    identity: str,
    *,
    label: str,
    metadata: dict | None = None,
    trust: str = "system_derived",
    observed_at: datetime | None = None,
) -> ECGNode:
    observed = aware(observed_at) or now_utc()
    ident = h(node_type, identity)[:64]
    node = await db.scalar(
        select(ECGNode).where(
            ECGNode.scope_key == scope_key,
            ECGNode.node_type == node_type,
            ECGNode.identity_hash == ident,
        )
    )
    if node is None:
        node = ECGNode(
            scope_key=scope_key,
            node_type=node_type,
            identity_hash=ident,
            label=label[:200],
            trust_level=trust,
            metadata_json=metadata or {},
            first_seen_at=observed,
            last_seen_at=observed,
        )
        db.add(node)
        await db.flush()
    else:
        node.last_seen_at = max(aware(node.last_seen_at) or observed, observed)
        if metadata:
            merged = dict(node.metadata_json or {})
            merged.update(metadata)
            node.metadata_json = merged
    return node


async def add_edge(
    db: AsyncSession,
    scope_key: str,
    src: ECGNode,
    dst: ECGNode,
    edge_type: str,
    ev: ECGEvidence,
    *,
    confidence: str | float | None = None,
    attributes: dict | None = None,
    observed_at: datetime | None = None,
    valid_to: datetime | None = None,
) -> ECGEdge:
    observed = aware(observed_at) or aware(ev.observed_at) or now_utc()
    existing = await db.scalar(
        select(ECGEdge).where(
            ECGEdge.scope_key == scope_key,
            ECGEdge.src_node_id == src.id,
            ECGEdge.dst_node_id == dst.id,
            ECGEdge.edge_type == edge_type,
            ECGEdge.evidence_id == ev.id,
            ECGEdge.independence_group == ev.independence_group,
        )
    )
    if existing is not None:
        existing.last_seen_at = max(aware(existing.last_seen_at) or observed, observed)
        if existing.status != "active":
            existing.status = "active"
        return existing
    edge = ECGEdge(
        scope_key=scope_key,
        src_node_id=src.id,
        dst_node_id=dst.id,
        evidence_id=ev.id,
        edge_type=edge_type,
        evidence_ref=ev.evidence_ref,
        provenance=f"{ev.detector}:{ev.source_kind}",
        confidence=ordinal(confidence if confidence is not None else ev.confidence),
        rule_version=ev.rule_version,
        independence_group=ev.independence_group,
        observed_at=observed,
        first_seen_at=observed,
        last_seen_at=observed,
        valid_from=observed,
        valid_to=aware(valid_to),
        attributes=attributes or {},
    )
    db.add(edge)
    await db.flush()
    return edge


async def set_evidence_status(
    db: AsyncSession, scope_key: str, evidence_id: str, status: str
) -> ECGEvidence | None:
    try:
        eid = UUID(evidence_id)
    except ValueError:
        return None
    ev = await db.scalar(
        select(ECGEvidence).where(ECGEvidence.id == eid, ECGEvidence.scope_key == scope_key)
    )
    if ev is None:
        return None
    ev.status = status
    edges = list(
        await db.scalars(
            select(ECGEdge).where(ECGEdge.scope_key == scope_key, ECGEdge.evidence_id == ev.id)
        )
    )
    for edge in edges:
        edge.status = status if status != "active" else "active"
        if status != "active":
            edge.valid_to = now_utc()
    await db.flush()
    return ev


async def expire_evidence(db: AsyncSession, scope_key: str, older_than: datetime) -> int:
    rows = list(
        await db.scalars(
            select(ECGEvidence).where(
                ECGEvidence.scope_key == scope_key,
                ECGEvidence.status == "active",
                ECGEvidence.observed_at < aware(older_than),
            )
        )
    )
    for ev in rows:
        ev.status = "expired"
        for edge in await db.scalars(select(ECGEdge).where(ECGEdge.evidence_id == ev.id)):
            edge.status = "expired"
            edge.valid_to = now_utc()
    await db.flush()
    return len(rows)


async def scoped_edges(
    db: AsyncSession,
    scope_key: str,
    *,
    since: datetime | None = None,
    edge_types: list[str] | None = None,
    limit: int = 5000,
) -> list[ECGEdge]:
    q = select(ECGEdge).where(ECGEdge.scope_key == scope_key, ECGEdge.status == "active")
    if since is not None:
        q = q.where(ECGEdge.observed_at >= aware(since))
    if edge_types:
        q = q.where(ECGEdge.edge_type.in_(edge_types))
    q = q.order_by(ECGEdge.observed_at.asc()).limit(max(1, min(limit, 5000)))
    return list(await db.scalars(q))


# END_G3
