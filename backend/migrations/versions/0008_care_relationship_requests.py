"""Require clinician acceptance after a patient grants summary access.

Revision ID: 0008_care_relationship_requests
Revises: 0007_organization_review_messages
Create Date: 2026-12-09
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_care_relationship_requests"
down_revision: Union[str, None] = "0007_organization_review_messages"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "uq_care_relationships_active_profile_clinician",
        table_name="care_relationships",
    )
    with op.batch_alter_table("care_relationships") as batch:
        batch.add_column(
            sa.Column(
                "status",
                sa.String(length=16),
                server_default=sa.text("'accepted'"),
                nullable=False,
            )
        )
        batch.create_check_constraint(
            "ck_care_relationships_status",
            "status IN ('pending', 'accepted', 'rejected')",
        )
    op.create_index(
        "uq_care_relationships_active_profile_clinician",
        "care_relationships",
        ["profile_id", "clinician_user_id"],
        unique=True,
        sqlite_where=sa.text(
            "revoked_at IS NULL AND status IN ('pending', 'accepted')"
        ),
        postgresql_where=sa.text(
            "revoked_at IS NULL AND status IN ('pending', 'accepted')"
        ),
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE care_relationships "
            "SET revoked_at = CURRENT_TIMESTAMP "
            "WHERE status = 'pending' AND revoked_at IS NULL"
        )
    )
    op.drop_index(
        "uq_care_relationships_active_profile_clinician",
        table_name="care_relationships",
    )
    with op.batch_alter_table("care_relationships") as batch:
        batch.drop_constraint("ck_care_relationships_status", type_="check")
        batch.drop_column("status")
    op.create_index(
        "uq_care_relationships_active_profile_clinician",
        "care_relationships",
        ["profile_id", "clinician_user_id"],
        unique=True,
        sqlite_where=sa.text("revoked_at IS NULL"),
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
