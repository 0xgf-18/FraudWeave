"""Evidence artifact provenance schema (Phase 0, backward compatible).

Revision ID: 0006_evidence_artifact_schema
Revises: 0005_security_center
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_evidence_artifact_schema"
down_revision = "0005_security_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column in (
        sa.Column("artifact_role", sa.String(16), nullable=False, server_default="original"),
        sa.Column("original_sha256", sa.String(64), nullable=True),
        sa.Column("original_media_type", sa.String(64), nullable=True),
        sa.Column("original_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("normalization", sa.String(64), nullable=True),
    ):
        op.add_column("evidence_items", column)
    op.execute(
        "UPDATE evidence_items SET original_sha256 = sha256, "
        "original_media_type = media_type, original_size_bytes = size_bytes "
        "WHERE original_sha256 IS NULL"
    )


def downgrade() -> None:
    for name in (
        "normalization",
        "original_size_bytes",
        "original_media_type",
        "original_sha256",
        "artifact_role",
    ):
        op.drop_column("evidence_items", name)
