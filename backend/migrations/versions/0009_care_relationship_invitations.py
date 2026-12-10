"""Support clinician-initiated patient connection requests.

Revision ID: 0009_care_relationship_invitations
Revises: 0008_care_relationship_requests
Create Date: 2026-12-10
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_care_relationship_invitations"
down_revision: Union[str, None] = "0008_care_relationship_requests"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("care_relationships") as batch:
        batch.add_column(
            sa.Column(
                "initiated_by",
                sa.String(length=16),
                server_default=sa.text("'patient'"),
                nullable=False,
            )
        )
        batch.create_check_constraint(
            "ck_care_relationships_initiated_by",
            "initiated_by IN ('patient', 'clinician')",
        )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE care_relationships "
            "SET revoked_at = CURRENT_TIMESTAMP "
            "WHERE initiated_by = 'clinician' AND status = 'pending' "
            "AND revoked_at IS NULL"
        )
    )
    with op.batch_alter_table("care_relationships") as batch:
        batch.drop_constraint(
            "ck_care_relationships_initiated_by", type_="check"
        )
        batch.drop_column("initiated_by")
