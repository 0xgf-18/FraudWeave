"""W1: device app_version and opaque refresh-token sessions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_device_sessions"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("app_version", sa.String(32), nullable=True))
    op.create_table(
        "device_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "device_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("devices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("refresh_token_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_device_sessions_device_active", "device_sessions", ["device_id", "revoked_at"]
    )
    op.create_index(
        "ix_device_sessions_token_hash", "device_sessions", ["refresh_token_hash"], unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_device_sessions_token_hash", table_name="device_sessions")
    op.drop_index("ix_device_sessions_device_active", table_name="device_sessions")
    op.drop_table("device_sessions")
    op.drop_column("devices", "app_version")
