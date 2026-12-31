"""Evidence Correlation Graph tables (Phase 3, additive).

Revision ID: 0007_ecg_graph
Revises: 0006_evidence_artifact_schema
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from app.db.models import (
    ECGCampaign,
    ECGCampaignEvidence,
    ECGEdge,
    ECGEvidence,
    ECGNode,
    ECGSubmission,
)

revision = "0007_ecg_graph"
down_revision = "0006_evidence_artifact_schema"
branch_labels = None
depends_on = None
TABLES = (
    ECGNode.__table__,
    ECGEvidence.__table__,
    ECGEdge.__table__,
    ECGSubmission.__table__,
    ECGCampaign.__table__,
    ECGCampaignEvidence.__table__,
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in TABLES:
        table.create(bind=bind, checkfirst=False)
    op.execute(sa.text("SELECT 1"))


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(TABLES):
        table.drop(bind=bind, checkfirst=False)
