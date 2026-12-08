"""Add patient-consented clinician profile-summary relationships.

Revision ID: 0003_care_relationships
Revises: 0002_clinician_verifications
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_care_relationships"
down_revision: Union[str, None] = "0002_clinician_verifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "care_relationships",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("profile_id", sa.String(length=32), nullable=False),
        sa.Column("clinician_user_id", sa.String(length=32), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "scope = 'profile_summary'", name="ck_care_relationships_scope"
        ),
        sa.ForeignKeyConstraint(["clinician_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_care_relationships_clinician_user_id"),
        "care_relationships",
        ["clinician_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_care_relationships_profile_id"),
        "care_relationships",
        ["profile_id"],
        unique=False,
    )
    op.create_index(
        "uq_care_relationships_active_profile_clinician",
        "care_relationships",
        ["profile_id", "clinician_user_id"],
        unique=True,
        sqlite_where=sa.text("revoked_at IS NULL"),
        postgresql_where=sa.text("revoked_at IS NULL"),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Care relationship and consent history is retained; this migration is intentionally irreversible."
    )
