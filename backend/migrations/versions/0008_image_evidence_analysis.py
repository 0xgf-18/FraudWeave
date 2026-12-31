"""Phase 4: image evidence provenance columns and analysis runs.

Revision ID: 0008_image_evidence_analysis
Revises: 0007_ecg_graph
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_image_evidence_analysis"
down_revision = "0007_ecg_graph"
branch_labels = None
depends_on = None
JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    for column in (
        sa.Column("parent_artifact_id", sa.Uuid(), nullable=True),
        sa.Column("provenance", JSON_TYPE, nullable=True),
        sa.Column("transformation_metadata", JSON_TYPE, nullable=True),
        sa.Column("processing_history", JSON_TYPE, nullable=True),
    ):
        op.add_column("evidence_items", column)
    op.create_index(
        "ix_evidence_items_parent_artifact_id", "evidence_items", ["parent_artifact_id"]
    )
    op.create_table(
        "image_analysis_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "evidence_id",
            sa.Uuid(),
            sa.ForeignKey("evidence_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "device_id",
            sa.Uuid(),
            sa.ForeignKey("devices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(16), nullable=False, server_default="completed"),
        sa.Column("error", sa.String(120), nullable=True),
        sa.Column("ruleset_version", sa.String(32), nullable=False, server_default="image-1.0.0"),
        sa.Column("metadata", JSON_TYPE, nullable=True),
        sa.Column("ocr", JSON_TYPE, nullable=True),
        sa.Column("forensics", JSON_TYPE, nullable=True),
        sa.Column("ai_detection", JSON_TYPE, nullable=True),
        sa.Column("payment_verification", JSON_TYPE, nullable=True),
        sa.Column("findings", JSON_TYPE, nullable=True),
        sa.Column("summary", JSON_TYPE, nullable=True),
        sa.Column("derived_artifact_ids", JSON_TYPE, nullable=True),
        sa.Column("processing_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('completed','failed')", name="ck_image_analysis_status"),
    )
    op.create_index(
        "ix_image_analysis_evidence_created", "image_analysis_runs", ["evidence_id", "created_at"]
    )
    op.create_index(
        "ix_image_analysis_device_created", "image_analysis_runs", ["device_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_image_analysis_device_created", table_name="image_analysis_runs")
    op.drop_index("ix_image_analysis_evidence_created", table_name="image_analysis_runs")
    op.drop_table("image_analysis_runs")
    op.drop_index("ix_evidence_items_parent_artifact_id", table_name="evidence_items")
    for name in (
        "processing_history",
        "transformation_metadata",
        "provenance",
        "parent_artifact_id",
    ):
        op.drop_column("evidence_items", name)
