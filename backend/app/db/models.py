"""Persistence schema: devices, device sessions, decisions, append-only audit."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base

_DECISION_STATUSES = "'pending','provisional','confirmed','rejected','inconclusive'"
_RISK_BANDS = "'unknown','low','suspicious','high'"
JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    app_version: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DeviceSession(Base):
    """Opaque refresh-token session; only the SHA-256 hash of the token is stored."""

    __tablename__ = "device_sessions"
    __table_args__ = (
        Index("ix_device_sessions_device_active", "device_id", "revoked_at"),
        Index("ix_device_sessions_token_hash", "refresh_token_hash", unique=True),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DecisionRow(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        CheckConstraint(f"status IN ({_DECISION_STATUSES})", name="ck_decisions_status"),
        CheckConstraint(f"risk_band IN ({_RISK_BANDS})", name="ck_decisions_risk_band"),
        Index("ix_decisions_status_created", "status", "created_at"),
        Index("ix_decisions_artifact_hash", "artifact_hash"),
    )

    decision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    artifact_hash: Mapped[str | None] = mapped_column(String(71))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    risk_band: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    payload: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class EvidenceItem(Base):
    """Owner-scoped evidence metadata; raw bytes live only in the quarantine/vault directory."""

    __tablename__ = "evidence_items"
    __table_args__ = (
        CheckConstraint(
            "status IN ('quarantined','verified','rejected')", name="ck_evidence_status"
        ),
        Index("ix_evidence_device_created", "device_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_role: Mapped[str] = mapped_column(String(16), nullable=False, default="original")
    original_sha256: Mapped[str | None] = mapped_column(String(64))
    original_media_type: Mapped[str | None] = mapped_column(String(64))
    original_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    normalization: Mapped[str | None] = mapped_column(String(64))
    parent_artifact_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), index=True)
    provenance: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    transformation_metadata: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    processing_history: Mapped[list[dict[str, object]] | None] = mapped_column(JSON_TYPE)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="quarantined")
    analysis: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    storage_name: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImageAnalysisRun(Base):
    """Immutable image-authenticity analysis record linked to original/derived evidence."""

    __tablename__ = "image_analysis_runs"
    __table_args__ = (
        CheckConstraint("status IN ('completed','failed')", name="ck_image_analysis_status"),
        Index("ix_image_analysis_evidence_created", "evidence_id", "created_at"),
        Index("ix_image_analysis_device_created", "device_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    evidence_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evidence_items.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="completed")
    error: Mapped[str | None] = mapped_column(String(120))
    ruleset_version: Mapped[str] = mapped_column(String(32), nullable=False, default="image-1.0.0")
    metadata_json: Mapped[dict[str, object] | None] = mapped_column("metadata", JSON_TYPE)
    ocr: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    forensics: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    ai_detection: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    payment_verification: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    findings: Mapped[list[dict[str, object]] | None] = mapped_column(JSON_TYPE)
    summary: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    derived_artifact_ids: Mapped[list[str] | None] = mapped_column(JSON_TYPE)
    processing_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnalysisJob(Base):
    """Queued deep-analysis job; only the worker subprocess fetches link targets."""

    __tablename__ = "analysis_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed')", name="ck_analysis_job_status"
        ),
        Index("ix_analysis_jobs_status_created", "status", "created_at"),
        Index("ix_analysis_jobs_decision", "decision_id"),
        Index("ix_analysis_jobs_device", "device_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    decision_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("decisions.decision_id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    job_type: Mapped[str] = mapped_column(String(32), nullable=False, default="link_sandbox")
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    error_code: Mapped[str | None] = mapped_column(String(64))
    result: Mapped[dict[str, object] | None] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_occurred", "occurred_at"),)

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actor_type: Mapped[str] = mapped_column(String(24), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    prev_hash: Mapped[str | None] = mapped_column(String(64))
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)


_SEVERITIES = "'info','low','medium','high','critical'"
_DETECTION_STATUSES = "'open','acknowledged','resolved','false_positive'"


class SecurityEvent(Base):
    """Append-only security telemetry; payloads never hold raw content or secrets."""

    __tablename__ = "security_events"
    __table_args__ = (
        CheckConstraint(f"severity IN ({_SEVERITIES})", name="ck_security_events_severity"),
        Index("ix_security_events_type_occurred", "event_type", "occurred_at"),
        Index("ix_security_events_subject_occurred", "subject_hash", "occurred_at"),
        Index("ix_security_events_device_occurred", "device_id", "occurred_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="info")
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    device_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    subject_hash: Mapped[str | None] = mapped_column(String(96))
    payload: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Detection(Base):
    """Correlated finding from a deterministic detection rule over recent events."""

    __tablename__ = "detections"
    __table_args__ = (
        CheckConstraint(f"severity IN ({_SEVERITIES})", name="ck_detections_severity"),
        CheckConstraint(f"status IN ({_DETECTION_STATUSES})", name="ck_detections_status"),
        UniqueConstraint("rule_id", "subject_key", name="uq_detections_rule_subject"),
        Index("ix_detections_status_last_seen", "status", "last_seen_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_key: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    device_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("devices.id", ondelete="SET NULL")
    )
    summary: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status_updated_by: Mapped[str | None] = mapped_column(String(64))
    status_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ECGNode(Base):
    __tablename__ = "ecg_nodes"
    __table_args__ = (
        UniqueConstraint("scope_key", "node_type", "identity_hash", name="uq_ecg_node_identity"),
        Index("ix_ecg_nodes_scope_type", "scope_key", "node_type"),
        Index("ix_ecg_nodes_scope_seen", "scope_key", "last_seen_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), nullable=False)
    identity_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    trust_level: Mapped[str] = mapped_column(String(24), nullable=False, default="system_derived")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSON_TYPE, nullable=False, default=dict
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ECGEvidence(Base):
    __tablename__ = "ecg_evidence"
    __table_args__ = (
        UniqueConstraint("scope_key", "evidence_key", name="uq_ecg_evidence_key"),
        Index("ix_ecg_evidence_scope_status", "scope_key", "status"),
        Index("ix_ecg_evidence_scope_observed", "scope_key", "observed_at"),
        Index("ix_ecg_evidence_group", "scope_key", "independence_group"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False)
    evidence_key: Mapped[str] = mapped_column(String(160), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(160), nullable=False)
    detector: Mapped[str] = mapped_column(String(80), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    independence_group: Mapped[str] = mapped_column(String(80), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    verification: Mapped[str] = mapped_column(String(24), nullable=False, default="system_derived")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    payload: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ECGEdge(Base):
    __tablename__ = "ecg_edges"
    __table_args__ = (
        UniqueConstraint(
            "scope_key",
            "src_node_id",
            "dst_node_id",
            "edge_type",
            "evidence_id",
            "independence_group",
            name="uq_ecg_edge_fingerprint",
        ),
        Index("ix_ecg_edges_scope_src", "scope_key", "src_node_id"),
        Index("ix_ecg_edges_scope_dst", "scope_key", "dst_node_id"),
        Index("ix_ecg_edges_scope_type", "scope_key", "edge_type", "observed_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False)
    src_node_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ecg_nodes.id", ondelete="CASCADE"), nullable=False
    )
    dst_node_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ecg_nodes.id", ondelete="CASCADE"), nullable=False
    )
    evidence_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ecg_evidence.id", ondelete="CASCADE"), nullable=False
    )
    edge_type: Mapped[str] = mapped_column(String(48), nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    provenance: Mapped[str] = mapped_column(String(128), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    independence_group: Mapped[str] = mapped_column(String(80), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    attributes: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ECGSubmission(Base):
    __tablename__ = "ecg_submissions"
    __table_args__ = (
        Index("ix_ecg_submissions_scope_status", "scope_key", "status"),
        Index("ix_ecg_submissions_created", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False)
    report_kind: Mapped[str] = mapped_column(String(32), nullable=False, default="scam_report")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="unverified")
    indicators: Mapped[list[dict[str, object]]] = mapped_column(
        JSON_TYPE, nullable=False, default=list
    )
    message_fingerprint: Mapped[str | None] = mapped_column(String(128))
    payload_summary: Mapped[dict[str, object]] = mapped_column(
        JSON_TYPE, nullable=False, default=dict
    )
    verification_notes: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[str | None] = mapped_column(String(120))


class ECGCampaign(Base):
    __tablename__ = "ecg_campaigns"
    __table_args__ = (
        UniqueConstraint("scope_key", "campaign_key", name="uq_ecg_campaign_key"),
        Index("ix_ecg_campaigns_scope_assessment", "scope_key", "assessment"),
        Index("ix_ecg_campaigns_scope_seen", "scope_key", "last_observed"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False)
    campaign_key: Mapped[str] = mapped_column(String(64), nullable=False)
    assessment: Mapped[str] = mapped_column(String(48), nullable=False)
    activity_status: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    first_observed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_observed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    independent_report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    report_json: Mapped[dict[str, object]] = mapped_column(JSON_TYPE, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ECGCampaignEvidence(Base):
    __tablename__ = "ecg_campaign_evidence"
    __table_args__ = (
        UniqueConstraint("campaign_id", "evidence_id", name="uq_ecg_campaign_evidence"),
        Index("ix_ecg_campaign_evidence_campaign", "campaign_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ecg_campaigns.id", ondelete="CASCADE"), nullable=False
    )
    evidence_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ecg_evidence.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False, default="related")
    is_independent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
