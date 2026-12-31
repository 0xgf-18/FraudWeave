"""W13: Security Center security events and correlated detections."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_security_center"
down_revision = "0004_analysis_jobs"
branch_labels = None
depends_on = None

_SEVERITIES = "severity IN ('info','low','medium','high','critical')"


def upgrade() -> None:
    op.create_table(
        "security_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="info"),
        sa.Column("source", sa.String(24), nullable=False),
        sa.Column(
            "device_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("devices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("subject_hash", sa.String(96), nullable=True),
        sa.Column(
            "payload",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(_SEVERITIES, name="ck_security_events_severity"),
    )
    op.create_index(
        "ix_security_events_type_occurred", "security_events", ["event_type", "occurred_at"]
    )
    op.create_index(
        "ix_security_events_subject_occurred", "security_events", ["subject_hash", "occurred_at"]
    )
    op.create_index(
        "ix_security_events_device_occurred", "security_events", ["device_id", "occurred_at"]
    )

    op.create_table(
        "detections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("subject_key", sa.String(128), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column(
            "device_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("devices.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "summary",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status_updated_by", sa.String(64), nullable=True),
        sa.Column("status_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "severity IN ('info','low','medium','high','critical')",
            name="ck_detections_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open','acknowledged','resolved','false_positive')",
            name="ck_detections_status",
        ),
        sa.UniqueConstraint("rule_id", "subject_key", name="uq_detections_rule_subject"),
    )
    op.create_index("ix_detections_status_last_seen", "detections", ["status", "last_seen_at"])


def downgrade() -> None:
    op.drop_index("ix_detections_status_last_seen", table_name="detections")
    op.drop_table("detections")
    op.drop_index("ix_security_events_device_occurred", table_name="security_events")
    op.drop_index("ix_security_events_subject_occurred", table_name="security_events")
    op.drop_index("ix_security_events_type_occurred", table_name="security_events")
    op.drop_table("security_events")
